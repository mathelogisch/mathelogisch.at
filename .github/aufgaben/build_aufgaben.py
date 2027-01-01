#!/usr/bin/env python3
"""Baut aus Arbeitsblatt- und Kurzlösungs-PDF je Aufgabe eine eigene Seite.

Aufruf:  python3 build_aufgaben.py <Wurzelordner der Website>
Läuft in GitHub Actions bei jedem Push (siehe .github/workflows/pages.yml).
Eingabe:  arbeitsblaetter/<thema>.pdf  und  arbeitsblaetter/<thema>-loesungen.pdf
Ausgabe:  themenbereiche/<thema>/aufgabe-<n>/index.html (+ Bilder), Aufgabenliste
          auf der Themenseite, Sitemap- und Suchindex-Einträge.
"""
import glob, html, json, os, re, subprocess, sys, tempfile, unicodedata, datetime, urllib.request
from urllib.parse import quote
import pdfplumber
from PIL import Image, ImageDraw

DPI = 200
S = DPI / 72.0
XMIN, XMAX = 28, 428          # Seitenbreite des Ausschnitts in pt: knapp links von QR-Code bzw. Erklärvideo-Button
BASE = "https://www.mathelogisch.at"
root = os.path.abspath(sys.argv[1])
cfgdir = os.path.join(root, ".github", "aufgaben")
cfg = json.load(open(os.path.join(cfgdir, "config.json"), encoding="utf-8"))
tpl = open(os.path.join(cfgdir, "aufgabe-template.html"), encoding="utf-8").read()
TSLUGS = list(cfg["topics"])
EXTRA = ("quiz", "game")      # Elemente mit eigener, fertiger Seite; erkannt am Link /themenbereiche/quiz-… bzw. /themenbereiche/game-… im PDF


def maxw(px):
    # Schrift im Bild höchstens so groß wie die größte Überschrift (1.7rem); 10 pt bei 200 dpi = 27.8 px
    return "calc(1.7rem*%.3f)" % (px / 27.8)


def endbox(slug, name):
    k = TSLUGS.index(slug) if slug in TSLUGS else -1
    btns = ""
    if 0 <= k + 1 < len(TSLUGS):
        nx = TSLUGS[k + 1]
        btns += '<a class="btn-f" href="/themenbereiche/%s/">Zum nächsten Thema</a>' % nx
        btns += '<a class="btn-o" href="/themenbereiche/">Zur Übersicht</a>'
    else:
        btns = '<a class="btn-f" style="grid-column:1/-1" href="/themenbereiche/">Zur Übersicht</a>'
    return '<div class="endbox"><div class="btns2">%s</div></div>\n' % btns


TODAY = datetime.date.today().isoformat()


def git_date(root, *paths, default=None):
    """Datum (JJJJ-MM-TT) der letzten Git-Änderung der Dateien, sonst heute."""
    try:
        ex = [p for p in paths if os.path.exists(os.path.join(root, p))]
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--"] + ex, cwd=root, capture_output=True, text=True, timeout=30).stdout.strip() if ex else ""
        return out or (TODAY if default is None else default)
    except Exception:
        return TODAY if default is None else default


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def ytid(uri):
    m = re.search(r"youtube\.com/watch\?[^#]*?v=([\w-]{11})", uri or "") or re.search(r"youtu\.be/([\w-]{11})", uri or "")
    return m.group(1) if m else None


