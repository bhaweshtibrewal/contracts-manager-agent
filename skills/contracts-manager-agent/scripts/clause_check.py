#!/usr/bin/env python3
"""Where are the 15 clauses that matter, which are missing and which words are dangerous? Python standard library only.

It reads one contract (.txt, .md or .docx) and prints exact quotes with their line. It changes nothing. No network. It does not decide
anything and it is not legal advice. In supply, distribution and agency contracts it says which side a passage hurts. It does not know which side you are.
It guesses the kind of contract from its words and says from which: rent, a pitch or stall, work to order, creator and event deals, loan, hire,
subscription, partners, NDA, platform. What costs a small party money or freedom in each stands in references/contract-kinds.md. What such a
contract usually says and this one does not is printed as a question, not as a danger.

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
    ("Slow payment", r"\bnet (?:6\d|[789]\d|1\d\d)\b|\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b.{0,60}\b(?:invoice|receipt)\b|\b(?:invoice|pay|paid|payment)\w*\b(?:(?![.;]\s).){0,60}\bwithin (?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d)\)? days\b", 4),
    ("Your product becomes theirs", r"\bwork (?:made )?for hire\b|\b(?:supplier|provider|vendor|contractor|consultant) (?:hereby )?(?:irrevocably )?assigns?\b", 9),
    ("You may not work for others", r"(?<!not )(?<!non-)\bexclusiv(?:e|ity|ely)\b(?! (?:property|rights?|remed\w+|jurisdiction|ownership))|\bnon-?compet\w*|\bshall not (?:provide|offer|sell)\b.{0,60}\bcompetit\w+", 9),
    ("Lowest price promise", r"\bmost[- ]favou?red\b|\bno less favou?rable\b.{0,60}\b(?:price|pricing|terms)\b|\b(?:another|other|any) (?:customer|client|buyer)s?\b.{0,30}\blower prices?\b", 7),
    ("One side decides alone", r"\b(?:sole|absolute) (?:and absolute )?discretion\b|\b(?:decides?|judges?|says?) (?:alone|on (?:its|his|her|their) own) (?:whether|if)\b.{0,60}\b(?:approved?|approval|accept\w*|satisf\w+|good|done|finished|complete)\b", 6),
    ("You answer for every claim, with no limit", r"\b(?:indemnif\w+|holds? harmless|holds?\b.{0,60}\bharmless)\b.{0,160}\b(?:with no|without(?: any)?|with no upper) (?:limit|cap|limitation)\b", 3),
    ("Terms that change alone", r"\b(?:may|can|reserves? the right to)\b.{0,30}\b(?:modify|change|amend|update)\b.{0,60}\b(?:at any time|without (?:prior )?notice)\b", 7),
    ("Penalty", r"\bliquidated damages\b|(?<!without )(?<!no )(?<!free of )\bpenalt(?:y|ies)\b", 1),
    ("Hiring ban", r"\bnon-?solicit\w*|\bshall not (?:hire|solicit)\b", 9),
    ("Breach notice in hours", r"\b(?:notif\w+|reports?|informs?|tells?|incident|breach)\b.{0,80}\bwithin (?:[\w-]+ \()?\d{1,2}\)? hours\b|\bwithin (?:[\w-]+ \()?\d{1,2}\)? hours\b.{0,60}\b(?:incident|breach)\b|\bimmediate(?:ly)?\b.{0,30}\bnotif\w+|\bnotif\w+\b.{0,40}\bimmediately\b", 10),
    ("Pays for everything", r"\bany and all (?:claims|losses|damages|liabilit\w+)\b", 3),
    ("The limit has a hole", r"\b(?:limit(?:ation)?s?|cap)\b.{0,40}\b(?:does|do|shall|will) not apply to\b.{0,60}\b(?:sections?|clauses?|articles?|paragraphs?)\b", 1),
    ("One side can leave at any time", r"\b" + "(?:customer|client|buyer|supplier|provider|agency|contractor|company)" + r"\b.{0,20}\b(?:may|can) (?:end|terminate|cancel)\b.{0,60}\bat any time\b(?! before (?:dispatch|delivery|shipping|it is sent))", 6),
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
    ("Short time to complain", r"\b(?:complaints?|claims?|defects?|objections?)\b.{0,80}\bwithin (?:[\w-]+ \()?(?:\d\)? (?:working |business |calendar )?days|1[0-3]\)? (?:calendar )?days|\d{1,2}\)? hours)\b|\bcount as accepted\b|\bdeemed (?:to be |to have been )?accepted\b", "D"),
    ("Late is allowed", r"\btarget dates?\b|\b(?:delivery|production|lead)\b.{0,30}\b(?:dates?|times?|weeks?)\b.{0,40}\b(?:estimates?|not binding|non-?binding|approximate|indicative)\b|\bexceeding\b.{0,40}\bno right\b|\bno right to (?:compensation|damages)\b", "E"),
    ("Their price can move", r"\b(?:may|can|reserves? the right to)\b.{0,20}\b(?:change|increase|adjust|raise|revise)\b.{0,20}\b(?:prices?|rates?|fees?|charges)\b|\bprice list\b.{0,20}\b(?:valid|in force|current)\b", "F"),
    ("Accounts or data in their name", r"\b(?:accounts?|profiles?|domains?|audiences?|tracking|licen[cs]es?)\b.{0,80}\b(?:in the name of|owned by|belongs? to|property of) (?:the )?" + P + r"\b|\bregistrations?\b.{0,80}\b(?:in the name of|owned by|belongs? to|property of) (?:the )?(?:distributor|dealer|reseller|agent|agency|buyer|customer|client|importer)\b", "G"),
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
# Supply, distribution and agency: words that hurt one side. The program does not guess which side you are, it names the one that is hurt.
SELLS = r"(?:supplier|producer|manufacturer|maker|vendor|seller|principal|licensor|brewery|grower|exporter|provider|contractor|agency|studio|publisher)"
BUYS = r"(?:distributor|dealer|reseller|agent|buyer|purchaser|customer|client|importer|wholesaler|retailer|licensee|franchisee|shop|gallery)"
MAY = r"(?:may|can|is free to|is entitled to|has the right to|is allowed to)(?! not)\b"
PCT = r"(?:%|percent\b|per cent\b)"
LONG = r"\b(?:(?:2[4-9]|[3-9]\d|1\d\d|twenty-four|thirty-six|forty-eight|sixty)\)?(?: \(\d+\))?[ -]months?|(?:[2-9]|[1-9]\d|two|three|four|five|ten)\)?(?: \(\d+\))?[ -](?:contract )?years?)\b"
OVER_A_YEAR = LONG[:-1] + r"b|\b(?:1[3-9]|2[0-3]|eighteen)\)?(?: \(\d+\))?[ -]months?\b"
SLOW = r"\b(?:[\w-]+ \()?(?:6\d|[789]\d|1\d\d|sixty|seventy(?:-five)?|eighty|ninety|one hundred(?: and \w+)?)\)? days (?:after|from|of|following|net|end)\b"
OFF = r"(?:deduct\w*|with(?:hold|held)\w*|takes? off|taken off)"
MARK = r"\b(?:trade[- ]?marks?|marks?|brands?|logos?|names?)\b"
PLACE = r"\b(?:in|into|within|for)\b.{0,20}\b(?:territor\w+|regions?|countr\w+|markets?|area)\b"
MADE = r"\b(?:recipes?|formula(?:s|e|tions?)?|process (?:sheets?|descriptions?|instructions?)|(?:manufacturing|production) (?:instructions?|know-?how|documents?|drawings?|process\w*))\b"
FULL = r"(?:\b(?:full|whole|entire)\b.{0,30}\b(?:price|credit|value|refund|amount)\b|\bat the [\w ]{0,20}\bprice\b|\bplus \d|\b1\d\d ?" + PCT + r"|\bcredited in full\b)"
FREE_PRICE = r"^(?!.*\b(?:if|when|as soon as)\b).*\b(?:may|can|free to)\b.{0,10}\b(?:give|offer|grant|sell|charge|agree)\b"  # "may give others a lower price" promises nothing
# name, row of the playbook, the words, words beside them that make it fair, who is hurt, rows of TRADE that say the same
HURTS = [
    ("The own shop or a whole market is closed", "P", rf"\b(?:{SELLS}|company)\b(?:(?!\band (?!its|their)).){{0,60}}?\b(?:shall|will|may|must|does|do|can|agrees?|undertakes?)\b (?:not|never)\b(?: to\b)?(?:,[^,]{{0,50}},)?(?: (?:itself|directly|indirectly|or|actively|knowingly)\b){{0,4}} "
     rf"(?:sell|offer|supply|deliver|market|distribute|ship|provide)\b.{{0,120}}?(?:{PLACE}|\b(?:other than|except|only) (?:to|through|via|by) (?:the )?{BUYS}\b)|"
     rf"\b(?:{SELLS}|company)\b.{{0,40}}\b(?:refrains?|abstains?|waives?|gives? up)\b.{{0,40}}\b(?:sales|selling)\b|\bsales\b.{{0,60}}{PLACE}.{{0,30}}\breserved (?:to|for) (?:the )?{BUYS}\b|"
     rf"\b(?:{SELLS}|company)\b.{{0,40}}\bsells?\b.{{0,80}}\b(?:only|solely|exclusively) (?:to|through|via) (?:the )?{BUYS}\b",
     r"\b(?:except|other than|save|apart from|unless|but)\b(?:(?!includ)[^.;]){0,80}\bown\b.{0,25}\b(?:shops?|stores?|sites?|customers|sales)\b|\b(?:may|can|is free to|remains free to|keeps?)\b(?! not)[^.;]{0,60}\b(?:own|itself|direct(?:ly)?|existing|present)\b|"
     r"\bown\b.{0,40}\b(?:remains?|stays?) (?:free|open|allowed|possible)\b|\b(?:customers|shops) (?:named|listed) in\b|\bpersonal data\b|\bbelow\b.{0,30}\bprice|\bdiscounts?\b|\bprices in\b|\b(?:unsafe|defective|faulty)\b|\blater than\b|\bwithout (?:a |an )?(?:written )?orders?\b", "supplier", "B"),
    ("A target, but no duty to buy", "P", r"\btargets?\b(?! dates?).{0,160}(?:\bnot (?:an? )?(?:\w+ ){0,2}?(?:oblig\w+|binding|duty|commit\w*|breach|good cause)\b|\bnon-?binding\b|\bno (?:right|obligation|duty|commitment)\b|\b(?:good faith|intent(?:ion)?|planning)\b)",
     None, "supplier", "A"),
    ("Sub-dealers without asking", "P", rf"\b(?:{BUYS}|it|they) {MAY}.{{0,30}}\b(?:appoint|use|engage|name)\b.{{0,20}}\bsub-? ?(?:distribut\w+|deal\w+|agents?|resell\w+|licen[cs]ees?)\b|\bsub-? ?(?:distribut\w+|deal\w+|agents?|resell\w+)\b.{{0,20}}\b(?:may|can) be (?:appointed|used|named|engaged)\b",
     r"\bonly\b|^(?!.*\bwithout\b.{0,25}\b(?:consent|approval|permission|agreement|asking)\b).*\b(?:consent|approval|permission|agreed)\b", "supplier", ""),
    ("Money taken off by itself", "Q", rf"\b{OFF}\b.{{0,80}}\b(?:each|every|all)\b.{{0,12}}\b(?:invoices?|payments?|orders?)\b|\b(?:each|every|all) (?:invoices?|payments?)\b.{{0,60}}\b{OFF}\b|"
     rf"(?:\b{OFF}\b|\ballowances?\b|\d ?{PCT}).{{0,120}}\bwhether or not\b|\d ?{PCT}.{{0,160}}\bdeduct\w*\b.{{0,40}}\b(?:payments?|invoices?)\b",
     r"\bif\b.{0,60}\bwithin\b|\bpaid within\b|\b(?:early|prompt)\b|\bcash discount\b|\btax(?:es)?\b|\bcommission\b|\bcredit notes?\b|\bservice credits?\b|\bdeposit\b|\bdown payment\b|\bundisputed\b", "supplier", ""),
    ("Any claim is set off", "Q", rf"\b{MAY}.{{0,30}}(?:\b(?:set[- ]?off|offset)\b.{{0,60}}|\bdeduct (?:any|all)\b.{{0,20}})\b(?:claims?|amounts?|sums?|debts?|anything)\b",
     r"\bundisputed\b|\bnot (?:in )?(?:disputed?|doubt)\b|\b(?:confirmed|acknowledged|accepted|agreed)\b|\bcourt\b|\bonly\b|\b(?:either|each|both|neither) part", "other", ""),
    ("Goods come back at the full price or more", "R", rf"(?:\b(?:buys?|purchases?|takes?) back\b|\brepurchase\w*|\bbuy-?back\b|\bunsold\b|\bnot (?:been )?sold\b|\bremaining stock\b).{{0,240}}?{FULL}",
     rf"\b(?:less|minus)\b|\b[1-9]?\d(?:[.,]\d+)? ?{PCT} of\b|\b{SELLS} (?:{MAY}|has an option to) (?:buy|purchase|take|repurchase)|\bif (?:the )?{SELLS}\b.{{0,20}}\b(?:ends|terminates)\b|\bstays? with\b|"
     r"\b(?:does|do|shall|will|is|are) not (?:have to |be )?(?:buy|bought|take|taken|sent|repurchase)", "supplier", ""),
    ("The other side registers the brand", "S", rf"\b(?:{BUYS}|it|they) (?:{MAY}|shall|will).{{0,60}}\b(?:register|apply for|file)\b|{MARK}.{{0,60}}\bregistered\b.{{0,40}}\b(?:in the name of|by|for) (?:the )?{BUYS}\b|\b{BUYS}\b.{{0,15}}\b(?:owns?|becomes? the owner of)\b.{{0,40}}\b(?:trade[- ]?marks?|brands?|logos?)\b",
     rf"\b(?:not|never|neither)\b.{{0,40}}\bregist|\bin the name of (?:the )?{SELLS}\b|\b{SELLS}'s name\b|\bon behalf of\b|\bfor the account of\b|\bregister (?:for|with|an? (?:account|warranty))\b", "supplier", "G"),
    ("Recipes or the way of making it are handed over", "S", rf"\b(?:{SELLS}|it|they)\b.{{0,60}}\b(?:hands? over|discloses?|delivers?|gives?|provides?|transfers?|makes? available|deposits?|places?)\b.{{0,80}}{MADE}|"
     rf"\b(?:if|when|where|in case)\b.{{0,80}}\b(?:cannot|can not|fails?|unable|late)\b.{{0,120}}\b(?:hands? over|discloses?|delivers?|gives?|provides?|transfers?)\b.{{0,60}}\b(?:source code|moulds?|design files)\b",
     rf"\bnot\b.{{0,30}}\b(?:hand|disclos|deliver|give|provide)|\breturns?\b|\b{BUYS}'s\b.{{0,20}}{MADE}|{MADE} (?:of|from) (?:the )?{BUYS}\b|\brecipe (?:cards?|ideas?|leaflets?|books?|booklets?|suggestions?)\b|\bauthorit(?:y|ies)\b|\blaw requires\b|\blist of\b", "supplier", "CN"),
    ("Lowest price promise", 7, r"\b(?:sells?|offers?|gives?|grants?|charges?|agrees?)\b.{0,40}\b(?:anybody|anyone|somebody|others?|another|third part\w+)\b.{0,50}\b(?:lower|better|cheaper|more favou?rable)\b.{0,15}\b(?:prices?|terms|conditions|rates?)\b|"
     r"\b(?:lower|better|cheaper|more favou?rable)\b.{0,15}\b(?:prices?|terms)\b.{0,30}\bto (?:anybody|anyone|another|any other|others)\b|\b(?:guarantees?|warrants?|promises?|gets?|receives?|pays?|is given)\b.{0,40}\b(?:best|lowest) prices?\b(?! for)",
     FREE_PRICE + r"|\bno right\b|\bnot have to\b", "supplier", ""),
    ("Slow payment", 4, rf"\b(?:pays?|paid|payments?|payable|due(?! to)|settles?|settled)\b.{{0,60}}{SLOW}|\bpayment terms?\b.{{0,20}}\b(?:6\d|[789]\d|1\d\d) days\b|\binvoices?\b.{{0,40}}{SLOW}|\b(?:pays?|paid|payable|due(?! to))\b.{{0,30}}\b(?:two|three|four|five|six|[2-6])\)? months (?:after|from|of)\b.{{0,40}}\b(?:invoice|deliver\w*|receipt|arrival|sale)\b",
     r"\b(?:unpaid|not paid|overdue|reminder|refund\w*|deposit|interest)\b|\bmay (?:end|terminate|cancel)\b", "supplier", ""),
    ("The price is held for more than a year", 7, rf"\b(?:prices?|fees?|rates?)\b.{{0,80}}\b(?:fixed|firm|frozen|unchanged|stay the same|not (?:be )?(?:chang|rais|increas|ris)\w*)\b.{{0,50}}(?:{OVER_A_YEAR}|(?P<term>\bterm\b|\bduration\b))|"
     rf"\bnot (?:raise|increase|change)\b.{{0,30}}\b(?:prices?|fees?|rates?)\b.{{0,50}}(?:{OVER_A_YEAR}|(?P<term2>\bterm\b|\bduration\b))|\b(?:guarantees?|holds?|keeps?)\b.{{0,20}}\bprices?\b.{{0,50}}\bfor\b.{{0,10}}(?:{OVER_A_YEAR})", r"\bindex\w*|\binflation\b|\bunless\b", "supplier", ""),
    ("It renews for years at a time", 5, rf"\b(?:renew\w*|extend\w*|prolong\w*)\b(?:(?!unless|notice).){{0,50}}\b(?:for|by|of)\b(?:(?!unless|notice).){{0,40}}?(?:{LONG}|(?P<term>\b(?:same|equal|identical)\b.{{0,15}}\b(?:period|term|length|duration)\b))",
     r"\b(?:may|can|option)\b.{0,20}\b(?:renew|extend|prolong)", "bound", ""),
]
HURTS = [(n, row, re.compile(p, re.I), re.compile(f, re.I | re.S) if f else None, side, same) for n, row, p, f, side, same in HURTS]
SIDE = {"They pay when they like it": "supplier", "Slow payment": "supplier", "Lowest price promise": "supplier", "Short time to complain": "buyer", "Late is allowed": "buyer"}  # said beside these in a contract about goods
GOODS = re.compile(r"\b(?:distributor|dealer|reseller|importer|wholesaler|sales agent|goods|products)\b", re.I)
NO_DUTY = re.compile(r"\b(?:forecasts?|volumes?|quantit\w+)\b.{0,160}(?:\bnot (?:an? )?(?:\w+ ){0,2}?(?:oblig\w+|binding|duty|commit\w*)\b)|\b(?:not obliged|no (?:obligation|duty)|not bound|not required) to (?:buy|purchase|order)\b", re.I)
KEEPS_IT_FAIR = re.compile(r"\b(?:end|ends|terminate|withdraw|loses?|lapses?|falls away)\b.{0,40}\bexclusiv|\bexclusiv\w+.{0,40}\b(?:ends?|lapses?|falls away|is lost)\b", re.I)
LEAVES = re.compile(rf"\b(?:(?P<s>{SELLS})|(?P<b>{BUYS})|(?P<all>(?:either|each|both|any) (?:party|parties|side)|a party))\b.{{0,30}}\b(?:may|can|is entitled to|has the right to)(?! not)\b.{{0,20}}\b(?:end|terminate|cancel|leave)\b(?P<rest>.*)", re.I)
MUST_STAY = re.compile(rf"\b(?:(?P<s>{SELLS})|(?P<b>{BUYS})|(?P<all>neither party))\b.{{0,15}}\b(?:may|can|shall|cannot|has no right to)\b(?: not)?\b.{{0,15}}\b(?:end|terminate|cancel|leave)\b(?P<rest>.*)", re.I)
FREELY = re.compile(r"\bat any time\b|\b(?:any|no|a) reason\b|\bwithout (?:cause|giving)\b|\bwhenever\b|\bat will\b|\bfor convenience\b|\bwith .{0,25}\b(?:days|weeks|months)'? (?:written |prior )?notice\b|\bdo(?:es)? (?:so|the same) too\b", re.I)
FOR_A_REASON = re.compile(r"\bonly\b|\b(?:breach|insolven\w+|bankrupt\w*|good cause|important reason)\b", re.I)
# The contracts a small founder signs besides these: ten kinds, each with its own list in references/contract-kinds.md. The kind is a guess from words.
# kind: (how it is printed, words with their weight, who is small in it, who is strong)
KINDS = {
    "rent": ("rent of a shop, studio or desk", {r"leases?\b(?! of (?:the )?(?:machine|equipment|vehicle|car))": 2, r"landlord": 4, r"tenan(?:t|cy)": 4, r"rent": 2, r"premises": 2, r"occupier": 4, r"(?:shop|kitchen|retail|business|storage) unit|unit \d+": 2, r"rental of (?:a|an|the) (?:\w+ )?(?:room|unit|shop|studio|office|workshop|kitchen|store|hall)": 5, r"sublet\w*": 3, r"desk": 2, r"shared (?:studio|office|workshop)|co-?working": 4, r"(?:shop|office|studio|workshop|floor) (?:space|room)|room": 1, r"member": 1, r"keys": 1, r"lessor|lessee": 2, r"ground floor|first floor|square met(?:re|er)s": 2, r"moving out|moves? out": 1},
             "tenant lessee member occupier licensee user", "landlord lessor owner studio licensor"),
    "place": ("licence to use a place, a pitch or a stall", {r"pitch(?:es)?": 4, r"stalls?": 4, r"stallholder": 4, r"market (?:day|square|place|manager)s?|(?:street|food|farmers'?|craft|flea) market|at (?:a|the) market": 3, r"licen[cs]e (?:to (?:use|occupy)|for a (?:stall|pitch|place))": 4, r"trailer|kiosk|food truck|cart": 2, r"trader": 2, r"site fee|pitch fee|stand fee": 3, r"stand": 1, r"organi[sz]er": 1, r"permission to (?:park|trade|use)": 3, r"concession(?:aire)?": 4, r"snack bar|coffee bar|food stand|kiosk": 2, r"(?:use|hire|rental) of (?:a|the) (?:\w+ )?(?:hall|yard|court|field|garden|terrace|space|square|venue|stage)": 5, r"halls?|yard|terrace|venue": 2},
              "trader stallholder concessionaire user operator licensee vendor exhibitor seller", "organiser organizer owner licensor landlord host council"),
    "freelance": ("freelance work or work to order", {r"freelanc\w+": 5, r"contractor": 2, r"illustrator|designer|photographer|developer|translator|consultant|copywriter": 3, r"deliverables?": 2, r"service agreement|assignments?": 1, r"agency|retainer|commissioned": 2, r"artist|animator|editor|writer": 1, r"animation|illustrations?|footage|logo|website|texts?": 1, r"approv(?:al|ed|es)": 1, r"rounds? of (?:changes|corrections|revisions)": 2, r"drawings?|sketch(?:es)?": 1, r"project": 1, r"contract for work|work to order|commissioned work|statement of work": 4, r"fixed price": 2, r"invoice": 1, r"client": 1, r"hours worked": 2},
                  "freelancer contractor illustrator designer photographer developer translator consultant copywriter artist animator writer editor maker studio supplier agency", "client customer company agency"),
    "creator": ("creator, sponsor or event deal", {r"creator": 4, r"influencer|ambassador": 4, r"sponsor(?:ship|ed|s)?": 4, r"brand": 1, r"posts?": 1, r"videos?|reels?|stories": 2, r"channels?": 1, r"campaign": 2, r"followers|views": 2, r"artist|performer|band|trio|musician|speaker": 3, r"gig|concert|performance|sets? of \w+ minutes|stage": 2, r"organi[sz]er": 1, r"shoot": 1},
                "creator influencer ambassador artist performer band speaker musician", "brand sponsor organiser organizer promoter client agency host company"),
    "loan": ("loan or advance", {r"loans?": 4, r"lend(?:er|s)": 4, r"borrower": 4, r"interest": 1, r"pa(?:y|ys|id) back|repa(?:y|id|yment|yable)\w*": 1, r"advance of|the advance|advance against|cash advance": 3, r"principal sum|principal amount": 3, r"royalt(?:y|ies)": 2, r"instal+ments?": 1, r"handling fee|arrangement fee": 2},
             "borrower author debtor artist merchant", "lender publisher creditor funder bank investor"),
    "hire": ("hire or leasing of equipment", {r"hirer": 5, r"hire(?! purchase)": 2, r"hire company|rental company": 4, r"lessor|lessee": 2, r"leas(?:es|ing) (?:one|of|a|the) (?:\w+ ){0,3}(?:machine|equipment|printer|vehicle|van|device)": 3, r"(?:the|this|a|one) (?:machine|equipment|digger|printer|vehicle|device)": 1, r"rental (?:equipment|period|fee|firm)|renter": 4, r"rental agreement for (?:a|an|the) (?!room|unit|shop|studio|office|workshop|kitchen|store|hall)\w+": 4, r"rents (?:a|an|the|one|two) (?!room|unit|shop|studio|office|workshop|kitchen|store|hall)": 3, r"breaks? down|breakdown": 1, r"spare parts": 1, r"(?:hire|rental) (?:terms|conditions|agreement|contract)|terms of (?:hire|rental)": 5, r"rental|rent is": 2, r"removal|collection|clean(?:ed|ing)?": 1},
             "hirer lessee renter customer user you", "owner lessor supplier provider company rental we"),
    "subscription": ("subscription or software", {r"subscri\w+": 4, r"software|saas|terms of (?:use|service)": 2, r"we provide|you pay \d+": 2, r"(?:an|the|your|counting|accounting|invoicing) app": 2, r"accounts?": 1, r"plan": 1, r"users?": 1, r"uptime|service levels?|availability": 2, r"in advance": 1, r"export\w*|download\w*": 1, r"hosted|hosting|cloud": 2},
                     "customer subscriber you user client", "provider we supplier vendor company"),
    "partners": ("partnership or shareholder letter", {r"sharehold\w+": 4, r"shares": 2, r"partners(?:hip)?": 2, r"each of us|both of us": 2, r"profits?": 1, r"founders?": 2, r"dividends?": 3, r"(?:one|a) half|halves": 1, r"joint venture": 4, r"vot(?:e|es|ing)": 1, r"founders' letter|shareholders' (?:letter|agreement)": 4},
                 "", ""),
    "nda": ("secrecy agreement (NDA)", {r"non-?disclosure|\bnda": 5, r"confidential\w*": 3, r"confidentiality (?:undertaking|agreement|letter)|secrecy agreement|letter on secrecy": 5, r"secre(?:t|cy)": 2, r"receiving party|disclosing party|recipient|discloser": 3},
            "recipient undersigned", "discloser"),
    "platform": ("platform or marketplace terms", {r"marketplace": 5, r"platform": 3, r"(?:booking|delivery|tour|selling|parcel|ride|courier) app|the app (?:sends|brings|pays|keeps|lists|shows)": 4, r"sellers?|guides?|hosts?|drivers?|riders?": 1, r"deactivat\w+": 2, r"keeps? (?:a commission of )?\d+ ?(?:percent|per cent|%)": 3, r"percent of each (?:job|ride|booking|sale|order)": 3, r"payouts?": 3, r"commission": 1, r"list(?:s|ed|ings?)?": 1, r"reviews?|ratings?": 2, r"partner conditions|seller terms": 4},
                 "seller you guide host partner merchant maker driver rider", "platform marketplace app operator we"),
    "goods": ("supply, distribution or commission of goods", {r"distribut(?:or|ion)\w*": 5, r"dealer|reseller|wholesaler|importer": 4, r"consign\w+": 5, r"suppl(?:ier|y)": 1, r"goods|products": 1, r"delivery (?:dates?|times?|terms)|deliver(?:y|ies|ed)": 1, r"territory": 3, r"orders?": 1, r"principal": 2, r"batch(?:es)?|recipe": 2}, "", ""),
}
SMALL = {k: set(v[2].split()) for k, v in KINDS.items()}
STRONG = {k: set(v[3].split()) for k, v in KINDS.items()}
KIND_WORDS = {k: [(re.compile(rf"\b(?:{w})\b", re.I), n) for w, n in v[1].items()] for k, v in KINDS.items()}
# What is quite usual in one kind and a danger in others
USUAL = {"loan": {"Long first term"}, "partners": {"Long first term"}, "nda": {"Long first term"}, "place": {"A share of your money"}, "platform": {"A share of your money"}, "creator": {"A share of your money"}}
ROLES = "|".join(sorted({w for v in KINDS.values() for w in (v[2] + " " + v[3]).split()} - {"we", "you", "user", "host", "maker", "band", "app"}, key=len, reverse=True)) + "|hire company|disclosing party|receiving party|supplier|buyer|dealer|distributor|producer"
DOES = r"(?:may|can|cannot|must|shall|will|agrees?|undertakes?|pays?|gives?|keeps?|lets?|lends?|makes?|has|have|gets?|sends?|brings?|starts?|takes|owns?|holds?|sells?|supplies|provides?|hires?|leases?|books?|needs?|processes|lists?|shows?)\b"
ACTOR = re.compile(rf"(?:\b(?P<we>[Ww]e|[Yy]ou)|(?:\b[Tt]he )?\b(?P<name>[A-Z][\w&'-]+(?: (?:[A-Z&][\w&'-]*)){{0,3}}|(?i:{ROLES})))(?: \([^)]{{1,60}}\))? (?:(?:also|then|only|hereby|alone) )?(?={DOES})")
NO_ACTOR = set("if when where while until unless should in on at for from after before by with without each either neither both any all every no nothing nobody everything everyone it this that these those they he she his her its their who whoever there party parties side sides agreement contract licence license lease rent fee fees price deposit notice invoice invoices payment payments data shares drawings pictures photos videos goods machine work rights annex reviews interest profit terms conditions new open further late others and or but as also then once within things one two what nor".split())
NUMBER = {**{w: k for k, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}, "a": 1, "an": 1, "twenty-one": 21, "twenty-four": 24, "twenty-eight": 28, "thirty": 30, "thirty-six": 36, "forty": 40, "forty-five": 45, "sixty": 60, "ninety": 90}
SPAN = re.compile(r"(?<![\w.,-])(\d{1,3}|" + "|".join(sorted(NUMBER, key=len, reverse=True)) + r")\)?(?: \(\d{1,3}\))?[\s-]+(?:(?:calendar|business|working|full|whole|clear|further) )*(hour|day|week|month|year)s?\b", re.I)
IN_DAYS = {"h": 1 / 24, "d": 1, "w": 7, "m": 30, "y": 365}
NOT = r"(?:(?:shall|may|must|will|can|does|do|is|are) not|cannot|never|not|no|nobody|nothing|neither|without)"
FORBID = r"(?:\b(?:shall|may|must|will|can|does|do) not|\bcannot|\bnever|\b(?:agrees?|undertakes?|promises?) not to|\brefrains? from|\bis (?:barred|banned|prohibited|forbidden) from|\bnot (?:allowed|permitted|entitled|free) to|\bneeds?\b.{0,30}\b(?:consent|permission|approval)\b.{0,20}\b(?:to|before|if)\b)"
ALONE_MAY = r"\b(?:may|can|reserves? the right to|(?:is|are|shall be) (?:free|entitled|allowed) to|has the right to)(?! not)\b"
YOURS = r"\b(?:tools?|equipment|stock|goods|belongings|things|items?|fixtures?|fittings|attachments?|improvements|alterations|additions|installations|shelv\w+|counters?|materials?|furniture|trailer|stall|anything|everything|property|instruments?)\b"
SUMS = r"\b(?:fees?|rents?|prices?|rates?|instal+ments?|payments?|charges?|hire|costs|pays?|paid|payable|due|owed|sums?|amounts?)\b"
LATE = r"\b(?:late|delay\w*|overdue|over-?run\w*|over-?stay\w*|after the (?:agreed|due|end|last)|not (?:\w+ ){0,2}(?:in time|returned|ready|removed|finished|cleared|delivered|paid|vacated|gone)|miss(?:es|ed)|stays? longer|too long|default)\b"
PER_DAY = r"\b(?:each|every|per|a) (?:\w+ ){0,3}?(?:day|week|hour)\b(?! ?(?:before|after|later))"
OUTSIDE = r"\b(?:storm|weather|flood|strike|war|epidemic|force majeure|ill(?:ness)?|sick|authorit\w+|law)\b"
CHANGED = r"\b(?:terms|rules|conditions|pitch|place|position|stall|desk|unit|location|site|hours|times|days|dates?|schedule|fees?|rent|prices?|rates?|commission|charges?|sums?|shares?|percentages?|scope|brief|specifications?|features|functions|services?|agreement|contract|licen[cs]e|programme|slot|plan)\b"
WAY_OUT = r"\b(?:only (?:if|with|after|when)|consent|agrees?|agreed|both|together)\b|\b(?:may|can)\b.{0,30}\b(?:leave|end|cancel|terminate|withdraw)\b"
ROUNDS = r"\b(?:unlimited|endless|any number of|as many(?: times)?)\b.{0,40}\b(?:changes|revisions|corrections|rounds|versions|amendments|takes)\b|\b(?:changes|revisions|corrections|versions|amendments|re-?shoots?|re-?takes|again|repeats?|re-?does|rework\w*)\b.{0,60}\b(?:until|till|as often as|as long as)\b.{0,40}\b(?:satisfied|happy|content|pleased|approve[sd]?|likes?|wants?|asks?|wish\w*)\b"
LEAVE_OFF = r"\b(?:cancel|call\b.{0,20}\boff|postpone|close|suspend|stop|withdraw|drop|end|terminate|abandon|pull out|back out|walk away|break off)\b"
BROKEN = r"\b(?:unusable|(?:cannot|can not|may not) be (?:used|opened|entered)|closed|closes?|shut|cancel\w*|broken|breaks? down|out of order|unavailable|down|flooded|under repair|outages?)\b"
TRADERS = r"(?:customers?|clients?|compan(?:y|ies)|firms?|brands?|part(?:y|ies)|markets?|events?|venues?|places?|shops?|stores?|studios?|business(?:es)?|platforms?|channels?|galler(?:y|ies)|employers?|makers?|halls?|sellers?|suppliers?|producers?|agenc(?:y|ies)|organi[sz]ers?|apps?|marketplaces?|festivals?|fairs?|restaurants?|caf[e\u00e9]s?|hotels?|clubs?|schools?|museums?|publishers?|breweries|bakeries|farms?|banks?|sponsors?|landlords?)"
AT_ONCE = r"\b(?:at any (?:time|hour|moment)|immediately|at once|with immediate effect|from one day to the next|without (?:\w+ )?(?:notice|warning)|without (?:telling|asking|informing|notifying|warning)|without (?:giving |naming |stating )?(?:a |any )?(?:reasons?|explanation)|for any reason|when(?:ever)? (?:it|he|she|they) (?:likes?|wants?|wish\w*|pleases?|sees? fit|finds?)|overnight)\b"
SHUT = r"\b(?:suspend|block|switch off|lock|disable|deactivate|close|terminate|cut off|shut|ban|remove|exclude|delist|delete)\b"
SMALL_PRINT = [
    ("general 2", "Payment although nothing is delivered or used", rf"\bnot (?:be )?entitled to (?:any )?(?:abatement|reduction|suspension|refund|rebate)\b|\bnon-?refundable\b.{{0,60}}\b(?:all|any) (?:circumstances|event|case)|\bnon-?refundable\b.{{0,60}}\bcancellation\b|{SUMS}.{{0,120}}\b(?:whether or not|even (?:if|when|while)|also (?:if|when|while|for)|regardless of|irrespective of|no matter (?:if|whether|what))\b.{{0,100}}\b(?:use[sd]?|opens?|closed|closes?|cancel\w*|deliver\w*|takes? place|broken|works?|working|repair\w*|attends?|weather|rain|idle|unavailable|available|occup\w+|held|ill|shut)\b|"
     rf"\b(?:whether or not|even (?:if|when)|regardless of|irrespective of|no matter (?:if|whether))\b.{{0,60}}\b(?:used?|opens?|closed|cancel\w*|deliver\w*|takes? place|broken|works?|working|unavailable|shut)\b.{{0,80}}{SUMS}|"
     r"\b(?:no|not|never|nothing)\b.{0,30}\b(?:refund\w*|reduc\w*|credit\w*|repaid|paid back|given back|money back|rebate)\b.{0,80}\b(?:closed|closure|unused|not used|cancel\w*|weather|rain|missed|broken|repairs?|postponed|unavailable|down|outage|does not take place)\b|\b(?:absolute|unconditional)\w*\b.{0,30}\b(?:obligation|duty) to pay\b|"
     rf"{BROKEN}.{{0,90}}{SUMS}.{{0,30}}\b(?:still|remains?|stays?|continues? to be|must)\b.{{0,20}}\b(?:payable|due|owed|paid)\b|{BROKEN}.{{0,90}}{SUMS}.{{0,20}}\bnot (?:lowered|reduced|cut|given back|refunded|paid back|credited|waived)\b|\b(?:fee|rent|hire|charge)\b.{{0,15}}\b(?:is|are) (?:not|never) (?:reduced|lowered|cut)\b",
     rf"\b(?:no|not|nothing|never)\b.{{0,40}}\b(?:due|owed|owes?|pays?|charged|payable|billed)\b|\bdoes not have to\b|\bpays? for the work\b|\bif the (?:\w+ ){{1,2}}cancels\b(?!.*\b(?:organi[sz]er|landlord|owner|provider|platform)\b)|{OUTSIDE}", "small", ""),
    ("general 3", "A ban on working elsewhere", rf"{FORBID}(?! use).{{0,60}}\b(?:works?(?! (?:product|results?)\b)|trade|sell|offer|perform|play|appear|teach|provide|supply|run|open|operate|accept|take[s]? (?:on|part|orders|jobs|work)|speak|praise|serve|advertise|promote|mention|recommend|endorse|represent|post|engage|enter into|do business|deal|collaborate|cooperate|act|render|exhibit|publish|set up|start|found|join|compete|have|make|produce|write|design|build|develop|film|be (?:employed|engaged|involved|active))\b.{{0,80}}"
     rf"(?:\b(?:others|(?:any |an |a )?(?:other(?! than)|another|third|competing|rival|similar) (?:[\w-]+ ){{0,2}}?{TRADERS})\b|\b(?:competit\w+|competing|rivals?|compete)\b|\belsewhere\b|\banywhere else\b|\b(?:within|in|inside)\b.{{0,25}}\b\d+ ?(?:km|kilomet\w+|miles?|met(?:re|er)s)\b|\bin the same (?:town|city|street|district|area|region|trade|field)\b|\b(?:customers?|clients?) of the\b)|"
     rf"{FORBID}.{{0,40}}\b(?:work|provide|offer|supply|sell|perform|appear|take on|act)\b.{{0,160}}\b(?:other than|except|apart from|besides) (?:for |to |with )?(?:the )?(?:{ROLES})\b|"
     rf"{FORBID} (?:\w+ )?(?:work|trade|compete|be (?:active|engaged|employed|involved))\b.{{0,80}}\b(?:years?|months?)\b",
     r"\bdoes not have to\b|\b(?:information|documents|papers|recipe|data)\b|\b(?:lower|less|cheaper)\b", "actor", "9BP"),
    ("general 3", "A ban on working elsewhere", rf"\b(?:works?|trades?|sells?|appears?|performs?|teaches|writes?|makes?|supplies|serves?) (?:for|with|to|at) no (?:other|one else)\b|\b(?:takes?|accepts?|has|have) no other (?:\w+ )?(?:{TRADERS}|work|jobs?|orders?)\b",
     r"\b(?:may|can|free to)\b.{0,40}\b(?:others?|elsewhere)\b", "actor", "9BP"),
    ("general 4", "They can call it off and pay nothing", rf"\b(?:may|can|entitled to) (?:\w+ )?(?:terminate|cancel|end)\b.{{0,100}}\bno (?:further )?(?:fees?|sums?|payments?|amounts?)\b.{{0,20}}\b(?:payable|due|owed|paid)\b|{ALONE_MAY}.{{0,40}}{LEAVE_OFF}.{{0,200}}(?:\b(?:no|not|without|nothing|never)\b.{{0,50}}\b(?:compensation|refund\w*|liab\w+|damages|claims?|paid|payment)\b|\bow(?:es?|ing) (?:\w+ )?nothing\b|\bnothing is (?:due|owed|paid)\b)|"
     rf"\b(?:is|are|be) (?:cancelled|canceled|called off|postponed|stopped|ended|dropped)\b.{{0,120}}\b(?:no|not|without|nothing|never)\b.{{0,50}}\b(?:compensation|refund\w*|claims?|paid|payment|fees?|due|owed)\b|{ALONE_MAY}.{{0,40}}{LEAVE_OFF}.{{0,120}}\b(?:no|not|without|nothing)\b.{{0,30}}\b(?:fees?|due|owed|owes)\b",
     rf"\bpays? (?:for|half|back|a )|\bpaid back\b|\bin full\b|\bhalf\b|\bif\b.{{0,40}}\b(?:breach|break|does not pay|unpaid|is not paid)|{OUTSIDE}", "canceller", ""),
    ("general 6", "Your things or content stay with them", rf"{YOURS}.{{0,80}}\b(?:become|becomes|pass(?:es)? to|falls? to|goes? to)\b.{{0,60}}|{YOURS}.{{0,30}}\b(?:left|remaining|not (?:removed|collected|fetched)|behind|still (?:on|in|at|there))\b.{{0,80}}\b(?:property of|belongs? to|may be (?:sold|disposed|kept|thrown|destroyed)|may (?:sell|dispose|keep|throw|destroy))\b|{YOURS}.{{0,30}}\b(?:put (?:up|in)|installed|fitted|built|added|brought in)\b.{{0,60}}\b(?:belongs?|property of|stays? with|owned by)\b|\b(?:that|which|what|whatever)\b.{{0,20}}\b(?:installed|fitted|built|put (?:up|in)|added)\b.{{0,30}}\b(?:belongs?|becomes?|pass(?:es)?|stays? with)\b|"
     rf"\b(?:may|can) (?:keep|hold|retain|detain|seize|hold back)\b.{{0,40}}(?:{YOURS}.{{0,80}}\b(?:until|as security|for unpaid|paid)\b)",
     r"\b(?:bought|paid for|sold to|buyer)\b|\bpays\b.{0,30}\bto the\b|\brisk\b", "small", "C"),
    ("general 7", "A penalty per day with no upper end", rf"{LATE}.{{0,140}}?{PER_DAY}|{PER_DAY}.{{0,80}}?{LATE}|\b(?:late|delay\w*|overdue)\b.{{0,80}}\bdaily (?:penalty|charge|fine|fee|rate)\b",
     r"\b(?:at most|up to|no more than|not more than|maximum|max|capped|cap|ceiling|limit\w*|in all|in total|and nothing)\b|\b(?:a|per) year\b|\bper annum\b|\breduced\b", "small", "1"),
    ("general 8", "One side changes it alone", rf"{ALONE_MAY}.{{0,30}}\b(?:change|alter|amend|vary|move|relocate|shift|replace|reassign|adjust|revise|modify|extend|shorten|(?<!an )(?<!the )increase|raise|redefine|set (?:a )?new|set\b.{{0,20}}\bnew|decide)\b.{{0,50}}{CHANGED}|{ALONE_MAY}.{{0,20}}\b(?:(?:change|alter|adjust)\b what\b|put up\b.{{0,20}}\b(?:prices?|fees?|rent|rates?))|{CHANGED}.{{0,40}}\b(?:may|can) be (?:changed|altered|amended|varied|adjusted|raised|increased|moved|revised) (?:by the|at any time|without|from time)\b",
     rf"{WAY_OUT}|\b(?:its|his|her|their) own\b|\b(?:limited to|at most)\b|\bmain (?:functions|features|parts)\b", "changer", "7F"),
    ("general 9", "A personal guarantee", r"\bguaranteed by\b.{0,30}\b(?:directors?|owners?|founders?|shareholders?|spouse|parents?)\b|\bjoint and several\b|\bpersonal(?:ly)?\b.{0,15}\b(?:guarant\w+|liab\w+|surety|answer\w*|responsib\w+)\b|\bguarant\w+\b.{0,60}\bpersonally\b|\bguarantor\b|\b(?:stands?|as) (?:a )?surety\b|\bjointly and severally\b|\b(?:own|private|personal|family) (?:assets|property|home|house|savings|money|means)\b.{0,60}\b(?:liab\w+|answers?|security|pledge\w*|guarant\w+)\b|\b(?:liab\w+|answers?|security|surety|pledge\w*|guarant\w+|vouch\w*|stands? (?:in|behind|good))\b.{0,60}\b(?:own|private|personal|family) (?:assets|property|home|house|savings|money|means)\b|"
     r"\b(?:directors?|owners?|founders?|shareholders?|spouse|parents?)\b.{0,40}\bguarantees?\b", r"\b(?:no|not|nobody|neither|without|never)\b", "small", ""),
    ("general 10", "Silence counts as a yes", r"(?:\bsilen(?:ce|t)\b|\b(?:says?|hears?) nothing\b|\bkeeps? quiet\b|\bdo(?:es)? not hear from\b|\b(?:does|do|did|has|have) not (?:\w+ )?(?:answer|reply|respond|object|react|answered|replied|objected|responded)\w*\b|\bno (?:answer|reply|objection|response)\b|\bfails? to (?:answer|reply|object|respond)\b|\bunless\b.{0,40}\bobjects?\b).{0,120}\b(?:agreed?|agreement|accept\w*|approv\w*|consent\w*|a yes|confirmed|renew\w*|granted|binding)\b|"
     r"\b(?:agreed|accepted|approved|confirmed|granted|binding)\b.{0,40}\b(?:unless|if no|if .{0,30}(?:does|do) not)\b.{0,40}\b(?:object\w*|objection|answer\w*|repl\w+|respond\w*)\b|\bcontinu\w+ (?:to )?(?:use|trad\w+|occup\w+|work\w*|sell\w*)\b.{0,80}\b(?:accept\w*|agree\w*|consent\w*)\b|\b(?:renew\w*|extended|agreed|accepted|approved)\b.{0,60}\b(?:if|unless|when)\b.{0,40}\b(?:silent|says nothing)\b|\b(?:goes|go) on \w+ing\b.{0,60}\baccepts?\b|\bby (?:using|continuing|keeping)\b.{0,60}\b(?:accept|agree|consent)\w*\b.{0,40}\b(?:changes?|new|terms)\b",
     r"\bsilence (?:is|counts as|means) (?:a )?(?:no\b|refus)|\bnot (?:\w+ )?(?:agreed|accepted|approved|a yes)\b", "silent", "ID"),
    ("rent 1", "Repairs of the building are yours", r"\b(?:repair\w*|maint\w+|upkeep|renew\w*|replac\w+|pays? for|keeps?|bears?|looks? after)\b.{0,80}\b(?:roof|structur\w+|walls|foundations?|exterior|outside|pipes|boiler|drains|heating|whole building)\b|\bfull(?:y)? repairing\b", r"\b(?:landlord|lessor|owner|studio)\b[^.;]{0,30}\b(?:keeps?|repairs?|maintains?|pays?|renews?|replaces?|bears?|looks? after|is responsible)\b|\blist(?:ed)?\b|\bannex\b", "small", ""),
    ("rent 2", "The rent only goes up or is what they find right", r"\brent\b.{0,60}\bhigher of\b|\brent\b.{0,80}\bdetermined by the (?:landlord|owner|lessor)\b|\b(?:landlord|owner|lessor)\b.{0,20}\b(?:names|sets|decides|fixes|determines)\b.{0,20}\brent\b|\brent\b.{0,80}(?:\bupwards?[- ]only\b|\bnever\b.{0,10}\b(?:falls?|less|lower\w*|goes down|reduced)\b|\bnot (?:fall|go down|be (?:reduced|lowered|less))\b|\b(?:landlord|owner|lessor)\b.{0,20}\b(?:finds?|considers?|thinks?|decides?|determines?|sets?|names?)\b)", r"\bindex\b.{0,60}\bat most\b", "small", ""),
    ("rent 3", "Side costs with no list and no limit", r"\b(?:service charges?|common costs|outgoings)\b.{0,80}\bdiscretion\b|\b(?:bills?|costs?|charges?)\b.{0,60}\bas (?:the )?\w+ (?:thinks?|finds?|decides?|sees?|considers?)\b|\b(?:service charges?|side costs|running costs|common costs|outgoings|shared costs)\b.{0,80}\b(?:as\b.{0,20}\b(?:billed|demanded|determined|notified|calculated|decided|decides|sees fit)|all\b|whatever|on demand|without limit)|\ball\b.{0,20}\b(?:service charges?|side costs|running costs|common costs|outgoings)\b", r"\b(?:at most|list(?:ed)?|annex\w*|receipts|ceiling|capped|not more than|up to|included)\b", "small", ""),
    ("rent 4", "You put it back as it was, also what they allowed", r"\b(?:original (?:state|condition)|as it was|bare shell|reinstat\w+|strip out)\b.{0,140}\b(?:approved|allowed|agreed|consent\w*|all|whatever|even)\b|\b(?:remove|take out)s? all (?:alterations|fittings|improvements|changes)\b", r"\bmay (?:stay|remain)\b|\bunless\b", "small", ""),
    ("rent 5", "They come in when they like", r"\b(?:may|can|has the right to|entitled to)\b.{0,20}\b(?:enter|come (?:in|into)|walk (?:in|into)|inspect|visit|go into|access)\b.{0,60}(?:" + AT_ONCE + r"|\bat all times\b)", r"\bnotice, or\b|\bemergency\b", "small", ""),
    ("place 3", "A share of your takings on top of a fixed fee", r"\b(?:on top of|in addition to|besides|plus)\b.{0,60}\d ?(?:%|percent|per cent) of\b|\b(?:plus|in addition|on top|as well as|also|and)\b.{0,40}\d ?(?:%|percent|per cent).{0,40}\b(?:takings|sales|turnover|revenue|income)\b|\d ?(?:%|percent|per cent).{0,40}\b(?:takings|sales|turnover|revenue|income)\b.{0,40}\b(?:in addition|on top|as well)\b", r"\bwhichever\b|\bwithout a\b|\binstead\b", "small", "H"),
    ("place 4", "You answer for everything that happens there", r"\bindemnif\w+\b.{0,80}\b(?:all|any)\b.{0,40}\b(?:howsoever|however|whatsoever|of any kind|of whatever)\b|\b(?:liable|responsible|answers?|indemnif\w+)\b.{0,30}\b(?:all|any|every\w*|anything)\b.{0,60}\b(?:happens?|visitors|whoever|whatever|on the (?:pitch|site|stand|place|area|grounds?)|at the stall)\b", r"\b(?:it|he|she|they|each) (?:has |have )?causes?d?\b|\bown (?:food|staff)\b", "small", "3O"),
    ("freelance 1", "Changes without end", ROUNDS, None, "small", ""),
    ("creator 2", "New versions until they are happy", ROUNDS, None, "small", ""),
    ("freelance 2", "Money only when their own customer pays", r"\b(?:paid|payment|payable|invoices?|fees?)\b.{0,60}\b(?:conditional|contingent|dependent|subject)\b.{0,40}\breceipt\b.{0,60}\b(?:funds|payment|money|sums)\b|\b(?:paid|pays?|payment|payable|invoices?|fees?|due)\b.{0,80}\b(?:after|when|once|as soon as|only if|until)\b.{0,60}\b(?:(?:own|end|final|third|its|their|his|her) (?:\w+ )?(?:customers?|clients?|part(?:y|ies)|buyers?|investors?|sponsors?|guests?|funders?)\b.{0,20}\b(?:paid|pays|sent|transferred|sends)|(?:client|customer) (?:has been|is|was|gets?) paid\b|has received\b.{0,20}\b(?:money|payment|funds)\b.{0,10}\bfrom)", None, "small", ""),
    ("freelance 3", "The work is theirs before it is paid", r"\bassigns?\b.{0,60}\b(?:with immediate effect|present and future)\b.{0,120}\b(?:rights?|copyright|title)\b|\b(?:rights?|copyright|title)\b.{0,100}\b(?:irrespective|regardless) of\b.{0,20}\bpayment\b|\b(?:rights?|ownership|title|copyright|code|work|drawings?|pictures?|results?|texts?|files?|designs?|deliverables)\b.{0,60}\b(?:pass\w*|transfer\w*|belongs?|vests?|assign\w*|moves?|goes?|go)\b.{0,80}\b(?:(?:on|upon|at the moment of) (?:its |their )?creation|as soon as (?:they are|it is) (?:made|created|written|drawn)|immediately|at once|from the (?:start|first|moment)|before (?:the )?payment|(?:whether or not|even if|also when)\b.{0,40}\b(?:paid|unpaid|open)|paid or not)\b", None, "small", "C9"),
    ("freelance 3", "The work is theirs before it is paid", r"\b(?:rights?|ownership|title|copyright)\b.{0,100}\b(?:pass\w*|transfer\w*|belongs?|moves?|goes?|go)\b.{0,80}\b(?:also|even) (?:if|when|while|though)\b.{0,60}\b(?:not|never|un|nothing|no)\b.{0,20}\b(?:paid|settled|payment)\b", None, "small", "C9"),
    ("freelance 4", "Your old tools and files pass too", r"\b(?:existing|earlier|previous|prior|background|old|general)\b.{0,30}\b(?:tools?|templates?|librar\w+|materials?|files?|code|know-how|methods?|works?)\b.{0,60}\b(?:pass(?:es)?|belongs?|transfer\w*|assign\w*|becomes?|property of|hands? over)\b|\b(?:everything|all|anything)\b.{0,60}\b(?:ever|before|already|brings?|earlier)\b.{0,60}\b(?:becomes?|belongs?|property of|pass(?:es)?)\b", r"\b(?:keeps?|remains?|stays?|not)\b", "small", "C9"),
    ("freelance 5", "More work for the same price", r"\b(?:revisions?|changes|amendments|work|services)\b.{0,80}\b(?:at no|without) (?:additional|extra|further) (?:charge|cost|fee|payment)\b|\b(?:further|extra|additional|more|other|any)\b.{0,20}\b(?:work|tasks?|services?|items?|jobs?|pieces?|pages?|pictures?|hours?|features?|drawings?|versions?)\b.{0,80}\b(?:without (?:extra |further |additional |more )?(?:pay\w*|charge|cost|fee)|at no (?:extra |additional )?(?:cost|charge|fee)|(?:is|are) (?:included|covered|part of the (?:price|fee)|in the (?:price|fee))\b|free of charge|for the same (?:price|fee))", None, "small", ""),
    ("creator 1", "They use your face or work for ever and everywhere", r"\b(?:use|show|licen[cs]e|rights?|name|face|image|likeness|voice|content|videos?|recordings?)\b.{0,120}\b(?:perpetual\w*|for ever|forever|in perpetuity|without (?:a )?(?:limit|end)\b|unlimited|for all time|as long as (?:it|he|she|they) (?:likes?|wants?|wish\w*)|(?:all|any) (?:media|channels|purposes?|medium))\b|\b(?:perpetual|irrevocable|unlimited)\b.{0,40}\b(?:right|licen[cs]e)\b", None, "small", "C"),
    ("general 6", "Your things or content stay with them", r"\b(?:perpetual\w*|irrevocabl[ey]|for ever|forever|in perpetuity|for all time)\b.{0,60}\b(?:licen[cs]e|rights?|use|show)\b|\b(?:licen[cs]e|rights?|use|show)\b.{0,80}\b(?:perpetual\w*|irrevocabl[ey]|for ever|forever|in perpetuity|for all time)\b", None, "platform", "C"),
    ("creator 3", "Money only after so many views or sales", r"\b(?:fees?|pays?|paid|payment|due|payable)\b.{0,80}\b(?:if|when|once|after|only)\b.{0,60}\b\d[\d,. ]*(?:\w+ )?(?:views?|clicks?|sales|orders|likes|tickets|followers|downloads|impressions|visitors|bookings)\b", r"\b(?:bonus|extra|on top|additional|further)\b", "small", ""),
    ("creator 4", "You pay it back when they do not like how you behave", r"(?=.*\b(?:fees?|payments?|money|sums?|everything)\b.{0,40}\b(?:returned|repaid|paid back|given back|refunded)\b).*\b(?:reputation|disrepute|behav\w+|conduct|offen\w+|scandal|image|good name|values)\b|(?=.*\b(?:repay\w*|pays? back|returns?|refunds?|claw\w*|reclaims?|gives?\b.{0,20}\bback|(?:asks? for|demands?)\b.{0,30}\bback)\b.{0,60}\b(?:fees?|payments?|money|sums?|everything|all)\b).*\b(?:reputation|disrepute|behav\w+|conduct|offen\w+|scandal|opinions?|image|bad light|good name|values)\b", None, "small", ""),
    ("loan 1", "All of it back whenever they ask", r"\b(?:repayable|payable|due|repaid|repays?|pays? back|paid back)\b.{0,40}\b(?:on (?:first )?(?:demand|request)|when(?:ever)? the lender|as soon as the lender)\b|\b(?:may|can)\b(?=.*(?:\bat any time\b|\bwhenever\b|\bwithout (?:giving )?(?:a )?reason)).{0,40}\b(?:demand|ask for|call (?:in|back|for|the)|recall|require|claim|reclaim|want)\b", r"\b(?:misse[sd]|unpaid|not paid|only if)\b", "taker", ""),
    ("loan 2", "Everything you own is security", r"\b(?:floating|fixed) charge\b|\bcharges?\b.{0,60}\ball\b.{0,60}\b(?:assets|undertaking)\b|\b(?:everything|all that|whatever)\b.{0,60}\b(?:owns?|has)\b.{0,60}\b(?:security|secures?|collateral|pledged?)\b|\ball\b.{0,40}\b(?:assets|property|stock|machines|receivables|belongings|possessions)\b.{0,80}\b(?:security|secured?|charge|pledged?|collateral|lien|mortgage)\b|\b(?:security|charge|pledges?|collateral|lien|mortgage)\b.{0,40}\b(?:over|on|of|in)\b.{0,15}\b(?:all|everything)\b", r"\bnot\b", "small", ""),
    ("loan 3", "Paying early saves nothing", r"\bearly\b.{0,30}\b(?:does not|do not|saves no|brings no|never)\b.{0,20}\b(?:lowers?|reduces?|saves?|changes?|saving|thing)\b|\b(?:early|earlier|ahead of (?:time|schedule)|prepa\w+|before the (?:end|due|last))\b.{0,100}\b(?:(?:full|all|whole|total|entire|remaining)\b.{0,30}\b(?:interest|charges?|costs?)|(?:interest|charges?|costs?)\b.{0,40}\b(?:full|all|whole|total|entire|remaining|same))\b|\b(?:no|not)\b.{0,30}\b(?:reduc\w+|rebate|discount|less)\b.{0,60}\b(?:early|earlier|prepay\w*)\b", r"\bonly for the days\b|\bno (?:interest|charges?|costs?)\b", "small", ""),
    ("loan 4", "Fees come off before you get the money", r"\b(?:fees?|costs?|charges?|interest|sum|percent|\d[\d.,]*)\b.{0,60}\b(?:deducted|taken off|withheld|kept back|held back|subtracted|comes? off)\b.{0,60}\b(?:before|from (?:the|what) (?:\w+ )?(?:loan|sum|amount|payout|advance|money|paid)|at the start|when\b.{0,25}\bpaid out)\b", None, "small", ""),
    ("loan 5", "Trouble in another contract counts here", r"\bcross-?default\b|\bany other (?:indebtedness|debt|borrowing|loan|agreement)\b.{0,60}\b(?:not paid|default|due|breach)\b|(?=.*\b(?:due|default|demand|repay\w*|ask for|end)\b).*\b(?:default\w*|breach\w*|miss\w*|late|fails?|behind)\b.{0,60}\b(?:under|in|of|with|on|to)\b.{0,10}\b(?:other|another)\b.{0,30}\b(?:agreements?|contracts?|loans?|creditors?|debts?|banks?|lenders?|leases?)\b", None, "small", ""),
    ("hire 1", "You pay for loss and damage whatever the cause", r"\b(?:make good|liable|responsible|pay)\b.{0,40}\b(?:loss|damage)\b.{0,40}\b(?:howsoever|however|whatsoever)\b|\b(?:liable|responsible|pays?|answers?|bears?|owes?)\b(?=.*\b(?:loss|lost|theft|stolen|damaged?)\b)(?:.{0,140}\b(?:whatever|however|any cause|regardless|irrespective|no matter|without fault|not at fault|whoever|of any kind|of every kind|accident\w*)\b|.{0,80}\b(?:(?:new|full|original) (?:replacement )?(?:price|value|cost)|(?:price|cost|value) of a new|as new)\b)", r"\b(?:careless\w*|it (?:has )?caused?s?|up to \d|at most)\b", "small", "O"),
    ("hire 2", "The fee runs while it is broken", r"\b(?:hire|rent|rate|fee|charge)s?\b.{0,30}\b(?:continues?|runs? on|remains? (?:due|payable)|stays? due|goes on|keeps? running|does not stop)\b.{0,80}\b(?:repair\w*|mended|fixed|damaged|broken|breakdown|out of order|replaced?|idle|stolen|lost)\b", r"\bnot (?:continue|run|due|payable|go on)\b", "small", ""),
    ("hire 3", "It goes on by itself after the last day", r"\bunless\b.{0,80}\b(?:extended|renew\w*|continues?|goes on|runs? on)\b|\b(?:hire|lease|agreement|contract|term|rental)\b.{0,40}\b(?:extended|renew\w*|continues?|goes on|runs? on)\b.{0,60}\b(?:automatically|by itself|unless|until\b.{0,40}\b(?:returned|collected|notice))\b|\bautomatically\b.{0,30}\b(?:extended|renew\w*|continues?)\b", r"\bnot\b.{0,20}\b(?:go on|continue|renew|extend)", "small", ""),
    ("hire 4", "All rates to the end if you give it back", r"\b(?:all|any|remaining|outstanding)\b.{0,20}\b(?:rates?|rentals?|instal+ments?|payments?|hire charges?|sums?)\b.{0,60}\b(?:for the (?:remainder|rest|balance)|fallen due)\b|\b(?:all|every|remaining|outstanding)\b.{0,20}\b(?:rates?|rentals?|instal+ments?|payments?)\b.{0,80}\b(?:end of the (?:term|lease|hire)|to the end|for the rest|at once|immediately)\b", None, "small", "J"),
    ("subscription 1", "They switch you off at once", rf"\b(?:may|can|reserves? the right to)\b.{{0,20}}{SHUT}.{{0,80}}{AT_ONCE}|\b(?:may|can)\b.{{0,5}}{AT_ONCE}.{{0,40}}{SHUT}", r"\b(?:attack|security|danger|abuse|law)\b|\b(?:customer|subscriber|you|either party|each party) (?:may|can)\b", "small", "6"),
    ("platform 2", "They close your account without a reason", rf"\b(?:may|can|reserves? the right to)\b.{{0,20}}{SHUT}.{{0,80}}(?:{AT_ONCE}|\bdiscretion\b)|\b(?:may|can)\b.{{0,5}}{AT_ONCE}.{{0,40}}{SHUT}", r"\b(?:seller|guide|host|you|either party|either side) (?:may|can)\b", "small", "6"),
    ("subscription 2", "Your data is gone on the last day", r"\b(?:on|upon|after) (?:termination|expiry|cancellation)\b.{0,60}\b(?:data|content|files|records)\b.{0,40}\b(?:deleted|erased|destroyed)\b|\b(?:data|everything|files|content|records)\b.{0,60}\b(?:deleted?|erased?|destroyed|wiped|lost|gone)\b.{0,60}\b(?:at the end|on the (?:last |same )?day|at once|immediately|(?:on|upon) (?:termination|cancellation|expiry)|when\b.{0,30}\bends?|the same (?:day|hour))\b|\b(?:no|not)\b.{0,30}\b(?:export|hand over|return|copy|copies)\b.{0,30}\bdata\b", None, "small", ""),
    ("subscription 3", "Use above the plan is billed with no limit", r"\b(?:above|beyond|over|more than)\b.{0,10}\b\d[\d,. ]*\w+.{0,40}\b(?:billed|charged|invoiced|costs?)\b|\b(?:above|beyond|over|exceed\w*|extra|additional|overage)\b.{0,30}\b(?:plan|use|usage|limit|allowance|quota|calls|volume|traffic|storage)\b.{0,60}\b(?:billed|charged|invoiced|costs?|paid)\b|\buse above\b.{0,40}\b(?:billed|charged|costs?)\b", r"\b(?:ask|ceiling|at most|capped|only (?:when|if|after)|warns?|warning|says? yes|stops)\b|\b(?:not|nothing)\b", "small", ""),
    ("subscription 4", "No money back, also when they stop", r"\b(?:non-?refundable|not refund(?:able|ed)|no refunds?|no money back)\b|\b(?:sums?|fees?|amounts?|payments?|money)\b.{0,30}\bpaid\b.{0,20}\b(?:kept|not (?:given|paid) back|stays? with|lost)\b", r"\b(?:except|unless|but)\b|\bif (?:you|the (?:customer|subscriber|user|client)) (?:stops?|cancels?|leaves?|ends?)\b", "small", ""),
    ("partners 1", "Who leaves gets nothing or the face value", r"\b(?:leaves?|leaver|leaving|goes|quits?|exits?|withdraws?|resigns?|departs?)\b.{0,140}\b(?:nothing|no (?:payment|compensation|claim|money)|(?:nominal|face|par|book) value|without (?:payment|compensation)|forfeit\w*|for (?:one|1) (?:euro|pound|dollar|rupee))\b", r"\bfair (?:value|price)\b", "", ""),
    ("partners 2", "More money on demand or your share shrinks", r"\b(?:needs?|short of|calls? for|asks? for)\b.{0,20}\b(?:cash|money|capital|funds)\b.{0,80}\b(?:pays? in|puts? in|contribut\w+|must|loses?)\b|\b(?:must|shall|has to|have to|is obliged to|are obliged to)\b.{0,40}\b(?:more|further|additional|fresh|extra)\b.{0,15}\b(?:money|capital|funds|cash|contributions?)\b|\b(?:shares?|stake|part)\b.{0,30}\b(?:shrinks?|diluted?|falls?|reduced)\b.{0,60}\b(?:pay|money|contribut\w*)\b", r"\b(?:not have to|nobody has to|only (?:if|when) (?:both|all))\b", "", ""),
    ("partners 3", "One decides alone", r"\balone (?:decides?|signs?|may|manages?|appoints?|sets?)\b|\b(?:decides?|decided|signs?|manages?|appoints?)\b.{0,30}\b(?:alone|without (?:asking|the consent of|consulting))\b|\b(?:casting|deciding) vote\b|\b(?:last word|final say)\b|\bdecides? (?:on |about )?(?:everything|all)\b", r"\b(?:each|both|either|nobody|not|no)\b", "", ""),
    ("partners 4", "They can make you sell", r"\b(?:require|force|oblige|make)s?\b (?:\w+ ){1,3}(?:to )?sell\b|\b(?:must|shall|has to|have to|is (?:bound|obliged|required) to|can be (?:forced|required|made) to)\b.{0,20}\b(?:sell|transfer|hand over)\b.{0,40}\b(?:shares?|stake|half|part|interest)\b|\b(?:require|force|oblige)s?\b.{0,40}\bto (?:sell|transfer)\b.{0,40}\b(?:shares?|stake|half|part)\b", r"\b(?:same price|fair (?:value|price))\b|\bnot (?:have to|obliged)\b", "", ""),
    ("nda 1", "Everything they ever say is secret", r"\b(?:confidential|secret)\b.{0,20}\b(?:is |are )?(?:everything|anything|all)\b|\b(?:all|any|every\w*)\b.{0,40}\b(?:information|anything|data|says?|said|shows?|shown|talks?|documents?)\b.{0,100}\b(?:whether or not\b.{0,30}\bmarked|in any form|of any (?:kind|nature)|(?:is|are|counts? as) (?:confidential|secret))\b", None, "secret", ""),
    ("nda 2", "It never ends", r"\b(?:no|without(?: a)?|unlimited in) (?:limit (?:in|of) )?time(?: limit)?\b|(?=.*\b(?:confiden\w+|secre\w+|duty|duties|obligations?)\b).*\b(?:perpetu\w+|indefinite\w*|for ever|forever|without (?:a )?(?:limit|end)\b|unlimited|no end|never ends?|does not end)\b", r"\btrade secrets?\b", "small", ""),
    ("nda 3", "A fixed sum for each breach", r"\b(?:each|every|any|per)\b.{0,20}\b(?:breach|violation|infringement|leak)\b.{0,80}\b(?:\d[\d.,]{2,}|penalt\w+|fine|fixed sum)\b|\b(?:\d[\d.,]{2,}|penalty|fine)\b.{0,40}\b(?:for each|for every|per)\b.{0,15}\b(?:breach|violation|leak)\b|\b(?:penalty|fine)\b.{0,40}\b(?:each|every|per) case\b", r"\b(?:real|proven|actual) loss\b|\binsur\w+|\bcover\b", "small", "1"),
    ("nda 4", "Ideas you had yourself become theirs", r"\bassigns?\b.{0,40}\b(?:all|any)\b.{0,30}\b(?:improvements?|ideas?|inventions?|derivative works|feedback)\b|\b(?:ideas?|inventions?|improvements?|developments?|feedback|suggestions?)\b.{0,100}\b(?:belongs? to|property of|owned by|pass(?:es)? to|assign\w*)\b", r"\b(?:keeps?|not)\b|\beach\b", "small", "C"),
    ("platform 1", "They hold your money with no day", r"\b(?:may|can|reserves? the right to|entitled to)\b.{0,20}\b(?:hold|withhold|retain|freeze)\b.{0,20}\b(?:any |all )?(?:amounts?|sums?)\b.{0,20}\b(?:payable|due|owed)\b|\b(?:payouts?|money|balance|payments?|funds|earnings|proceeds)\b.{0,20}\b(?:may|can) be (?:held|withheld|kept|frozen|delayed|blocked)\b|\b(?:may|can|reserves? the right to)\b.{0,20}\b(?:hold|withhold|retain|freeze|keep|delay)\b.{0,60}\b(?:payouts?|money|balance|payments?|funds|earnings|proceeds)\b", r"\bonly the price\b", "small", ""),
    ("platform 3", "Nowhere cheaper, also not in your own shop", r"\bprices?\b.{0,40}\b(?:no|not) (?:be )?(?:higher|less favou?rable)\b.{0,80}\b(?:other|elsewhere|own)\b|\b(?:not|never|no)\b.{0,80}\b(?:lower|cheaper|better|less)\b.{0,60}\b(?:elsewhere|anywhere|other (?:platforms?|sites?|shops?|channels?|places?)|own (?:shop|site|website|store))\b|\b(?:lowest|best) price\b.{0,40}\b(?:platform|marketplace|app)\b", r"\bmay sell\b.{0,40}\bless\b", "small", "7BP"),
    ("platform 4", "They pay a buyer back from your money without asking", r"\bgets? (?:their|the|his|her) money back\b.{0,80}\b(?:deducts?|takes?|charges?)\b|\b(?:refunds?|pays? back|reimburses?|repays?|(?:returns?|gives? back) (?:the |his |her |their )?money)\b.{0,120}\b(?:without (?:asking|your|the seller|consult\w*|prior)|discretion|deducts?|takes? it from|charges?)\b", r"\b(?:ask|hear)s? (?:you|the \w+) first\b", "small", ""),
]
SMALL_PRINT = [(ref, n, re.compile(p, re.I), re.compile(f, re.I) if f else None, how, same) for ref, n, p, f, how, same in SMALL_PRINT]
PAPER = re.compile(r"\b(?:agreement|contract|terms|lease|licen[cs]e|rental|undertaking|parties)\b", re.I)
REFS = {x[0] for x in SMALL_PRINT} | {"general 1", "general 5"}
# What to ask when the contract does not say it: kind, question, words that show it is said, the number of the danger that answers it
OPEN = {
    "rent": [("When does the deposit come back and what may they keep?", r"\bdeposit\b"), ("Who repairs the roof, the walls and the pipes?", r"\b(?:repairs?|maintain\w*|good order|roof)\b"), ("How may the rent rise, and is there a ceiling?", r"\b(?:index|increase\w*|rent (?:rises?|review)|follows|fixed rent)\b"),
             ("Which side costs come on top?", r"\b(?:side costs|service charges?|running costs|electricity|heating|included)\b"), ("How can you leave early?", r"\b(?:notice|break clause|leave)\b"), ("May you share it or pass it on?", r"\b(?:sublet\w*|share|pass (?:it )?on|assign\w*|another tenant)\b")],
    "place": [("What happens to the fee on a day when the place is shut?", r"\b(?:clos\w+|shut|called? off|calls? .{0,30}\boff|cancel\w*|weather|wind)\b"), ("Can they move you, and to where?", r"\b(?:move|moved|relocat\w+|marked pitch)\b"), ("Who else may sell the same thing there?", r"\b(?:exclusiv\w+|same (?:goods|kind|products)|other traders)\b"), ("Do you get the place again next season?", r"\b(?:renew\w*|next (?:season|year)|first (?:choice|refusal)|extend\w*)\b"),
              ("Who pays for power, water and waste?", r"\b(?:power|electricity|water|waste)\b"), ("Who pays for damage to your things?", r"\b(?:insur\w+|damage|theft)\b")],
    "freelance": [("How many rounds of changes are in the price?", r"\b(?:rounds?|revisions?|corrections?|changes)\b"), ("When is each part paid?", r"\b(?:paid|payable|pays?)\b.{0,80}\b(?:days?|start|arrives?|signing|delivery)\b"), ("What is due if they stop halfway?", r"\b(?:stops?|cancel\w*|terminat\w+|ends?) (?:the |this |it)"), ("When do the rights pass, and what do you keep?", r"\b(?:rights?|copyright|may use|ownership)\b"),
                  ("What does extra work cost?", r"\b(?:further|extra|additional|more|not listed)\b"), ("May you show the work and work for others?", r"\b(?:portfolio|work for (?:others|other|anybody))\b")],
    "creator": [("Where and how long may they use it, and may they pay for adverts with it?", r"\b(?:repost|use|licen[cs]e|advertis\w+)\b.{0,80}\b(?:months?|years?|channels?|website)\b"), ("What is due if they cancel?", r"\bcancel\w*|\bcalled? off\b"), ("How many new versions do they get?", r"\b(?:rounds?|changes|re-?shoot\w*|versions?|edits?)\b"), ("Which day is the money there?", r"\bpa(?:id|ys?)\b.{0,80}\b(?:days?|night|signed|signing)\b"), ("Who pays for travel, the room and the gear?", r"\b(?:travel|train|hotel|expenses|provides)\b")],
    "loan": [("What does it cost in one yearly rate with all fees?", r"\b\d[\d.,]* ?(?:%|percent|per cent) (?:a|per) (?:year|annum)\b|\bwithout interest\b"), ("May you pay back early, and what does it save?", r"\b(?:early|earlier|prepay\w*)\b"), ("What happens after one missed payment?", r"\b(?:miss\w*|late|default|does not hand in)\b"), ("What is the security?", r"\b(?:security|secured|unsecured|collateral|pledge)\b"), ("Do they get a say in the company?", r"\b(?:no say|vote|consent|board|influence)\b")],
    "hire": [("Who pays when it breaks down?", r"\b(?:breaks? down|breakdown|repairs?|working order|spare parts)\b"), ("What do you pay for damage and theft, up to which sum?", r"\b(?:damage|theft|stolen)\b"), ("Does it end on the last day by itself?", r"\b(?:ends? on|does not go on|last day|by itself|automatically)\b"), ("What does giving it back early cost?", r"\b(?:early|cancel\w*|before the end)\b"), ("Who brings it, fetches it and pays for that?", r"\b(?:delivery|collect\w*|transport|brings?)\b")],
    "subscription": [("How do you get your data out at the end?", r"\b(?:export\w*|download\w*|copy of (?:the|your) data)\b"), ("How do you stop it, and by which day?", r"\b(?:cancel\w*|notice|renews? only)\b"), ("How much may the price rise?", r"\b(?:price|fees?|costs?)\b"), ("What do you get when it is down?", r"\b(?:uptime|down|availability|credit)\b"), ("Who else sees your data?", r"\b(?:personal data|sub-?processors?|helpers|privacy)\b")],
    "partners": [("Which things need both of you?", r"\b(?:both|consent|unanimous\w*|majority)\b"), ("What does somebody get who leaves?", r"\b(?:leaves?|leave|fair value)\b"), ("What happens when you cannot agree?", r"\b(?:cannot agree|mediat\w+|dispute|deadlock)\b"), ("Must anybody put in more money?", r"\b(?:more money|put in|contribut\w+|new shares)\b"), ("Who works how much for which pay?", r"\b(?:hours|a month|salary|pay for)\b"), ("Who sees the books?", r"\b(?:books|figures|accounts)\b")],
    "nda": [("What is not secret: known before, public, found by yourself?", r"\b(?:public|known before|knew)\b"), ("When does it end?", r"\b(?:years?|months?|until)\b"), ("Does it bind both sides?", r"\b(?:mutual|both sides|each side|each party|in the same way)\b"), ("What may you show to a court or an adviser?", r"\b(?:court|authorit\w+|adviser|advisor|law)\b"), ("What is owed after a slip?", r"\b(?:loss|damages|careless|liab\w+)\b")],
    "platform": [("On which day are you paid?", r"\bpa(?:id|ys?)\b.{0,80}\b(?:days?|friday|monday|week\w*|month\w*)\b"), ("For what reason may they close your account, and how can you object?", r"\b(?:close|suspend|offline|object\w*)\b"), ("Who pays when a buyer wants money back?", r"\b(?:refund\w*|money back|complains?|cancel\w*)\b"), ("May you sell elsewhere at your own price?", r"\b(?:elsewhere|anywhere|own (?:shop|website))\b"), ("How early do you hear of new terms?", r"\b(?:change these|new conditions|new terms)\b"), ("May they use your pictures for something else?", r"\b(?:pictures|photo\w*|content|images)\b")],
}
OPEN = {k: [(q, re.compile(p, re.I)) for q, p in v] for k, v in OPEN.items()}
ANNEX = re.compile(r"^\W*(annex|schedule|exhibit|appendix|attachment)\s+([A-Z]|\d+)\b[\s:.\-]*(.*)$", re.I)
EMPTY = re.compile(r"\b(?:none|nothing|n/a|tbd|not applicable|intentionally (?:left )?blank)\W*$|\bhanded over separately\b|\bto be (?:agreed|added|confirmed|defined|completed|attached)\b|\[[^\]]{0,40}\]\W*$", re.I)
MONTHS = "january february march april may june july august september october november december".split()
STARTS = re.compile(r"\b(?:starts?|begins?|commenc\w+|effective|from)\b.{0,30}?\b(?:(\d{1,2}) (" + "|".join(MONTHS) + r"),? (\d{4})|(" + "|".join(MONTHS) + r") (\d{1,2}),? (\d{4})|(\d{4})-(\d\d)-(\d\d))", re.I)
CLAUSES = [(n, re.compile(p, re.I)) for n, p in CLAUSES]
DANGER = [(n, re.compile(p, re.I), c) for n, p, c in DANGER]
WORDS = {"one": 1, "two": 2, "three": 3, "five": 5, "nine": 9, "eighteen": 18, "twenty-four": 24, "thirty-six": 36, "four": 4, "six": 6, "seven": 7, "ten": 10, "twelve": 12, "fourteen": 14, "fifteen": 15,
         "thirty": 30, "forty-five": 45, "sixty": 60, "eighty": 80, "ninety": 90}
NOTICE = re.compile(r"(?<![\w-])(\d{1,3}|(?a:(?:a|one|two)[\s-]+hundred(?:(?:[\s-]+and)?[\s-]+(?:" + "|".join(WORDS) + r"))?)|(?<!hundred[\s-])(?<!hundred and )(?a:" + "|".join(WORDS) + r"))\)?[\s-]+(?:calendar |business |working )?(days?|weeks?|months?)", re.I)
# Words around a length of time that say how long the contract runs, not how early the notice has to come.
RUNS_AFTER = re.compile(r"^\W*(?:(?!notice\b)\w+\W+)?(?:periods?|terms?|renewals?|extensions?)\b", re.I)
RUNS_BEFORE = re.compile(r"(?:\b(?:successive|additional|further|another|initial|subsequent|renew\w*(?: \w+)? for|extend\w*(?: \w+)? (?:for|by)|"
                         r"(?<!notice )(?:periods?|terms?) of)\s+(?:a |an |one |another )?(?:[\w-]+ \()?)$", re.I)


def notice_periods(t: str) -> list[re.Match]:
    """The lengths of time in a renewal clause that can be the notice, without those that say how long it runs."""
    return [m for m in NOTICE.finditer(t) if not RUNS_AFTER.search(t[m.end():]) and not RUNS_BEFORE.search(t[:m.start()])]


def days_before(ends: date, m: re.Match) -> date:
    unit = m[2].lower()[0]
    hundreds, _, rest = m[1].lower().rpartition("hundred")  # "one hundred and ninety" is 190
    rest = re.sub(r"^(?:[\s-]+and)?[\s-]+", "", rest)
    k = int(rest) if rest.isdigit() else (200 if "two" in hundreds else 100 if hundreds else 0) + (WORDS[rest] if rest else 0)
    if unit == "d" and re.search(r"business|working", m[0], re.I):  # Monday to Friday
        while k:
            ends -= timedelta(days=1)
            k -= ends.weekday() < 5
        return ends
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


def one_sided_ending(sentences) -> dict:
    """Who may leave freely and who only for a reason. {"free": {side: (line, sentence)}, "bound": the same}. An order is not the contract."""
    out = {"free": {}, "bound": {}}
    for n, s in sentences:
        stays = re.search(r"\b(?:may|can|shall) not\b|\bcannot\b|\bno right to\b", s, re.I) and MUST_STAY.search(s)
        m = stays or LEAVES.search(s)
        if not m or re.match(r"\W*(?:\w+\W+){0,2}orders?\b", m["rest"]):
            continue
        why = stays or FOR_A_REASON.search(m["rest"])
        kind = "bound" if why else "free" if FREELY.search(m["rest"]) else ""
        for side in ("supplier", "buyer") if m["all"] else ("supplier",) if m["s"] else ("buyer",):
            if kind and not (kind == "bound" and m["all"]):  # a serious breach ends it for both, that takes nothing away
                out[kind].setdefault(side, (n, s))
    return out


def who_is_hurt(paras) -> tuple[list, dict]:
    """Passages in supply, distribution and agency contracts with the side they hurt. Then how each side can leave."""
    split = [(n, [s for s in re.split(r"(?<=[.;])\s+(?=[A-Z(\"\u201c])", t) if s.strip()]) for n, t in paras]
    text = " ".join(t for _, t in paras)
    goods, exclusive = GOODS.search(text), re.search(r"(?<!not )(?<!non-)\b(?:exclusive|sole)\b(?! (?:property|rights?|remed\w+|jurisdiction|ownership|trader|discretion))", text, re.I)
    long_term = any(rx.search(s) for name, rx, _ in DANGER if name == "Long first term" for _, ss in split for s in ss if not re.search(r"\bconfidential|\bsecret|\brenew|\bextend", s, re.I))
    leave = one_sided_ending([(n, s) for n, ss in split for s in ss])
    bound = next((x for x, y in (("supplier", "buyer"), ("buyer", "supplier")) if x in leave["bound"] and x not in leave["free"] and y in leave["free"]), None)
    out = []
    for name, row, rx, fair, side, same in HURTS:
        for n, ss in split:
            if len(" ".join(ss).split()) <= 4:
                continue
            for k, s in enumerate(ss):
                two = " ".join(ss[k:k + 2])
                m = rx.search(s)
                if name in ("A target, but no duty to buy", "Goods come back at the full price or more", "Money taken off by itself") and not m:
                    m = rx.search(two)  # "Goods not sold may be sent back. The Maker credits the full price."
                    s = two if m else s
                if name.startswith("The price is held") and not m and re.search(r"[.;]\s+(?:They|These|It)\b", two):
                    m = rx.search(two)  # "See the list for all prices. They stay the same for three years."
                    s = two if m else s
                if name.startswith("A target"):
                    m = m or exclusive and (NO_DUTY.search(s) or NO_DUTY.search(two))
                    s = two if m and (NO_DUTY.search(two[len(s):]) or not (rx.search(s) or NO_DUTY.search(s))) else s
                    if m and (not (goods or re.search(r"\b(?:volume|quantit\w+|sales|buy|purchase|order)", two, re.I)) or KEEPS_IT_FAIR.search(two) and not re.search(r"\bno right\b", two, re.I)):
                        continue
                if not m or fair and fair.search(two):
                    continue
                if name.startswith("It renews") and re.search(r"\bconfidential|\bsecret", " ".join(ss[:k + 1]), re.I):
                    continue
                if name.startswith("A target") and re.search(r"\b(?:not|non-?) ?exclusive\b", text, re.I):
                    continue
                if "registers" in name and not (goods and re.search(MARK, s, re.I)):
                    continue
                if not long_term and any(v for g, v in m.groupdict().items() if g.startswith("term")):
                    continue
                who = side
                if side == "other":
                    who = "buyer" if re.search(rf"\b{SELLS} (?:\w+ )?{MAY}", s, re.I) else "supplier"
                elif name.startswith("Money taken") and re.search(rf"\b{SELLS} (?:may |shall )?{OFF}", s, re.I):
                    who = "buyer"
                elif side == "bound":
                    who = bound or "both"
                out.append((name, row, n, s if len(s) <= 420 else s[:420] + " [...]", who, same))
                break
    if bound:
        (a, free), (b, only) = leave["free"]["buyer" if bound == "supplier" else "supplier"], leave["bound"][bound]
        out.append(("One side can leave at any time, the other only for a reason", 6, f"{a} and {b}" if a != b else a, f"{free} {only}"[:420], bound, ""))
    return out, leave


def guess_kind(paras) -> list[tuple[str, str]]:
    """The likely kind of contract with the words it rests on, best first, at most two. A word counts four times at most, in the first two paragraphs double."""
    text, top = "\n".join(t for _, t in paras), "\n".join(t for _, t in paras[:2])[:600]
    points = {}
    for kind, words in KIND_WORDS.items():
        words_in = [(rx.findall(text), rx.search(text), weight, bool(rx.search(top))) for rx, weight in words]
        found = sorted(((weight * (min(len(a), 4) + 2 * t), m[0].lower(), len(a)) for a, m, weight, t in words_in if a), reverse=True)
        points[kind] = (sum(x[0] for x in found), len(found), ", ".join(f'"{w}" ({k})' for _, w, k in found[:4]), any(t and (weight >= 5 or weight >= 3 and len(a) >= 4) for a, _, weight, t in words_in))
    order = sorted(points, key=lambda k: -points[k][0])
    best = points[order[0]][0]
    return [(k, points[k][2]) for k in order[:2] if points[k][0] >= 10 and (points[k][1] >= 2 or points[k][3]) and points[k][0] >= 0.6 * best]


def two_sides(paras, kinds) -> tuple[list[str], str]:
    """The two names that act most in the text, and which of them is the small one in this kind of contract ("" when that is not clear)."""
    count, shown = Counter(), {}
    for _, t in paras:
        for m in ACTOR.finditer(t):
            words = (m["we"] or m["name"]).split()
            while words and words[0].lower() in NO_ACTOR | {"the"}:
                words.pop(0)
            name = " ".join(words)
            if name and not any(w.lower() in NO_ACTOR for w in words) and not re.fullmatch(r"\W*|.*'s", name):
                count[name.lower()] += 1
                shown.setdefault(name.lower(), name)
    pairs = [(SMALL[k], STRONG[k]) for k in kinds if SMALL[k]]
    role = lambda name, group: name in group or name.split()[-1] in group or name.split()[0] in group and name != "company"  # noqa: E731
    for small, strong in pairs:
        s = next((n for n, _ in sorted(count.most_common(), key=lambda x: role(x[0], strong)) if role(n, small)), "")  # an agency can be either
        g = next((n for n, _ in count.most_common() if role(n, strong) and n != s), "")
        if s and g:
            return [s, g], s
        if s and len(count) > 1:
            return [s, next(n for n, _ in count.most_common() if n != s)], s
        if g and len(count) > 1:
            s = next(n for n, _ in count.most_common() if n != g)
            return [s, g], s
        if s:
            return [s], s
    return [n for n, _ in count.most_common(2)], ""


def spans(s: str) -> list[tuple[float, int, int]]:
    return [((NUMBER.get(m[1].lower()) if m[1].lower() in NUMBER else int(m[1])) * IN_DAYS[m[2].lower()[0]], m.start(), m.end()) for m in SPAN.finditer(s)]


class Sides:
    """Who is meant in a sentence."""

    def __init__(self, names, small):
        self.names, self.small = names, small
        self.rx = {n: re.compile(rf"\b{re.escape(n)}\b(?!'s)", re.I) for n in names}

    def last(self, s: str) -> str:
        """The name that stands last in this piece."""
        found = [(m.start(), n) for n, rx in self.rx.items() for m in rx.finditer(s)]
        return max(found)[1] if found else ""

    def other(self, name: str) -> str:
        return next((n for n in self.names if n != name), "") if name else ""

    def label(self, name: str) -> str:
        return "" if not name else f'. Bad for "{name}"' if name in ("we", "you") else ". Bad for the " + name.title() if any(name in v[k].split() for v in KINDS.values() for k in (2, 3)) or re.fullmatch(ROLES, name, re.I) else f". Bad for {name.title()}"


def notice_apart(sentences, sides: Sides):
    """The two sides may leave with a very different notice: name, line, quote, who has to wait longer."""
    known = {}
    for n, s in sentences:
        if not re.search(r"\b(?:ends?|terminat\w*|cancel\w*|leaves?|quit)\b|\bnotice (?:is|period|of)\b|\b(?:must|has to|shall|needs? to) give\b.{0,30}\bnotice\b", s, re.I) or re.search(r"\b(?:breach|break|unpaid|arrears|miss\w*|default|insolv\w+|prices?|rules|hours change|renew\w*|event|booking|order|enter|visit)\b", s, re.I):
            continue
        both = re.search(r"\b(?:either|each|both|any) (?:part|side)|\ba party\b", s, re.I)
        found = [x for x in spans(s) if re.match(r"'?s?'?.{0,25}\b(?:notice|before|in advance|ahead|warning|for the)\b", s[x[2]:], re.I) or re.search(r"\b(?:notice\b.{0,25}|(?:giving|gives?|with|on|needs?) (?:at least |a |of )*)$", s[:x[1]], re.I)]
        for days, a, b in found:
            after = re.match(r".{0,25}?\b(?:for|by) (?:the )?(.{1,30})", s[b:])
            who = next((x for x, rx in sides.rx.items() if after and rx.match(after[1])), "")
            acting = [(m.start(), x) for x, rx in sides.rx.items() for m in re.finditer(rx.pattern + r"(?= (?:may|can|must|shall|needs?|has to|have to|gives?|only|is bound|wants)\b)", s[:a], re.I)]
            who = who or (max(acting)[1] if acting else sides.last(s[:a]))
            if who and not both and days <= 800:
                known.setdefault(who, (days, n, s))
        m = re.search(rf"{ALONE_MAY}.{{0,20}}\b(?:end|terminate|leave|cancel)\b.{{0,40}}\b(?:at any time|at once|immediately|without notice)\b", s, re.I)
        if m and not found and not both and (who := sides.last(s[:m.start()])):
            known.setdefault(who, (0, n, s))
    if len(known) == 2:
        (short, a), (long, b) = sorted(known.items(), key=lambda x: x[1][0])
        if b[0] - a[0] >= 14 and b[0] >= 2 * a[0] and not (sides.small and long != sides.small):
            return ("general 1", "Notice of very different length", f"{a[1]} and {b[1]}" if a[1] != b[1] else a[1], a[2] if a[2] == b[2] else f"{a[2]} {b[2]}", long, "")
    return None


def deposit_open(sentences, sides: Sides):
    """A deposit whose day of return or whose reasons for keeping it are nowhere said."""
    said = [(n, s) for n, s in sentences if re.search(r"\bdeposits?\b", s, re.I)]
    first = next(((n, s) for n, s in said if re.search(r"\b(?:a|the|security|damage|rental) deposit\b(?! \w*\s?(?:account|box))", s, re.I) and re.search(r"\bdeposit\b(?! (?:goes|went|on|is (?:kept|returned)))\D{0,40}\b\d(?!\d* ?(?:%|percent))(?!0\d\d\b)|\b\d[\d.,]*(?: \w+)? deposit\b|\bmonths'? .{0,12}deposit\b", s, re.I) and not re.search(r"\b(?:no|not)\b.{0,10}\bdeposit|\bdeposit\b.{0,20}\b\d+ ?(?:%|percent)|\bset against\b|\bpart of the price\b|\bsource code\b|\brecipe\b", s, re.I)), None)
    if not first or any(re.search(r"\b(?:set against|credited (?:to|against)|part of the (?:price|fee)|last invoice)\b", s, re.I) for _, s in said):
        return None
    k = {n for n, _ in said}
    near = " ".join(s for n, s in sentences if n in k)
    day = any(re.search(r"\b(?:return\w*|refund\w*|pa(?:id|ys?) back|gives? back|given back|gets? .{0,20}back|released?|repa\w+|gets? it back)\b", s, re.I) and (spans(s) or re.search(r"\bon the (?:last )?day\b|\bon (?:the )?return\b|\bat once\b", s, re.I)) for s in re.split(r"(?<=[.;])\s", near))
    reason = re.search(r"\b(?:less|minus|deduct\w*|only|take from it)\b.{0,80}\b(?:damage|unpaid|open|owed|cleaning|loss|broken|missing|repairs?|bills?|fees?|rent)\b|\bif\b.{0,20}\b(?:nothing|no|not)\b.{0,20}\b(?:damage\w*|broken|missing|open|unpaid|owed)\b", near, re.I)
    if day and reason:
        return None
    why = "no day and no reason" if not day and not reason else "no day" if not day else "no reason for keeping it"
    return ("general 5", f"A deposit with {why}", first[0], first[1], sides.small or sides.last(first[1]), "")


def small_print(paras, kinds) -> tuple[list, Sides]:
    """What costs a small party money or freedom: (where in contract-kinds.md, name, line, quote, who is hurt, rows that say the same)."""
    if not kinds and not PAPER.search(" ".join(t for _, t in paras)):
        return [], Sides([], "")  # a note or a mail
    names, small = two_sides(paras, kinds)
    sides, out = Sides(names, small), []
    split = [(n, [s for s in re.split(r"(?<=[.;])\s+(?=[A-Z(\"“]|\d+\.\d)", re.sub(r"^\W*(?:\d+(?:\.\d+)*[.)]?|\([a-z]\)|[a-z]\))\s+", "", t)) if s.strip()]) for n, t in paras if len(t.split()) > 4]
    flat = [(n, s) for n, ss in split for s in ss]
    everything = " ".join(s for _, s in flat)
    free = bool(re.search(r"\b(?:is|are|was|becomes?|already) (?:\w+ )?public\b|\bpublic(?:ly)? (?:known|domain|available)\b|\b(?:known|knew)\b.{0,20}\b(?:before|already)\b", everything, re.I))
    for ref, name, rx, fair, how, same in SMALL_PRINT:
        part = ref.split()[0]
        if part != "general" and part not in kinds and ref != "nda 3" or how == "platform" and "platform" not in kinds:
            continue
        for n, ss in split:
            for k, s in enumerate(ss):
                two, m = " ".join(ss[k:k + 2]), rx.search(s)
                if not m and ref in ("general 4", "platform 4", "place 3") and (m := rx.search(two)) and not rx.search(" ".join(ss[k + 1:k + 2])):
                    s = two
                if not m or fair and fair.search(two if ref in ("general 4", "general 7", "general 8", "hire 1", "subscription 3", "platform 1", "place 3") else s):
                    continue
                before = sides.last(s[:m.start() + 1])  # who acts. "It may" and "is cancelled" name nobody: then the small side is hurt
                actor = before or sides.last(m[0])
                if ref == "general 7" and not re.search(r"\b(?:pays?|penalt\w+|charged?|fined?|fees?|costs?|owes?|deduct\w*|damages|due|owed|price|loses?)\b", s[max(0, m.start() - 60):m.end() + 60], re.I):
                    continue
                hurt = sides.small
                if how == "actor":  # who may not work elsewhere
                    hurt = actor or sides.small
                    if any(0 < x[0] <= 31 for x in spans(s)) and not re.search(r"\bafter the end\b", s, re.I):
                        continue
                elif how == "canceller":
                    hurt = sides.other(before) or sides.small
                    if any(x[0] >= 30 for x in spans(s)):
                        continue
                elif how == "changer":
                    hurt = sides.other(before) or sides.small
                    if before == "you" or not before and re.search(r"\b(?:either|each|both|any) (?:part|side)", s[:m.start()], re.I):
                        continue
                elif how == "taker":
                    if before == sides.small != "":
                        continue
                elif how == "silent":
                    hurt = sides.last(s[:m.end()]) if re.search(r"\b(?:not|no|fails?|unless)\b", m[0], re.I) else sides.small
                    hurt = hurt or sides.small
                elif how == "secret" and free:
                    continue
                elif not how:
                    hurt = ""
                if sides.small and hurt and hurt != sides.small and how in ("actor", "canceller", "changer", "silent"):
                    continue  # it binds the strong side
                if ref == "general 6" and any(x[0] >= 14 for x in spans(two)) or ref == "general 6" and re.search(r"\b(?:stays?|remains?)\b", m[0]):
                    continue
                if ref in ("subscription 1", "subscription 2") and any(x[0] >= 7 for x in spans(two)) or ref == "platform 1" and spans(two):
                    continue
                out.append((ref, name, n, s, hurt, same))
                break
    first = {(x[2], x[3]) for x in out if x[0].split()[0] in ("general", *kinds[:1])}
    out = [x for x in out if x[0].split()[0] in ("general", *kinds[:1]) or (x[2], x[3]) not in first]  # the second kind says nothing twice
    out += [x for x in (notice_apart(flat, sides), deposit_open(flat, sides)) if x]
    return sorted(out, key=lambda x: (not x[0].startswith("general"), int(x[0].split()[1]))), sides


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


def fair_here(name: str, t: str, m: re.Match) -> bool:
    """Rows that are fair with the words beside them."""
    s = sentence(t, m)
    if name == "Their price can move":  # told early and free to go
        return bool(re.search(r"\b(?:you|customer|client|buyer|user|member|tenant|either party|each party)\b.{0,30}\b(?:may|can)\b.{0,20}\b(?:cancel|leave|end|terminate)\b", t[m.start():], re.I) and any(x[0] >= 30 for x in spans(t)))
    if name == "A share of your money":  # the share goes to the one who made it
        return bool(re.search(r"\broyalt(?:y|ies)\b", s, re.I))
    if name == "Short time to complain":  # who delivers work is glad of it, ten days are fair
        return any(x[0] >= 10 for x in spans(s)) and not re.search(r"\b(?:goods|defects?|delivery)\b", s, re.I)
    return False


def fair_danger(name: str, t: str, m: re.Match) -> bool:
    if name == "No limit":
        return bool(re.search(r"(?i)\bintent\b|gross negligence", sentence(t, m)))
    if name == "Breach notice in hours":  # 48 hours can be lived with, 72 are usual
        return bool((h := re.search(r"(\d{1,2})\)? hours", m[0])) and int(h[1]) >= 48)
    return False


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
    guess_of = guess_kind(paras)
    kinds, first_kind = [k for k, _ in guess_of], guess_of[0][0] if guess_of else ""
    if guess_of:
        see = "See rows A to S of references/positions-playbook.md." if first_kind == "goods" else f'See "{first_kind}" in references/contract-kinds.md.'
        print(f"LOOKS LIKE (a guess): {KINDS[first_kind][0]}, from the words {guess_of[0][1]}. {see}")
        for k, why in guess_of[1:]:
            print(f"It also has words of: {KINDS[k][0]}, {why}.")
    else:
        print("LOOKS LIKE: no kind found. Look yourself which list in references/contract-kinds.md fits.")
    print("\nREAD THESE FIRST")
    hits = 0
    ends_given, said = ends, set()
    if not ends and (guess := first_end(paras)):
        ends = guess[0]
    hurt, leave = who_is_hurt(paras)
    uneven = [x[2] for x in hurt if x[0].startswith("One side can leave")]
    goods = any(GOODS.search(t) for _, t in paras)
    usual = USUAL.get(first_kind, set())
    for name, rx, row in DANGER:
        if name in usual:
            continue
        for n, t in paras:
            if name == "Lowest price promise" and re.match(FREE_PRICE, t, re.I):
                continue
            if name == "One side can leave at any time" and (uneven or len(leave["free"]) == 2):
                continue  # said below with the other side of it, or both may leave
            if (m := next((x for x in rx.finditer(t) if not fair_danger(name, t, x)), None)) and not (len(t.split()) <= 4 and not t.rstrip().endswith(".")):  # a headline says nothing yet
                hits += 1
                said |= {(SAME.get(name), n), (name, n)} | ({(row, n)} if row != 1 or name == "Penalty" else set())
                side = f". Bad for the {SIDE[name]}" if goods and name in SIDE else ""
                print(f'  {name} (row {row} of the playbook), line {n}{side}\n    "{sentence(t, m)}"')
    if not hits:
        print("  none of the known words of this group. Read the groups below too. That does not make the contract good.")
    hurt = [x for x in hurt if (x[0], x[2]) not in said]
    if hurt:
        print("\nWHO IS HURT? Which side are you?")
        for name, row, n, quote, who, same in hurt:
            said |= {(x, n) for x in same}
            print(f'  {name} (row {row} of the playbook), line {n}. Bad for {"both sides" if who == "both" else "the " + who}\n    "{quote}"')
        hits += len(hurt)
    trade = [(name, row, n, sentence(t, m)) for name, rx, row in TRADE for n, t in paras if (m := rx.search(t)) and len(t.split()) > 4 and (row, n) not in said and name not in usual and not fair_here(name, t, m)]
    blank = empty_annexes([p for p in paras if isinstance(p[0], int)])  # a footnote is not what stands on an annex
    if trade or blank:
        print("\nGOODS, DISTRIBUTION, SERVICES OR WORK TO ORDER")
        for name, row, n, quote in trade:
            side = f". Bad for the {SIDE[name]}" if goods and name in SIDE else ""
            print(f'  {name} (row {row} of the playbook), line {n}{side}\n    "{quote}"')
        for n, t in blank:
            print(f'  An annex that says nothing (row C of the playbook), line {n}. What should stand on it?\n    "{t[:200]}"')
        hits += len(trade) + len(blank)
    said |= {(row, n) for _, row, n, _ in trade}
    costs, sides = small_print(paras, kinds)
    costs = [x for x in costs if not any((int(r) if r.isdigit() else r, x[2]) in said for r in x[5]) and not (x[0] == "general 1" and uneven)]
    if costs:
        print("\nWHAT COSTS A SMALL PARTY MONEY OR FREEDOM")
        for ref, name, n, quote, who, _ in costs:
            print(f'  {name} ({ref} in contract-kinds.md), line {n}{sides.label(who)}\n    "{quote if len(quote) <= 420 else quote[:420] + " [...]"}"')
        hits += len(costs)
    if first_kind != "platform" and any(COMMISSION.search(t) for _, t in paras):
        print("\nGOODS ON COMMISSION (row O of the playbook)")
        for ask, rx in ASK:
            where = [str(n) for n, t in paras if rx.search(t) and len(t.split()) > 4]
            print(f"  {ask} " + (f"line {', '.join(where[:4])}" if where else "NOT FOUND, ask them"))
    if ask := [q for q, rx in OPEN.get(first_kind, []) if not any(rx.search(t) for _, t in paras)]:
        print(f"\nNOT FOUND, ASK THEM (usual in: {KINDS[first_kind][0]}). A question, not a danger")
        for q in ask:
            print(f"  {q}")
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
            note = " Weekends are left out, public holidays are not: check." if re.search("business|working", names) else ""
            sure = "" if len(found) == 1 else f" NOT CLEAR: line {n} names {names}. This is the earliest reading."
            print(f"\nLAST DAY TO CANCEL  {say(last)} ({names} before {say(ends)}, line {n}). Put a reminder on "
                  f"{say(last - timedelta(days=30))}.{note}{sure}" + ("" if ends_given else f" The end is worked out from the start day and the length in line {guess[1]}.") + " Read the line yourself.")
    if ends_given and not renew:
        print("\nLAST DAY TO CANCEL  not found: no sentence speaks of renewal and notice.")
    print(f"\n{hits} dangerous passages, {15 - len(gone)} of 15 clauses found.")
    print("It knows only certain wordings. In our own trial with new sentences it found 25 of 73 dangers at the first try. Read every clause yourself.")
    return 1 if hits or gone or notes else 0


if __name__ == "__main__":
    sys.exit(main())
