import * as pdfjsLib from "/js/pdfjs/pdf.min.js";
pdfjsLib.GlobalWorkerOptions.workerSrc = "/js/pdfjs/pdf.worker.min.js";

function rel(u) {
  var m = /^https?:\/\/(?:www\.)?mathelogisch\.at(\/[^?#]*)?(.*)$/i.exec(u);
  if (!m) return null;
  var p = m[1] || "/";
  if (!/\.[a-z0-9]+$/i.test(p) && !p.endsWith("/")) p += "/";
  return p + (m[2] || "");
}
function label(u) {
  if (/watch\?v=|youtu\.be\//.test(u)) return "Erklärvideo ansehen";
  if (/youtube\.com\/@/.test(u)) return "YouTube-Kanal MatheLOgisch";
  if (rel(u) === "/") return "Zur Startseite von MatheLOgisch";
  return "Link öffnen";
}

var MAXPX = 14e6; // Obergrenze Pixel pro Seite (iOS-Canvas-Limit)
async function renderPage(page, wrap, zoom) {
  zoom = zoom || 1;
  var vp1 = page.getViewport({ scale: 1 });
  var cssW = wrap.clientWidth || 600;
  var ratio = Math.min(window.devicePixelRatio || 1, 2) * zoom;
  var scale = (cssW * ratio) / vp1.width;
  var maxScale = Math.sqrt(MAXPX / (vp1.width * vp1.height));
  if (scale > maxScale) scale = maxScale;
  var vp = page.getViewport({ scale: scale });
  var canvas = document.createElement("canvas");
  canvas.width = Math.floor(vp.width);
  canvas.height = Math.floor(vp.height);
  await page.render({ canvasContext: canvas.getContext("2d"), viewport: vp }).promise;
  var old = wrap.querySelector("canvas");
  if (old) { wrap.replaceChild(canvas, old); wrap._scale = scale; return; }
  wrap._scale = scale; wrap._page = page;
  wrap.insertBefore(canvas, wrap.firstChild);
  var anns = await page.getAnnotations();
  anns.forEach(function (a) {
    var url = a.url || a.unsafeUrl;
    if (a.subtype !== "Link" || !url || !a.rect) return;
    var v = page.view, vw = v[2] - v[0], vh = v[3] - v[1];
    var x0 = Math.min(a.rect[0], a.rect[2]), x1 = Math.max(a.rect[0], a.rect[2]);
    var y0 = Math.min(a.rect[1], a.rect[3]), y1 = Math.max(a.rect[1], a.rect[3]);
    var x = (x0 - v[0]) / vw * vp1.width, w = (x1 - x0) / vw * vp1.width;
    var y = (v[3] - y1) / vh * vp1.height, h = (y1 - y0) / vh * vp1.height;
    var el = document.createElement("a");
    el.className = "hot";
    el.style.left = (x / vp1.width * 100) + "%";
    el.style.top = (y / vp1.height * 100) + "%";
    el.style.width = (w / vp1.width * 100) + "%";
    el.style.height = (h / vp1.height * 100) + "%";
    var local = rel(url);
    el.href = local || url;
    if (!local) { el.target = "_blank"; el.rel = "noopener"; }
    el.setAttribute("aria-label", label(url));
    wrap.appendChild(el);
  });
}

function nrm(s) { return s.toLowerCase().replace(/ä/g, "a").replace(/ö/g, "o").replace(/ü/g, "u").replace(/ß/g, "s"); }
async function jumpToHit(doc, host) {
  var m = /^#seite-(\d+)$/.exec(location.hash);
  if (!m) return;
  var n = Number(m[1]), wrap = host.querySelector('[data-n="' + n + '"]');
  if (!wrap) return;
  var hdr = document.querySelector("header");
  var off = (hdr ? hdr.getBoundingClientRect().height : 0) + 12;
  var target = wrap, extra = 0;
  var go = function () { window.scrollTo({ top: target.getBoundingClientRect().top + window.pageYOffset - off - extra, behavior: "auto" }); };
  go(); setTimeout(go, 250); setTimeout(go, 800);
  wrap.classList.add("hit");
  var qs = new URLSearchParams(location.search).get("s");
  if (!qs) return;
  var base = nrm(qs).split(/\s+/).filter(Boolean), terms = [];
  base.forEach(function (t) { terms.push(t); var u = t.replace(/ae/g, "a").replace(/oe/g, "o").replace(/ue/g, "u"); if (u !== t) terms.push(u); });
  try {
    var page = await doc.getPage(n);
    var tc = await page.getTextContent();
    var v = page.view, vw = v[2] - v[0], vh = v[3] - v[1];
    tc.items.forEach(function (it) {
      if (!it.str) return;
      var s = nrm(it.str);
      terms.forEach(function (t) {
        var i = -1;
        while ((i = s.indexOf(t, i + 1)) > -1) {
          var cw = it.width / s.length;
          var x = it.transform[4] + i * cw, w = t.length * cw, h = it.height || Math.abs(it.transform[3]) || 10;
          var el = document.createElement("span");
          el.className = "hl";
          el.style.left = ((x - v[0]) / vw * 100) + "%";
          el.style.top = ((v[3] - it.transform[5] - h * 0.95) / vh * 100) + "%";
          el.style.width = (w / vw * 100) + "%";
          el.style.height = (h * 1.15 / vh * 100) + "%";
          wrap.appendChild(el);
        }
      });
    });
    var first = wrap.querySelector(".hl");
    if (first) { target = first; extra = Math.round(window.innerHeight * 0.25); go(); }
  } catch (e) {}
}

async function run(box) {
  var host = box.querySelector(".pdf-pages");
  try {
    var doc = await pdfjsLib.getDocument({
      url: box.dataset.pdf,
      standardFontDataUrl: "/js/pdfjs/standard_fonts/"
    }).promise;
    host.textContent = "";
    var io = "IntersectionObserver" in window ? new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (!en.isIntersecting) return;
        io.unobserve(en.target);
        var n = Number(en.target.dataset.n);
        doc.getPage(n).then(function (p) { return renderPage(p, en.target); }).then(function () { en.target.classList.add("ready"); });
      });
    }, { rootMargin: "800px 0px" }) : null;
    for (var i = 1; i <= doc.numPages; i++) {
      var page = await doc.getPage(i);
      var vp = page.getViewport({ scale: 1 });
      var wrap = document.createElement("div");
      wrap.className = "pdf-page";
      wrap.dataset.n = i;
      wrap.style.aspectRatio = vp.width + " / " + vp.height;
      host.appendChild(wrap);
      wrap.id = "seite-" + i;
      if (io) io.observe(wrap);
      else renderPage(page, wrap);
    }
    jumpToHit(doc, host);
  } catch (err) {
    host.innerHTML = '<p class="pdf-error">Das Arbeitsblatt konnte nicht angezeigt werden. <a href="' + box.dataset.pdf + '">PDF öffnen</a></p>';
  }
}
document.querySelectorAll(".pdfview[data-pdf]").forEach(run);

