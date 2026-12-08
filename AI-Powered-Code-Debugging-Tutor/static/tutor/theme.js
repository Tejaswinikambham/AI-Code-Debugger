(() => {
  const storageKey = "debugging-tutor-theme";
  const toggle = document.querySelector("#theme-toggle");
  const savedTheme = localStorage.getItem(storageKey);
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;

  function applyTheme(theme) {
    document.body.dataset.theme = theme;
    if (toggle) {
      const isDark = theme === "dark";
      toggle.textContent = isDark ? "☀️ Light mode" : "🌙 Dark mode";
      toggle.setAttribute("aria-pressed", String(isDark));
    }
  }

  applyTheme(savedTheme || (prefersDark ? "dark" : "light"));
  toggle?.addEventListener("click", () => {
    const nextTheme = document.body.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem(storageKey, nextTheme);
    applyTheme(nextTheme);
  });
})();
