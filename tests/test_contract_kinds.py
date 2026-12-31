"""The contracts a small founder signs besides supply and software: the kind, what hurts in it, what to ask. All texts are made up."""
import contextlib
import importlib.util
import io
import pathlib
import re
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
HOME = next(p.parents[1] for p in sorted(HERE.parent.glob("**/scripts/clause_check.py")) if (p.parents[1] / "references/contract-kinds.md").is_file())
spec = importlib.util.spec_from_file_location("clause_check_kinds", HOME / "scripts/clause_check.py")
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)
FAIR = [x.split("\n", 1) for x in re.split(r"(?m)^=== ", (HERE / "fair-contracts.txt").read_text(encoding="utf-8"))[1:]]
FILL = "\n\n" + "The parties meet once a month to talk about how it goes and write down what they agree on. " * 6
# a neutral head for each kind, so that the kind and the two sides are clear
HEAD = {
    "rent": "Lease of a shop. The Landlord lets the shop to the Tenant. The Tenant pays the rent each month.",
    "place": "Licence for a pitch at a market. The Organiser lets the Trader use the pitch. The Trader pays a fee for each market day.",
    "freelance": "Freelance agreement. The Designer makes the drawings for the Client. The Client pays the fee against an invoice for the project.",
    "creator": "Sponsorship agreement. The Creator makes a video and posts it on her channel. The Brand pays the fee for the campaign.",
    "loan": "Loan agreement. The Lender lends the Borrower 9,000. The Borrower pays interest and pays the loan back.",
    "hire": "Equipment hire. The Hirer hires the machine from the Owner. The Hirer pays the hire each week.",
    "subscription": "Subscription terms. The Provider gives the Customer an account for the software. The Customer pays the plan each month.",
    "partners": "Letter between two shareholders of the company. Moss may vote with 60 shares. Fern may vote with 40 shares. The partners share the profit.",
    "nda": "Non-disclosure agreement. The Discloser shows confidential information to the Recipient. The Recipient shall keep it secret.",
    "platform": "Seller terms of the marketplace. The Platform lists the goods of the Seller. The Seller pays a commission. The Platform pays the payouts to the Seller.",
}