def parse(path):
    """Orientierung an den QR-Codes (YouTube-Links): je Video ein Element.
    -> Liste [{"video", "n" (Aufgabennummer oder None), "segs", "qr", "text"}] in Lesereihenfolge,
       dazu die Quiz-Links des Dokuments."""
    items, quiz = [], []
    with pdfplumber.open(path) as pdf:
        for pi, p in enumerate(pdf.pages):
            lines = p.extract_text_lines()
            annots = p.annots or []
            stop = float(p.height) - 50
            quiztops, qboxes, qrawtops = [], [], []
            for a in annots:
                u = a.get("uri") or ""
                if re.search(r"/themenbereiche/(?:quiz|game)-[a-z-]+", u):
                    qt = float(a["top"])
                    for l in lines:        # Überschrift „Quiz: …“ über dem Kasten gehört zum Quiz
                        if re.match(r"^Quiz\s*:", nfkc(l["text"]).strip()) and qt - 40 <= l["top"] <= qt + 5:
                            qt = min(qt, float(l["top"]) - 2)
                    quiztops.append(qt)
                    m = re.search(r"(/themenbereiche/(?:quiz|game)-[a-z-]+)/?(?![a-z-])", u)
                    if m:
                        qnorm = m.group(1) + "/"
                    if m and qnorm not in quiz:
                        quiz.append(qnorm)
                    if m:
                        qboxes.append((qt, qnorm))
                        qrawtops.append(float(a["top"]))
                if u.rstrip("/") == "http://www.mathelogisch.at" and a["top"] > 700:
                    stop = min(stop, float(a["top"]) - 3)
            # Zwischenüberschriften des Arbeitsblatts (große Schrift, z. B. „Normalverteilung“) gehören zu keiner Aufgabe
            secheads = []
            for l in lines:
                try:
                    sz = max(c["size"] for c in l["chars"])
                except Exception:
                    continue
                tt = nfkc(l["text"]).strip()
                if sz >= 17 and float(l["top"]) > 80 and not re.match(r"^Aufgabe\s+\d+", tt) and len(tt) > 2:
                    secheads.append(float(l["top"]))
            # Kopfzeile der Seite (Logo + Trennlinie ganz oben) gehört zu keiner Aufgabe
            hdr = 0.0
            for sh in list(p.lines) + list(p.rects):
                if float(sh["top"]) < 62 and float(sh["x1"]) - float(sh["x0"]) > 400 and float(sh["bottom"]) - float(sh["top"]) < 3:
                    hdr = max(hdr, float(sh["bottom"]) + 2)
            vids, qrs = [], {}
            for a in sorted(annots, key=lambda a: (a["top"], a["x0"])):
                vid = ytid(a.get("uri"))
                if not vid:
                    continue
                if any(abs(float(a["top"]) - t) < 8 for t in qrawtops):
                    continue          # Video-Link im Quiz-Kasten gehört zum Quiz
                r = (float(a["top"]), float(a["bottom"]), float(a["x0"]), float(a["x1"]), vid)
                same = [v for v in vids if v[4] == vid and abs(v[0] - r[0]) < 4]
                if same:
                    qrs.setdefault((same[0][4], same[0][0]), []).append(r)
                    continue
                vids.append(r)
                qrs[(vid, r[0])] = [r]
            heads = []
            for l in lines:
                t = nfkc(l["text"]).strip()
                m = re.match(r"^Aufgabe\s+(\d+)\b\s*(.*)$", t)
                if m and l["x0"] < 70 and len(t) < 70:
                    heads.append((float(l["top"]), int(m.group(1)), m.group(2).strip(" ()–-:")))
            # Start je Element: Überschrift knapp über dem QR-Code, sonst knapp über dem QR-Code selbst
            starts = []
            for vt, vb, vx0, vx1, vid in vids:
                cand = [h for h in heads if vt - 45 <= h[0] <= vt + 2]
                if cand:
                    h = max(cand)
                    starts.append((h[0] - 6, h[1], h[2]))
                else:
                    near = [float(l["top"]) for l in lines if l["x0"] < 70 and vt - 32 <= l["top"] <= vt + 2]
                    starts.append(((min(near) - 5) if near else (vt - 8), None, ""))
            for i, (vt, vb, vx0, vx1, vid) in enumerate(vids):
                y0 = max(starts[i][0], 20.0, hdr)
                y1 = (starts[i + 1][0] - 4) if i + 1 < len(vids) else stop
                for q in quiztops:        # Quiz-Bereich gehört nicht zum Element
                    if y0 + 30 < q < y1:
                        y1 = q - 4
                y1 = min(y1, stop)
                for hq in secheads:
                    if y0 + 30 < hq < y1:
                        y1 = hq - 4
                if y1 - y0 < 30:
                    continue
                try:
                    cr = p.crop((0, y0, min(420, p.width), min(y1, p.height)))
                    txt = [nfkc(x["text"]).strip() for x in cr.extract_text_lines()]
                except Exception:
                    txt = []
                txt = [x for x in txt if not re.match(r"^Aufgabe\s+\d+\b", x) and len(x) > 2]
                items.append({"video": vid, "n": starts[i][1], "sub": starts[i][2], "segs": [(pi, y0, y1)], "qr": [(pi, r[2], r[0], r[3], r[1]) for rr in qrs.values() for r in rr if r[2] >= 300],
                              "text": " ".join(txt), "lines": txt})
            # Fortsetzung des vorigen Elements (Inhalt über dem ersten Element der Seite)
            if vids and items and pi > 0:
                first = max(starts[0][0], 20.0)
                hl = min([h for h in secheads if h < first] + [first])
                lead = [l for l in lines if 66 <= l["top"] < hl - 8 and l["bottom"] < stop]
                prev = [it for it in items if "segs" in it and it["segs"][0][0] < pi]
                if lead and prev:
                    prev[-1]["segs"].append((pi, max(20.0, hdr), hl - 4))
            for qt, qp in qboxes:
                if not any(it.get("quizpath") == qp for it in items):
                    items.append({"quizpath": qp, "page": pi, "top": qt})
    items.sort(key=lambda it: (it["page"], it["top"]) if "quizpath" in it else (it["segs"][0][0], it["segs"][0][1]))
    return items, quiz


