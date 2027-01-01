// Type filter on the updates page. Without JavaScript the buttons stay hidden.
(function () {
  const bar = document.querySelector(".filters");
  const status = document.querySelector('[role="status"]');
  if (!bar) {
    return;
  }
  bar.hidden = false;
  bar.addEventListener("click", function (event) {
    const chosen = event.target.closest("button");
    if (!chosen) {
      return;
    }
    bar.querySelectorAll("button").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button === chosen));
    });
    let shown = 0;
    document.querySelectorAll(".month").forEach(function (month) {
      let inMonth = 0;
      month.querySelectorAll("li[data-type]").forEach(function (item) {
        item.hidden = chosen.dataset.filter !== "all" && item.dataset.type !== chosen.dataset.filter;
        inMonth += item.hidden ? 0 : 1;
      });
      month.hidden = inMonth === 0;
      shown += inMonth;
    });
    status.textContent = shown + (shown === 1 ? " update shown" : " updates shown");
  });
})();
