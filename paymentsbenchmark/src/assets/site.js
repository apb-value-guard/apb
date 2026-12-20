/* paymentsbenchmark.com · progressive enhancement only: motion, the request form helper and
   the click-to-load explainer video. Every word and number is already in the HTML. */
// ---- Motion: section fade-ins, bars, table marks and count-ups. Off with reduced motion. ----
(function () {
  if (!("IntersectionObserver" in window) || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var root = document.documentElement;
  var each = function (sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); };
  // Counts up to the figure already in the page, then puts that exact text back.
  function countUp(el) {
    var text = el.textContent, m = /^([0-9]+)([.]([0-9]+))?%$/.exec(text);
    if (!m) return;
    var to = parseFloat(text), dec = (m[3] || "").length, t0 = null;
    var step = function (ts) {
      if (t0 === null) t0 = ts;
      var p = Math.min(1, (ts - t0) / 1600);
      el.textContent = p < 1 ? (to * (1 - Math.pow(1 - p, 3))).toFixed(dec) + "%" : text;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (!e.isIntersecting) return;
      io.unobserve(e.target);
      e.target.classList.remove("wait");
      e.target.classList.add("is-in");
      if (e.target.hasAttribute("data-count")) countUp(e.target);
    });
  }, { rootMargin: "0px 0px -8% 0px" });
  each(".content>section,.content>.row2,.content>.row3", function (el) {
    if (el.getBoundingClientRect().top < window.innerHeight) return; // already fading in on load
    el.classList.add("wait");
    io.observe(el);
  });
  each("[data-inview],[data-count],.steps", function (el) { io.observe(el); });
  root.classList.add("anim");
})();

// ---- APB v3.1: pilot request. No server: it opens the visitor's own mail app. ----
(function () {
  var form = document.getElementById("pilot-form");
  if (!form) return;
  var status = document.getElementById("pilot-status");
  var to = form.getAttribute("action").replace(/^mailto:/, "");
  var labels = { name: "Name", email: "Work email", organization: "Organization", role: "Role", workflow: "Workflow type",
    current_level: "Current agent authority level", target_stage: "Target deployment stage", data: "Data availability",
    timing: "Preferred contact timing" };
  function text() {
    var lines = ["APB workflow assessment request", ""];
    Object.keys(labels).forEach(function (k) { lines.push(labels[k] + ": " + (form.elements[k].value || "").trim()); });
    lines.push("", "Consent to be contacted: yes");
    return lines.join("\n");
  }
  function valid() {
    var ok = true;
    ["name", "email", "organization"].forEach(function (k) {
      var el = form.elements[k];
      var v = el.value.trim();
      var bad = !v || (k === "email" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v));
      el.setAttribute("aria-invalid", bad ? "true" : "false");
      if (bad) ok = false;
    });
    if (!form.elements.consent.checked) ok = false;
    if (!ok) status.textContent = "Please add your name, a valid work email and your organization, and tick the consent box.";
    return ok;
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!valid()) return;
    window.location.href = "mailto:" + to + "?subject=" + encodeURIComponent("APB workflow assessment request") +
      "&body=" + encodeURIComponent(text());
    status.textContent = "Your mail app should open with the request. If it does not, use Copy request text and email " + to + ".";
  });
  document.getElementById("pilot-copy").addEventListener("click", function () {
    if (!valid()) return;
    var t = text();
    var done = function () { status.textContent = "Copied. Paste it into an email to " + to + "."; };
    var fail = function () { status.textContent = "Copy failed. Select and copy the fields manually."; };
    if (navigator.clipboard) navigator.clipboard.writeText(t).then(done, fail); else fail();
  });
})();

// ---- Click-to-load YouTube (privacy-enhanced). No YouTube request before the click. ----
(function () {
  document.querySelectorAll("[data-yt]").forEach(function (box) {
    var link = box.querySelector(".yt-poster");
    if (!link) return;
    link.addEventListener("click", function (e) {
      e.preventDefault();
      var id = box.getAttribute("data-yt");
      if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
      var frame = document.createElement("iframe");
      // Playback starts because the visitor clicked play.
      frame.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0";
      frame.title = "APB in 60 seconds";
      frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      frame.allowFullscreen = true;
      frame.referrerPolicy = "strict-origin-when-cross-origin";
      box.replaceChildren(frame);
      frame.focus();
    });
  });
})();
