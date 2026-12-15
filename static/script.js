document.addEventListener("DOMContentLoaded", () => {
  // Confirm before deleting any task so accidental clicks do not lose data.
  const deleteForms = document.querySelectorAll("form[data-confirm-delete]");
  for (const form of deleteForms) {
    form.addEventListener("submit", (event) => {
      const promptMessage =
        form.getAttribute("data-confirm-delete") ||
        "Are you sure you want to delete this task?";
      if (!window.confirm(promptMessage)) {
        event.preventDefault();
      }
    });
  }
});
