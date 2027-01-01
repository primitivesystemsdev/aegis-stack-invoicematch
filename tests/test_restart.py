"""A real FastAPI router and SQLite queue, with the host's auth supplied here."""

import hashlib
import subprocess
import sys
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

TREE = Path(str(files("aegis_stack_invoicematch"))) / "templates" / "{{ project_slug }}"
URL = "/api/v1/invoicematch/reports/march"
BATCH = {"invoices": [50, 75], "payment": 125}


class InvoiceMatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(TREE / "app" / "services"))
        try:
            from invoicematch import binding
        finally:
            sys.path.pop(0)
        cls.binding = binding

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.queue = Path(directory.name) / "matches.sqlite"
        self.worker("init")

    def worker(self, command):
        result = subprocess.run(
            [
                sys.executable,
                "-EsB",
                "-m",
                "app.services.invoicematch",
                command,
                str(self.queue),
            ],
            cwd=TREE,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def client(self, user=7, *, auth=True, enabled=True):
        def require_admin():
            if user is None:
                raise HTTPException(status_code=403)
            return SimpleNamespace(id=user)

        settings = SimpleNamespace(AUTH_ENABLED=auth)
        app = FastAPI()
        app.include_router(
            self.binding.invoice_router(
                self.queue if enabled else None, require_admin, settings
            ),
            prefix="/api/v1/invoicematch",
        )
        return TestClient(app)

    def test_starter_bytes(self):
        service = TREE / "app" / "services" / "invoicematch"
        manifest = Path(__file__).with_name("starter.sha256")
        # Only the two Aegis naming exceptions differ from the upstream files.
        notes = {
            "jobs.py": b"  # noqa: N818 - Keep the starter exception name.",
            "routes.py": b"  # noqa: N815 - Keep the receipt JSON field.",
        }
        for line in manifest.read_text().splitlines():
            digest, name = line.split()
            with self.subTest(file=name):
                source = (service / name).read_bytes()
                if name in notes:
                    self.assertEqual(source.count(notes[name]), 1)
                    source = source.replace(notes[name], b"")
                actual = hashlib.sha256(source).hexdigest()
                self.assertEqual(actual, digest)

    def test_restart(self):
        with self.client() as client:
            response = client.post(URL, json=BATCH)
            self.assertEqual(response.status_code, 202)
            self.assertEqual(response.headers["location"], "./march")
        with self.client() as fresh:
            receipt = fresh.get(URL).json()
            self.assertEqual(receipt["state"], "pending")
        with self.client(8) as other:
            self.assertEqual(other.get(URL).status_code, 404)

        self.assertIn("Saved a result", self.worker("work"))
        with self.client() as fresh:
            result = fresh.get(URL)
            self.assertEqual(result.headers["cache-control"], "no-store")
            self.assertEqual(
                result.json(),
                {**receipt, "state": "succeeded", "result": {"minimumInvoices": 2}},
            )
            self.assertEqual(fresh.post(URL, json=BATCH).status_code, 200)
        self.assertIn("No pending jobs", self.worker("work"))

    def test_no_opt_in_or_no_admin(self):
        with self.client(enabled=False) as client:
            self.assertEqual(client.post(URL, json=BATCH).status_code, 404)
        for case in ({"user": None}, {"auth": False}, {"user": 0}):
            with self.subTest(case=case), self.client(**case) as client:
                self.assertEqual(client.post(URL, json=BATCH).status_code, 403)
                self.assertEqual(client.get(URL).status_code, 403)
        self.assertIn("No pending jobs", self.worker("work"))

    def test_only_reviewed_batch(self):
        with self.client() as client:
            changed = {**BATCH, "payment": 124}
            self.assertEqual(client.post(URL, json=changed).status_code, 403)
            self.assertEqual(client.post(URL + "2", json=BATCH).status_code, 403)
            with patch.object(self.binding, "MARCH_REVISION", "another"):
                self.assertEqual(client.post(URL, json=BATCH).status_code, 403)
            self.assertEqual(client.get(URL).status_code, 404)

    def test_missing_queue_stays_missing(self):
        self.queue = self.queue.with_name("absent.sqlite")
        with self.client() as client:
            self.assertEqual(client.get(URL).status_code, 503)
            self.assertEqual(client.post(URL, json=BATCH).status_code, 503)
        self.assertFalse(self.queue.exists())
