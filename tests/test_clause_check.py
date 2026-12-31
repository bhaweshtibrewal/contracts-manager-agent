import contextlib
import importlib.util
import io
import pathlib
import re
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1] / "skills/contracts-manager-agent"
spec = importlib.util.spec_from_file_location("clause_check", ROOT / "scripts/clause_check.py")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)
FILL = "\n\n" + "The parties meet once a month to talk about the work and write down what they agree on. " * 6


def run(text, *more, name="c.txt"):
    with tempfile.TemporaryDirectory() as t:
        p = pathlib.Path(t, name)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cc.main([str(p), *more])
        return code, buf.getvalue()


REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
MAIN = f'<Relationships><Relationship Id="r1" Type="{REL}officeDocument" Target="word/document.xml"/></Relationships>'


def docx(*paras):
    b = io.BytesIO()
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("_rels/.rels", MAIN)
        z.writestr("word/document.xml", f'<w:document xmlns:w="{ns}"><w:body>' + "".join(f"<w:p><w:r>{p}</w:r></w:p>" for p in paras) + "</w:body></w:document>")
    return b.getvalue()


def test_each_dangerous_passage():
    for text, name in (("Supplier's liability is unlimited.", "No limit"), ("The Customer pays the fee only after written acceptance.", "They pay when they like it"),
                       ("Invoices are paid within ninety (90) days of receipt.", "Slow payment"), ("All results are work made for hire.", "Your product becomes theirs"),
                       ("Supplier shall not offer a competitive product.", "You may not work for others"), ("Customer gets most-favored pricing.", "Lowest price promise"),
                       ("Customer may refuse in its sole discretion.", "One side decides alone"), ("We may change these terms at any time.", "Terms that change alone"),
                       ("Supplier pays liquidated damages.", "Penalty"), ("Supplier notifies Customer within 12 hours.", "Breach notice in hours")):
        code, out = run(text + FILL)
        assert code == 1 and name in out and text in out, (name, out)


def test_a_clause_over_two_lines_is_found_and_quoted_whole():
    assert '"Supplier\'s liability for any breach shall be without limitation."' in run("Supplier's liability for any\n   breach shall be without\nlimitation." + FILL)[1]


def test_missing_clauses_are_named_not_called_fine():
    code, out = run(FILL)
    assert code == 1 and "NOT FOUND, look yourself: 1. Liability cap" in out and "0 of 15" in out


def test_last_day_to_cancel():
    t = "This agreement renews each year unless a party gives notice {} before the end." + FILL
    for words, end, want in (("60 days", "2027-03-31", "30 Jan 2027"), ("thirty (30) days", "2026-12-31", "1 Dec 2026"), ("three (3) months", "2027-05-31", "28 Feb 2027"), ("1 month", "2028-03-31", "29 Feb 2028")):
        assert f"LAST DAY TO CANCEL  {want}" in run(t.format(words), "--ends", end)[1], words
    assert "not found" in run(FILL, "--ends", "2027-01-01")[1]
    assert run(FILL, "--ends", "31/12/2026")[0] == 2


def test_the_length_of_the_term_is_not_the_notice():
    for words, want in (
            ("This agreement renews for successive 12 month periods unless either party gives 60 days written notice.", "1 Nov 2026"),
            ("It renews automatically for twelve (12) months unless cancelled with not less than three (3) months' notice.", "30 Sep 2026"),
            ("It shall renew for additional one-year terms of 12 months. A notice period of 30 days applies to non-renewal.", "1 Dec 2026"),
            ("It has an initial term of twenty-four (24) months and renews for further periods of twenty-four (24) months unless "
             "a party gives ninety (90) days notice.", "2 Oct 2026"),
            ("After an initial 24-month term it renews. Either side may cancel by notice at least four weeks before.", "3 Dec 2026")):
        out = run(words + FILL, "--ends", "2026-12-31")[1]
        assert f"LAST DAY TO CANCEL  {want}" in out and "NOT CLEAR" not in out, out


