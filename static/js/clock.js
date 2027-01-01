// Show the current time in Yerevan. Without JavaScript only the city is shown.
(function () {
  const clocks = document.querySelectorAll(".clock");
  const format = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Yerevan",
    hour: "2-digit",
    minute: "2-digit",
  });
  function tick() {
    const now = format.format(new Date());
    clocks.forEach(function (clock) {
      const time = clock.querySelector("time");
      time.textContent = now;
      time.setAttribute("datetime", now);
      clock.hidden = false;
    });
  }
  tick();
  setInterval(tick, 30000);
})();
