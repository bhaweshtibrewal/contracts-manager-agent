#!/usr/bin/env python3
"""Where are the 15 clauses that matter, which are missing and which words are dangerous? Python standard library only.

It reads one contract (.txt, .md or .docx) and prints exact quotes with their line. It changes nothing. No network. It does not decide
anything and it is not legal advice.

    python3 clause_check.py their-contract.docx
    python3 clause_check.py their-contract.txt --ends 2026-12-31     also counts back the last day to cancel. Without --ends it takes
                                                                     the start day and the length when the contract names both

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
    ("Liability cap", r"\b(?:total|aggregate|cumulative|maximum) liability\b|\blimitation of liability\b|\bliability\b.{0,60}\b(?:exceed|limited to|capped)\b|\b(?:is|are) (?:only )?liable\b.{0,80}\b(?:only|up to|at most|no more than)\b|\bliable only\b"),
    ("Kinds of damage left out", r"\b(?:indirect|consequential|incidental|punitive)\b.{0,60}\b(?:damages?|loss(?:es)?)\b|\bloss of profits?\b"),
    ("Indemnity", r"\bindemnif\w+|\bholds? harmless\b|\b(?:holds?|keeps?)\b.{0,40}\b(?:free|harmless) (?:from|against|of)\b.{0,30}\bclaims?\b"),
    ("Payment terms", r"\b(?:invoice[sd]?|payment|pay)\b.{0,80}\bdays\b|\bnet \d+\b|\bpaid (?:with|before|on|as follows)\b|\b(?:payable|due|paid) (?:monthly |yearly |quarterly )?in advance\b|\blate payment\b"),
    ("Term and renewal", r"\b(?:automatically|auto)[- ]?renew\w*|\brenew(?:s|al|ed)?\b|\binitial term\b|\bsubscription term\b|"
     r"\b(?:is|are|be) (?:then |automatically )?(?:extended|prolonged)\b|\b(?:runs?|continues?|lasts?) for\b.{0,30}\b(?:months?|years?)\b|\bstarts on\b.{0,60}\bends?\b"),
    ("Ending it early", r"\bterminat\w+\b.{0,80}\b(?:convenience|breach|cause|any reason|notice)\b|\b(?:may|can) end (?:it|this agreement|the agreement|this contract)\b|\b(?:ends?|ending|to end|cancels?) (?:it|(?:the|this) (?:agreement|contract))\b.{0,40}\b(?:early|reason|cause)\b"),
    ("Price changes", r"\b(?:increase|change|adjust)\w*\b.{0,40}\b(?:fees?|prices?|rates?)\b|\b(?:fees?|prices?|rates?)\b.{0,40}\b(?:increase|change|adjust)\w*"),
    ("Service levels", r"\buptime\b|\bavailability\b.{0,40}%|\bservice levels?\b|\bservice credits?\b|\bSLA\b"),
    ("Who owns what", r"\bintellectual property\b|\bretains? (?:all )?(?:right|title|ownership)|\bwork (?:made )?for hire\b|\bassigns? (?:all|to)\b.{0,40}\b(?:right|title|interest)|"
     r"\bbelongs? to\b|\b(?:is|are|remains?|becomes?) (?:the )?(?:exclusive |sole )?property of\b|\bkeeps? all rights\b|\brights in\b.{0,60}\b(?:stay|remain|pass|belong)\b"),
    ("Data and breach notice", r"\bpersonal data\b|\bpersonal information\b|\bdata (?:processing|breach|protection)\b|\bsecurity incident\b"),
    ("Confidentiality", r"\bconfidential(?:ity)?\b|\bnon-?disclosure\b|\bkeeps?\b.{0,60}\bsecret\b"),
    ("Warranties", r"\bwarrant(?:s|y|ies)\b|\bas[- ]is\b|\bcorrects? (?:any |all )?defects\b|\bnot (?:owe )?(?:a|any) (?:certain|particular|specific) results?\b"),
    ("Audit", r"\baudit(?:s|ed|or|ing)?\b|\bmay check\b.{0,40}\bon site\b|\binspect(?:ion)?\b.{0,40}\b(?:records|premises)\b"),
    ("Handing the contract on", r"\bassign(?:ment|s|ed)?\b.{0,80}\b(?:consent|agreement|merger|successor|affiliate)\b|\bchange of (?:control|owner(?:ship)?)\b|\bpass(?:es)? (?:on )?(?:the|this) (?:agreement|contract)\b|\bshares in (?:the )?(?:supplier|company|provider)\b.{0,80}\b(?:transfer|consent)"),
    ("Law and court", r"\bgoverned by\b|\b(?:the laws? of \w+|\w+ law) appl(?:y|ies)\b|\bgoverning law\b|\bjurisdiction\b|\barbitrat\w+|\bcourts? of\b"),
]
DANGER = [
    ("No limit", r"\b(?:unlimited|uncapped)\b.{0,30}\bliab\w+|\bliab\w+\b.{0,40}\b(?:unlimited|uncapped|without limit(?:ation)?|shall not be limited)\b", 1),
    ("They pay when they like it", r"\b(?:pay\w*|fees?|invoices?)\b.{0,160}\b(?:upon|after|on|following)\b.{0,20}\bacceptance\b|\bpay[- ]when[- ]paid\b", 4),
    ("Slow payment", r"\bnet (?:6\d|[789]\d|1\d\d)\b|\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b.{0,60}\b(?:invoice|receipt)\b|\b(?:invoice|pay|paid|payment)\w*\b.{0,60}\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b", 4),
    ("Your product becomes theirs", r"\bwork (?:made )?for hire\b|\b(?:supplier|provider|vendor|contractor|consultant) (?:hereby )?(?:irrevocably )?assigns?\b", 9),
    ("You may not work for others", r"(?<!not )(?<!non-)\bexclusiv(?:e|ity|ely)\b(?! (?:property|rights?|remed\w+|jurisdiction|ownership))|\bnon-?compet\w*|\bshall not (?:provide|offer|sell)\b.{0,60}\bcompetit\w+", 9),
    ("Lowest price promise", r"\bmost[- ]favou?red\b|\bno less favou?rable\b.{0,60}\b(?:price|pricing|terms)\b|\b(?:another|other|any) (?:customer|client|buyer)s?\b.{0,30}\blower prices?\b", 7),
    ("One side decides alone", r"\b(?:sole|absolute) (?:and absolute )?discretion\b", 6),
    ("Terms that change alone", r"\b(?:may|can|reserves? the right to)\b.{0,30}\b(?:modify|change|amend|update)\b.{0,60}\b(?:at any time|without (?:prior )?notice)\b", 7),
    ("Penalty", r"\bliquidated damages\b|\bpenalt(?:y|ies)\b", 1),
    ("Hiring ban", r"\bnon-?solicit\w*|\bshall not (?:hire|solicit)\b", 9),
    ("Breach notice in hours", r"\b(?:notif\w+|reports?|informs?|tells?|incident|breach)\b.{0,80}\bwithin (?:[\w-]+ \()?\d{1,2}\)? hours\b|\bwithin (?:[\w-]+ \()?\d{1,2}\)? hours\b.{0,60}\b(?:incident|breach)\b|\bimmediate(?:ly)?\b.{0,30}\bnotif\w+|\bnotif\w+\b.{0,40}\bimmediately\b", 10),
    ("Pays for everything", r"\bany and all (?:claims|losses|damages|liabilit\w+)\b", 3),
    ("The limit has a hole", r"\b(?:limit(?:ation)?s?|cap)\b.{0,40}\b(?:does|do|shall|will) not apply to\b.{0,60}\b(?:sections?|clauses?|articles?|paragraphs?)\b", 1),
    ("One side can leave at any time", r"\b" + "(?:customer|client|buyer|supplier|provider|agency|contractor|company)" + r"\b.{0,20}\b(?:may|can) (?:end|terminate|cancel)\b.{0,60}\bat any time\b", 6),
    ("Long first term", r"\b(?:runs?|terms?|lasts?|continues?|period|duration)\b.{0,40}\b(?:(?:2[4-9]|[3-9]\d|1\d\d|twenty-four|thirty-six|forty-eight|sixty)\)?(?: \(\d+\))?[ -]months?|(?:[2-9]|[1-9]\d|two|three|four|five|ten)\)?(?: \(\d+\))?[ -]years?)\b(?! after)", 5),
]
# Goods, distribution, an agency or a studio, work to order. Row = the letter in the second table of positions-playbook.md.
P = r"(?:supplier|producer|manufacturer|contractor|agency|studio|freelancer|publisher|platform|partner|provider|vendor|seller|distributor|reseller|dealer|agent|customer|client|buyer|company)"
TRADE = [
    ("Minimum quantity", r"\bminimum (?:order|quantit\w+|purchase|volume|turnover|sales|commitment)\b|\b(?:orders?|buys?|purchases?|takes?|sells?)\b.{0,30}\b(?:at least|no less than|not less than|a minimum of)\b|"
     r"\bsmallest order\b|\bif " + P + r" (?:orders?|buys?|purchases?|sells?) less\b|\btake[- ]or[- ]pay\b|\bshortfall\b", "A"),
    ("Only from them or not for others", r"(?<!not )(?<!non-)\bexclusiv(?:e|ity|ely)\b(?! (?:property|rights?|remed\w+|jurisdiction|ownership)).{12,}|\b(?:sole|only) (?:distributor|supplier|agent|reseller|provider|agency|partner)\b|\b(?:made|supplied|bought|sold|purchased|ordered)\b.{0,40}\b(?:by|from|through) (?:the )?" + P + r" (?:only|alone|exclusively)\b|"
     r"\b(?:only|solely|exclusively) (?:from|by|through) (?:the )?" + P + r"\b|\b(?:does|do|shall|will|may) not (?:directly or indirectly )?(?:supply|sell|provide|offer|deliver|distribute|market|make|buy|represent|develop)\b.{0,90}\b(?:other (?:compan|customer|client|supplier|part|person|retailer|shop|brand|firm|business)\w*|others|third part\w+|compet\w+)", "B"),
    ("What you make or improve becomes theirs", r"\b(?:changes?|improvements?|developments?|modifications?|work product|results?|deliverables|adaptations?)\b.{0,140}\b(?:belongs? to|(?:is|are|becomes?) (?:the )?(?:exclusive |sole )?property of|vests? in)\b|"
     r"\b(?:tools|libraries|know[- ]how|models)\b.{0,90}\b(?:used for|needed to|contained in)\b", "C"),
    ("Short time to complain", r"\b(?:complaints?|claims?|defects?|objections?)\b.{0,80}\bwithin (?:[\w-]+ \()?\d{1,2}\)? (?:working |business |calendar )?(?:days|hours)\b|\bcount as accepted\b|\bdeemed (?:to be |to have been )?accepted\b", "D"),
    ("Late is allowed", r"\btarget dates?\b|\b(?:delivery|production|lead)\b.{0,30}\b(?:dates?|times?|weeks?)\b.{0,40}\b(?:estimates?|not binding|non-?binding|approximate|indicative)\b|\bexceeding\b.{0,40}\bno right\b|\bno right to (?:compensation|damages)\b", "E"),
    ("Their price can move", r"\b(?:may|can|reserves? the right to)\b.{0,20}\b(?:change|increase|adjust|raise|revise)\b.{0,20}\b(?:prices?|rates?|fees?|charges)\b|\bprice list\b.{0,20}\b(?:valid|in force|current)\b", "F"),
    ("Accounts or data in their name", r"\b(?:accounts?|profiles?|domains?|audiences?|tracking|licen[cs]es?|registrations?)\b.{0,80}\b(?:in the name of|owned by|belongs? to|property of) (?:the )?" + P + r"\b", "G"),
    ("Your use ends with the contract", r"\b(?:may|can) (?:only )?(?:use|keep)\b.{0,60}\b(?:as long as|only (?:while|during)|until the end)\b", "G"),
    ("A share of your money", r"\b\d+(?:[.,]\d+)? ?(?:%|percent|per cent).{0,80}\b(?:net sales|sales|revenue|turnover|profits?|budget|spend(?:ing)?)\b", "H"),
    ("Silence is a yes", r"\b(?:counts?|(?:is|are) (?:deemed|considered|regarded)|deemed|treated|regarded)(?: to be| as)? (?:approved|agreed|confirmed|granted)\b", "I"),
    ("Leaving early costs the rest", r"\b(?:fees?|payments?|amounts?|instal+ments?)\b.{0,40}\b(?:up to|until|for|through) the (?:end|rest|remainder|remaining)\b.{0,60}\b(?:due|payable|paid|owed)\b|\bremaining (?:fees|payments|instal+ments)\b", "J"),
    ("They owe effort, not a result", r"\bowes?\b.{0,30}\beffort|\b(?:best|reasonable) (?:efforts|endeavou?rs)\b|\bnot (?:owe )?(?:a|any) (?:certain|particular|specific) results?\b|\bno guarantee of (?:success|results?)\b", "K"),
    ("They pay little when they fail", r"\b" + P + r"\b.{0,20}\b(?:is|are) (?:only )?liable (?:only )?(?:for|up to)\b.{0,60}\b(?:intent|gross negligence)\b(?!.{0,80}\bwithout limit)", "K"),
    ("What was said does not count", r"\bno (?:spoken|oral|verbal)\b|\bentire agreement\b|\breplaces? all (?:earlier|previous|prior)\b|\bsupersedes?\b", "L"),
    ("The annexes win", r"\b(?:annex\w*|schedules?|exhibits?|appendi\w+|general (?:terms|conditions))\b.{0,40}\b(?:takes? priority|takes? precedence|prevails?|overrides?)\b", "M"),
    ("Your source code or company in their hands", r"\bsource code\b.{0,80}\b(?:trustee|escrow|deposit\w*|hand(?:ed|s)? over)\b|\b(?:deposits?|receives?|right to)\b.{0,100}\bsource code\b|\bshares in (?:the )?" + P + r"\b.{0,120}\bconsent\b", "N"),
]
TRADE = [(n, re.compile(p, re.I), row) for n, p, row in TRADE]
SAME = {"Your product becomes theirs": "C", "You may not work for others": "B"}  # said once is enough
ANNEX = re.compile(r"^\W*(annex|schedule|exhibit|appendix|attachment)\s+([A-Z]|\d+)\b[\s:.\-]*(.*)$", re.I)
EMPTY = re.compile(r"\b(?:none|nothing|n/a|tbd|not applicable|intentionally (?:left )?blank)\W*$|\bhanded over separately\b|\bto be (?:agreed|added|confirmed|defined|completed|attached)\b|\[[^\]]{0,40}\]\W*$", re.I)
MONTHS = "january february march april may june july august september october november december".split()
STARTS = re.compile(r"\b(?:starts?|begins?|commenc\w+|effective|from)\b.{0,30}?\b(?:(\d{1,2}) (" + "|".join(MONTHS) + r"),? (\d{4})|(" + "|".join(MONTHS) + r") (\d{1,2}),? (\d{4})|(\d{4})-(\d\d)-(\d\d))", re.I)
CLAUSES = [(n, re.compile(p, re.I)) for n, p in CLAUSES]
DANGER = [(n, re.compile(p, re.I), c) for n, p, c in DANGER]
WORDS = {"one": 1, "two": 2, "three": 3, "five": 5, "nine": 9, "eighteen": 18, "twenty-four": 24, "thirty-six": 36, "four": 4, "six": 6, "seven": 7, "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15,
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
    return month_steps(ends, -k)


def month_steps(d: date, k: int) -> date:
    y, mo = divmod(d.year * 12 + d.month - 1 + k, 12)
    return date(y, mo + 1, min(d.day, monthrange(y, mo + 1)[1]))


def first_end(paras) -> tuple[date, int] | None:
    """The last day of the first term, when one paragraph names the start day and the length. Two different ones: None."""
    ends = set()
    for n, t in paras:
        s = STARTS.search(t)
        long = s and re.search(r"\b(?:for|of|lasts?)\b[^.;]{0,30}?(?<![\w-])(\d{1,3}|" + "|".join(WORDS) + r")\)?(?: \(\d{1,3}\))?[\s-]+(months?|years?)\b", t[s.end():], re.I)
        if long:
            k = (WORDS.get(long[1].lower()) or int(long[1])) * (12 if long[2].lower()[0] == "y" else 1)
            try:
                start = date(int(s[3]), MONTHS.index(s[2].lower()) + 1, int(s[1])) if s[1] else date(int(s[6]), MONTHS.index(s[4].lower()) + 1, int(s[5])) if s[4] else date(int(s[7]), int(s[8]), int(s[9]))
                ends.add((month_steps(start, k) - timedelta(days=1), n))
            except ValueError:
                continue
    return ends.pop() if len(ends) == 1 else None


def empty_annexes(paras) -> list[tuple[int, str]]:
    """Annexes that say nothing: what stands on such a list is protected or promised, and nothing stands on it."""
    out = []
    for k, (n, t) in enumerate(paras):
        t = re.split(r"\s*\bsigned\b", t, flags=re.I)[0]
        m = ANNEX.match(t)
        if not m or len(t.split()) > 25:
            continue
        nxt = re.split(r"\s*\bsigned\b", paras[k + 1][1], flags=re.I)[0] if k + 1 < len(paras) else ""
        title_only = len(m[3].split()) <= 4 and not m[3].endswith(".")
        if EMPTY.search(m[3]) or title_only and (not nxt.strip(" ._") or ANNEX.match(nxt) or len(nxt.split()) <= 12 and EMPTY.search(nxt)):
            out.append((n, t if EMPTY.search(m[3]) else f"{t} {'' if ANNEX.match(nxt) else nxt}".strip()))
    return out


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
        if line.strip() and not (buf and re.match(r"\s*(?:\d+(?:\.\d+)*[.)]?|[A-Z]\d{1,2}[.:)]|\([a-z]\)|#+)\s+\S", line)):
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
    ends_given, said = ends, set()
    if not ends and (guess := first_end(paras)):
        ends = guess[0]
    for name, rx, row in DANGER:
        for n, t in paras:
            if (m := next((x for x in rx.finditer(t) if not (name == "No limit" and re.search(r"(?i)\bintent\b|gross negligence", sentence(t, x)))), None)) and not (len(t.split()) <= 4 and not t.rstrip().endswith(".")):  # a headline says nothing yet
                hits += 1
                said.add((SAME.get(name), n))
                print(f'  {name} (row {row} of the playbook), line {n}\n    "{sentence(t, m)}"')
    if not hits:
        print("  none of the known words. That does not make the contract good.")
    trade = [(name, row, n, sentence(t, m)) for name, rx, row in TRADE for n, t in paras if (m := rx.search(t)) and len(t.split()) > 4 and (row, n) not in said]
    blank = empty_annexes(paras)
    if trade or blank:
        print("\nGOODS, DISTRIBUTION, SERVICES OR WORK TO ORDER")
        for name, row, n, quote in trade:
            print(f'  {name} (row {row} of the playbook), line {n}\n    "{quote}"')
        for n, t in blank:
            print(f'  An annex that says nothing (row C of the playbook), line {n}. What should stand on it?\n    "{t[:200]}"')
        hits += len(trade) + len(blank)
    print("\nTHE 15 CLAUSES")
    gone = []
    for i, (name, rx) in enumerate(CLAUSES, 1):
        where = [n for n, t in paras if rx.search(t) and (len(t.split()) > 6 or len(t.split()) > 3 and t.endswith("."))]
        if where:
            print(f"  {i:>2}. {name}: line {', '.join(map(str, where[:4]))}")
        else:
            gone.append(f"{i}. {name}")
    if gone:
        print("  NOT FOUND, look yourself: " + ", ".join(gone))
    renew = [(n, t) for n, t in paras if re.search(r"\brenew|\b(?:is|are|be) (?:then |automatically )?(?:extended|prolonged)\b", t, re.I)
             and re.search(r"\bnotice\b|\bnotif|\bcancel|\bnon-?renewal|\bunless\b.{0,60}\b(?:ends?|terminat\w+)\b", t, re.I)]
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
                  f"{say(last - timedelta(days=30))}.{note}{sure}" + ("" if ends_given else f" The end is worked out from the start day and the length in line {guess[1]}.") + " Read the line yourself.")
    if ends_given and not renew:
        print("\nLAST DAY TO CANCEL  not found: no sentence speaks of renewal and notice.")
    print(f"\n{hits} dangerous passages, {15 - len(gone)} of 15 clauses found.")
    return 1 if hits or gone else 0


if __name__ == "__main__":
    sys.exit(main())
