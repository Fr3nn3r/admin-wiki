#!/usr/bin/env python3
"""Compute every obligation date in the vault: what is overdue, due soon, later or undated.

Usage:
    python scripts/obligations.py [--within 30] [--today YYYY-MM-DD] [--json]

The script reads and prints. It never writes a page.
It needs only the Python standard library.

It runs both scans:
1. The checkbox lines under `## Obligations` on every hub (matters, orgs, people, projects,
   personal).
2. The `valid-until:` frontmatter of every note in wiki/references/.

A line carries its date in one of two ways, never both:
    due 2026-08-31                           a date that a document states
    rule: <rule>                             a rule; the script computes the date

Rules:
    rule: 2026-09-15 plus 10d                counted from a dated event
    rule: 2027-03-31 less 3m                 notice before a fixed date
    rule: yearly 09-30 · met: 2026-09-30     every year on that day
    rule: yearly 09-30 less 3m · met: ...    every year, with notice

Units are d, w, m and y. `met:` is the last computed date that is settled. A yearly rule needs it:
without it, a missed year would roll to the next one with no warning.

Exit codes: 0 all lines read, 1 at least one line has a problem (see "Problems" in the output).
"""
import argparse
import calendar
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB_GLOBS = ("matters/*.md", "orgs/*.md", "people/*.md", "projects/*.md", "personal.md")

_ITEM = re.compile(r"^- \[([ xX])\]\s+(.*)$")
_PARTS = re.compile(r"\*\*(owe|owed)\*\*\s*(→|←)\s*(.+?)(?:\s+—\s+|:\s+)(.*)$")
_ARROW = {"owe": "→", "owed": "←"}
_DUE = re.compile(r"\bdue\s+(~?)(\d{4}-\d{2}-\d{2})(?:\s*→\s*(\d{4}-\d{2}-\d{2}))?")
_FIELD = re.compile(r"(?:^|·)\s*(rule|met):\s*([^·\[]*)")
_STRAY_RULE = re.compile(r"\brule:\s*(?:yearly|\d{4}-)")
_OFFSET_RULE = re.compile(r"(\d{4}-\d{2}-\d{2})\s+(plus|less)\s+(\d+)([dwmy])")
_YEARLY_RULE = re.compile(r"yearly\s+(\d{2})-(\d{2})(?:\s+less\s+(\d+)([dwmy]))?")
_VALID = re.compile(r"^valid-until:\s*['\"]?([^'\"#\n]*?)['\"]?\s*(?:#.*)?$", re.M)
_OWNER = re.compile(r"^owner:\s*['\"]?([\w-]+)", re.M)
_ANY_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{2})\.(\d{2})\.(\d{4})\b")


def shift(day, count, unit):
    """day moved by count units. A month or year step keeps the day, or takes the month's last."""
    if unit in "dw":
        return day + dt.timedelta(days=count * (7 if unit == "w" else 1))
    months = day.year * 12 + day.month - 1 + count * (12 if unit == "y" else 1)
    return on_day(months // 12, months % 12 + 1, day.day)


def on_day(year, month, day):
    return dt.date(year, month, min(day, calendar.monthrange(year, month)[1]))


def compute(rule, met=None):
    """The date a rule gives. Raises ValueError when the rule or its `met:` date is unusable."""
    rule = rule.strip()
    m = _OFFSET_RULE.fullmatch(rule)
    if m:
        if met:
            raise ValueError("`met:` belongs to a yearly rule; check the box instead")
        count = int(m.group(3)) * (1 if m.group(2) == "plus" else -1)
        return shift(dt.date.fromisoformat(m.group(1)), count, m.group(4))
    m = _YEARLY_RULE.fullmatch(rule)
    if not m:
        raise ValueError(f"unknown rule `{rule}`")
    if not met:
        raise ValueError("a yearly rule needs `met:`, the last date that is settled")
    month, day = int(m.group(1)), int(m.group(2))
    dt.date(2024, month, day)                # a leap year, so 02-29 is allowed
    settled = dt.date.fromisoformat(met.strip())
    year = settled.year - 1
    while True:
        due = on_day(year, month, day)
        if m.group(3):
            due = shift(due, -int(m.group(3)), m.group(4))
        if due > settled:
            return due
        year += 1


def items(text):
    """(line number, checked, text) for every checkbox line under `## Obligations`.
    A wrapped line is joined. A blank line, a heading or the next bullet ends it."""
    out, inside, current = [], False, None
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"^## ", line):
            inside, current = line.strip() == "## Obligations", None
            continue
        if not inside:
            continue
        m = _ITEM.match(line)
        if m:
            current = [number, m.group(1) != " ", m.group(2).strip()]
            out.append(current)
        elif not line.strip() or re.match(r"^(#|- )", line):
            current = None
        elif current:
            current[2] += " " + line.strip()
    return [tuple(i) for i in out]


def last_dated(text, today):
    """The newest date in the text that is not in the future, or None."""
    found = []
    for y, m, d, d2, m2, y2 in _ANY_DATE.findall(text):
        try:
            day = dt.date(int(y or y2), int(m or m2), int(d or d2))
        except ValueError:
            continue
        if day <= today:
            found.append(day)
    return max(found, default=None)


