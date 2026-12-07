"""Run supported student languages in short-lived restricted Docker containers.

This is a local learning implementation, not a hardened public-code sandbox.
Submitted source is passed as data to a container and is never executed on the
Django host or mounted from the host filesystem.
"""

import logging

MAX_SOURCE_CHARS = 50_000
MAX_INPUT_CHARS = 10_000
MAX_OUTPUT_BYTES = 8_000
RUN_TIMEOUT_SECONDS = 10
MEMORY_LIMIT = "256m"

RUNNER_IMAGES = {
    "python": "python:3.12-slim",
    "c": "gcc:14",
    "cpp": "gcc:14",
    "java": "eclipse-temurin:21-jdk-noble",
}

# Student source and input are passed as environment variables. They are not
# inserted into these fixed command strings.
RUNNER_COMMANDS = {
    "python": [
        "python", "-I", "-B", "-c",
        "import io,os,sys; "
        "sys.stdin=io.TextIOWrapper(io.BytesIO(os.environ.get('TUTOR_INPUT','').encode()),encoding='utf-8'); "
        "namespace={'__name__':'__main__','__file__':'<student-submission>'}; "
        "exec(compile(os.environ['TUTOR_SOURCE'],'<student-submission>','exec'),namespace)",
    ],
    "c": [
        "sh", "-c",
        "printf '%s' \"$TUTOR_SOURCE\" > /tmp/main.c && "
        "printf '%s' \"$TUTOR_INPUT\" > /tmp/input.txt && "
        "gcc -std=c17 -O0 -pipe -o /tmp/program /tmp/main.c && "
        "/tmp/program < /tmp/input.txt",
    ],
    "cpp": [
        "sh", "-c",
        "printf '%s' \"$TUTOR_SOURCE\" > /tmp/main.cpp && "
        "printf '%s' \"$TUTOR_INPUT\" > /tmp/input.txt && "
        "g++ -std=c++17 -O0 -pipe -o /tmp/program /tmp/main.cpp && "
        "/tmp/program < /tmp/input.txt",
    ],
    "java": [
        "sh", "-c",
        "printf '%s' \"$TUTOR_SOURCE\" > /tmp/Main.java && "
        "printf '%s' \"$TUTOR_INPUT\" > /tmp/input.txt && "
        "javac -encoding UTF-8 -d /tmp /tmp/Main.java && "
        "java -Djava.io.tmpdir=/tmp -cp /tmp Main < /tmp/input.txt",
    ],
}

logger = logging.getLogger(__name__)


def _is_read_timeout(error) -> bool:
    """Recognize read timeouts, including ones wrapped by Windows named pipes."""
    pending = [error]
    seen = set()

    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue

        seen.add(id(current))

        if "read timed out" in str(current).lower():
            return True

        pending.append(getattr(current, "__cause__", None))
        pending.append(getattr(current, "__context__", None))

    return False


