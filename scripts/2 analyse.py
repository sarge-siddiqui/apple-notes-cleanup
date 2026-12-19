#!/usr/bin/env python3
"""Analyse an Apple Notes export and build a clean-up plan.

Reads notes_export.txt (made by "1 Export Notes.applescript") and writes, in the same folder:

  report.txt     what was found: duplicates, formatting problems, empty notes
  plan.txt       actions for "3 Apply Plan.applescript"
  bodies/        reformatted note content used by the B (reformat) actions
  queue.txt      notes that still contain Evernote metadata but have attachments,
                 for "4 Show Next Note Containing.applescript" (fix those by hand)

Nothing in Notes changes until you review plan.txt and run "3 Apply Plan".

Usage:
  python3 "2 analyse.py" [--dir ~/notes-cleanup] [--no-dupes] [--no-format] [--no-empty]
                         [--moves moves.tsv] [--threshold 0.95]

moves.tsv (optional): one line per note to move, "<note id><TAB><folder path>".
"""
import argparse
import collections
import difflib
import html
import json
import os
import re


def parse_export(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    notes = []
    for rec in text.split("@@@NOTE@@@")[1:]:
        f = rec.split("@@F@@", 6)
        if len(f) < 7:
            continue
        nid, folder, name, created, modified, att, body = f
        body = body.rstrip("\n")
        plain = re.sub(r"<br\s*/?>|</div>|</p>|</li>|</h\d>", "\n", body)
        plain = html.unescape(re.sub(r"<[^>]+>", "", plain))
        notes.append(dict(id=nid.strip(), folder=folder, name=name.strip(), created=created,
                          modified=modified, att=int(att or 0), html=body, text=plain))
    return notes


def norm(t):
    t = re.sub(r"Evernote Data:.*$", "", t, flags=re.S)
    return re.sub(r"\s+", " ", t).strip().lower()


def find_duplicates(notes, threshold):
    """Group notes by their opening text, then compare full text inside each group.
    The copy kept is the one with most attachments, then the longest, then the oldest."""
    for n in notes:
        n["norm"] = norm(n["text"])
    groups = collections.defaultdict(list)
    for n in notes:
        if len(n["norm"]) >= 15:
            groups[n["norm"][:40]].append(n)
    dupes = []
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(key=lambda x: (-x["att"], -len(x["norm"]), x["created"]))
        kept = []
        for n in g:
            match = None
            for k in kept:
                a, b = n["norm"], k["norm"]
                if min(len(a), len(b)) / max(len(a), len(b)) < 0.85:
                    continue
                r = 1.0 if a == b else difflib.SequenceMatcher(None, a[:3000], b[:3000]).ratio()
                if r >= threshold and n["att"] <= k["att"]:
                    match = (k, r)
                    break
            if match:
                # A duplicate with attachments but little text can't be compared reliably: leave it.
                if n["att"] > 0 and len(n["norm"]) < 100:
                    continue
                dupes.append((n, match[0], match[1]))
            else:
                kept.append(n)
    return dupes


def is_empty(n):
    rest = re.sub(r"(?i)untitled( note)?|new note|evernote data:.*", "", n["text"], flags=re.S)
    return n["att"] == 0 and not rest.replace("\ufffc", "").strip()


# ---------- formatting ----------

def _esc(s):
    return html.escape(s, quote=False)


def _inline(s):
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]*)\]\(([^)\s]*)\)", s):
        out.append(_esc(s[pos:m.start()]))
        label, url = m.group(1), m.group(2)
        if re.match(r"https?://", url):
            out.append('<a href="%s">%s</a>' % (html.escape(url), _esc(label or url)))
        else:  # link to another exported file (e.g. Notion .md): keep the label only
            out.append(_esc(re.sub(r"\s+[0-9a-f]{32}$", "", label)))
        pos = m.end()
    out.append(_esc(s[pos:]))
    r = "".join(out)
    r = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", r)
    return re.sub(r"`([^`]+)`", r"\1", r)


def markdown_to_notes_html(text):
    """Convert Markdown pasted or imported as plain text (e.g. a Notion export) to Notes HTML."""
    blocks, lst, gap = [], None, False

    def close():
        nonlocal lst
        if lst:
            items = "".join("<li>%s</li>" % x for x in lst[1])
            blocks.append("<%s>%s</%s>" % (lst[0], items, lst[0]))
            lst = None

    for line in text.split("\n"):
        s = line.strip()
        if not s or s == "---":
            gap = True
            continue
        h = re.match(r"^(#{1,3})\s+(.*)", s)
        ul = re.match(r"^[-*]\s+(\[( |x)\]\s*)?(.*)", s)
        ol = re.match(r"^\d+\.\s+(.*)", s)
        if ul:
            item = _inline(ul.group(3))
            if ul.group(1):
                item = ("\u2611 " if ul.group(2) == "x" else "\u2610 ") + item
            if lst and lst[0] == "ul":
                lst[1].append(item)
            else:
                close()
                lst = ["ul", [item]]
            gap = False
            continue
        if ol:
            if lst and lst[0] == "ol":
                lst[1].append(_inline(ol.group(1)))
            else:
                close()
                lst = ["ol", [_inline(ol.group(1))]]
            gap = False
            continue
        close()
        if h:
            if blocks:
                blocks.append("<div><br></div>")
            lvl = len(h.group(1))
            blocks.append("<h%d>%s</h%d>" % (lvl, _inline(h.group(2)), lvl))
        else:
            if blocks and gap:
                blocks.append("<div><br></div>")
            blocks.append("<div>%s</div>" % _inline(s))
        gap = False
    close()
    return "\n".join(blocks)


