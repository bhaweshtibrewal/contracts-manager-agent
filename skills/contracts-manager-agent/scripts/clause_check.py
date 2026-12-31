#!/usr/bin/env python3
"""Where are the 15 clauses that matter, which are missing and which words are dangerous? Python standard library only.

It reads one contract (.txt, .md or .docx) and prints exact quotes with their line. It changes nothing. No network. It does not decide
anything and it is not legal advice.

    python3 clause_check.py their-contract.docx
    python3 clause_check.py their-contract.txt --ends 2026-12-31     also counts back the last day to cancel

It does NOT see: scanned pages, words in other documents the contract points to, contracts in another language than English, a
clause written in words it does not know. "Not found" means look yourself, not "it is missing".
Exit code: 0 all 15 found and no dangerous words, 1 something to read, 2 nothing was read.
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree

# number: (name as in positions-playbook.md, words that show the clause is there)
CLAUSES = [
    ("Liability cap", r"\b(?:total|aggregate|cumulative|maximum) liability\b|\blimitation of liability\b|\bliability\b.{0,60}\b(?:exceed|limited to|capped)\b"),
    ("Kinds of damage left out", r"\b(?:indirect|consequential|incidental|punitive)\b.{0,60}\b(?:damages?|loss(?:es)?)\b|\bloss of profits?\b"),
    ("Indemnity", r"\bindemnif\w+|\bhold harmless\b"),
    ("Payment terms", r"\b(?:invoice[sd]?|payment|pay)\b.{0,80}\bdays\b|\bnet \d+\b"),
    ("Term and renewal", r"\b(?:automatically|auto)[- ]?renew\w*|\brenew(?:s|al|ed)?\b|\binitial term\b|\bsubscription term\b"),
    ("Ending it early", r"\bterminat\w+\b.{0,80}\b(?:convenience|breach|cause|any reason|notice)\b"),
    ("Price changes", r"\b(?:increase|change|adjust)\w*\b.{0,40}\b(?:fees?|prices?|rates?)\b|\b(?:fees?|prices?|rates?)\b.{0,40}\b(?:increase|change|adjust)\w*"),
    ("Service levels", r"\buptime\b|\bavailability\b.{0,40}%|\bservice levels?\b|\bservice credits?\b|\bSLA\b"),
    ("Who owns what", r"\bintellectual property\b|\bretains? (?:all )?(?:right|title|ownership)|\bwork (?:made )?for hire\b|\bassigns? (?:all|to)\b.{0,40}\b(?:right|title|interest)"),
    ("Data and breach notice", r"\bpersonal data\b|\bpersonal information\b|\bdata (?:processing|breach|protection)\b|\bsecurity incident\b"),
    ("Confidentiality", r"\bconfidential(?:ity)?\b|\bnon-?disclosure\b"),
    ("Warranties", r"\bwarrant(?:s|y|ies)\b|\bas[- ]is\b"),
    ("Audit", r"\baudit(?:s|ed|or|ing)?\b|\binspect(?:ion)?\b.{0,40}\b(?:records|premises)\b"),
    ("Handing the contract on", r"\bassign(?:ment|s|ed)?\b.{0,80}\b(?:consent|agreement|merger|successor|affiliate)\b|\bchange of control\b"),
    ("Law and court", r"\bgoverned by\b|\bgoverning law\b|\bjurisdiction\b|\barbitrat\w+|\bcourts? of\b"),
]
DANGER = [
    ("No limit", r"\b(?:unlimited|uncapped)\b.{0,30}\bliab\w+|\bliab\w+\b.{0,40}\b(?:unlimited|uncapped|without limit(?:ation)?|shall not be limited)\b", 1),
    ("They pay when they like it", r"\b(?:pay\w*|fees?|invoices?)\b.{0,160}\b(?:upon|after|on|following)\b.{0,20}\bacceptance\b|\bpay[- ]when[- ]paid\b", 4),
    ("Slow payment", r"\bnet (?:6\d|[789]\d|1\d\d)\b|\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b.{0,60}\b(?:invoice|receipt)\b|\b(?:invoice|pay|paid|payment)\w*\b.{0,60}\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b", 4),
    ("Your product becomes theirs", r"\bwork (?:made )?for hire\b|\b(?:supplier|provider|vendor|contractor|consultant) (?:hereby )?(?:irrevocably )?assigns?\b", 9),
    ("You may not work for others", r"\bexclusiv(?:e|ity|ely)\b|\bnon-?compet\w*|\bshall not (?:provide|offer|sell)\b.{0,60}\bcompetit\w+", 9),
    ("Lowest price promise", r"\bmost[- ]favou?red\b|\bno less favou?rable\b.{0,60}\b(?:price|pricing|terms)\b", 7),
    ("One side decides alone", r"\b(?:sole|absolute) (?:and absolute )?discretion\b", 6),
    ("Terms that change alone", r"\b(?:may|can|reserves? the right to)\b.{0,30}\b(?:modify|change|amend|update)\b.{0,60}\b(?:at any time|without (?:prior )?notice)\b", 7),
    ("Penalty", r"\bliquidated damages\b|\bpenalt(?:y|ies)\b", 1),
    ("Hiring ban", r"\bnon-?solicit\w*|\bshall not (?:hire|solicit)\b", 9),
    ("Breach notice in hours", r"\bwithin (?:[\w-]+ \()?\d{1,2}\)? hours\b|\bimmediate(?:ly)?\b.{0,30}\bnotif\w+|\bnotif\w+\b.{0,40}\bimmediately\b", 10),
    ("Pays for everything", r"\bany and all (?:claims|losses|damages|liabilit\w+)\b", 3),
]
CLAUSES = [(n, re.compile(p, re.I)) for n, p in CLAUSES]
DANGER = [(n, re.compile(p, re.I), c) for n, p, c in DANGER]
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6, "seven": 7, "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15,
         "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90}
NOTICE = re.compile(r"(?<![\w-])(\d{1,3}|" + "|".join(WORDS) + r")\)?[\s-]+(?:calendar |business )?(days?|weeks?|months?)", re.I)
# Words around a length of time that say how long the contract runs, not how early the notice has to come.
RUNS_AFTER = re.compile(r"^\W*(?:\w+\W+)?(?:periods?|terms?|renewals?|extensions?)\b", re.I)
RUNS_BEFORE = re.compile(r"(?:\b(?:successive|additional|further|another|initial|subsequent|renew\w*(?: \w+)? for|extend\w*(?: \w+)? (?:for|by)|"
                         r"(?<!notice )(?:periods?|terms?) of)\s+(?:a |an |one |another )?(?:[\w-]+ \()?)$", re.I)


def notice_periods(t: str) -> list[re.Match]:
    """The lengths of time in a renewal clause that can be the notice, without those that say how long it runs."""
    return [m for m in NOTICE.finditer(t) if not RUNS_AFTER.search(t[m.end():]) and not RUNS_BEFORE.search(t[:m.start()])]


def days_before(ends: date, m: re.Match) -> date:
    k, unit = WORDS.get(m[1].lower()) or int(m[1]), m[2].lower()[0]
    if unit != "m":
        return ends - timedelta(days=k * (7 if unit == "w" else 1))
    y, mo = divmod(ends.year * 12 + ends.month - 1 - k, 12)
    return date(y, mo + 1, min(ends.day, monthrange(y, mo + 1)[1]))


class Stop(Exception):
    """Nothing was read. The message says what to fix."""


def paragraphs(path: Path) -> list[tuple[int, str]]:
    if not path.is_file():
        raise Stop(f"file not found: {path}")
    if path.suffix.lower() == ".docx":
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        try:
            with zipfile.ZipFile(path) as z:
                if z.getinfo("word/document.xml").file_size > 50_000_000:
                    raise Stop("the document is too large.")
                raw = z.read("word/document.xml")
            if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
                raise Stop("the document holds an XML entity, which a normal contract never does.")
            root = ElementTree.fromstring(raw)
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
            raise Stop("this is not a readable .docx file. Save it again from your editor.") from None
        # deleted text of tracked changes sits in w:delText and is left out
        return [(n, t) for n, p in enumerate(root.iter(ns + "p"), 1) if (t := "".join(x.text or "" for x in p.iter(ns + "t")).strip())]
    if path.suffix.lower() not in (".txt", ".md", ".text", ""):
        raise Stop(f"{path.suffix} is not read here. Copy the text of the contract into a .txt file.")
    raw = path.read_bytes()
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    out, buf, start = [], [], 1
    for n, line in enumerate(text.splitlines() + [""], 1):
        if line.strip() and not (buf and re.match(r"\s*(?:\d+(?:\.\d+)*[.)]?|\([a-z]\)|#+)\s+\S", line)):
            start = start if buf else n
            buf.append(line.strip())
            continue
        if buf:
            out.append((start, " ".join(buf)))
        buf, start = ([line.strip()], n) if line.strip() else ([], n)
    if buf:
        out.append((start, " ".join(buf)))
    return out


def say(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def sentence(text: str, m: re.Match) -> str:
    """The whole sentence around the hit, so that nobody reads half of it."""
    a = max((x.end() for x in re.finditer(r"(?<=[.;])\s+(?=[A-Z(\"“])", text[:m.start()])), default=0)
    b = re.search(r"[.;](?=\s+[A-Z(\"“]|\s*$)", text[m.end():])
    s = text[a:m.end() + b.end() if b else len(text)].strip()
    return s if len(s) <= 420 else s[:420] + " [...]"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("contract")
    ap.add_argument("--ends", help="last day of the current term, 2026-12-31: prints the last day to cancel")
    a = ap.parse_args(argv)
    try:
        ends = date.fromisoformat(a.ends) if a.ends else None
        paras = paragraphs(Path(a.contract))
        words = sum(len(t.split()) for _, t in paras)
        if words < 80:
            raise Stop(f"only {words} words found. A scan? Copy the text into a .txt file.")
    except ValueError:
        print(f'NOTHING READ: --ends "{a.ends}" is not a date like 2026-12-31.')
        return 2
    except Stop as e:
        print(f"NOTHING READ: {e}")
        return 2
    print(f"Read: {Path(a.contract).name}, {words} words, {len(paras)} paragraphs. Not legal advice.\n\nREAD THESE FIRST")
    hits = 0
    for name, rx, row in DANGER:
        for n, t in paras:
            if m := rx.search(t):
                hits += 1
                print(f'  {name} (row {row} of the playbook), line {n}\n    "{sentence(t, m)}"')
    if not hits:
        print("  none of the known words. That does not make the contract good.")
    print("\nTHE 15 CLAUSES")
    gone = []
    for i, (name, rx) in enumerate(CLAUSES, 1):
        where = [n for n, t in paras if rx.search(t) and len(t.split()) > 6]
        if where:
            print(f"  {i:>2}. {name}: line {', '.join(map(str, where[:4]))}")
        else:
            gone.append(f"{i}. {name}")
    if gone:
        print("  NOT FOUND, look yourself: " + ", ".join(gone))
    renew = [(n, t) for n, t in paras if re.search(r"\brenew", t, re.I) and re.search(r"\bnotice\b|\bnotif|\bcancel|\bnon-?renewal", t, re.I)]
    for n, t in renew:
        found = {m[0].replace(")", "").lower(): m for m in notice_periods(t)}
        names = " and ".join(found)
        if not found:
            print(f"\nLAST DAY TO CANCEL  not clear: line {n} speaks of renewal, but no length of notice was found in it. Read it yourself.")
        elif not ends:
            print(f"\nCANCEL WINDOW  {names}, line {n}. Give --ends with the last day of the term to get the date.")
        else:
            last = min(days_before(ends, m) for m in found.values())
            note = " Business days count differently: check." if "business" in names else ""
            sure = "" if len(found) == 1 else f" NOT CLEAR: line {n} names {names}. This is the earliest reading."
            print(f"\nLAST DAY TO CANCEL  {say(last)} ({names} before {say(ends)}, line {n}). Put a reminder on "
                  f"{say(last - timedelta(days=30))}.{note}{sure} Read the line yourself.")
    if ends and not renew:
        print("\nLAST DAY TO CANCEL  not found: no sentence speaks of renewal and notice.")
    print(f"\n{hits} dangerous passages, {15 - len(gone)} of 15 clauses found.")
    return 1 if hits or gone else 0


if __name__ == "__main__":
    sys.exit(main())
