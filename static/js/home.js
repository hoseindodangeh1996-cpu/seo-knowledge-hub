// Home page motion and search. The HTML is already complete without it.
(function () {
  const motion =
    !matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window;

  function whenSeen(element, run) {
    const observer = new IntersectionObserver(
      function (entries) {
        if (entries.some((entry) => entry.isIntersecting)) {
          observer.disconnect();
          run();
        }
      },
      { threshold: 0.25 }
    );
    observer.observe(element);
  }

  // Only what is still below the window is hidden first, so nothing seen disappears.
  function isBelow(element) {
    return motion && element.getBoundingClientRect().top > innerHeight;
  }

  // ---------- search ----------

  const panel = document.querySelector(".search");
  const data = JSON.parse(document.getElementById("search-data").textContent);
  const chips = panel.querySelector(".chips");
  const buttons = Array.from(chips.children);
  const text = panel.querySelector(".query-text");
  const count = panel.querySelector(".result-count");
  const status = panel.querySelector('[role="status"]');
  const list = document.getElementById("results");
  const control = panel.querySelector(".control");
  let shown = 0;
  let timer;
  let stopped = false;

  function add(parent, tag, className, content) {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = content;
    parent.appendChild(element);
    return element;
  }

  function show(index, animate) {
    const query = data.queries[index];
    shown = index;
    text.textContent = query.q;
    count.textContent = query.count + (query.count === 1 ? " update" : " updates") + ", newest first";
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    list.textContent = "";
    query.ids.forEach(function (id, i) {
      const item = data.items[id];
      const row = add(list, "li", animate ? "serp is-new" : "serp", "");
      row.style.setProperty("--i", i);
      add(row, "p", "serp-path", "updates › " + item.slug);
      add(add(row, "p", "serp-title", ""), "a", "", item.title).href = "updates/" + item.slug + "/";
      add(row, "p", "serp-meta", [item.date, item.source, item.type].join(" · "));
    });
  }

  function stop() {
    stopped = true;
    clearTimeout(timer);
    text.textContent = data.queries[shown].q;
    control.textContent = "Replay";
  }

  // Type each search once, then go back to the latest updates.
  function play(next) {
    const index = next % data.queries.length;
    const query = data.queries[index].q;
    let letters = 0;
    (function type() {
      text.textContent = query.slice(0, ++letters);
      if (letters < query.length) {
        timer = setTimeout(type, 60);
        return;
      }
      show(index, true);
      timer = setTimeout(index ? () => play(index + 1) : stop, index ? 2500 : 500);
    })();
  }

  function start(delay) {
    stopped = false;
    control.hidden = false;
    control.textContent = "Pause";
    timer = setTimeout(() => play(1), delay);
  }

  chips.hidden = false;
  buttons.forEach(function (button, index) {
    button.addEventListener("click", function () {
      stop();
      show(index, motion);
      status.textContent = count.textContent;
    });
  });
  control.addEventListener("click", function () {
    if (stopped) {
      start(0);
    } else {
      stop();
    }
  });
  function interrupt(event) {
    if (event.target !== control && !stopped) {
      stop();
    }
  }
  panel.addEventListener("mouseenter", interrupt);
  panel.addEventListener("focusin", interrupt);
  if (motion && data.queries.length > 1) {
    whenSeen(panel, function () {
      if (!stopped) {
        start(1200);
      }
    });
  }

  // ---------- pipeline ----------

  const pipeline = document.querySelector(".pipeline");
  if (isBelow(pipeline)) {
    pipeline.classList.add("armed");
    whenSeen(pipeline, () => pipeline.classList.add("run"));
  }

  // ---------- log replay ----------

  const run = document.querySelector(".console");
  if (run && motion) {
    const log = run.querySelector("pre");
    const lines = log.querySelectorAll(".line");
    const button = run.querySelector(".control");
    let next = 0;
    let ticking = null;
    let follow = true;

    function pause(label) {
      clearInterval(ticking);
      ticking = null;
      button.textContent = label;
    }

    function resume() {
      button.textContent = "Pause";
      ticking = setInterval(function () {
        const line = lines[next++];
        line.classList.add("is-shown");
        if (follow) {
          log.scrollTop = line.offsetTop + line.offsetHeight - log.clientHeight;
        }
        if (next === lines.length) {
          pause("Replay");
        }
      }, 90);
    }

    function restart() {
      lines.forEach((line) => line.classList.remove("is-shown"));
      run.classList.add("armed");
      log.scrollTop = 0;
      next = 0;
      follow = true;
      resume();
    }

    button.addEventListener("click", function () {
      if (ticking) {
        pause("Resume");
      } else if (next && next < lines.length) {
        resume();
      } else {
        restart();
      }
    });
    // A reader who scrolls the log keeps their place.
    ["wheel", "pointerdown", "keydown", "touchstart"].forEach(function (name) {
      log.addEventListener(name, () => (follow = false), { passive: true });
    });

    if (isBelow(run)) {
      run.classList.add("armed");
      whenSeen(log, function () {
        button.hidden = false;
        restart();
      });
    } else {
      button.textContent = "Replay";
      button.hidden = false;
    }
  }

  // ---------- journey ----------

  const journey = document.querySelector(".journey");
  if (journey && motion) {
    const steps = journey.querySelectorAll(".rail li");
    const cards = journey.querySelectorAll(".card");
    const progress = journey.querySelector(".progress");
    const wide = matchMedia("(min-width: 64rem)");

    function activate(index) {
      steps.forEach((step, i) => step.classList.toggle("is-active", i === index));
      cards.forEach((card, i) => card.classList.toggle("is-active", i === index));
      progress.style.transform = "scaleY(" + (index + 1) / steps.length + ")";
    }

    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            activate(Array.prototype.indexOf.call(steps, entry.target));
          }
        });
      },
      { rootMargin: "-45% 0px -45% 0px" }
    );
    steps.forEach((step) => observer.observe(step));
    // A keyboard user who reaches a link in a card sees that card.
    cards.forEach((card, i) => card.addEventListener("focusin", () => activate(i)));

    const arrange = () => journey.classList.toggle("is-sticky", wide.matches);
    wide.addEventListener("change", arrange);
    arrange();
  }
})();
