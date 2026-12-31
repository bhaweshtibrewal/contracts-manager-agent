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


def docx(*paras):
    b = io.BytesIO()
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(b, "w") as z:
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
    assert buf.getvalue().strip() in (ROOT / "references/worked-example.md").read_text()