def read_item(hub, path, number, checked, text, today):
    row = {"kind": "obligation", "hub": hub, "where": f"{path}:{number}", "done": checked,
           "direction": None, "counterparty": None, "text": text, "due": None, "rule": None,
           "approximate": False, "last_dated": None, "problem": None}
    m = _PARTS.match(text)
    if m and _ARROW[m.group(1)] == m.group(2):
        row.update(direction=m.group(1), counterparty=m.group(3).strip(), text=m.group(4).strip())
    else:
        row["problem"] = "no `**owe** → [[x]] — ` or `**owed** ← [[x]] — ` at the start"
    if checked:
        return row
    plain = text.replace("**", "").replace("`", "")
    fields = {k: v.strip() for k, v in _FIELD.findall(plain)}
    due = _DUE.findall(plain)
    row["last_dated"] = last_dated(plain, today)
    try:
        if "rule" in fields:
            row["rule"] = fields["rule"]
            row["due"] = compute(fields["rule"], fields.get("met"))
            if due:
                row["problem"] = "has both `due` and `rule:`; keep one (the rule is used here)"
        elif _STRAY_RULE.search(plain):
            row["problem"] = "`rule:` is not its own field; put ` · ` before it"
        elif due:
            row["due"] = dt.date.fromisoformat(due[-1][2] or due[-1][1])
            row["approximate"] = bool(due[-1][0])
    except (ValueError, OverflowError) as e:
        row["problem"] = str(e)
    return row


def read_reference(path, text):
    """The row for a reference note with `valid-until:` in its frontmatter, or None."""
    if not text.startswith("---"):
        return None
    front = text.split("\n---", 1)[0]
    m = _VALID.search(front)
    if not m or not m.group(1).strip():
        return None
    owner = _OWNER.search(front)
    row = {"kind": "document", "hub": owner.group(1) if owner else None, "where": str(path),
           "done": False, "direction": "expires", "counterparty": None,
           "text": f"[[{Path(path).stem}]]", "due": None, "rule": None, "approximate": False,
           "last_dated": None, "problem": None}
    try:
        row["due"] = dt.date.fromisoformat(m.group(1).strip())
    except ValueError:
        row["problem"] = f"valid-until is not a date: {m.group(1).strip()}"
    return row


def collect(root, today):
    rows, wiki = [], Path(root) / "wiki"
    for pattern in HUB_GLOBS:
        for path in sorted(wiki.glob(pattern)):
            rel = path.relative_to(root).as_posix()
            for number, checked, text in items(path.read_text(encoding="utf-8")):
                rows.append(read_item(path.stem, rel, number, checked, text, today))
    for path in sorted((wiki / "references").glob("*.md")):
        row = read_reference(path.relative_to(root).as_posix(), path.read_text(encoding="utf-8"))
        if row:
            rows.append(row)
    return rows


def group(rows, today, within):
    limit = today + dt.timedelta(days=within)
    open_rows = [r for r in rows if not r["done"]]
    dated = sorted((r for r in open_rows if r["due"]), key=lambda r: r["due"])
    return {
        "problems": [r for r in rows if r["problem"]],
        "overdue": [r for r in dated if r["due"] < today],
        "due_soon": [r for r in dated if today <= r["due"] <= limit],
        "later": [r for r in dated if r["due"] > limit],
        "undated": sorted((r for r in open_rows if not r["due"]),
                          key=lambda r: r["last_dated"] or dt.date.min),
        "done_not_pruned": [r for r in rows if r["done"]],
    }


def describe(row, lead, width=170):
    text = re.sub(r"\s+", " ", row["text"].replace("**", ""))
    if len(text) > width:
        text = text[:width].rsplit(" ", 1)[0] + " …"
    if row["direction"] == "expires":
        who = "expires"
    elif row["direction"]:
        who = f"{row['direction']} {_ARROW[row['direction']]} {row['counterparty']}:"
    else:
        who = "?"
    hub = f" · on [[{row['hub']}]]" if row["hub"] else ""
    return f"- {lead} · {who} {text}{hub} · {row['where']}"


def report(groups, today, within):
    def when(r):
        mark = "~" if r["approximate"] else ""
        rule = f" (rule: {r['rule']})" if r["rule"] else ""
        days = (r["due"] - today).days
        gap = f"{-days} days late" if days < 0 else "today" if days == 0 else f"in {days} days"
        return f"{mark}{r['due']}{rule} · {gap}"

    sections = [
        ("Problems", "problems", lambda r: r["problem"]),
        ("Overdue", "overdue", when),
        (f"Due inside {within} days", "due_soon", when),
        ("Later", "later", when),
        ("No date, oldest activity first", "undated",
         lambda r: f"last dated {r['last_dated'] or 'never'}"),
        ("Done, not pruned to the Timeline", "done_not_pruned", lambda r: "done"),
    ]
    lines = [f"# Obligations on {today}"]
    for title, key, lead in sections:
        rows = groups[key]
        if key == "problems" and not rows:
            continue
        lines += ["", f"## {title} ({len(rows)})"]
        lines += [describe(r, lead(r)) for r in rows]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compute every obligation date in the vault.")
    ap.add_argument("--within", type=int, default=30, help="days in the due-soon window")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=None)
    ap.add_argument("--root", type=Path, default=ROOT, help="folder containing wiki/")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    today = args.today or dt.date.today()
    groups = group(collect(args.root, today), today, args.within)
    if args.json:
        print(json.dumps(groups, ensure_ascii=False, indent=1, default=str))
    else:
        print(report(groups, today, args.within))
    return 1 if groups["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