BLANK = r"<div>(?:<(?:font|span|b|i)[^>]*>)*<br>(?:</(?:font|span|b|i)>)*</div>\s*"


def tidy_html(h, name):
    """Remove an Evernote metadata footer, collapse runs of blank lines,
    and drop a meaningless 'Untitled' first line so the real first line becomes the title."""
    h2 = re.sub(r"(?:" + BLANK + r")*<div>(?:<[^>]+>)*Evernote Data:(?:</[^>]+>)*</div>.*$", "", h, flags=re.S)
    h2 = re.sub(r"(?:" + BLANK + r"){2,}", "<div><br></div>\n", h2)
    if name.strip().lower() in ("untitled", "untitled note"):
        h2 = re.sub(r"^\s*<div>(?:<[^>]+>)*Untitled(?: Note)?(?:</[^>]+>)*</div>\s*(?:" + BLANK + r")*",
                    "", h2, count=1, flags=re.I)
    return re.sub(r"(?:" + BLANK + r")+$", "", h2.rstrip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=os.path.expanduser("~/notes-cleanup"))
    ap.add_argument("--threshold", type=float, default=0.95, help="text similarity for a duplicate (default 0.95)")
    ap.add_argument("--no-dupes", action="store_true")
    ap.add_argument("--no-format", action="store_true")
    ap.add_argument("--no-empty", action="store_true")
    ap.add_argument("--moves", help="TSV of <note id> <folder path> to move")
    a = ap.parse_args()

    notes = parse_export(os.path.join(a.dir, "notes_export.txt"))
    by_id = {n["id"]: n for n in notes}
    report = ["Notes exported: %d" % len(notes), ""]
    deletes = {}

    if not a.no_dupes:
        dupes = find_duplicates(notes, a.threshold)
        report.append("Duplicates to delete: %d" % len(dupes))
        for n, keep, r in dupes:
            deletes[n["id"]] = "duplicate"
            report.append("  %.2f  %s  [%s]  (keeping copy in %s)" % (r, n["name"][:60], n["folder"], keep["folder"]))
        report.append("")

    if not a.no_empty:
        empties = [n for n in notes if n["id"] not in deletes and is_empty(n)]
        report.append("Empty notes to delete: %d" % len(empties))
        for n in empties:
            deletes[n["id"]] = "empty"
            report.append("  %s  [%s]" % (n["name"][:60] or "(no title)", n["folder"]))
        report.append("")

    moves = {}
    if a.moves:
        for line in open(a.moves, encoding="utf-8"):
            if "\t" in line:
                nid, folder = line.rstrip("\n").split("\t", 1)
                if nid in by_id and nid not in deletes:
                    moves[nid] = folder

    fixes, kinds = {}, collections.Counter()
    if not a.no_format:
        for n in notes:
            if n["id"] in deletes or n["att"] > 0:
                continue  # never rewrite notes with attachments: it would remove them
            if n["name"].startswith("# "):
                new = markdown_to_notes_html(n["text"])
                kinds["markdown converted"] += 1
            else:
                new = tidy_html(n["html"], n["name"])
                if new.strip() == n["html"].strip():
                    continue
                kinds["tidied"] += 1
            fixes[n["id"]] = new
        report.append("Text-only notes to reformat: %d (%s)" % (len(fixes), ", ".join("%d %s" % (v, k) for k, v in kinds.items())))

    queue = [n["id"] for n in notes if n["id"] not in deletes and n["att"] > 0 and "Evernote Data:" in n["text"]]
    report.append("Notes with attachments that still have Evernote metadata (fix by hand): %d" % len(queue))

    bdir = os.path.join(a.dir, "bodies")
    os.makedirs(bdir, exist_ok=True)
    for f in os.listdir(bdir):
        os.remove(os.path.join(bdir, f))
    lines = []
    for nid, folder in moves.items():
        lines.append("M\t%s\t%s\t%s" % (nid, by_id[nid]["modified"], folder))
    for i, (nid, h) in enumerate(fixes.items(), 1):
        fname = "%d.html" % i
        open(os.path.join(bdir, fname), "w", encoding="utf-8").write(h)
        lines.append("B\t%s\t%s\t%s" % (nid, "-" if nid in moves else by_id[nid]["modified"], fname))
    for nid in deletes:
        lines.append("D\t%s\t%s" % (nid, by_id[nid]["modified"]))
    open(os.path.join(a.dir, "plan.txt"), "w", encoding="utf-8").write("\n".join(lines))
    open(os.path.join(a.dir, "queue.txt"), "w", encoding="utf-8").write("\n".join(queue))
    open(os.path.join(a.dir, "report.txt"), "w", encoding="utf-8").write("\n".join(report) + "\n")
    print("\n".join(report[:1] + [l for l in report if l and not l.startswith("  ")][1:]))
    print("Plan: %d actions written to %s" % (len(lines), os.path.join(a.dir, "plan.txt")))


if __name__ == "__main__":
    main()
