#!/usr/bin/env python3
"""Where are the 15 clauses that matter, which are missing and which words are dangerous? Python standard library only.

It reads one contract (.txt, .md or .docx) and prints exact quotes with their line. It changes nothing. No network. It does not decide
anything and it is not legal advice.

    python3 clause_check.py their-contract.docx
    python3 clause_check.py their-contract.txt --ends 2026-12-31     also counts back the last day to cancel. Without --ends it takes
                                                                     the start day and the length when the contract names both

In a Word file it reads the main text that the file itself names, footnotes, endnotes, page heads and text boxes. Every other part that holds
words, and pictures, comments and inserted files, it names as NOT READ. It does not look at the facts about the file (author, title). Two parts
with one name, or no clear main text: it stops. Hidden characters are taken out before it searches and it says where they were. Text that Word
hides (also by a style) and white or very small text (under 5 points) is read and named. Other tricks of layout it does not know.

It does NOT see: scanned pages, letters of another alphabet that look like ours, words in other documents the contract points to, contracts in another language than English, a
clause written in words it does not know. "Not found" means look yourself, not "it is missing".
Exit code: 0 all 15 found, no dangerous words, everything read and nothing hidden, white or tiny, 1 something to read, 2 nothing was read.
"""
from __future__ import annotations

import argparse
import posixpath
import re
import sys
import unicodedata
import zipfile
import zlib
from calendar import monthrange
from collections import Counter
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
# loss of or damage to things, not lost profit or indirect loss, which both sides often leave out
HARM = r"(?:(?!indirect|consequential|incidental|special|profit|revenue)[^.;]){0,60}?\b(?:loss(?:es)?(?! of (?:profit|revenue|use|data|business|income|earnings|sales|goodwill|opportunit|production|anticipated))|theft|stolen|damaged?|breakage)\b"
DANGER = [
    ("They do not answer for your goods", r"\b(?:not|no|never)\W+(?:(?!limit|exclu|restrict)\w+\W+){0,4}(?:responsib\w+|liab\w+)\b" + HARM + r"|\bliab\w+\b" + HARM + r"[^.;]{0,40}\b(?:is|are) excluded\b|\bat the [\w' ]{0,30}\b(?:own|sole) risk\b", "O"),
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
# Goods that a shop, gallery or dealer sells for you: five questions, each of them is worth money.
COMMISSION = re.compile(r"\bconsign(?:ment|or|ed)\b(?! notes?\b)|\b(?:on|sales) commission\b|\bcommission (?:agreement|contract|sale|agent)\b|\bcommission of (?:\w+ )?\(?\d|\b\d+ ?(?:%|percent|per cent) commission\b|\bsale[- ]or[- ]return\b", re.I)
ASK = [
    ("Who sets the price, who may lower it?", r"\b(?:reduc|lower|cut|discount|chang|set|fix|mark)\w*\b.{0,40}\bprices?\b|\bprices?\b.{0,60}\b(?:reduced|lowered|discount\w*|set by|fixed|agreed)\b|\bsells?\b.{0,40}\b(?:at|for)\b.{0,15}\d|\bdiscounts?\b"),
    ("The commission: of which price? Work out what is left for you at the lowest price they may take.", r"\bcommission of\b|\b(?:keeps?|receives?|retains?|deducts?|takes?)\b.{0,30}(?:\bcommission\b|\d ?(?:%|percent|per cent))|\bcommission (?:is|amounts)\b"),
    ("Who pays for loss, theft and damage?", r"\b(?:loss|losses|lost|theft|stolen|damaged?|insur\w+)\b|\bat the [\w' ]{0,30}\brisk\b"),
    ("When are you paid?", r"\b(?:pays?|paid|payment|payable|transfers?)\b.{0,100}\b(?:days?|weeks?|months?|weekly|monthly)\b|\b(?:weekly|monthly)\b.{0,60}\b(?:pays?|paid|payment|payable)\b"),
    ("Who pays the way back?", r"\b(?:returns?|returned|returning|sen[dt] back|collects?|collected|picks? up|picked up|takes? back|taken back)\b.{0,100}\b(?:costs?|expenses?|charge|free)\b"),
]
ASK = [(n, re.compile(p, re.I)) for n, p in ASK]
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


# Characters nobody sees that are no control or format characters: fillers, an empty braille sign, variation selectors
FILLER = "\u034f\u115f\u1160\u17b4\u17b5\u180b\u180c\u180d\u180f\u2800\u3164\uffa0" + "".join(map(chr, [*range(0xFE00, 0xFE10), *range(0xE0100, 0xE01F0)]))
FILLER = dict.fromkeys(map(ord, FILLER))
HARMLESS = {0xAD, 0xFE0E, 0xFE0F}  # a place where a word may break, the two looks of a symbol: taken out, not worth a warning
# Raised numbers, fractions and numbers in circles stay as they are and stand alone: "30\u00b2 days" must not become 302 days
ALONE = re.compile("([\u00b2\u00b3\u00b9\u00bc-\u00be\u2070-\u2079\u2080-\u2089\u2150-\u215f\u2189\u2460-\u249b\u2120\u2122]+)")


def clean(text: str) -> str:
    """One line without hidden characters or terminal codes, so a contract cannot write lines of this report."""
    return "".join(c for c in " ".join(text.split()) if c.isprintable())


def tidy(text: str) -> tuple[str, int]:
    """The text in plain letters as somebody reads it and how many hidden characters were in it."""
    hidden = sum(1 for c in text if ord(c) not in HARMLESS and (ord(c) in FILLER or not c.isspace() and unicodedata.category(c) in ("Cf", "Cc")))
    text = clean(text.translate(FILLER))
    text = "".join(f" {x} " if k % 2 else unicodedata.normalize("NFKC", x) for k, x in enumerate(ALONE.split(text)))
    return clean(text.replace("\u2010", "-").replace("\u2011", "-").translate(FILLER)), hidden


def local(node) -> str:
    return node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""


def values(node) -> dict:
    return {k.rsplit("}", 1)[-1]: v for k, v in node.attrib.items()}


def look(rpr) -> dict:
    """What one set of run properties says about hidden, white and small. What it does not name is not in the answer."""
    out = {}
    for x in rpr:
        kind, v = local(x), values(x)
        if kind == "vanish":
            out["hidden"] = v.get("val") not in ("0", "false", "off")
        elif kind == "color":
            out["white"] = bool(re.fullmatch(r"(?i)(?:f[0-9a-f]){3}", v.get("val", "")) or v.get("themeColor") in ("background1", "light1") and re.fullmatch(r"(?i)[ef][0-9a-f]", v.get("themeShade", "FF")))
        elif kind == "sz":  # in half points
            m = re.fullmatch(r"(\d+(?:\.\d+)?)(pt)?", v.get("val", ""))
            out["small"] = not m or float(m[1]) * (2 if m[2] else 1) < 10
    return out


class Styles:
    """The styles of a Word file: does one of them hide text or make it white or tiny?"""

    def __init__(self, root=None):
        self.read, self.asked, self.all, self.usual, self.base = root is not None, False, {}, "", {}
        for x in root if root is not None else ():
            if local(x) == "docDefaults":
                self.base = {k: v for y in x.iter() if local(y) == "rPr" for k, v in look(y).items()}
            elif local(x) == "style":
                v, own = values(x), {k: w for y in x if local(y) == "rPr" for k, w in look(y).items()}
                if v.get("type") == "table" and any(look(y).get("hidden") for y in x.iter() if local(y) == "rPr"):  # only its first row, for example
                    own["hidden"] = True
                self.all[v.get("styleId")] = (own, next((values(y).get("val") for y in x if local(y) == "basedOn"), None))
                if v.get("type") == "paragraph" and v.get("default") in ("1", "true", "on"):
                    self.usual = v.get("styleId")

    def of(self, ident) -> dict:
        """What this style says, with what it takes from the styles it is based on."""
        self.asked = self.asked or bool(ident)
        out, seen = {}, set()
        while ident in self.all and ident not in seen:
            seen.add(ident)
            own, up = self.all[ident]
            out, ident = {**own, **out}, up
        return out

    def flags(self, run, para, table) -> set:
        rpr = next((x for x in run if local(x) == "rPr"), ())
        own, rest = look(rpr), [self.of(named(rpr, "rStyle")), self.of(para) if para else self.of(self.usual) if self.usual else {}, self.of(table), self.base]
        said = {k: next((x[k] for x in (own, *rest) if k in x), False) for k in ("white", "small")}
        out = {"pale"} if (said["white"] or said["small"]) and any(local(x) == "t" and (x.text or "").strip() for x in run) else set()
        hide = own["hidden"] if "hidden" in own else any(x.get("hidden") for x in rest)
        return out | ({"hidden"} if hide and any(local(x) == "t" and (x.text or "").strip() for x in run.iter()) else set())


def named(node, kind) -> str:
    return next((values(x).get("val", "") for x in node if local(x) == kind), "")


def word_paragraphs(root, styles: Styles) -> list[tuple[int, str, set]]:
    """Every paragraph of one part of a Word file: number, text, is some of it hidden or pale. A text box inside a paragraph is its own one."""
    out, count = [], 0

    def walk(node, buf, para, table):  # buf: [the pieces, what is odd about them]
        nonlocal count
        for x in node:
            kind = local(x)
            if kind == "p":
                count += 1
                n, mine = count, [[], set()]
                walk(x, mine, next((named(y, "pStyle") for y in x if local(y) == "pPr"), ""), table)
                out.append((n, "".join(mine[0]), mine[1]))
            elif kind == "t":
                buf[0].append(x.text or "")
            elif kind in ("br", "cr", "tab", "ptab", "sym"):
                buf[0].append(" ")
            elif kind == "noBreakHyphen":
                buf[0].append("-")
            elif kind == "AlternateContent":  # the same box for a new and for an old Word: the second only where it differs
                said, before = set(), set()
                for y in x:
                    at, piece = len(out), [[], set()]
                    walk(y, piece, para, table)
                    out[at:] = [p for p in out[at:] if p[1] not in before]
                    before |= {t for _, t, _ in out[at:]}
                    if (inline := "".join(piece[0])) not in said:
                        said.add(inline)
                        buf[0].append(inline)
                    buf[1] |= piece[1]
            elif kind not in ("pPr", "rPr", "sectPr", "moveFrom", "delText"):  # taken away in a tracked change: moveFrom, delText
                if kind == "r":
                    buf[1] |= styles.flags(x, para, table)
                walk(x, buf, para, next((named(y, "tblStyle") for y in x if local(y) == "tblPr"), "") if kind == "tbl" else table)

    walk(root, [[], set()], "", "")
    return sorted(out, key=lambda p: p[0])


UNREAD = (KeyError, RuntimeError, OSError, EOFError, ValueError, zipfile.BadZipFile, zlib.error, ElementTree.ParseError)
READ_TOO = re.compile(r"word/((?:foot|end)notes|(?:header|footer)\d*)\.xml")
NO_TEXT = re.compile(r"(?i)docProps/(?:core\.xml|app\.xml|thumbnail\.\w+)|word/fonts/.*|.*/")  # facts about the file and letter shapes
MOST = 50_000_000


def part_xml(z: zipfile.ZipFile, name: str):
    if z.getinfo(name).file_size > MOST:
        raise Stop("the document is too large.")
    raw = z.read(name)
    if b"<!DOCTYPE" in raw.replace(b"\0", b"") or b"<!ENTITY" in raw.replace(b"\0", b""):
        raise Stop("the document holds an XML entity, which a normal contract never does.")
    return ElementTree.fromstring(raw)


def pointed_to(z: zipfile.ZipFile, name: str, kind: str) -> list[str]:
    """The parts of this kind that the list of links in the Word file names. One outside the file has an empty name."""
    links = [values(x) for x in part_xml(z, name).iter() if local(x) == "Relationship"]
    folder = posixpath.dirname(posixpath.dirname(name))
    return ["" if v.get("TargetMode") == "External" else posixpath.normpath(posixpath.join("/", folder, v.get("Target", ""))).lstrip("/") for v in links if v.get("Type", "").rsplit("/", 1)[-1] == kind]


def main_part(z: zipfile.ZipFile) -> str:
    """The part Word shows as the text. When that is not sure, nothing is read."""
    twice = [n for n, k in Counter(n.lower() for n in z.namelist()).items() if k > 1]
    if twice:
        raise Stop(f"the file holds {twice[0]} twice, so nobody can say what Word shows. Save it again from your editor.")
    try:
        found = pointed_to(z, "_rels/.rels", "officeDocument")
    except UNREAD:
        found = []
    if len(found) != 1 or found[0] not in z.namelist():
        raise Stop("the file does not say clearly which part is its main text. Save it again from your editor.")
    return found[0]


def read_styles(z: zipfile.ZipFile, main: str) -> Styles:
    try:
        folder, name = posixpath.split(main)
        [styles] = pointed_to(z, f"{folder}/_rels/{name}.rels".lstrip("/"), "styles")
        return Styles(part_xml(z, styles))
    except (Stop, *UNREAD):
        return Styles()


def has_words(z: zipfile.ZipFile, name: str) -> bool:
    """Are there words in a part that is not read here? One that cannot be opened counts as yes."""
    if not name.lower().endswith((".xml", ".rels", ".vml")):
        return True
    try:
        root = part_xml(z, name)
    except (Stop, *UNREAD):
        return True
    word = re.compile(r"[^\W\d_]{2}")
    return any(word.search(f"{x.text or ''} {x.tail or ''}") or local(x) == "lvlText" and len(re.findall(r"[^\W\d_]{2,}", values(x).get("val", ""))) > 1 for x in root.iter())  # "Article %1." is no text


def read_word(path: Path):
    """The numbered paragraphs of a Word file, the names of the parts that hold more and were not read. Last: are the styles unknown?"""
    unread = []
    try:
        with zipfile.ZipFile(path) as z:
            main = main_part(z)
            styles = read_styles(z, main)
            found = word_paragraphs(part_xml(z, main), styles)
            names, seen = sorted(set(z.namelist()) - {main}), set()
            for name in names:
                if m := READ_TOO.fullmatch(name):
                    try:
                        more = [p for p in word_paragraphs(part_xml(z, name), styles) if p[1].strip()]
                    except (Stop, *UNREAD):
                        unread.append(name)
                        continue
                    if (m[1].startswith("header") or m[1].startswith("footer")) and tuple(t for _, t, _ in more) in seen:
                        continue  # each section repeats its page head
                    seen.add(tuple(t for _, t, _ in more))
                    found += [(f"{n} of {'the ' if 'notes' in name else ''}{m[1]}", t, h) for n, t, h in more]
                elif not NO_TEXT.fullmatch(name) and has_words(z, name):
                    unread.append(name)
            unknown = not styles.read and (styles.asked or any(re.fullmatch(r"(?i).*/styles\.xml", n) for n in names))
    except UNREAD:
        raise Stop("this is not a readable .docx file. Save it again from your editor.") from None
    pictures = [x for x in unread if x.startswith("word/media/")]
    unread = [clean(x.removeprefix("word/"))[:60] for x in unread if x not in pictures]
    unread = unread[:12] + ([f"{len(unread) - 12} more parts"] if len(unread) > 12 else [])
    return found, unread + ([f"{len(pictures)} picture{'s' * (len(pictures) > 1)}"] if pictures else []), unknown


def paragraphs(path: Path):
    """The paragraphs with their line and, as whole sentences, what a reader has to know about what was not read or was hidden."""
    if not path.is_file():
        raise Stop(f"file not found: {path}")
    out, buf, start, hidden, odd, unread, unknown = [], [], 1, {}, {"hidden": [], "pale": []}, [], False
    if path.suffix.lower() == ".docx":
        found, unread, unknown = read_word(path)
        for n, text, flags in found:
            text, k = tidy(text)
            if k:
                hidden[n] = k
            if text:
                out.append((n, text))
                for flag in flags:
                    odd[flag].append(n)
    elif path.suffix.lower() not in (".txt", ".md", ".text", ""):
        raise Stop(f"{path.suffix} is not read here. Copy the text of the contract into a .txt file.")
    else:
        raw = path.read_bytes()
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
        for n, line in enumerate(text.splitlines() + [""], 1):
            line, k = tidy(line)
            if k:
                hidden[n] = k
            if line and not (buf and re.match(r"(?:\d+(?:\.\d+)*[.)]?|[A-Z]\d{1,2}[.:)]|\([a-z]\)|#+)\s+\S", line)):
                start = start if buf else n
                buf.append(line)
                continue
            if buf:
                out.append((start, " ".join(buf)))
            buf, start = ([line], n) if line else ([], n)
        if buf:
            out.append((start, " ".join(buf)))
    lines = lambda ns: ", ".join(map(str, list(ns)[:10])) + (" and more" if len(ns) > 10 else "")  # noqa: E731
    notes = []
    if unread:
        notes.append(f"NOT READ, look yourself: {', '.join(unread)}.")
    if hidden:
        notes.append(f"HIDDEN CHARACTERS: {sum(hidden.values())} taken out, line {lines(hidden)}. They can hide a word from a search or speak to an AI. Look there in the original.")
    if odd["hidden"]:
        notes.append(f"HIDDEN TEXT: Word does not show some words in line {lines(odd['hidden'])}. They are read here. Ask why they are hidden.")
    if odd["pale"]:
        notes.append(f"WHITE OR VERY SMALL TEXT in line {lines(odd['pale'])}. It is read here. White on a dark field is normal, on white paper nobody sees it. Look there.")
    if unknown:
        notes.append("STYLES NOT READ: nobody can say here if a style hides some of the words or makes them white. Look at the file in Word.")
    return out, notes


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
        paras, notes = paragraphs(Path(a.contract))
        words = sum(len(t.split()) for _, t in paras)
        if words < 80:
            raise Stop(f"only {words} words found. A scan? Copy the text into a .txt file.")
    except ValueError:
        print(f'NOTHING READ: --ends "{clean(a.ends)}" is not a date like 2026-12-31.')
        return 2
    except Stop as e:
        print(f"NOTHING READ: {clean(str(e))}")
        return 2
    print(f"Read: {clean(Path(a.contract).name)}, {words} words, {len(paras)} paragraphs. Not legal advice.")
    for note in notes:
        print(note)
    print("\nREAD THESE FIRST")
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
    blank = empty_annexes([p for p in paras if isinstance(p[0], int)])  # a footnote is not what stands on an annex
    if trade or blank:
        print("\nGOODS, DISTRIBUTION, SERVICES OR WORK TO ORDER")
        for name, row, n, quote in trade:
            print(f'  {name} (row {row} of the playbook), line {n}\n    "{quote}"')
        for n, t in blank:
            print(f'  An annex that says nothing (row C of the playbook), line {n}. What should stand on it?\n    "{t[:200]}"')
        hits += len(trade) + len(blank)
    if any(COMMISSION.search(t) for _, t in paras):
        print("\nGOODS ON COMMISSION (row O of the playbook)")
        for ask, rx in ASK:
            where = [str(n) for n, t in paras if rx.search(t) and len(t.split()) > 4]
            print(f"  {ask} " + (f"line {', '.join(where[:4])}" if where else "NOT FOUND, ask them"))
    print("\nTHE 15 CLAUSES")
    gone = []  # a page head that says "confidential" is no clause
    for i, (name, rx) in enumerate(CLAUSES, 1):
        where = [n for n, t in paras if "header" not in str(n) and "footer" not in str(n) and rx.search(t) and (len(t.split()) > 6 or len(t.split()) > 3 and t.endswith("."))]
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
    return 1 if hits or gone or notes else 0


if __name__ == "__main__":
    sys.exit(main())