// Beim Zoomen (Fingerzoom am Handy, Browser-Zoom) scharf nachzeichnen
(function () {
  var vv = window.visualViewport, timer = 0, busy = false;
  function sharpen() {
    if (busy) return;
    var z = vv ? vv.scale : 1;
    var cssZoom = Math.max(1, z);
    var vh = window.innerHeight;
    var pages = [].slice.call(document.querySelectorAll(".pdf-page.ready"));
    busy = true;
    var jobs = pages.filter(function (w) {
      var r = w.getBoundingClientRect();
      if (r.bottom < -vh || r.top > 2 * vh || !w._page) return false;
      var need = (w.clientWidth * Math.min(window.devicePixelRatio || 1, 2) * cssZoom);
      var r2 = w._scale ? (need / w._page.getViewport({ scale: 1 }).width) / w._scale : 1; return w._scale && (r2 > 1.15 || r2 < 0.6);
    });
    (async function () {
      for (var i = 0; i < jobs.length; i++) {
        try { await renderPage(jobs[i]._page, jobs[i], cssZoom); } catch (e) {}
      }
      busy = false;
    })();
  }
  function later() { clearTimeout(timer); timer = setTimeout(sharpen, 300); }
  if (vv) { vv.addEventListener("resize", later); }
  window.addEventListener("resize", later);
})();
