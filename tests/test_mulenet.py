import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from mulenet.evaluate import score
from mulenet.extract import amount_lost, extract
from mulenet.generate import generate
from mulenet.link import analyse


def found(text):
    return [(e.kind, e.value, e.role) for e in extract(text)]


def complaints(*texts):
    return [{"id": f"C{i}", "text": t} for i, t in enumerate(texts, 1)]


class ExtractTests(unittest.TestCase):
    def test_phone_spellings_match(self):
        for text in ["9812345601", "+91 9812345601", "+91-98123 45601", "09812345601",
                     "919812345601"]:
            self.assertEqual(found(f"Called from {text}."), [("phone", "9812345601", "suspect")])

    def test_upi_is_not_email(self):
        self.assertEqual(found("Paid Rahul.91@YBL."), [("upi", "rahul.91@ybl", "suspect")])
        self.assertEqual(found("Mail me at rahul@gmail.com please."), [])

    def test_account_needs_label_and_utr_is_ignored(self):
        self.assertEqual(found("Sent to A/c no. 1234 5678 9012, UTR 987654321012."),
                         [("account", "123456789012", "suspect")])
        self.assertEqual(found("Order 123456789012 never arrived."), [])

    def test_short_forms(self):
        for text in ["SBI ac 33445566778", "Acc No. 33445566778", "A/C number: 33445566778"]:
            self.assertEqual(found(text), [("account", "33445566778", "suspect")])
        self.assertEqual(found("My no. is 9812345601")[0][2], "own")

    def test_roles(self):
        self.assertEqual(found("My mobile number is 9812345601.")[0][2], "own")
        self.assertEqual(found("Mera number 9812345601 hai.")[0][2], "own")
        self.assertEqual(found("I rang the official bank helpline 9812345601.")[0][2], "official")
        self.assertEqual(found("Their customer care number is 9812345601.")[0][2], "suspect")

    def test_amount(self):
        self.assertEqual(amount_lost("Paid Rs. 500 then ₹12,500."), 12500)


class LinkTests(unittest.TestCase):
    def test_chain_of_shared_items_makes_one_group(self):
        result = analyse(complaints("Paid a1@ybl. Call from 9812345601.",
                                    "Call from +91 98123 45601. Paid b2@ybl.",
                                    "Paid B2@ybl.", "Paid c3@ybl."))
        self.assertEqual(result.groups, [{"C1", "C2", "C3"}])

    def test_common_item_is_held_until_approved(self):
        data = complaints(*[f"Paid m{i}@ybl. Also paid shop@okaxis." for i in range(8)])
        result = analyse(data)
        self.assertEqual(result.groups, [])
        self.assertIn(("upi", "shop@okaxis"), result.held)
        self.assertEqual(len(analyse(data, approve=[("upi", "shop@okaxis")]).groups[0]), 8)

    def test_marked_genuine_stops_linking(self):
        data = complaints("Paid a1@ybl.", "Paid a1@ybl.")
        self.assertEqual(analyse(data, ignore=[("upi", "a1@ybl")]).groups, [])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            analyse([{"id": "1", "text": ""}, {"id": "1", "text": ""}])

    def test_filters_improve_demo_accuracy(self):
        data = generate()
        naive = score(data, analyse(data, use_roles=False, hold_common=False))
        filtered = score(data, analyse(data))
        self.assertGreater(filtered["correct_links"], naive["correct_links"] + 0.4)
        self.assertGreater(filtered["links_found"], 0.8)


class AppTests(unittest.TestCase):
    def test_dashboard_runs(self):
        app = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=60)
        app.run()
        self.assertFalse(app.exception)
        # Dismissing the most connected item must change the result without errors.
        before = [m.value for m in app.metric]
        next(b for b in app.button if b.label.startswith("Mark as genuine")).click().run()
        self.assertFalse(app.exception)
        self.assertNotEqual(before, [m.value for m in app.metric])


if __name__ == "__main__":
    unittest.main()