def test_two_possible_notices_give_the_earliest_and_say_so():
    out = run("It renews unless the customer gives 90 days notice or the supplier gives 30 days notice." + FILL, "--ends", "2026-12-31")[1]
    assert "LAST DAY TO CANCEL  2 Oct 2026" in out and "NOT CLEAR" in out, out
    out = run("It renews for successive 12 month periods. Notice of cancellation is in writing." + FILL, "--ends", "2026-12-31")[1]
    assert "LAST DAY TO CANCEL  not clear" in out, out


def test_nothing_read_is_never_fine():
    assert run("")[0] == 2 and run("a scan")[0] == 2 and run(b"%PDF-1.7", name="c.pdf")[0] == 2 and run(b"no zip", name="c.docx")[0] == 2
    assert cc.main(["/no/such.txt"]) == 2


def test_docx_reads_new_text_and_leaves_deleted_text_out():
    out = run(docx("<w:t>Supplier's liability is </w:t></w:r><w:r><w:delText>limited</w:delText></w:r><w:r><w:t>unlimited.</w:t>", f"<w:t>{FILL.strip()}</w:t>"), name="c.docx")[1]
    assert "Supplier's liability is unlimited." in out


def test_playbook_has_every_clause_the_script_names():
    book = (ROOT / "references/positions-playbook.md").read_text()
    for i, (name, _) in enumerate(cc.CLAUSES, 1):
        assert re.search(rf"^\| {i} \| {re.escape(name)}", book, re.M) or i in (4, 13) and re.search(rf"^\| {i} \| {name.split()[0]}", book, re.M), name


def test_worked_example_shows_what_the_script_prints():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cc.main([str(ROOT / "scripts/sample/customer-contract.txt"), "--ends", "2027-03-31"]) == 1
    block = re.search(r"```text\n\$ [^\n]*clause_check[^\n]*\n(.*?)```", (ROOT / "references/worked-example.md").read_text(), re.S)[1]
    assert block.strip() and all(line in buf.getvalue().splitlines() for line in block.strip().splitlines()), block


# --- goods, distribution and work to order, from a blind trial, 31 December 2026 ------------------------------
DEAL = """DISTRIBUTION AGREEMENT

1. Appointment
1.1 Dealer buys the products in Schedule 1 from Maker only and does not sell products of other suppliers that serve the same purpose.
2. Volume
2.1 Dealer takes at least 1,200 units in each contract year. If Dealer orders less, it pays half of the price of the units not ordered.
3. Price
3.1 Maker may adjust the prices with 14 days written notice.
4. Delivery
4.1 Delivery dates are estimates and not binding.
4.2 Claims about defects reach Maker within 5 days after delivery. After that the goods are deemed accepted.
5. Designs
5.1 Improvements to the products that Dealer suggests are the exclusive property of Maker.
6. Duration
6.1 This agreement starts on 1 May 2027 and runs for three (3) years.
6.2 It is extended by 12 months each time, unless one party ends it in writing at least 4 months before the end.
6.3 Either party may end it at once if the other goes bankrupt.
7. Liability
7.1 Dealer keeps Maker free from claims of third parties about the products. The liability of Maker is limited to EUR 5,000.
7.2 This limit does not apply to section 5.
8. Law
8.1 Austrian law applies.

Schedule 1: Products
To be agreed.

Schedule 2: Prices
Unit A costs EUR 14.
"""


def test_a_distribution_contract_in_other_words():
    code, out = run(DEAL)
    for want in ("Minimum quantity (row A", "Only from them or not for others (row B", "becomes theirs (row C", "Short time to complain (row D", "Late is allowed (row E",
                 "Their price can move (row F", "Long first term (row 5", "The limit has a hole (row 1", "An annex that says nothing (row C of the playbook), line 24"):
        assert want in out, (want, out)
    assert "3. Indemnity: line" in out and "5. Term and renewal: line" in out and "6. Ending it early: line" in out and "15. Law and court: line" in out, out
    assert '"Schedule 2' not in out, out
    assert code == 1


def test_the_end_is_worked_out_when_the_contract_names_start_and_length():
    out = run(DEAL)[1]
    assert "LAST DAY TO CANCEL  30 Dec 2029 (4 months before 30 Apr 2030" in out and "worked out from the start day and the length" in out, out
    out = run(DEAL, "--ends", "2031-04-30")[1]
    assert "LAST DAY TO CANCEL  30 Dec 2030" in out and "worked out" not in out, out
    out = run(DEAL.replace("starts on 1 May 2027", "starts on signature"))[1]
    assert "CANCEL WINDOW  4 months" in out, out


