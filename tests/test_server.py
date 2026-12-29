import unittest

from fastapi.testclient import TestClient

from server import app

client = TestClient(app)


def post(**body):
    return client.post("/api/analyse", json=body)


class ServerTests(unittest.TestCase):
    def test_demo(self):
        data = post().json()
        self.assertTrue(data["demo"])
        self.assertEqual(len(data["complaints"]), 200)
        self.assertEqual(len(data["groups"][0]["complaints"]), 37)
        for group in data["groups"]:
            self.assertTrue(all(0 <= n["x"] <= 1 and 0 <= n["y"] <= 1 for n in group["nodes"]))

    def test_segments_rebuild_the_text(self):
        for c in post().json()["complaints"]:
            self.assertEqual("".join(s[0] for s in c["segments"]), c["text"])

    def test_marked_genuine_changes_result(self):
        first = post().json()["groups"][-1]
        item = first["items"][0]
        after = post(genuine=[{"kind": item["kind"], "value": item["value"]}]).json()
        self.assertNotIn(first["complaints"], [g["complaints"] for g in after["groups"]])

    def test_own_csv(self):
        data = post(csv="\ufeffText,State\nPaid a1@ybl,Delhi\nSent to a1@ybl,Goa\n,\n").json()
        self.assertFalse(data["demo"])
        self.assertIsNone(data["score"])
        self.assertEqual(data["groups"][0]["states"], ["Delhi", "Goa"])

    def test_bad_input_is_rejected_with_a_message(self):
        for body in [{"csv": "name\nx\n"}, {"complaints": []},
                     {"complaints": [{"id": "1", "text": "a"}, {"id": "1", "text": "b"}]},
                     {"csv": "text\n" + "x" * 3000 + "\n"}]:
            response = post(**body)
            self.assertEqual(response.status_code, 400, body)
            self.assertIsInstance(response.json()["detail"], str)

    def test_check_a_message(self):
        report = client.post("/api/check", json={"text": "Share the OTP now"}).json()
        self.assertEqual(report["level"], "high")
        for text, status in [("  ", 400), ("x" * 3000, 422)]:
            self.assertEqual(client.post("/api/check", json={"text": text}).status_code, status)

    def test_website_is_served(self):
        self.assertIn("MuleNet", client.get("/").text)
        self.assertEqual(client.get("/config.js").text.strip(), 'window.API_BASE = "";')
        self.assertEqual(client.get("/api/health").json(), {"ok": True})


if __name__ == "__main__":
    unittest.main()
