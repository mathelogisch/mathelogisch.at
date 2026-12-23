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

async function renderPage(page, wrap) {
  var vp1 = page.getViewport({ scale: 1 });
  var cssW = wrap.clientWidth || 600;
  var ratio = Math.min(window.devicePixelRatio || 1, 2);
  var scale = (cssW * ratio) / vp1.width;
  var vp = page.getViewport({ scale: scale });
  var canvas = document.createElement("canvas");
  canvas.width = Math.floor(vp.width);
  canvas.height = Math.floor(vp.height);
  await page.render({ canvasContext: canvas.getContext("2d"), viewport: vp }).promise;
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
      if (io) io.observe(wrap);
      else renderPage(page, wrap);
    }
  } catch (err) {
    host.innerHTML = '<p class="pdf-error">Das Arbeitsblatt konnte nicht angezeigt werden. <a href="' + box.dataset.pdf + '">PDF öffnen</a></p>';
  }
}
document.querySelectorAll(".pdfview[data-pdf]").forEach(run);
