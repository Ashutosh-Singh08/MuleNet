import unittest

from mulenet.check import check
from mulenet.generate import generate
from mulenet.link import analyse

RESULT = analyse(generate(200, 7))


def level(text):
    return check(text, RESULT)["level"]


class CheckTests(unittest.TestCase):
    def test_common_scams_are_high_risk(self):
        cases = {
            "Your electricity will be disconnected tonight. Install this app and pay Rs 10.": "Electricity bill scam",
            "Dear customer your KYC has expired, your account will be blocked today. Click here to update.": "KYC or account block scam",
            "A man on video call said he is a CBI officer and I am under digital arrest.": "Digital arrest scam",
            "I joined a Telegram group for part time work and they asked me to deposit money.": "Fake job or task scam",
            "Someone promised to double my money through stock trading.": "Investment or trading scam",
            "Congratulations you have won a KBC lottery. Pay the processing fee to claim.": "Lottery or prize scam",
            "Scan this QR code to receive your refund.": "Receive-money (QR or PIN) trick",
        }
        for text, scam in cases.items():
            report = check(text, RESULT)
            self.assertEqual(report["level"], "high", text)
            self.assertEqual(report["scam"]["name"], scam, text)

    def test_asking_for_a_code_is_high_risk(self):
        for text in ["He asked me to share the OTP.", "Caller asked for my UPI PIN", "Apna OTP batao",
                     "Please install AnyDesk so I can help", "Don't worry, just share the OTP."]:
            self.assertEqual(level(text), "high", text)

    def test_ordinary_messages_are_low_risk(self):
        for text in [
            "Your OTP for login is 482913. Do not share it with anyone.",
            "We will never ask you to share your OTP or password.",
            "OTP kisi ko mat batayein.",
            "You never need to enter your PIN to receive money.",
            "Rs 500 debited from A/c XX1234. If not you, call your bank.",
            "Your order is out for delivery and will arrive today.",
            "Your electricity bill of Rs 1200 is due on 5 January.",
            "Can you send me the photos from yesterday?",
        ]:
            self.assertEqual(level(text), "low", text)

    def test_wordings_that_were_once_missed_or_wrongly_flagged(self):
        self.assertEqual(level("He wants the 6 digit code sent to my phone."), "high")
        self.assertEqual(level("Police ne call karke bola beta arrest ho gaya, turant paise bhejo"), "high")
        self.assertEqual(level("Your KYC has been verified successfully."), "low")
        self.assertEqual(level("Your appointment is today. Click here: https://clinic.example/a"), "low")

    def test_known_detail_is_matched(self):
        report = check("Someone wants money on RAHUL.390@okhdfcbank", RESULT)
        self.assertEqual(report["level"], "high")
        self.assertEqual(report["matches"][0]["value"], "rahul.390@okhdfcbank")
        self.assertEqual(len(report["matches"][0]["complaints"]), 7)

    def test_common_shop_and_own_number_are_not_held_against_anyone(self):
        shop = check("I bought rice and paid citymart.store@okaxis", RESULT)
        self.assertEqual(shop["level"], "low")
        self.assertTrue(shop["matches"][0]["common"])
        self.assertEqual(check("My number is 9579754323.", RESULT)["matches"], [])

    def test_help_after_paying(self):
        paid = check("I paid Rs 5000 after a caller said my KYC expired and account would be blocked.", RESULT)
        self.assertIn("1930 now", paid["actions"][0])
        shared = check("I shared the OTP with a caller who asked for my OTP.", RESULT)
        self.assertTrue(any("block your card" in step for step in shared["actions"]))

    def test_hindi_script_is_flagged_as_unread(self):
        self.assertTrue(check("आपका खाता बंद हो जाएगा", RESULT)["hindi_script"])


if __name__ == "__main__":
    unittest.main()