def render_pages(path, tmp, tag):
    out = {}
    subprocess.run(["pdftoppm", "-r", str(DPI), "-png", path, os.path.join(tmp, tag)], check=True)
    for f in glob.glob(os.path.join(tmp, tag + "-*.png")):
        out[int(re.search(r"-(\d+)\.png$", f).group(1)) - 1] = f
    return out


def crop_task(t, pages):
    parts = []
    for (pi, y0, y1) in t["segs"]:
        im = Image.open(pages[pi]).convert("RGB")
        d = ImageDraw.Draw(im)
        for (qp, x0, ty, x1, ty1) in t["qr"]:
            if qp == pi:
                d.rectangle(((x0 - 3) * S, (ty - 3) * S, (x1 + 3) * S, (ty1 + 3) * S), fill="white")
        parts.append(im.crop((int(XMIN * S), int(y0 * S), int(XMAX * S), int(min(y1 * S, im.height)))))
    h = sum(p.height for p in parts)
    img = Image.new("RGB", (parts[0].width, h), "white")
    y = 0
    for p in parts:
        img.paste(p, (0, y)); y += p.height
    g = img.convert("L").point(lambda v: 255 if v > 244 else 0).convert("L")
    # Zeilen mit Inhalt (dunkle Pixel = 0 im Binärbild -> invertieren)
    inv = g.point(lambda v: 255 - v)
    bb = inv.getbbox()
    if not bb:
        return None
    top = max(bb[1] - int(5 * S), 0)
    bot = min(bb[3] + int(6 * S), img.height)
    # volle, feste Seitenbreite: alle Aufgaben erscheinen im gleichen Maßstab
    return img.crop((0, top, img.width, bot))


def esc(s):
    return html.escape(s, quote=True)


def short(txt, n):
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) <= n:
        return txt
    cut = txt[:n].rsplit(" ", 1)[0].rstrip(" ,;:.-–=⋅·(")
    return cut + " …"


def clean_for_text(txt):
    txt = re.sub(r"[⋅·]+", "·", txt)
    return re.sub(r"\s+", " ", txt).strip()


def oembed_title(vid):
    try:
        url = "https://www.youtube.com/oembed?format=json&url=" + quote("https://www.youtube.com/watch?v=" + vid, safe="")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as r:
            return (json.load(r).get("title") or "").strip() or None
    except Exception:
        return None


def quiz_label(path):
    w = path.strip("/").split("/")[-1].split("-")
    return " ".join(x if x == "zu" else x.capitalize() for x in w)


