(() => {
  const editor = document.querySelector("#test-case-formset");
  const template = document.querySelector("#empty-test-case-template");
  const list = document.querySelector("#test-case-list");

  if (!editor || !template || !list) return;

  const prefix = editor.dataset.prefix;
  const totalForms = editor.querySelector(`[name="${prefix}-TOTAL_FORMS"]`);
  const maxForms = editor.querySelector(`[name="${prefix}-MAX_NUM_FORMS"]`);

  const autoResize = (textarea) => {
    textarea.style.height = "auto";
    textarea.style.height = `${textarea.scrollHeight}px`;
  };

  const resizeTextareas = (root) => {
    root.querySelectorAll("textarea").forEach((textarea) => {
      autoResize(textarea);
      textarea.addEventListener("input", () => autoResize(textarea));
    });
  };

  resizeTextareas(list);

  list.addEventListener("click", (event) => {
    const addButton = event.target.closest(".add-test-case");
    if (!addButton || Number(totalForms.value) >= Number(maxForms.value)) return;

    const index = Number(totalForms.value);
    const markup = template.innerHTML.replaceAll("__prefix__", String(index));
    const fragment = document.createRange().createContextualFragment(markup);
    list.appendChild(fragment);
    totalForms.value = String(index + 1);
    const newRow = list.lastElementChild;
    resizeTextareas(newRow);
    newRow.querySelector("textarea")?.focus();
    list.querySelectorAll(".add-test-case").forEach((button) => {
      button.disabled = Number(totalForms.value) >= Number(maxForms.value);
    });
  });

  list.addEventListener("change", (event) => {
    if (event.target.matches('.remove-test-case input[type="checkbox"]')) {
      event.target.closest(".test-case-row").classList.toggle("marked-for-deletion", event.target.checked);
    }
  });

  list.querySelectorAll(".add-test-case").forEach((button) => {
    button.disabled = Number(totalForms.value) >= Number(maxForms.value);
  });
})();