def run(text):
    with tempfile.TemporaryDirectory() as t:
        p = pathlib.Path(t, "c.txt")
        p.write_text(text, encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cc.main([str(p)])
        return code, buf.getvalue()


def with_head(kind, text):
    return run(HEAD[kind] + "\n\n" + text + FILL)[1]


def hit(kind, text, ref, who=None):
    out = with_head(kind, text)
    line = next((x for x in out.splitlines() if f"({ref} in contract-kinds.md)" in x), None)
    assert line, (kind, text, ref, out)
    assert who is None or f"Bad for {who}" in line, (text, line)


def quiet(kind, *texts):
    for text in texts:
        out = with_head(kind, text)
        assert "\n0 dangerous passages" in out, (kind, text, out)


def test_the_heads_alone_are_quiet_and_name_their_kind():
    for kind in HEAD:
        out = with_head(kind, "")
        assert "\n0 dangerous passages" in out, (kind, out)
        assert re.search(rf'^LOOKS LIKE \(a guess\): .*See "{kind}" in', out, re.M), (kind, out)


def test_fair_contracts_of_each_kind_give_no_danger():
    assert all(sum(k == x for x, _ in FAIR) >= 2 for k in HEAD)
    for kind, text in FAIR:
        out = run(text)[1]
        assert "\n0 dangerous passages" in out, (kind, out)
        assert re.search(rf'^LOOKS LIKE \(a guess\): .*See "{kind}" in', out, re.M), (kind, out)


def test_the_guess_says_on_which_words_it_rests_and_no_kind_is_said():
    out = with_head("place", "The pitch is by the north gate.")
    assert re.search(r'^LOOKS LIKE \(a guess\): .*from the words .*"pitch" \(\d', out, re.M), out
    out = run("Both sides promise to be kind to each other and to water the plants in turn on Fridays." + FILL)[1]
    assert "LOOKS LIKE: no kind found" in out and "contract-kinds.md" in out, out


def test_what_is_missing_is_a_question_and_no_danger():
    out = with_head("rent", "")
    assert "NOT FOUND, ASK THEM" in out and "deposit" in out.split("NOT FOUND, ASK THEM")[1] and "0 dangerous passages" in out, out
    assert "place is shut" not in with_head("place", "The Organiser may close the market for a day. No fee is due then.")
    after = with_head("rent", "The Tenant pays a deposit of 900. It is returned within 20 days after the last day, less the cost of damage.")
    assert "deposit" not in after.split("NOT FOUND, ASK THEM")[1].split("THE 15 CLAUSES")[0], after


def test_every_point_the_script_names_stands_in_the_reference():
    text = (HOME / "references/contract-kinds.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 90
    parts = {x.split(":")[0].strip(): len(re.findall(r"(?m)^\d+\. ", x)) for x in re.split(r"(?m)^## ", text)[1:]}
    refs = {r for r in cc.REFS}
    assert set(HEAD) | {"General"} == set(parts), parts
    for r in refs:
        part, n = r.split()
        assert 1 <= int(n) <= parts["General" if part == "general" else part], r


def test_1_notice_of_very_different_length():
    hit("place", "The Organiser may end this licence with 7 days' notice. The Trader may end it with three months' notice.", "general 1", "the Trader")
    hit("freelance", "Notice is two weeks for the Client and ninety (90) days for the Designer.", "general 1", "the Designer")
    hit("hire", "The Owner may terminate this agreement at any time without notice. The Hirer must give six weeks' notice.", "general 1", "the Hirer")
    hit("creator", "4.1 The Brand can leave on ten days' notice.\n4.2 If the Creator wants to leave, she gives notice of four months.", "general 1", "the Creator")
    quiet("rent", "The Landlord may end the lease with six months' notice. The Tenant may end it with two months' notice.", "Each party may end the lease with 60 days' notice. The Tenant pays within 7 days.")
    quiet("place", "The Organiser may end the licence with 30 days' notice and the Trader may end it with 45 days' notice.")


def test_2_payment_although_nothing_is_delivered_or_used():
    hit("place", "The fee is payable whether or not the market takes place.", "general 2", "the Trader")
    hit("rent", "The rent stays due in full even if the shop cannot be used after a fire.", "general 2", "the Tenant")
    hit("place", "No refund is given for days on which the square is closed.", "general 2")
    hit("hire", "Regardless of whether the machine works, the Hirer pays the full hire.", "general 2", "the Hirer")
    hit("subscription", "Fees are not reduced when the service is unavailable.", "general 2", "the Customer")
    quiet("place", "No fee is due for a day on which the market is closed.", "The Trader does not pay, even if it is told late that the market is closed.", "If the Trader cancels less than two days before, the fee for that day is not refunded.")
    quiet("freelance", "The Client pays for the work done, even if it does not use the drawings.")


def test_3_a_ban_on_working_elsewhere():
    hit("place", "During the season the Trader may not sell at any other market within 15 km.", "general 3", "the Trader")
    hit("freelance", "For one year after the end the Designer shall not work for any customer of the Client.", "general 3", "the Designer")
    hit("creator", "The Creator agrees not to appear in advertising for a rival brand for nine months.", "general 3", "the Creator")
    hit("partners", "Who leaves must not open a similar business in the same town for three years.", "general 3")
    hit("freelance", "The Designer needs the written consent of the Client before she takes on other customers.", "general 3", "the Designer")
    hit("freelance", "The Designer does not offer drawings to any shop, school or person other than the Client.", "general 3", "the Designer")
    quiet("subscription", "The Provider does not give the data to anybody other than the Customer.")
    quiet("freelance", "The Designer may work for other customers, also for rivals of the Client.", "The Designer does not have to tell the Client for which other customers she works.")
    quiet("creator", "The Creator does not post for another tea brand for ten days.")
    quiet("place", "The Trader may not open the stall other than on market days.")
    quiet("rent", "The Landlord shall not let another unit in the building to a competitor of the Tenant.")
    quiet("nda", "The Recipient may not show the drawings to other people.")


def test_4_called_off_and_nothing_is_paid():
    hit("creator", "The Brand may cancel the shoot at any time. In this case no fee is due.", "general 4", "the Creator")
    hit("place", "The Organiser may close the market at short notice without any compensation.", "general 4", "the Trader")
    hit("freelance", "If the project is stopped, the Designer has no claim to payment for work under way.", "general 4", "the Designer")
    quiet("creator", "The Brand may cancel the shoot. It then pays half of the fee, and all of it in the last week.", "If the shoot is cancelled because of a storm, no fee is due.")
    quiet("hire", "The Hirer may cancel the day before without cost.")
    assert "general 4" not in with_head("subscription", "The Customer may cancel at any time without a fee.")


def test_5_a_deposit_with_no_day_or_no_reason():
    hit("rent", "The Tenant pays a deposit of 2,000 before the start.", "general 5", "the Tenant")
    hit("hire", "The security deposit is 300. The Owner may keep it in its sole discretion.", "general 5", "the Hirer")
    hit("place", "The Trader leaves a deposit of 150. It is given back at the end if the Organiser is satisfied.", "general 5", "the Trader")
    quiet("rent", "The deposit of 900 is paid back within a month after the last day. The Landlord may take from it only unpaid rent and the cost of damage.")
    quiet("freelance", "A deposit of 30 percent of the price is paid at the start and set against the last invoice.")
    quiet("rent", "No deposit is asked for.")


def test_6_tools_stock_or_content_stay_with_them():
    hit("rent", "Anything left in the shop after the last day becomes the property of the Landlord.", "general 6", "the Tenant")
    hit("place", "The Organiser may keep the stock and the equipment of the Trader until all fees are paid.", "general 6", "the Trader")
    hit("hire", "Attachments that the Hirer has fitted pass to the Owner without payment.", "general 6", "the Hirer")
    hit("platform", "The Seller gives the Platform a perpetual and irrevocable licence to its photographs.", "general 6", "the Seller")
    quiet("rent", "Things left behind are kept for 30 days. After that the Landlord may sell them and pays the money to the Tenant.", "The furniture stays the property of the Tenant.")
    quiet("hire", "The machine stays the property of the Owner.")


def test_7_a_penalty_per_day_with_no_upper_end():
    hit("freelance", "For each day of delay the Designer pays 2 percent of the price.", "general 7", "the Designer")
    hit("place", "A pitch that is not cleared by 6 pm costs the Trader 60 per hour.", "general 7", "the Trader")
    hit("loan", "On late payments the Borrower owes 25 for every day.", "general 7", "the Borrower")
    quiet("freelance", "For each day of delay the Designer pays 1 percent of the price, at most 5 percent.")
    quiet("hire", "The hire is 40 per day. Late payment bears interest of 4 percent a year.")


def test_8_one_side_changes_it_alone():
    hit("place", "The Organiser may move the Trader to another pitch.", "general 8", "the Trader")
    hit("platform", "The Platform reserves the right to amend the commission from time to time.", "general 8", "the Seller")
    hit("rent", "The Landlord can alter the opening hours of the building by a note at the door.", "general 8", "the Tenant")
    hit("creator", "The Brand is entitled to shift the date of the shoot.", "general 8", "the Creator")
    quiet("place", "The Organiser may move the pitch only with the consent of the Trader.", "The Organiser may change the hours with 30 days' notice and the Trader may then leave.")
    quiet("subscription", "The Customer may change the plan each month.")


def test_9_a_personal_guarantee():
    hit("rent", "The directors of the Tenant guarantee the rent personally.", "general 9", "the Tenant")
    hit("loan", "Mr Orme stands surety for the whole loan with his own house.", "general 9", "the Borrower")
    hit("hire", "The person who signs is personally liable for all sums due.", "general 9", "the Hirer")
    quiet("loan", "No personal guarantee is given.", "The owners of the Borrower are not personally liable.")


def test_10_silence_counts_as_a_yes():
    hit("place", "If the Trader does not object within three days, the new hours are agreed.", "general 10", "the Trader")
    hit("platform", "Continued use of the marketplace means that the Seller accepts the new terms.", "general 10", "the Seller")
    hit("creator", "Silence for 24 hours is taken as approval of the edit by the Creator.", "general 10", "the Creator")
    quiet("creator", "Silence is a no.", "The edit is used only if the Creator says yes in writing.")
    quiet("freelance", "If the Client does not answer within ten working days, the drawings are accepted.")


def test_what_hurts_in_one_kind():
    for ref, *texts in (
        ("rent 1", "The Tenant repairs the roof, the outer walls and the drains at its own cost.", "This is a full repairing lease."),
        ("rent 2", "The rent is reviewed each year and never falls.", "Each January the rent rises to the level that the Landlord considers right."),
        ("rent 3", "The Tenant pays the service charge as demanded by the Landlord.", "All running costs of the building are shared as the Landlord decides."),
        ("rent 4", "At the end the Tenant puts the shop back in its original state, including changes the Landlord has approved."),
        ("rent 5", "The Landlord may enter the shop at any time."),
        ("place 3", "The Trader pays a fixed fee of 50 and in addition 10 percent of its takings."),
        ("place 4", "The Trader is liable for everything that happens on the pitch, whoever caused it."),
        ("freelance 1", "The price includes unlimited rounds of changes.", "The Designer makes corrections until the Client is satisfied.", "The Designer makes the corrections that the Client names until the drawings are approved."),
        ("freelance 2", "The invoice is paid once the Client's own customer has paid."),
        ("freelance 3", "All rights pass to the Client on creation, also when the invoice is still open."),
        ("freelance 4", "The Designer's existing templates and tools pass to the Client with the drawings."),
        ("freelance 5", "Further tasks that the Client needs are included in the fee."),
        ("creator 1", "The Brand may use the name and face of the Creator in all media without limit in time."),
        ("creator 2", "The Creator films new versions until the Brand is happy."),
        ("creator 3", "The fee is due only when the video has reached 50,000 views."),
        ("creator 4", "The Creator pays back the whole fee if her conduct could harm the image of the Brand."),
        ("loan 1", "The loan is repayable on demand.", "The Lender may at any time ask for the whole sum back."),
        ("loan 2", "All present and future assets of the Borrower are security for the loan."),
        ("loan 3", "If the Borrower repays early, the full interest for the whole term is still owed."),
        ("loan 4", "A fee of 4 percent is deducted before the money is paid out."),
        ("loan 5", "The loan falls due if the Borrower is late under any other contract."),
        ("hire 1", "The Hirer pays the new price of the machine for loss or damage, whatever the cause."),
        ("hire 2", "The hire continues while the machine is being repaired."),
        ("hire 3", "The hire is extended automatically by a month each time."),
        ("hire 4", "If the Hirer gives the machine back early, all rates to the end of the term are due at once."),
        ("subscription 1", "The Provider may suspend the account at any time without warning."),
        ("subscription 2", "All data is deleted on the day the plan ends."),
        ("subscription 3", "Use above the plan is billed at 0.20 for each record."),
        ("subscription 4", "Fees are not refundable, also when the Provider stops the service."),
        ("partners 1", "A partner who leaves receives the face value of the shares."),
        ("partners 2", "Each partner must put in more money when the company asks. If not, the share shrinks."),
        ("partners 3", "Moss alone decides about loans, wages and new shares."),
        ("partners 4", "If Moss sells, Fern must sell her shares too."),
        ("nda 1", "All information of any kind is confidential, whether or not it is marked."),
        ("nda 2", "The duty of secrecy never ends."),
        ("nda 3", "For each breach the Recipient pays 20,000."),
        ("nda 4", "Ideas that the Recipient has during the talks belong to the Discloser."),
        ("platform 1", "The Platform may hold back payouts for as long as it finds necessary."),
        ("platform 2", "The Platform may close the account of the Seller without giving a reason."),
        ("platform 3", "The Seller may not offer the goods at a lower price elsewhere, also not in its own shop."),
        ("platform 4", "The Platform may refund a buyer without asking the Seller and deducts the sum from the next payout."),
    ):
        for text in texts:
            hit(ref.split()[0], text, ref)


def test_the_same_in_formal_words():
    """How a law firm writes it. (kind, where it stands in contract-kinds.md, the words)"""
    for kind, ref, text in (
        ("rent", "rent 1", "The Tenant shall keep the Premises, including the main structure, roof and foundations, in good and substantial repair and condition."),
        ("rent", "rent 2", "The rent payable following each review shall be the higher of the passing rent and the open market rent as determined by the Landlord."),
        ("rent", "rent 3", "The Tenant shall pay on demand such proportion of the service charge as the Landlord shall in its absolute discretion determine."),
        ("rent", "rent 4", "Upon expiry the Tenant shall at its own cost reinstate the Premises to their original condition notwithstanding any consent previously given by the Landlord to alterations."),
        ("rent", "rent 5", "The Landlord and its agents shall be entitled to enter upon the Premises at all times."),
        ("rent", "general 2", "The Tenant shall not be entitled to any abatement of rent by reason of damage to or closure of the building."),
        ("rent", "general 9", "The Tenant's obligations hereunder are guaranteed by its directors on a joint and several basis."),
        ("place", "general 8", "The Licensor reserves the right to relocate the Trader to an alternative pitch at any time."),
        ("place", "general 2", "The Licence Fee is non-refundable in all circumstances, including cancellation of the event by the Organiser."),
        ("place", "place 4", "The Trader shall indemnify the Organiser against all claims howsoever arising in connection with the pitch."),
        ("place", "general 4", "The Organiser may terminate this licence forthwith without liability to the Trader."),
        ("freelance", "freelance 2", "Payment shall be conditional upon receipt by the Client of corresponding funds from the End Customer."),
        ("freelance", "freelance 3", "The Designer hereby assigns to the Client with immediate effect all present and future intellectual property rights in the drawings, irrespective of payment."),
        ("freelance", "freelance 5", "The Designer shall carry out such revisions as the Client may reasonably or unreasonably require at no additional charge."),
        ("freelance", "general 3", "During the term and for twelve (12) months thereafter the Designer shall not, directly or indirectly, provide services to any competitor of the Client."),
        ("freelance", "general 7", "Time is of the essence and a sum of 1% of the contract price shall accrue for each day of delay."),
        ("creator", "creator 1", "The Creator grants the Brand an irrevocable, perpetual, worldwide, royalty-free licence to use the video in any and all media now known or hereafter devised."),
        ("creator", "general 4", "The Brand may terminate for convenience on 24 hours' notice, in which event no further sums shall be payable."),
        ("creator", "creator 4", "In the event of conduct which in the Brand's opinion brings it into disrepute, the Creator shall forthwith repay all fees received."),
        ("loan", "loan 1", "The Lender may at any time by written demand require immediate repayment of all outstanding sums."),
        ("loan", "loan 2", "The Borrower charges by way of floating charge all its undertaking, property and assets, both present and future."),
        ("loan", "loan 5", "An event of default shall occur if any other indebtedness of the Borrower is not paid when due."),
        ("loan", "loan 4", "An arrangement fee of 3% shall be deducted from the advance on drawdown."),
        ("loan", "loan 3", "On prepayment the Borrower shall pay all interest which would have accrued to the end of the term."),
        ("hire", "hire 1", "Risk in the machine passes to the Hirer on delivery and the Hirer shall make good all loss or damage howsoever caused."),
        ("hire", "hire 2", "The hire charges shall continue to accrue during any period of breakdown."),
        ("hire", "hire 4", "Upon early termination the Hirer shall forthwith pay all rentals which would have fallen due for the remainder of the term."),
        ("hire", "hire 3", "This agreement shall renew automatically for successive periods of twelve months."),
        ("subscription", "subscription 1", "The Provider may suspend access to the Services with immediate effect and without liability."),
        ("subscription", "subscription 2", "Upon termination all Customer data will be permanently deleted."),
        ("subscription", "subscription 4", "All fees are non-cancellable and non-refundable."),
        ("partners", "partners 1", "A Bad Leaver shall transfer all shares at nominal value."),
        ("partners", "partners 4", "The holder of a majority of the shares may require all other shareholders to sell their shares on the same date."),
        ("partners", "partners 3", "Moss shall have a casting vote at all meetings."),
        ("nda", "nda 1", "Confidential Information means all information disclosed, whether oral or written and whether or not marked confidential."),
        ("nda", "nda 2", "The obligations in this agreement shall survive indefinitely."),
        ("nda", "nda 4", "The Recipient assigns to the Discloser all improvements and derivative works."),
        ("platform", "platform 1", "The Platform may withhold any amounts payable to the Seller where it reasonably suspects a breach."),
        ("platform", "platform 2", "The Platform may suspend or terminate the account of the Seller with immediate effect."),
        ("platform", "platform 3", "The Seller warrants that the prices listed are no higher than those offered through any other sales channel."),
        ("platform", "general 10", "By continuing to use the Marketplace following any amendment the Seller is deemed to have accepted it."),
    ):
        hit(kind, text, ref)


def test_formal_and_plain_words_that_are_fair():
    for kind, text in (
        ("rent", "The Tenant shall keep the interior of the Premises in good repair, fair wear and tear excepted."),
        ("rent", "The Landlord shall keep the structure and exterior of the Premises in good repair."),
        ("rent", "If the Premises are rendered unfit for use, the rent shall be suspended until they have been reinstated."),
        ("rent", "The Landlord may enter the Premises on not less than 48 hours' written notice, save in an emergency."),
        ("rent", "The Tenant shall not assign or underlet without the consent of the Landlord, such consent not to be unreasonably withheld."),
        ("place", "The Trader shall indemnify the Organiser against claims caused by the negligence of the Trader or its staff."),
        ("place", "The Organiser shall refund the Licence Fee in full within 14 days if the event is cancelled."),
        ("place", "The Trader shall comply with all food safety regulations and shall not obstruct other stalls."),
        ("freelance", "Intellectual property rights in the drawings shall vest in the Client upon receipt of payment in full."),
        ("freelance", "The Designer shall perform the work with reasonable care and skill."),
        ("freelance", "Upon termination the Client shall pay for all work performed up to the date of termination."),
        ("freelance", "The Designer is an independent contractor and may provide services to third parties during the term."),
        ("creator", "The Creator grants the Brand a non-exclusive licence to use the video on its own website for a period of six months."),
        ("creator", "The Creator warrants that the video is original and does not infringe the rights of any third party."),
        ("loan", "The Borrower may prepay the loan in whole or in part at any time without penalty."),
        ("loan", "The Lender may demand repayment if a payment remains outstanding 30 days after written notice."),
        ("loan", "The Borrower shall notify the Lender of any change of its registered office."),
        ("hire", "The Hirer shall return the machine in the condition in which it was received, fair wear and tear excepted."),
        ("hire", "The Owner shall repair or replace a defective machine without charge and no hire shall be payable meanwhile."),
        ("hire", "The Hirer shall not sell, charge or part with possession of the machine."),
        ("subscription", "The Provider shall make the Customer data available for export for 30 days following termination."),
        ("subscription", "The Provider may suspend access where necessary to prevent a security threat."),
        ("subscription", "Each party shall comply with applicable data protection law."),
        ("partners", "A shareholder wishing to transfer shares shall first offer them to the other shareholders at a fair price."),
        ("partners", "The consent of both shareholders is required for the issue of new shares."),
        ("nda", "Confidential Information does not include information which is or becomes public other than through breach."),
        ("nda", "The Recipient shall use the information solely for the purpose and shall not disclose it to any third party."),
        ("nda", "Neither party grants the other any licence under its intellectual property rights."),
        ("platform", "The Platform shall give the Seller 30 days' notice of any amendment and the Seller may terminate before it takes effect."),
        ("platform", "The Seller remains free to offer the goods through other channels at any price."),
        ("platform", "The Platform shall remit payouts within seven days of dispatch."),
        ("rent", "The Landlord may show the shop to new tenants in the last two months, by appointment."),
        ("rent", "Nobody has to paint the walls when the lease ends."),
        ("rent", "The Tenant may put up a sign over the door. It takes the sign down at the end."),
        ("rent", "If the Tenant is more than ten days late with the rent, the Landlord sends a reminder that costs 5."),
        ("rent", "The Landlord insures the building against fire and water."),
        ("place", "The Trader keeps a gap of two metres to the next stall."),
        ("place", "The Trader may not sell alcohol and may not play loud music."),
        ("place", "The Organiser may close a stall at once if the food makes people ill."),
        ("place", "The market is open from 8 am to 2 pm each Saturday."),
        ("place", "If it rains so hard that the market ends early, half the fee is given back."),
        ("freelance", "The Designer tells the Client at once when a date is in danger."),
        ("freelance", "The Client may use the drawings in all countries and in every size after the last payment."),
        ("freelance", "The Designer does not pass the Client's papers to other customers."),
        ("freelance", "The price holds for sixty days."),
        ("freelance", "The Designer may hand part of the work to somebody else if the Client agrees."),
        ("creator", "The Creator says in each post that it is an advertisement."),
        ("creator", "The Brand sends two boxes of the product, which the Creator may keep."),
        ("creator", "If the Creator posts later than agreed, the Brand may ask for a new date."),
        ("creator", "The Creator chooses the music and has the rights to it."),
        ("loan", "The Borrower tells the Lender if it moves."),
        ("loan", "The Lender may pass the loan to somebody else if the Borrower agrees."),
        ("loan", "Interest is 4 percent a year and is worked out by the day."),
        ("loan", "The machine bought with the loan is security until it is paid back."),
        ("hire", "The Hirer does not lend the machine to other people."),
        ("hire", "The Hirer cleans the machine before it goes back. If not, cleaning costs 25."),
        ("hire", "The Owner may look at the machine after a phone call."),
        ("hire", "The machine stays the property of the Owner and may not be sold."),
        ("subscription", "The Customer keeps the password secret and tells the Provider at once when it is stolen."),
        ("subscription", "The Provider may add functions at any time."),
        ("subscription", "If the Customer needs more users, the price list shows what each costs."),
        ("subscription", "The Provider makes a copy of the data each night."),
        ("partners", "Moss and Fern both sign loans."),
        ("partners", "If one of them is ill, the other runs the shop alone for that time."),
        ("partners", "Shares may be sold only when the other has had thirty days to buy them at the same price."),
        ("nda", "The Recipient tells its helpers that all of this is secret."),
        ("nda", "The Recipient may use other suppliers."),
        ("nda", "This agreement ends two years after the last talk."),
        ("platform", "The Seller answers buyers within two days."),
        ("platform", "The Platform may show the goods in its newsletter."),
        ("platform", "The Platform does not check the goods before they are listed."),
        ("platform", "The Seller may close the account at any time."),
    ):
        quiet(kind, text)


def test_what_stands_beside_it_can_make_it_fair():
    quiet("freelance", "The Designer has a liability insurance of at least 1,000,000 per case.")
    quiet("rent", "The deposit is 700. It is returned within 40 days if nothing is damaged.")
    quiet("hire", "The Owner may lend the machine to others for a day with two days' notice. The Hirer may end the hire with six weeks' notice.")
    out = run("Market notes. I can move the date once. On late days we lose 40 per day. The cup has a deposit of 2, people like it." + "\n\nWe talked to eleven people in the queue and most of them came for the soup and not for the bread. " * 5)[1]
    assert "\n0 dangerous passages" in out, out


def test_an_agency_can_be_the_strong_side():
    out = run("Work order. The Agency orders an animation from the Artist for its client. The Agency pays the Artist a fee. The Artist sends the files.\n\nFor each day of delay the fee falls by 3 percent." + FILL)[1]
    assert "(general 7 in contract-kinds.md), line 3. Bad for the Artist" in out, out


def test_the_same_passage_is_said_once():
    out = with_head("freelance", "If the Designer does not object within two days, the change is deemed approved.")
    assert len(re.findall(r"^  .*, line 3\b", out.split("THE 15 CLAUSES")[0], re.M)) == 1, out


def test_more_plain_ways_to_say_it():
    hit("freelance", "The Designer works for no other studio while this runs.", "general 3", "the Designer")
    hit("creator", "The Creator takes no other brand on board until June.", "general 3", "the Creator")
    hit("freelance", "Copyright passes to the Client with each file, even when the bill is not settled.", "freelance 3")
    for text, name in (("The Client decides alone whether the drawings are accepted.", "One side decides alone (row 6"),
                       ("The Designer holds the Client harmless against all claims of others, without any limit.", "You answer for every claim, with no limit (row 3")):
        assert name in with_head("freelance", text), (name, with_head("freelance", text))
    quiet("freelance", "The Designer may also work for other studios.", "Copyright passes to the Client when the last invoice is paid.", "The Designer decides alone how and when the work is done.",
          "The rights stay with the Designer if the fee is not paid.")


def test_it_says_how_much_it_misses():
    out = with_head("freelance", "The parties meet once a month.")
    assert "Read every clause yourself." in out and "Read the groups below too." in out, out


def test_a_long_contract_costs_no_more_than_its_length():
    """Four times the length takes about seven times as long, on any machine. A pattern that runs away takes sixteen times or far more."""
    body = "\n\n".join(x for _, x in FAIR) + "\n\n" + "\n\n".join(HEAD.values())

    def cost(text):
        best = 99.0
        for _ in range(3):
            start = time.process_time()
            run(text)
            best = min(best, time.process_time() - start)
        return best
    short, long = "\n\n".join([body] * 3), "\n\n".join([body] * 12)
    assert len(long.split()) > 30000  # 60 pages of 500 words
    assert cost(long) < 13 * cost(short)
    one = " ".join(long.split())  # all in one paragraph
    assert cost(one[:len(one) // 4]) < 13 * cost(one[:len(one) // 16])