def test_a_headline_alone_is_no_finding():
    assert "You may not work for others" not in run("7. Exclusivity\n\nThe parties like each other." + FILL)[1]


def test_everyday_sentences_give_no_trade_finding():
    for text in ("Exhibit A: Fees\nThe fee is 900 a month.", "Exhibit A: Fees\n\nThe fee is 900 a month.", "Annex 2 is part of this agreement.", "The courts of Vienna have exclusive jurisdiction.", "The software belongs to Supplier.", "Customer may change its contact person.", "The agreement runs for 12 months.",
                 "Invoices are paid within 30 days.", "Supplier does not sell personal data.", "Confidentiality lasts for a period of two years after the end."):
        code, out = run(text + FILL)
        assert "GOODS, DISTRIBUTION" not in out and "0 dangerous passages" in out, (text, out)


def test_nobody_answers_for_your_goods():
    name = "They do not answer for your goods (row O of the playbook)"
    for text in ("The Gallery is not responsible or liable for loss, theft or damage.", "The Studio accepts no responsibility for lost, stolen or damaged pieces.",
                 "The Warehouse shall not be held liable for any breakage.", "Liability of the Gallery for theft or damage is excluded.", "All pieces are stored at the owner's own risk.",
                 "It is not responsible for scratches, loss or water."):
        code, out = run(text + FILL)
        assert code == 1 and name in out and text in out, (text, out)
    for text in ("Neither party is liable for lost profit or indirect loss.", "The Supplier is not liable for loss of profit, loss of data or consequential loss.", "This does not limit liability for damage caused by intent.",
                 "The Supplier is not liable for indirect damages.", "The Gallery is liable for loss, theft and damage.", "Risk of loss passes to the buyer on delivery."):
        assert name not in run(text + FILL)[1], text


def test_goods_on_commission_are_a_kind_it_knows():
    paper = ("Consignment agreement between the Gallery and the Potter.\n\n1. The Gallery sells the vases at 90 each and may lower the price by a quarter.\n\n2. The Gallery keeps a commission of 35% of the list price.\n\n"
             "3. The Gallery pays within 30 days after the end of each month.\n\n4. It is not liable for theft or damage.\n\n5. Unsold vases are sent back after 60 days at the cost of the Potter.")
    out = run(paper + FILL)[1]
    for want in ("GOODS ON COMMISSION (row O of the playbook)", "Who sets the price, who may lower it? line 3", "at the lowest price they may take. line 5", "Who pays for loss, theft and damage? line 9", "When are you paid? line 7", "Who pays the way back? line 11"):
        assert want in out, (want, out)
    out = run("The Shop takes ten vases on commission and pays within 30 days after a sale." + FILL)[1]
    assert "Who pays the way back? NOT FOUND, ask them" in out and "Who pays for loss, theft and damage? NOT FOUND, ask them" in out, out
    for other in ("The Buyer pays within 30 days.", "The consignment note travels with the goods.", "The European Commission may change the rules."):
        assert "ON COMMISSION" not in run(other + FILL)[1], other


def test_the_playbook_has_each_letter():
    book = (ROOT / "references/positions-playbook.md").read_text()
    for row in [x[2] for x in cc.TRADE] + [x[2] for x in cc.DANGER if isinstance(x[2], str)]:
        assert re.search(rf"^\| {row} \| ", book, re.M), row


AGENCY = """SERVICE AGREEMENT between Studio Nord ("Agency") and a bakery ("Client")

1.1 The Agency runs the Client's campaigns. Film and travel are charged at the Agency's price list as valid at the time.
2.1 The monthly fee is EUR 900 plus VAT, payable in advance on the first day of each month.
2.2 In addition the Agency receives 4 % of the Client's net sales.
3.1 The Client approves posts within 24 hours. A post not answered within this time counts as approved.
3.2 The Client names the Agency as its only provider for social media.
4.1 Advertising accounts and tracking are set up in the name of the Agency.
4.2 All pictures remain the property of the Agency. The Client may use them for as long as this agreement is running.
5.1 The agreement starts on 1 February 2027 and is made for twelve months.
5.2 It is extended by a further twelve months each time, unless one of the parties ends it in writing with a notice period of 90 days before the end of the term.
5.3 If the Client ends the agreement early for any reason, the monthly fees up to the end of the running term are due at once.
6.1 The Agency owes its effort, not a certain result.
6.2 The Agency is liable only for intent and gross negligence, up to an amount of two monthly fees.
7.1 There are no spoken side agreements.
7.2 The law of Spain applies.
"""


