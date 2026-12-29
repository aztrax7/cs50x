"""OpenAI Codex generated these local checks. Run python -m unittest discover -s tests -v."""

from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from app import create_app
from rules import result


class TestRules(unittest.TestCase):
    def test_ties_fail(self):
        self.assertEqual(result("Simple majority", 2, 1, 1, 2), "Failed")

    def test_exact_two_thirds(self):
        self.assertEqual(result("Two-thirds", 4, 2, 1, 1), "Passed")
        self.assertEqual(result("Two-thirds", 4, 3, 2, 1), "Failed")

    def test_all_abstain(self):
        self.assertEqual(result("Simple majority", 2, 0, 0, 2), "No decision")

    def test_no_quorum(self):
        self.assertEqual(result("Simple majority", 3, 1, 0, 1), "No quorum")


class CommitteeTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_app(self.temp.name)
        self.app.testing = True
        self.chair = self.new()
        self.password = "local sample password"
        self.post(
            self.chair,
            "/access/create",
            name="Chair",
            conference="Demo",
            committee="General Assembly",
            password=self.password,
        )
        self.code = self.row("SELECT code FROM room")[0]

    def row(self, query):
        with sqlite3.connect(self.app.config["DB"]) as db:
            return db.execute(query).fetchone()

    def new(self):
        c = self.app.test_client()
        c.get("/")
        return c

    def post(self, client, path, **data):
        with client.session_transaction() as s:
            data["token"] = s["token"]
        return client.post(path, data=data, follow_redirects=True)

    def delegate(self, name="Mina", country="EG", status="present"):
        c = self.new()
        self.post(
            c,
            "/access/join",
            name=name,
            country=country,
            code=self.code,
            password=self.password,
        )
        if status:
            with c.session_transaction() as s:
                path = "/member/" + str(s["uid"])
            self.post(self.chair, path, action="approve")
            self.post(self.chair, path, action=status)
        return c

    def start(self, kind="Resolution", title="Clean water"):
        return self.post(
            self.chair, "/start", kind=kind, title=title, rule="Simple majority"
        )

    def test_registration_approval_and_login(self):
        c = self.delegate(status=None)
        self.assertIn(b"Awaiting chair approval", c.get("/room/records").data)
        self.post(self.chair, "/member/2", action="approve")
        self.assertIn(b"Absent", c.get("/room/floor").data)
        self.post(c, "/logout")
        self.assertIn(
            b"Check your room code",
            self.post(
                c,
                "/access/login",
                name="Mina",
                code=self.code,
                password="different password",
            ).data,
        )
        self.assertIn(
            b"General Assembly",
            self.post(
                c, "/access/login", name="mina", code=self.code, password=self.password
            ).data,
        )

    def test_competing_seat_requests(self):
        self.delegate(status=None)
        self.delegate("Alex", status=None)
        self.post(self.chair, "/member/2", action="approve")
        response = self.post(self.chair, "/member/3", action="approve")
        self.assertIn(b"already holds", response.data)
        self.assertEqual(
            self.row("SELECT count(*) FROM member WHERE status='pending'")[0], 1
        )

    def test_locked_roster(self):
        self.delegate()
        self.start()
        self.assertIn(
            b"Close voting", self.post(self.chair, "/member/2", action="remove").data
        )
        self.assertEqual(self.row("SELECT count(*) FROM member")[0], 2)
        self.assertIn(b"already open", self.start().data)

    def test_pending_and_absent_blocked(self):
        self.delegate()
        self.delegate("Sam", "JP")
        absent = self.delegate("Rae", "CA", "absent")
        pending = self.delegate("Tara", "DE", None)
        self.start()
        for client in [self.chair, absent, pending]:
            self.assertEqual(
                self.post(client, "/vote/1", choice="For").status_code, 403
            )

    def test_roles_and_cross_room(self):
        c = self.delegate()
        self.start()
        self.assertEqual(c.get("/records.csv").status_code, 403)
        for path in ("/close/1", "/start", "/member/2"):
            self.assertEqual(self.post(c, path).status_code, 403)
        other = self.new()
        self.post(
            other,
            "/access/create",
            name="Other",
            conference="B",
            committee="Council",
            password=self.password,
        )
        self.assertNotIn(b"Clean water", other.get("/room/floor").data)
        self.post(other, "/close/1")
        self.post(other, "/member/2", action="remove")
        self.assertIsNone(self.row("SELECT closed FROM motion")[0])
        self.assertEqual(self.row("SELECT count(*) FROM member")[0], 3)

    def test_no_csrf(self):
        self.assertEqual(self.chair.post("/start", data={}).status_code, 400)

    def test_abstention_rules(self):
        c = self.delegate(status="voting")
        self.start()
        self.assertIn(b"unavailable", self.post(c, "/vote/1", choice="Abstain").data)
        self.post(self.chair, "/close/1")
        self.post(self.chair, "/member/2", action="present")
        self.start("Procedural")
        self.post(c, "/vote/2", choice="Abstain")
        self.assertEqual(self.row("SELECT count(choice) FROM seat_vote")[0], 0)
        self.post(self.chair, "/close/2")
        self.start()
        self.post(c, "/vote/3", choice="Abstain")
        self.assertIn(b"No decision", self.post(self.chair, "/close/3").data)

    def test_single_ballot_history_and_late_vote(self):
        c = self.delegate()
        self.start()
        self.post(c, "/vote/1", choice="For")
        self.post(c, "/vote/1", choice="Against")
        self.assertNotIn(b"Clean water", self.chair.get("/records.csv").data)
        self.post(self.chair, "/close/1")
        self.assertIn(b"has closed", self.post(c, "/vote/1", choice="Against").data)
        self.post(self.chair, "/member/2", action="remove")
        self.assertIn(b",1,1,1,1,0,0,Passed", self.chair.get("/records.csv").data)
        self.assertEqual(c.get("/room/floor").status_code, 302)

    def test_concurrent_ballots(self):
        c = self.delegate()
        self.start()
        second = self.new()
        self.post(
            second, "/access/login", name="Mina", code=self.code, password=self.password
        )
        with ThreadPoolExecutor(2) as pool:
            futures = [
                pool.submit(self.post, client, "/vote/1", choice=v)
                for client, v in ((c, "For"), (second, "Against"))
            ]
            pages = [f.result().data for f in futures]
            self.assertEqual(
                sum(b"Ballot recorded. Your vote is final." in page for page in pages),
                1,
            )
            self.assertEqual(
                sum(
                    b"Vote already recorded or option unavailable." in page
                    for page in pages
                ),
                1,
            )
        self.assertEqual(self.row("SELECT count(choice) FROM seat_vote")[0], 1)

    def test_quorum_and_invalid_choices(self):
        c = self.delegate(status="absent")
        self.assertIn(b"Mark at least", self.start().data)
        self.post(self.chair, "/member/2", action="present")
        self.start()
        self.assertEqual(self.post(c, "/vote/1", choice="bad").status_code, 400)
        self.assertIn(b"No quorum", self.post(self.chair, "/close/1").data)

    def test_csv_and_html(self):
        self.delegate()
        self.assertIn(b"&lt;svg&gt;", self.start(title="=<svg>").data)
        self.post(self.chair, "/close/1")
        self.assertIn(b"'=<svg>", self.chair.get("/records.csv").data)

    def test_normal_mode_disables_demo(self):
        self.assertEqual(self.post(self.new(), "/access/demo-chair").status_code, 404)

    def test_database_survives_restart(self):
        self.delegate()
        self.start()
        self.app = create_app(self.temp.name)
        anon = self.new()
        self.assertIn(
            b"Clean water",
            self.post(
                anon,
                "/access/login",
                name="Chair",
                password=self.password,
                code=self.code,
            ).data,
        )


if __name__ == "__main__":
    unittest.main()
