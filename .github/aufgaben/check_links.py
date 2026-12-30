#!/usr/bin/env python3
"""Linktest: prüft alle YouTube-Links in den Arbeitsblättern und Lösungs-PDFs.

Für jedes Video wird bei YouTube nachgefragt (oEmbed):
  - gefunden            -> alles in Ordnung
  - 404                 -> Video gelöscht, privat oder Link falsch  (FEHLER)
  - 401 / 403           -> Video darf nicht eingebettet werden       (FEHLER, auf der Website wird das Video eingebettet)
  - anderes / Netzwerk  -> nur Hinweis, YouTube war nicht erreichbar (kein Fehler)
Zusätzlich wird gemeldet, wenn ein YouTube-Link keine gültige Video-Kennung enthält.
Ausgabe: Zusammenfassung im GitHub-Lauf (Job Summary). Exit-Code 1 bei Fehlern, damit GitHub eine Mail schickt.
"""
import glob, json, os, re, sys, time
import urllib.error, urllib.request
from urllib.parse import quote

import pdfplumber

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
ID_RE = (re.compile(r"youtube\.com/watch\?[^#]*?v=([\w-]{11})"), re.compile(r"youtu\.be/([\w-]{11})"),
         re.compile(r"youtube(?:-nocookie)?\.com/embed/([\w-]{11})"))


def video_id(uri):
    for rx in ID_RE:
        m = rx.search(uri or "")
        if m:
            return m.group(1)
    return None


def collect(root):
    """-> (links, ohne_kennung): links[vid] = [(datei, seite)], ohne_kennung = [(datei, seite, uri)]"""
    links, bad = {}, []
    for f in sorted(glob.glob(os.path.join(root, "arbeitsblaetter", "*.pdf"))):
        name = os.path.basename(f)
        try:
            with pdfplumber.open(f) as pdf:
                for pi, page in enumerate(pdf.pages, 1):
                    for a in page.annots or []:
                        uri = a.get("uri") or ""
                        if "youtu" not in uri:
                            continue
                        v = video_id(uri)
                        if v:
                            links.setdefault(v, []).append((name, pi))
                        elif re.search(r"watch\?|youtu\.be/|/embed/|/shorts/", uri):   # Video-Link ohne gültige Kennung
                            bad.append((name, pi, uri))
                        # Kanal-, Playlist- und Abo-Links (z. B. youtube.com/@MatheLOgisch) werden nicht geprüft
        except Exception as e:  # kaputte PDF soll den Test nicht abbrechen
            bad.append((name, 0, "PDF nicht lesbar: %s" % e))
    return links, bad


def status(vid):
    """-> ('ok'|'fehler'|'hinweis', Text)"""
    url = "https://www.youtube.com/oembed?format=json&url=" + quote("https://www.youtube.com/watch?v=" + vid, safe="")
    last = ""
    for versuch in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "mathelogisch-linktest"}), timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))
                return "ok", data.get("title", "")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "fehler", "nicht gefunden (gelöscht, privat oder falscher Link)"
            if e.code in (401, 403):
                return "fehler", "Einbetten nicht erlaubt (in YouTube Studio „Einbetten zulassen“ aktivieren)"
            last = "HTTP %s" % e.code
        except Exception as e:
            last = str(e)
        time.sleep(2 * (versuch + 1))
    return "hinweis", "YouTube nicht erreichbar (%s)" % last


def main():
    links, bad = collect(ROOT)
    rows, fehler, hinweise = [], 0, 0
    for vid in sorted(links, key=lambda v: links[v][0]):
        st, txt = status(vid)
        wo = ", ".join("%s S. %d" % x for x in links[vid][:4]) + (" …" if len(links[vid]) > 4 else "")
        if st == "fehler":
            fehler += 1
        elif st == "hinweis":
            hinweise += 1
        rows.append((st, vid, wo, txt))
        time.sleep(0.15)
    fehler += len(bad)
    out = ["## Linktest YouTube-Links", "",
           "%d Videos geprüft: **%d Fehler**, %d Hinweise." % (len(rows), fehler, hinweise), ""]
    probs = [r for r in rows if r[0] != "ok"]
    if probs or bad:
        out += ["| | Video | Stelle | Problem |", "|---|---|---|---|"]
        for st, vid, wo, txt in probs:
            out.append("| %s | [%s](https://www.youtube.com/watch?v=%s) | %s | %s |" % ("❌" if st == "fehler" else "⚠️", vid, vid, wo, txt))
        for name, seite, uri in bad:
            out.append("| ❌ | – | %s S. %d | Keine gültige Video-Kennung im Link: `%s` |" % (name, seite, uri[:80]))
    else:
        out.append("Alle Links sind in Ordnung. ✅")
    text = "\n".join(out) + "\n"
    print(text)
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        with open(summ, "a", encoding="utf-8") as fh:
            fh.write(text)
    for st, vid, wo, txt in probs:
        if st == "fehler":
            print("::error title=Defekter Videolink::%s (%s): %s" % (vid, wo, txt))
    for name, seite, uri in bad:
        print("::error title=Ungültiger Videolink::%s S. %d: %s" % (name, seite, uri[:80]))
    sys.exit(1 if fehler else 0)


if __name__ == "__main__":
    main()