def build_topic(slug, name):
    ws = os.path.join(root, "arbeitsblaetter", slug + ".pdf")
    ls = os.path.join(root, "arbeitsblaetter", slug + "-loesungen.pdf")
    if not os.path.exists(ws):
        print("kein Arbeitsblatt:", slug); return []
    iw, quiz = parse(ws)
    isol = parse(ls)[0] if os.path.exists(ls) else []
    sol_by_vid = {}
    for x in isol:
        if "quizpath" in x:
            continue
        sol_by_vid.setdefault(x["video"], x)
    if not iw:
        print("keine QR-Codes erkannt:", slug); return []
    done, seen_n, k_info, k_vq = [], set(), 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        pw = render_pages(ws, tmp, "w")
        pl = render_pages(ls, tmp, "l") if isol else {}
        # Games aus der config.json ergänzen, falls das PDF (noch) keinen Game-Link enthält
        for gm in cfg.get("games", {}).get(slug, []):
            if any(x.get("quizpath") == gm["path"] for x in iw):
                continue
            pos = [i for i, x in enumerate(iw) if gm.get("after") is not None and gm["after"] in (x.get("n"), x.get("quizpath"))]
            iw.insert(pos[-1] + 1 if pos else len(iw), {"quizpath": gm["path"]})
        isgame = lambda x: "/game-" in x["quizpath"]
        nq = sum(1 for x in iw if "quizpath" in x and not isgame(x))
        ng = sum(1 for x in iw if "quizpath" in x and isgame(x))
        for t in iw:
            if "quizpath" in t:
                gm = isgame(t)
                done.append({"kind": "game" if gm else "quiz", "label": ("Game" if gm else "Quiz") if (ng if gm else nq) == 1 else quiz_label(t["quizpath"]), "sub": "", "key": t["quizpath"].strip("/").split("/")[-1],
                             "path": t["quizpath"], "n": None, "size": None, "lo": None, "video": None, "vtitle": None, "text": ""})
                continue
            sub = t.get("sub") or ""
            is_vq = False
            if t["n"] is not None:
                if t["n"] in seen_n:
                    continue
                seen_n.add(t["n"]); kind, label, key = "aufgabe", "Aufgabe %d" % t["n"], "aufgabe-%d" % t["n"]
            elif re.search(r"video-?quiz|quiz zum thema", t["text"], re.I):
                k_vq += 1; is_vq = True; kind, label, key = "info", "Video-Quiz %d" % k_vq, "video-quiz-%d" % k_vq
                m = re.search(r"Thema:?\s*(.*?)\s*(?:mit\s+\d+\s+Fragen.*)?$", t["text"], re.I)
                sub = m.group(1).strip() if m and m.group(1) else ""
                label = "Video-Quiz (%s)" % sub if sub else "Video-Quiz"; sub = ""
            else:
                k_info += 1; kind, key = "info", "info-%d" % k_info
                ls_ = t.get("lines") or []
                first = ls_[0] if ls_ else ""
                if len(ls_) > 1 and len(first) >= 40 and ":" not in first and not re.search(r"[.?!]$", first):
                    first = first + " " + ls_[1]
                sub = short(re.sub(r"^Infovideo\s*", "", first), 80) if len(t["text"]) < 260 else ""
                label = "Infovideo" if sub else "Infovideo %d" % k_info
            im = crop_task(t, pw)
            if im is None:
                continue
            old_key, key = key, "v-" + t["video"]
            d = os.path.join(root, "themenbereiche", slug, key)
            os.makedirs(d, exist_ok=True)
            if not is_vq:
                im.save(os.path.join(d, "aufgabe.webp"), "WEBP", quality=86, method=6)
            lo = None
            if kind == "aufgabe" and t["video"] in sol_by_vid:
                lim = crop_task(sol_by_vid[t["video"]], pl)
                if lim is not None:
                    lim.save(os.path.join(d, "loesung.webp"), "WEBP", quality=86, method=6)
                    lo = lim.size
            done.append({"kind": kind, "label": label, "sub": sub, "key": key, "n": t["n"], "size": im.size, "lo": lo, "vq": is_vq, "old": old_key, "video": t["video"],
                         "vtitle": oembed_title(t["video"]), "text": clean_for_text(t["text"])})
    last_aufg = max([i for i, x in enumerate(done) if x["kind"] == "aufgabe"], default=-1)
    qbtn = ""
    def href_of(o):
        return o["path"] if o["kind"] in EXTRA else "/themenbereiche/%s/%s/" % (slug, o["key"])
    def opt_label(o):
        if o["kind"] == "aufgabe":
            return o["label"]
        if o.get("vq") and o["sub"]:
            return "Video-Quiz (%s)" % o["sub"]
        return o["label"]
    def select_html(cur):
        return ('<select class="mid navsel" aria-label="Aufgabe auswählen" onchange="if(this.value)location.href=this.value">%s</select>'
                % "".join('<option value="%s"%s>%s</option>' % (href_of(o), " selected" if o is cur else "", esc(opt_label(o))) for o in done))
    refw = max([x["size"][0] for x in done if x.get("size")] or [1200])
    for k, it in enumerate(done):
        if it["kind"] in EXTRA:
            continue
        path = "/themenbereiche/%s/%s/" % (slug, it["key"])
        n, label = it["n"], it["label"]
        full = label + (" (%s)" % it["sub"] if it["sub"] else "")
        shown = label if it["kind"] == "info" else full
        if it["kind"] == "aufgabe":
            titles = ["%s: %s mit Video und Lösung" % (name, full), "%s: %s – Video & Lösung" % (name, full), "%s: %s" % (name, full), "%s: %s" % (name, label)]
            tail = " Mit Erklärvideo und Kurzlösung."
        else:
            titles = ["%s: %s mit Erklärvideo" % (name, full), "%s: %s – Erklärvideo" % (name, full), "%s: %s" % (name, full), "%s: %s" % (name, label)]
            tail = " Mit Erklärvideo."
        titles.append("%s: %s" % (name, re.sub(r"\s*\(.*\)\s*$", "", label)))
        title = next((t_ for t_ in titles if len(t_) <= 65), titles[-1])     # zu lange Titel kürzt Google ab
        for n_core, tl in ((105, tail), (85, tail), (65, tail), (65, "")):
            core = short(it["text"], n_core)
            lead = it["vtitle"] if (it["kind"] == "info" and it["vtitle"]) else core
            lead = short(lead, n_core + 20) if not lead.endswith("…") else lead
            desc = "%s zu %s%s%s" % (label, name, (": " + (lead if lead.endswith("…") else lead.rstrip(".") + ".")) if lead else ".", tl)
            if len(desc) <= 165:
                break
        if it.get("vq"):
            desc = "Erklärvideo zum %s aus dem Arbeitsblatt %s von MatheLOgisch." % (label, name)
        alt = "%s, %s: %s" % (label, name, short(it["text"], 300))
        def arrow(j, word, sym):
            o = done[j]
            return '<a class="arr" href="%s" title="%s" aria-label="%s: %s">%s</a>' % (href_of(o), o["label"], word, o["label"], sym)
        prev_a = arrow(k - 1, "Vorheriges Element", "←") if k > 0 else "<span></span>"
        next_a = arrow(k + 1, "Nächstes Element", "→") if k < len(done) - 1 else "<span></span>"
        vid = ""
        if it["video"]:
            v = it["video"]
            vt = esc(it["vtitle"]) if it["vtitle"] else ""
            vid = ('<section class="aufg-video">%s<div class="vcard solo"><button type="button" class="vthumb" data-id="%s" aria-label="Video abspielen: %s %s">'
                   '<img src="https://i.ytimg.com/vi/%s/hqdefault.jpg" alt="" width="480" height="360" loading="lazy"><span class="vplay"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z" fill="#fff"/></svg></span></button></div></section>'
                   % ((('<h2>Erklärvideo</h2>' if not it["kind"] == "info" else "") + ""), v, esc(name), label, v))
        loes = ""
        if it["lo"]:
            loes = ('<details class="loes"><summary class="btn-f">Kurzlösung anzeigen</summary><figure class="aufg aufg-lo" style="width:%d%%;max-width:%s"><img src="%sloesung.webp" alt="Kurzlösung zu %s, %s" width="%d" height="%d" loading="lazy"></figure></details>'
                    % (max(30, min(100, round(100.0 * it["lo"][0] / (it["size"][0] if it.get("size") else refw)))), maxw(it["lo"][0]), path, label, esc(name), it["lo"][0], it["lo"][1]))
        quizbox = ""
        if qbtn and k == last_aufg:
            quizbox = '<div class="aufg-quiz"><p>Alle Aufgaben geschafft? Teste dein Wissen im Quiz.</p><p>%s</p></div>' % qbtn
        ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Startseite", "item": BASE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Themenbereiche", "item": BASE + "/themenbereiche/"},
                {"@type": "ListItem", "position": 3, "name": name, "item": BASE + "/themenbereiche/%s/" % slug},
                {"@type": "ListItem", "position": 4, "name": label, "item": BASE + path}]},
              {"@context": "https://schema.org", "@type": "LearningResource", "name": "%s: %s" % (name, label),
               "description": desc, "url": BASE + path, "inLanguage": "de-AT", "isAccessibleForFree": True,
               "learningResourceType": (["Übungsaufgabe", "Erklärvideo", "Kurzlösung"] if it["kind"] == "aufgabe" else ["Erklärvideo", "Lerntext"]),
               "educationalLevel": "Oberstufe (AHS/BHS)",
               "about": {"@type": "Thing", "name": name}, "audience": {"@type": "EducationalAudience", "educationalRole": "student"},
               "isPartOf": {"@type": "CreativeWork", "name": name, "url": BASE + "/themenbereiche/%s/" % slug},
               "author": {"@type": "Person", "name": "MatheLOgisch", "url": BASE + "/"}, "dateModified": TODAY}]
        ldh = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + "</script>\n" for x in ld)
        rep = {"@@TITLE@@": esc(title), "@@DESC@@": esc(desc), "@@SLUG@@": slug, "@@KEY@@": it["key"], "@@LABEL@@": esc(shown),
               "@@TOPIC@@": esc(name), "@@LD@@": ldh, "@@SELECT@@": select_html(it),
               "@@FIG@@": ("" if it["kind"] == "info" else
                           '<figure class="aufg" style="max-width:%s"><img src="%saufgabe.webp" width="%d" height="%d" alt="%s"></figure>\n<p class="aufg-zoomhint">Zum Vergrößern auf die Aufgabe tippen.</p>\n' % (maxw(it["size"][0]), path, it["size"][0], it["size"][1], esc(alt))),
               "@@IMG@@": path + "aufgabe.webp", "@@IW@@": str(it["size"][0]), "@@IH@@": str(it["size"][1]),
               "@@ALT@@": esc(alt), "@@VIDEO@@": vid, "@@LOES@@": loes, "@@QUIZ@@": quizbox, "@@PREV@@": prev_a, "@@NEXT@@": next_a,
               "@@MAILSUBJ@@": quote("Fehler in %s, %s" % (name, label)), "@@WUNSCHSUBJ@@": quote("Wunsch für neue Aufgaben: " + name), "@@SRTEXT@@": esc(short(it["text"], 600)), "@@ENDBOX@@": (endbox(slug, name) if k == len(done) - 1 else "")}
        page = tpl
        for a_, b_ in rep.items():
            page = page.replace(a_, b_)
        open(os.path.join(root, "themenbereiche", slug, it["key"], "index.html"), "w", encoding="utf-8").write(page)
    # Liste auf der Themenseite
    tp = os.path.join(root, "themenbereiche", slug, "index.html")
    if os.path.exists(tp) and done:
        s_ = open(tp, encoding="utf-8").read()
        def chips(sel):
            return "".join('<li><a%s href="%s" aria-label="%s">%s</a></li>' % (' class="qchip"' if it["kind"] in EXTRA else "", href_of(it), it["label"], (str(it["n"]) if it["kind"] == "aufgabe" else ("Video-Quiz (%s)" % it["sub"] if it.get("vq") and it["sub"] else it["label"]))) for it in sel)
        block = '<section class="aufgliste"><h2>Einzeln durcharbeiten</h2><p>Alles in der Reihenfolge des Arbeitsblatts. Jeder Eintrag hat eine eigene Seite.</p><ul class="aufgrid">%s</ul>' % chips(done)
        block += '<p class="modeswitch"><button type="button" class="btn-o" data-mode="wahl">Andere Ansicht wählen</button></p></section>'
        block = block.replace('<section class="aufgliste">', '<section class="aufgliste" id="einzeln" hidden>', 1)
        wahl = ('<section class="modechoose" id="wahl"><h2>Wie möchtest du üben?</h2><div class="modegrid">'
                '<button type="button" class="modebtn" data-mode="blatt"><b>Ganzes Arbeitsblatt</b></button>'
                '<a class="modebtn" href="%s"><b>Schritt für Schritt</b></a>'
                '</div><noscript><style>#blatt[hidden],#einzeln[hidden]{display:block!important}.modechoose,.modeswitch{display:none}</style></noscript></section>') % href_of(done[0])
        js = ('<script>(function(){var R=(document.currentScript&&document.currentScript.closest&&document.currentScript.closest("section[data-route]"))||document;function q(i){return R.querySelector("#"+i)}var P={wahl:q("wahl"),blatt:q("blatt"),einzeln:q("einzeln")};'
              'function show(m,push){for(var k in P)if(P[k])P[k].hidden=(k!==m);document.documentElement.setAttribute("data-view",m);'
              'if(m==="blatt"){try{window.dispatchEvent(new Event("resize"))}catch(e){}}'
              'if(push){try{history.replaceState(null,"",m==="wahl"?location.pathname:location.pathname+"#"+m)}catch(e){}}}'
              'R.addEventListener("click",function(e){var b=e.target.closest("[data-mode]");if(!b)return;show(b.getAttribute("data-mode"),true);var t=P[b.getAttribute("data-mode")];if(t&&t.scrollIntoView)t.scrollIntoView({block:"start"})});'
              'var h=location.hash,q=location.search;'
              'if(h==="#einzeln")show("einzeln");else if(h==="#blatt"||/^#seite-/.test(h)||/[?&]s=/.test(q))show("blatt");else show("wahl");window.addEventListener("hashchange",function(){var h=location.hash;show(h==="#einzeln"?"einzeln":h==="#blatt"||/^#seite-/.test(h)?"blatt":"wahl")})})();</script>')
        s_ = s_.replace("<!--BLATT--><div id=\"blatt\">", wahl + '<div id="blatt" hidden><p class="modeswitch"><button type="button" class="btn-o" data-mode="wahl">Andere Ansicht wählen</button></p>', 1)
        s_ = s_.replace("<!--AUFGABEN-->", block + js)
        s_ = s_.replace("<!--BLATT-->", "")
        open(tp, "w", encoding="utf-8").write(s_)
    for j, o in enumerate(done):
        if o["kind"] not in EXTRA:
            continue
        qp = os.path.join(root, o["path"].strip("/"), "index.html")
        if not os.path.exists(qp):
            continue
        def qa(x, word, sym):
            return '<a class="arr" href="%s" title="%s" aria-label="%s: %s">%s</a>' % (href_of(x), x["label"], word, x["label"], sym) if x else "<span></span>"
        qnav = ('<nav class="navrow aufg-nav top" aria-label="Aufgaben">%s%s%s</nav>\n'
                % (qa(done[j - 1] if j > 0 else None, "Vorheriges Element", "←"), select_html(o), qa(done[j + 1] if j + 1 < len(done) else None, "Nächstes Element", "→")))
        q_ = open(qp, encoding="utf-8").read().replace("<!--QNAV-->\n", "").replace("<!--QNAV-->", "")
        full = o["label"]
        top = ('<nav class="crumbs" aria-label="Brotkrumen"><a href="/themenbereiche/">Themenbereiche</a> › <a href="/themenbereiche/%s/">%s</a> › %s</nav>\n'
               '<div class="btns back"><a class="btn-o qback" href="/themenbereiche/%s/">Zurück zur Übersicht</a></div>\n'
               % (slug, esc(name), esc(full), slug)) + qnav + '<h1 class="aufg-h1">%s: %s</h1>\n' % (esc(name), esc(full))
        q2 = re.sub(r'<div class="btns back">.*?</script>\n<div class="quizpage">\s*<h1>.*?</h1>\n', lambda m: top + '<div class="quizpage" style="text-align:left;max-width:none">\n', q_, count=1, flags=re.S)
        if q2 == q_:
            q2 = q_.replace("<h1>", qnav + "<h1>", 1)
        q_ = q2
        botnav = qnav.replace("aufg-nav top", "aufg-nav")
        if j == len(done) - 1:
            botnav += endbox(slug, name)
        q_ = q_.replace('<div class="sharerow">', botnav + '<div class="sharerow">', 1)
        fb = re.search(r'<div class="fehler">.*?</div></div>\n', tpl, re.S)
        if fb and "class=\"fehler\"" not in q_:
            fbh = fb.group(0).replace("@@MAILSUBJ@@", quote("Fehler im %s: %s, %s" % ("Game" if o["kind"] == "game" else "Quiz", name, full))).replace("@@WUNSCHSUBJ@@", quote("Wunsch für neue Aufgaben: " + name))
            q_ = q_.replace("</div></main>", fbh + "</div></main>", 1)
        open(qp, "w", encoding="utf-8").write(q_)
    sp = os.path.join(root, "sitemap.xml")
    if os.path.exists(sp):
        s_ = open(sp, encoding="utf-8").read()
        add = "".join("<url><loc>%s/themenbereiche/%s/%s/</loc><lastmod>%s</lastmod></url>\n" % (BASE, slug, it["key"], git_date(root, "arbeitsblaetter/%s.pdf" % slug)) for it in done if it["kind"] not in EXTRA)
        open(sp, "w", encoding="utf-8").write(s_.replace("</urlset>", add + "</urlset>"))
    ip = os.path.join(root, "search-index.json")
    if os.path.exists(ip):
        idx = json.load(open(ip, encoding="utf-8"))
        for it in done:
            if it["kind"] in EXTRA:
                continue
            idx.append({"t": "%s: %s" % (name, it["label"]), "u": "/themenbereiche/%s/%s/" % (slug, it["key"]), "s": [], "i": 1,
                        "x": ("%s %s" % (it["sub"] or "", it["text"])).strip(), "p": []})
        json.dump(idx, open(ip, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for o_ in done:
        if o_["kind"] in EXTRA or not o_.get("old") or o_["old"] == o_["key"]:
            continue
        dd = os.path.join(root, "themenbereiche", slug, o_["old"])
        os.makedirs(dd, exist_ok=True)
        tgt = "/themenbereiche/%s/%s/" % (slug, o_["key"])
        open(os.path.join(dd, "index.html"), "w", encoding="utf-8").write(
            '<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Weiterleitung | MatheLOgisch</title>'
            '<meta http-equiv="refresh" content="0;url=%s"><meta name="robots" content="noindex"><link rel="canonical" href="%s%s">'
            '<script>location.replace("%s")</script></head><body><p><a href="%s">Weiter zur Seite</a></p></body></html>\n' % (tgt, BASE, tgt, tgt, tgt))
    print("%s: %d Seiten (%d Aufgaben, %d Info), Quiz/Game: %s" % (slug, len(done), sum(1 for x in done if x["kind"] == "aufgabe"), k_info, ", ".join(quiz) or "-"))
    return done


def refresh_lastmod(root):
    """Setzt bei den festen Sitemap-Einträgen das Datum der letzten Änderung (aus Git) ein."""
    sp = os.path.join(root, "sitemap.xml")
    if not os.path.exists(sp):
        return
    def fix(m):
        path = m.group(1)[len(BASE):] if m.group(1).startswith(BASE) else m.group(1)
        base = path.strip("/")
        files = [(base + "/index.html") if base else "index.html", base + ".html"]
        mm = re.match(r"themenbereiche/([^/]+)$", base)
        if mm:
            files.append("arbeitsblaetter/%s.pdf" % mm.group(1))
        d = git_date(root, *files, default="")
        return "<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (m.group(1), d or m.group(2))
    s_ = open(sp, encoding="utf-8").read()
    open(sp, "w", encoding="utf-8").write(re.sub(r"<url><loc>([^<]+)</loc><lastmod>([^<]*)</lastmod></url>", fix, s_))


failed = []
for slug, name in cfg["topics"].items():
    try:
        build_topic(slug, name)
    except Exception as ex:
        failed.append(slug)
        print("FEHLER bei", slug, ex, file=sys.stderr)
if failed:
    print("Fehler bei: %s" % ", ".join(failed), file=sys.stderr)
    refresh_lastmod(root)
    sys.exit(1)     # der Lauf wird auf GitHub rot und schickt eine E-Mail (die Website wird trotzdem veröffentlicht)
refresh_lastmod(root)