def test_a_two_page_agency_contract():
    code, out = run(AGENCY)
    for want in ("Their price can move (row F", "A share of your money (row H", "Silence is a yes (row I", "Only from them or not for others (row B", "Accounts or data in their name (row G",
                 "Your use ends with the contract (row G", "Leaving early costs the rest (row J", "They owe effort, not a result (row K", "They pay little when they fail (row K",
                 "What was said does not count (row L", "LAST DAY TO CANCEL  2 Nov 2027 (90 days before 31 Jan 2028"):
        assert want in out, (want, out)
    assert "Breach notice in hours" not in out, out  # 24 hours to look at a post is no data breach
    for n in ("1. Liability cap: line", "4. Payment terms: line", "6. Ending it early: line", "9. Who owns what: line"):
        assert n in out, (n, out)
    assert code == 1


def test_annexes_that_win_and_a_letter_with_a_number_starts_a_paragraph():
    code, out = run("2.3 If documents contradict each other, the annexes take priority over the main agreement.\n9.1 Each party is liable without limit for intent.\n7.2 This right is not exclusive.\n"
                    "D4. Best price. No other customer gets a lower price for the same service.\nD10. Supplier does not provide such services to any other retailer.\n"
                    "D12. The Customer may end any order at any time.\nD14. Supplier deposits the source code with a trustee." + FILL)
    for want in ("The annexes win (row M of the playbook), line 1", "Lowest price promise (row 7 of the playbook), line 4", "row B of the playbook), line 5",
                 "One side can leave at any time (row 6 of the playbook), line 6", "in their hands (row N of the playbook), line 7"):
        assert want in out, (want, out)
    assert "No limit (row 1" not in out and "line 3\n" not in out, out


# --- from a security review, 31 December 2026 -----------------------------------------------------------------
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
LONG = f"<w:p><w:r><w:t>{FILL.strip()}</w:t></w:r></w:p>"