def run_code_case(language: str, source: str, input_data: str) -> dict:
    """Run one test case for a supported language in a fresh Docker container."""
    if language not in RUNNER_IMAGES:
        return {
            "status": "error",
            "error": "Execution is not available for this language yet.",
        }

    if len(source) > MAX_SOURCE_CHARS:
        return {
            "status": "error",
            "error": "Code is too long to run (50,000 character limit).",
        }

    if len(input_data) > MAX_INPUT_CHARS:
        return {
            "status": "error",
            "error": "Test input is too long to run (10,000 character limit).",
        }

    if "\0" in source or "\0" in input_data:
        return {
            "status": "error",
            "error": "Code and test input cannot contain null characters.",
        }

    try:
        import docker
        from docker.errors import DockerException, ImageNotFound
        from requests.exceptions import ConnectionError as RequestsConnectionError
        from requests.exceptions import ReadTimeout
    except ImportError:
        return {
            "status": "infrastructure_error",
            "error": (
                "Docker support is not installed. Install the project "
                "requirements and restart Django."
            ),
        }

    image = RUNNER_IMAGES[language]
    client = None
    container = None

    try:
        client = docker.from_env(timeout=5)

        try:
            client.images.get(image)
        except ImageNotFound:
            return {
                "status": "infrastructure_error",
                "error": (
                    f"Runner image is missing. Start Docker and run: "
                    f"docker pull {image}"
                ),
            }

        container = client.containers.create(
            image=image,
            command=RUNNER_COMMANDS[language],
            user="65534:65534",
            working_dir="/tmp",
            environment={
                "TUTOR_INPUT": input_data,
                "TUTOR_SOURCE": source,
            },
            network_disabled=True,
            read_only=True,
            mem_limit=MEMORY_LIMIT,
            nano_cpus=500_000_000,
            pids_limit=32,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            tmpfs={"/tmp": "rw,exec,nosuid,nodev,size=32m"},
            log_config=docker.types.LogConfig(
                type="json-file",
                config={"max-size": "64k", "max-file": "1"},
            ),
            detach=True,
        )

        container.start()

        try:
            wait_result = container.wait(timeout=RUN_TIMEOUT_SECONDS)
        except (ReadTimeout, RequestsConnectionError) as error:
            if isinstance(error, RequestsConnectionError) and not _is_read_timeout(error):
                raise

            try:
                container.kill()
            except (DockerException, ReadTimeout, RequestsConnectionError):
                logger.warning(
                    "Could not stop timed-out container cleanly",
                    exc_info=True,
                )

            return {
                "status": "timed_out",
                "error": (
                    f"Execution exceeded {RUN_TIMEOUT_SECONDS} seconds "
                    "and was stopped."
                ),
            }

        stdout = container.logs(stdout=True, stderr=False)
        stderr = container.logs(stdout=False, stderr=True)

        output_text = stdout[:MAX_OUTPUT_BYTES].decode(
            "utf-8",
            errors="replace",
        )
        error_text = stderr[:MAX_OUTPUT_BYTES].decode(
            "utf-8",
            errors="replace",
        )

        if len(stdout) > MAX_OUTPUT_BYTES:
            output_text += "\n[Output truncated]"

        if len(stderr) > MAX_OUTPUT_BYTES:
            error_text += "\n[Error output truncated]"

        exit_code = wait_result.get("StatusCode", 1)

        return {
            "status": "completed" if exit_code == 0 else "runtime_error",
            "output": output_text,
            "error": error_text,
            "exit_code": exit_code,
        }

    except docker.errors.APIError as error:
        detail = getattr(error, "explanation", None) or str(error)
        if not isinstance(detail, str):
            detail = str(detail)

        logger.exception("Docker rejected the isolated code runner request")
        return {
            "status": "infrastructure_error",
            "error": (
                "Docker could not start the isolated runner: "
                f"{detail[:400]}"
            ),
        }

    except (ReadTimeout, RequestsConnectionError):
        logger.exception("Could not communicate with Docker Desktop")
        return {
            "status": "infrastructure_error",
            "error": (
                "The connection to Docker Desktop timed out or was interrupted. "
                "Check that Docker Desktop is running, then try again."
            ),
        }

    except DockerException:
        logger.exception("Docker is unavailable")
        return {
            "status": "infrastructure_error",
            "error": "Docker is unavailable. Start Docker Desktop and try again.",
        }

    finally:
        if container is not None:
            try:
                container.remove(force=True)
            except (DockerException, ReadTimeout, RequestsConnectionError):
                logger.warning(
                    "Could not remove the runner container cleanly",
                    exc_info=True,
                )

        if client is not None:
            client.close()


def run_submission(language: str, source: str, test_cases: list[dict]) -> dict:
    """Run each saved case and compare normalized output when expected output exists."""
    cases = test_cases or [{"input_data": "", "expected_output": ""}]
    results = []

    for index, case in enumerate(cases, start=1):
        result = run_code_case(language, source, case["input_data"])
        result["case_number"] = index
        result["expected_output"] = case["expected_output"]

        if result["status"] == "completed":
            if case["expected_output"].strip():
                passed = result["output"].strip() == case["expected_output"].strip()
                result["status"] = "passed" if passed else "failed"
            else:
                result["status"] = "ran"

        results.append(result)

        # Stop after a timeout or infrastructure problem; don't repeat it
        # for every remaining test case.
        if result["status"] in {"infrastructure_error", "timed_out"}:
            break

    last_result = results[-1] if results else {}

    return {
        "results": results,
        "infrastructure_error": (
            last_result.get("error", "")
            if last_result.get("status") == "infrastructure_error"
            else ""
        ),
    }