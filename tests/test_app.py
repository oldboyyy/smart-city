"""Regressions for local triage, migration and the operator workflow."""
import base64
import csv
import io
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from fastapi.testclient import TestClient
from PIL import Image

from app import app
from smartcity import storage
from smartcity.domain import priority_decision

FORM = {
    "district": "Әуезов",
    "address": "Оқу үлгісі, аялдама маңы",
    "description": "Аялдама жанында жолдың оң жақ жолағында терең шұңқыр пайда болды. Көліктер оны айналып өтіп жатыр.",
}
RID = "5957ff4a-7f96-4def-8bc4-f26b63d893ef"


def test_client(**kwargs):
    return TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), **kwargs)


class SmartCityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.db = Path(temporary) / "startup.sqlite3"
        cls.enterClassContext(patch.object(storage, "DB_PATH", cls.db))
        cls.enterClassContext(patch("app.dotenv_values", return_value={}))
        cls.client = cls.enterClassContext(test_client())

    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(storage, "DB_PATH", Path(temporary) / "test.sqlite3"))
        storage.initialize()
        app.state.operator_token = ""
        app.state.photo_config = None

    def submit(self, **fields):
        return self.client.post("/api/appeals", data={**FORM, **fields})

    def changes(self, item, **fields):
        return self.client.patch(f'/api/operator/appeals/{item["id"]}', json={
            "status": "active", "category": "road", "priority": "high", "version": item["version"], **fields,
        })

    def details(self, response):
        number = int(response.json()["number"].removeprefix("SC-"))
        return self.client.get(f"/api/operator/appeals/{number}").json()

    def test_triage_and_public_status(self):
        created = self.submit()
        self.assertEqual(created.status_code, 201)
        result = created.json()
        self.assertEqual((result["category"], result["priority"], result["status"]), ("road", "high", "new"))
        self.assertIsNotNone(result["priority_reason"])
        self.assertEqual([event["kind"] for event in result["history"]], ["created"])
        operator = self.details(created)
        self.assertEqual(self.changes(operator).status_code, 200)
        tracked = self.client.post("/api/appeals/track", json={"code": result["code"].upper()})
        self.assertEqual(tracked.headers["Cache-Control"], "no-store")
        self.assertEqual([event["status"] for event in tracked.json()["history"]], ["new", "active"])
        self.assertNotIn("address", tracked.json())
        self.assertNotIn("description", tracked.json())

    def test_russian_and_manual_queue(self):
        russian = self.submit(description="На перекрестке возле школы глубокая яма в асфальте, повреждено дорожное покрытие.")
        self.assertEqual(russian.json()["category"], "road")
        uncertain = self.submit(description="Осы маңдағы мәселені қарап шықсаңыздар екен.")
        self.assertEqual(uncertain.json()["status"], "review")
        queue = self.client.get("/api/operator/queue", params={"status": "review", "category": "unassigned"}).json()
        self.assertEqual(queue["total"], 1)
        self.assertIsNone(queue["rows"][0]["category"])
        item = self.details(uncertain)
        self.assertEqual(self.changes(item, category=None, priority=None).status_code, 422)
        self.assertEqual(self.changes(item, category="waste", priority="medium").status_code, 200)

    def test_stale_edit_and_unchanged_save(self):
        item = self.details(self.submit())
        unchanged = self.changes(item, status="new")
        self.assertEqual(unchanged.json()["version"], item["version"])
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda state: self.changes(item, status=state), ("active", "resolved")))
        self.assertEqual(sorted(response.status_code for response in results), [200, 409])
        latest = self.client.get(f'/api/operator/appeals/{item["id"]}').json()
        self.assertEqual(len(latest["history"]), 2)
        self.assertEqual(latest["version"], item["version"] + 1)

    def test_retry_is_idempotent_and_rejects_unrelated_request(self):
        with ThreadPoolExecutor(2) as pool:
            first, second = pool.map(lambda _: self.submit(request_key=RID).json(), range(2))
        self.assertEqual(first["code"], second["code"])
        self.assertNotEqual(first["already_received"], second["already_received"])
        self.assertEqual(self.submit(request_key=RID, address="Басқа оқу мекенжайы").status_code, 409)
        self.assertEqual(self.client.get("/api/operator/queue").json()["total"], 15)

    def test_queue_filter_paging_and_csv_privacy(self):
        self.submit(description="Жолда терең шұңқыр бар. ЖӨНДЕУ қажет.")
        page = self.client.get("/api/operator/queue", params={"page": 2}).json()
        self.assertEqual(len(page["rows"]), 5)
        self.assertEqual(page["page"], 2)
        self.assertEqual(page["total"], 15)
        params = {"district": "Әуезов", "query": "жөндеу", "priority": "high", "days": 7}
        filtered = self.client.get("/api/operator/queue", params=params).json()
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(filtered["districts"]["Әуезов"], 1)
        exported = self.client.get("/api/operator/export.csv", params=params)
        records = list(csv.reader(io.StringIO(exported.content.decode("utf-8-sig"))))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[1][1:5], ["Әуезов", "Жол жабыны", "Жоғары", "Жаңа"])
        self.assertNotIn("ЖӨНДЕУ", exported.text)
        self.assertNotIn(FORM["address"], exported.text)
        self.assertEqual(self.client.get("/api/operator/queue", params={"sort": "unknown"}).status_code, 422)

    def test_optional_access_code_and_local_origin(self):
        app.state.operator_token = "training-operator-code"
        self.assertEqual(self.client.get("/api/operator/queue").status_code, 401)
        self.assertEqual(self.client.get("/api/operator/queue", headers={
            "Authorization": "Bearer training-operator-code",
        }).status_code, 200)
        self.assertEqual(self.client.get("/api/operator/export.csv").status_code, 401)
        self.assertEqual(self.client.get("/.env").status_code, 404)
        self.assertEqual(self.client.get("/", headers={"Host": "nonlocal.invalid"}).status_code, 400)
        self.assertEqual(self.client.post("/api/appeals", data=FORM, headers={
            "Origin": "https://nonlocal.invalid",
        }).status_code, 403)
        with TestClient(app, base_url="http://localhost", client=("192.0.2.1", 50000)) as remote:
            self.assertEqual(remote.get("/api/operator/queue").status_code, 403)

    def test_photo_consent_and_provider_failure(self):
        app.state.photo_config = ("gemini", "test-key", "gemini-flash-latest")
        buffer = io.BytesIO()
        Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
        photo = {"photo": ("demo.png", buffer.getvalue(), "image/png")}
        with patch("smartcity.photos.request_json") as transport:
            transport.return_value = {"candidates": [{"content": {"parts": [{"text": "Шұңқыр көрінеді."}]}}]}
            skipped = self.client.post("/api/appeals", data={**FORM, "consent": "openai"}, files=photo)
            self.assertIn("жіберілген жоқ", skipped.json()["photo_note"])
            transport.assert_not_called()
            accepted = self.client.post("/api/appeals", data={**FORM, "consent": "gemini"}, files=photo)
            self.assertEqual(accepted.json()["photo_note"], "Шұңқыр көрінеді.")
            url, headers, body = transport.call_args.args
            self.assertTrue(url.endswith("gemini-flash-latest:generateContent"))
            self.assertEqual(headers["x-goog-api-key"], "test-key")
            payload = body["contents"][0]["parts"][1]["inline_data"]
            self.assertTrue(base64.b64decode(payload["data"]).startswith(b"\xff\xd8"))
            transport.side_effect = URLError("simulated offline")
            unavailable = self.client.post("/api/appeals", data={**FORM, "consent": "gemini"}, files=photo)
            self.assertEqual(unavailable.status_code, 201)
            self.assertIn("қолжетімсіз", unavailable.json()["photo_note"])

    def test_invalid_upload_and_payload_limit(self):
        invalid = self.client.post("/api/appeals", data=FORM, files={"photo": ("bad.png", b"invalid", "image/png")})
        self.assertEqual(invalid.status_code, 422)
        oversized = self.client.post("/api/appeals", content=b"x" * 6_000_000)
        self.assertEqual(oversized.status_code, 413)
        self.assertEqual(self.client.get("/api/operator/queue").json()["total"], 14)

    def test_legacy_database_migration_preserves_record(self):
        old = storage.DB_PATH.with_name("old.sqlite3")
        with sqlite3.connect(old) as database:
            database.execute("""
                CREATE TABLE appeals (
                   id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, district TEXT NOT NULL,
                   address TEXT NOT NULL, description TEXT NOT NULL, category TEXT, priority TEXT,
                   confidence REAL, status TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            database.execute("INSERT INTO appeals (id, code, district, address, description, category, priority, status) VALUES (?,?,?,?,?,?,?,?)",
                             (42, "aa123412341234aa", "Алмалы", "Оқу мекенжайы", "Тексеру", "road", "medium", "active"))
        with patch.object(storage, "DB_PATH", old):
            storage.initialize()
            storage.initialize()
            existing = self.client.get("/api/appeals/aa123412341234aa").json()
            self.assertEqual(existing["number"], "SC-042")
            self.assertEqual(existing["history"], [
                {"kind": "snapshot", "status": "active", "occurred_at": None},
            ])
            details = self.client.get("/api/operator/appeals/42").json()
            self.assertEqual(self.changes(details, status="resolved").status_code, 200)
            storage.initialize()
            existing = self.client.get("/api/appeals/aa123412341234aa").json()
            self.assertEqual([event["status"] for event in existing["history"]], ["active", "resolved"])

    def test_priority_negation_and_missing_service(self):
        self.assertEqual(priority_decision("Мүлдем су жоқ."), ("high", "outage"))
        self.assertEqual(priority_decision("Опасности нет, ремонт плановый."), ("low", "routine"))
        self.assertEqual(priority_decision("Қауіп жоқ, шамды ыңғайлы кезде ауыстырыңыз."), ("low", "routine"))


if __name__ == "__main__":
    unittest.main()