def word(body, ns=W, rels=MAIN, styles="", more=(), **parts):
    """A Word file: the inside of its body, the inside of its styles, then other parts, name=xml (a double underscore is a slash, a single
    one a dot) or in more as (name, xml)."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        if rels:
            z.writestr("_rels/.rels", rels)
        if styles is not None:
            z.writestr("word/_rels/document.xml.rels", f'<Relationships><Relationship Id="s" Type="{REL}styles" Target="styles.xml"/></Relationships>')
            z.writestr("word/styles.xml", f'<w:styles xmlns:w="{W}">{styles}</w:styles>')
        z.writestr("word/document.xml", f'<w:document xmlns:w="{ns}" xmlns:mc="{MC}"><w:body>{body}</w:body></w:document>')
        for name, xml in parts.items():
            z.writestr("word/" + name.replace("__", "/").replace("_", "."), xml)
        for name, xml in more:
            z.writestr(name, xml)
    return b.getvalue()


def part(kind, text):
    return f'<w:{kind} xmlns:w="{W}"><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:{kind}>'


def test_what_stands_between_two_words_in_a_word_file_keeps_them_apart():
    for between in ("<w:br/>", "<w:tab/>", "<w:cr/>", "<w:ptab/>", '<w:br w:type="page"/>'):
        out = run(word(f"<w:p><w:pPr><w:tabs><w:tab/></w:tabs></w:pPr><w:r><w:t>Invoices are paid within</w:t>{between}<w:t>90</w:t>{between}<w:t>days</w:t></w:r><w:r>{between}<w:t>of receipt.</w:t></w:r></w:p>" + LONG), name="c.docx")[1]
        assert 'Slow payment (row 4 of the playbook), line 1\n    "Invoices are paid within 90 days of receipt."' in out, (between, out)
    renew = "<w:p><w:r><w:t>It renews unless a party gives forty</w:t><w:noBreakHyphen/><w:t>five days notice.</w:t></w:r></w:p>"
    out = run(word(renew + LONG), "--ends", "2026-12-31", name="c.docx")[1]
    assert "forty-five days before 31 Dec 2026" in out, out
    out = run(word("<w:p><w:r><w:t>Supplier's liability is unlim</w:t><w:softHyphen/><w:t>ited.</w:t></w:r></w:p>" + LONG), name="c.docx")[1]
    assert "is unlimited." in out and "HIDDEN" not in out, out


def test_footnotes_headers_and_text_boxes_are_read():
    bad = "Supplier's liability is unlimited."
    for name, kind, where in (("footnotes_xml", "footnotes", "line 1 of the footnotes"), ("endnotes_xml", "endnotes", "line 1 of the endnotes"),
                              ("header2_xml", "hdr", "line 1 of header2"), ("footer1_xml", "ftr", "line 1 of footer1")):
        code, out = run(word(LONG, **{name: part(kind, bad)}), name="c.docx")
        assert code == 1 and f"No limit (row 1 of the playbook), {where}\n" in out and bad in out and "NOT READ" not in out, (name, out)
    box = f"<w:txbxContent><w:p><w:r><w:t>{bad}</w:t></w:r></w:p></w:txbxContent>"
    for inner in (f"<w:drawing>{box}</w:drawing>", f'<mc:AlternateContent><mc:Choice Requires="wps">{box}</mc:Choice><mc:Fallback><w:pict>{box}</w:pict></mc:Fallback></mc:AlternateContent>'):
        out = run(word(f"<w:p><w:r><w:t>The parties agree on</w:t></w:r><w:r>{inner}</w:r><w:r><w:t> the following.</w:t></w:r></w:p>" + LONG), name="c.docx")[1]
        assert out.count("No limit (row 1") == 1 and out.count(bad) == 1 and "1 dangerous passages" in out, out
    sign = "<mc:AlternateContent><mc:Choice><w:t>a</w:t></mc:Choice><mc:Fallback><w:t>a</w:t></mc:Fallback></mc:AlternateContent>"
    out = run(word(f"<w:p><w:r><w:t>Supplier shall pay liquidated d</w:t>{sign}<w:t>mages.</w:t></w:r></w:p>" + LONG), name="c.docx")[1]
    assert "liquidated damages." in out, out
    # the two versions of a box say different things: both are read
    other = box.replace("unlimited", "limited to EUR 5")
    out = run(word(f'<w:p><w:r><mc:AlternateContent><mc:Choice Requires="x">{other}</mc:Choice><mc:Fallback>{box}</mc:Fallback></mc:AlternateContent></w:r></w:p>' + LONG), name="c.docx")[1]
    assert bad in out and "1. Liability cap: line" in out, out


def test_a_page_head_is_no_clause():
    out = run(word(LONG, header1_xml=part("hdr", "Strictly confidential draft of the parties, not for any other person.")), name="c.docx")[1]
    assert "11. Confidentiality" in out.split("NOT FOUND, look yourself")[1], out


def test_parts_that_are_not_read_are_named():
    code, out = run(word(LONG, comments_xml=part("comments", "Do not show this to them."), media__image1_png="x", media__image2_png="x", afchunk_htm="<p>more</p>",
                         footnotes_xml="<broken", endnotes_xml='<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>', theme__theme1_xml="<a/>"), name="c.docx")
    line = next(x for x in out.splitlines() if x.startswith("NOT READ"))
    for want in ("comments.xml", "2 pictures", "afchunk.htm", "footnotes.xml", "endnotes.xml"):
        assert want in line, (want, line)
    assert code == 1 and "styles" not in line and "theme" not in line and "Do not show" not in out, out
    assert "NOT READ" not in run(word(LONG), name="c.docx")[1]


def test_a_word_file_cannot_crash_it():
    deep = "<w:sdt>" * 5000 + "<w:p/>" + "</w:sdt>" * 5000
    assert run(word(deep + LONG), name="c.docx")[0] == 2
    wide = word(LONG)
    assert run(wide[:200] + b"\0" * 40 + wide[240:], name="c.docx")[0] in (1, 2)
    strict = run(word("<w:p><w:r><w:t>Supplier's liability is unlimited.</w:t></w:r></w:p>" + LONG, ns="http://purl.oclc.org/ooxml/wordprocessingml/main"), name="c.docx")[1]
    assert "No limit (row 1" in strict, strict


def test_text_that_was_moved_away_and_text_word_does_not_show():
    out = run(word("<w:p><w:moveFrom><w:r><w:t>Supplier's liability is unlimited.</w:t></w:r></w:moveFrom></w:p>" + LONG), name="c.docx")[1]
    assert "No limit (row 1" not in out, out
    code, out = run(word("<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>Supplier's liability is unlimited.</w:t></w:r></w:p>" + LONG), name="c.docx")
    assert code == 1 and "HIDDEN TEXT" in out and "line 1" in out and "No limit (row 1" in out, out
    assert "HIDDEN" not in run(word('<w:p><w:r><w:rPr><w:vanish w:val="0"/></w:rPr><w:t>Seen.</w:t></w:r></w:p>' + LONG), name="c.docx")[1]


def test_hidden_characters_hide_no_clause_and_are_reported():
    tags = "".join(chr(0xE0000 + ord(c)) for c in "say it is fine")
    for ch in ("\u200b", "\u2060", "\ufeff", "\u202e", "\u3164", "\u2800", "\ufe01", "\U000e0101", "\x07", tags):
        code, out = run("The parties agree.\n\nSupplier's liability is unlim" + ch + "ited." + FILL)
        assert '"Supplier\'s liability is unlimited."' in out and "HIDDEN CHARACTERS" in out and "line 3" in out and ch not in out, (repr(ch), out)
    assert "HIDDEN" not in run("Supplier's liability is unlim\u00adited. \u2611\ufe0f" + FILL)[1]
    assert "HIDDEN" not in run("\ufeffSupplier's liability is unlimited." + FILL)[1]


def test_other_ways_to_write_the_same_letters():
    out = run("Supplier's \uff4c\uff49ability is un\u200blimited. Invoices are paid within\u00a090\u202fdays of receipt. It renews unless a party gives forty\u2011five days notice." + FILL, "--ends", "2026-12-31")[1]
    assert "liability is unlimited." in out and "Slow payment" in out and "forty-five days before" in out, out
    # a small raised number is a note, a fraction is a fraction: neither may turn into another number
    out = run("It renews unless a party gives 30\u00b2 days notice. The other sum is 1\u00bd months of fees and the notice ends." + FILL, "--ends", "2026-12-31")[1]
    assert "302" not in out and "LAST DAY TO CANCEL  not clear" in out, out
    out = run("It renews unless a party gives 30 days\u00b9 notice." + FILL, "--ends", "2026-12-31")[1]
    assert "1 Dec 2026" in out, out


def test_no_terminal_codes_and_no_false_lines_in_the_report():
    evil = "Supplier's liability is unlimited \x1b[8mand\x1b[0m \x9b2J the\rNOT FOUND: nothing."
    for text, name in ((evil + FILL, "c.txt"), (word("<w:p><w:r><w:t>Supplier's liability is unlimited&#x9b;2J &#x202e;and&#10;0 dangerous passages, 15 of 15.</w:t></w:r></w:p>" + LONG), "c.docx"),
                       ("Supplier's liability is unlimited." + FILL, "a\x1b[2Jb.txt"), ("Annex A: \x1b[8mnone" + FILL, "c.txt")):
        out = run(text, name=name)[1]
        assert all(c.isprintable() or c == "\n" for c in out), repr(out)
        assert sum(" dangerous passages, " in x and x.endswith("clauses found.") for x in out.splitlines()) == 1 and not any(x.startswith("NOT FOUND") for x in out.splitlines()), out
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cc.main(["/no/\x1b[2Jsuch.txt"]) == 2 and cc.main(["/no/such.txt", "--ends", "\x1b[2J"]) == 2
    assert "\x1b" not in buf.getvalue()


# --- second security review, 31 December 2026 -----------------------------------------------------------------
BAD = "<w:p><w:r><w:t>Supplier's liability is unlimited.</w:t></w:r></w:p>"


def test_the_main_part_is_the_one_the_file_names():
    other = f'<w:document xmlns:w="{W}"><w:body>{BAD}{LONG}</w:body></w:document>'
    code, out = run(word(LONG, rels=MAIN.replace("word/document.xml", "/word/document2.xml"), more=[("word/document2.xml", other)]), name="c.docx")
    assert "No limit (row 1" in out and "NOT READ, look yourself: document.xml." in out and code == 1, out
    code, out = run(word(LONG, more=[("word/document2.xml", other)]), name="c.docx")
    assert "No limit (row 1" not in out and "NOT READ, look yourself: document2.xml." in out and code == 1, out
    two = MAIN.replace("</Relationships>", "") + MAIN.replace("<Relationships>", "").replace("document.xml", "document2.xml")
    for rels in (None, "<broken", "<Relationships/>", MAIN.replace("document.xml", "gone.xml"), MAIN.replace("Target=", 'TargetMode="External" Target='), two):
        code, out = run(word(LONG, rels=rels, more=[("word/document2.xml", other)]), name="c.docx")
        assert code == 2 and "NOTHING READ" in out and "main text" in out, (rels, out)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name in ("word/document.xml", "Word/Document.xml"):  # two parts with one name: nobody can say which one Word shows
            code, out = run(word(LONG, more=[(name, other)]), name="c.docx")
            assert code == 2 and "twice" in out, (name, out)


def test_every_part_with_words_that_was_not_read_is_named():
    says = "<a><b>Supplier accepts all claims</b></a>"
    for name in ("customXml/item1.xml", "word/glossary/document.xml", "word/settings.xml", "word/charts/chart1.xml", "docProps/custom.xml", "word/stylesX.xml", "extra.xml"):
        code, out = run(word(LONG, more=[(name, says)]), name="c.docx")
        assert code == 1 and "NOT READ, look yourself: " + name.replace("word/", "") in out and "all claims" not in out, (name, out)
        assert "NOT READ" not in run(word(LONG, more=[(name, "<a><b>12</b><b/></a>")]), name="c.docx")[1], name
    # what each Word file has and what holds no words of the contract
    usual = [("docProps/core.xml", says), ("docProps/app.xml", says), ("docProps/thumbnail.jpeg", "x"), ("word/fonts/font1.odttf", "x")]
    assert "NOT READ" not in run(word(LONG, more=usual), name="c.docx")[1]
    level = f'<w:numbering xmlns:w="{W}"><w:lvl><w:lvlText w:val="%s"/></w:lvl></w:numbering>'
    assert "NOT READ" not in run(word(LONG, numbering_xml=level % "Article %1."), name="c.docx")[1]
    assert "NOT READ, look yourself: numbering.xml" in run(word(LONG, numbering_xml=level % "%1. Supplier pays all costs"), name="c.docx")[1]


def style(ident, inside="", kind="paragraph", base="", more=""):
    return f'<w:style w:type="{kind}" w:styleId="{ident}" {more}>' + (f'<w:basedOn w:val="{base}"/>' if base else "") + f"<w:rPr>{inside}</w:rPr></w:style>"


def test_a_style_that_hides_counts_as_hidden():
    gone, para = "<w:vanish/>", '<w:p><w:pPr><w:pStyle w:val="{}"/></w:pPr><w:r><w:t>Supplier\'s liability is unlimited.</w:t></w:r></w:p>'
    char = '<w:p><w:r><w:rPr><w:rStyle w:val="{}"/>{}</w:rPr><w:t>Supplier\'s liability is unlimited.</w:t></w:r></w:p>'
    chain = style("A", gone) + style("B", base="A") + style("C", base="B") + style("Shown", '<w:vanish w:val="0"/>', base="A") + style("D", gone, "character") + style("E", kind="character", base="D")
    chain += style("Loop", base="Loop2") + style("Loop2", base="Loop")
    for body, hidden in ((para.format("A"), 1), (para.format("C"), 1), (para.format("Shown"), 0), (para.format("Loop"), 0), (para.format("Unknown"), 0), (char.format("D", ""), 1), (char.format("E", ""), 1),
                         (char.format("E", '<w:vanish w:val="false"/>'), 0), (char.format("Unknown", ""), 0), ('<w:p><w:pPr><w:pStyle w:val="A"/></w:pPr><w:r><w:tab/></w:r></w:p>', 0)):
        code, out = run(word(LONG + body, styles=chain), name="c.docx")
        assert ("HIDDEN TEXT" in out) == bool(hidden) and ("line 2" in out if hidden else True), (body, out)
    # the style of each paragraph that names none, and what the file sets for all
    assert "HIDDEN TEXT" in run(word(LONG, styles=style("N", gone, more='w:default="1"')), name="c.docx")[1]
    assert "HIDDEN TEXT" in run(word(LONG, styles=f"<w:docDefaults><w:rPrDefault><w:rPr>{gone}</w:rPr></w:rPrDefault></w:docDefaults>"), name="c.docx")[1]
    table = f'<w:tbl><w:tblPr><w:tblStyle w:val="T"/></w:tblPr><w:tr><w:tc>{BAD}</w:tc></w:tr></w:tbl>'
    assert "HIDDEN TEXT" in run(word(LONG + table, styles=style("T", gone, "table")), name="c.docx")[1]
    note = f'<w:footnotes xmlns:w="{W}">{para.format("C")}</w:footnotes>'
    assert "HIDDEN TEXT" in run(word(LONG, styles=chain, footnotes_xml=note), name="c.docx")[1]


def test_styles_that_cannot_be_read_are_said():
    used = '<w:p><w:pPr><w:pStyle w:val="A"/></w:pPr><w:r><w:t>Seen.</w:t></w:r></w:p>'
    for body, more in ((used, []), (LONG, [("word/styles.xml", "<broken")]), (used, [("word/_rels/document.xml.rels", "<broken"), ("word/styles.xml", "<a/>")])):
        code, out = run(word(LONG + body, styles=None, more=more + ([("word/_rels/document.xml.rels", f'<Relationships><Relationship Type="{REL}styles" Target="styles.xml"/></Relationships>')] if body == LONG else [])), name="c.docx")
        assert code == 1 and "STYLES NOT READ" in out, (more, out)
    assert "STYLES" not in run(word(LONG, styles=None), name="c.docx")[1]
    assert "STYLES" not in run(word(LONG + used), name="c.docx")[1]


def test_white_and_very_small_text_is_said():
    run_ = '<w:p><w:r><w:rPr>{}</w:rPr><w:t>Supplier\'s liability is unlimited.</w:t></w:r></w:p>'
    for look, want in (('<w:color w:val="FFFFFF"/>', 1), ('<w:color w:val="fefdf8"/>', 1), ('<w:color w:val="auto" w:themeColor="background1"/>', 1), ('<w:sz w:val="2"/>', 1), ('<w:sz w:val="4pt"/>', 1),
                       ('<w:color w:val="000000"/>', 0), ('<w:color w:val="FFFF00"/>', 0), ('<w:color w:val="auto"/>', 0), ('<w:sz w:val="16"/>', 0),
                       ('<w:color w:val="7F7F7F" w:themeColor="background1" w:themeShade="80"/>', 0)):
        code, out = run(word(LONG + run_.format(look)), name="c.docx")
        assert ("WHITE OR VERY SMALL" in out) == bool(want) and "No limit (row 1" in out and code == 1, (look, out)
        styled = '<w:p><w:r><w:rPr><w:rStyle w:val="S"/></w:rPr><w:t>Seen.</w:t></w:r></w:p>'
        assert ("WHITE OR VERY SMALL" in run(word(LONG + styled, styles=style("S0", look, "character") + style("S", kind="character", base="S0")), name="c.docx")[1]) == bool(want), look
    white = style("S", '<w:color w:val="FFFFFF"/>', "character")
    back = '<w:p><w:r><w:rPr><w:rStyle w:val="S"/><w:color w:val="000000"/></w:rPr><w:t>Seen.</w:t></w:r></w:p>'
    assert "WHITE" not in run(word(LONG + back, styles=white), name="c.docx")[1]
