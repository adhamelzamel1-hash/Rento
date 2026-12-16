"""Batch 4.1.1: follow-up notes, aging buckets, opening balances import, backups."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "mobile"))
import rento_core as core


def _make_contract(start, end, rent=32000, cycle="نصف سنوي", no="1000"):
    return core.ex(
        "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,cycle,"
        "due_timing,status,vat_inclusive,apply_vat,contract_type,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (no, _make_contract.unit, _make_contract.tenant, start.isoformat(), end.isoformat(),
         rent, cycle, "بداية الفترة", "نشط", "غير شامل", "لا", "إيراد", core.now()))


class Batch411Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        core.DB = os.path.join(self.tmp.name, "test.db")
        core.CURRENT_LANG = "ar"
        core.init_db()
        global _make_contract
        self.prop = core.ex(
            "INSERT INTO properties(name,created_at) VALUES(?,?)", ("Tower", core.now()))
        self.unit = core.ex(
            "INSERT INTO units(property_id,unit_no) VALUES(?,?)", (self.prop, "101"))
        self.tenant = core.ex("INSERT INTO tenants(name) VALUES(?)", ("Ehab",))
        _make_contract.unit = self.unit
        _make_contract.tenant = self.tenant
        self.today = date.today()

    def tearDown(self):
        self.tmp.cleanup()

    # ---------- follow-up
    def test_followup_saved_on_rows_and_reminder_count(self):
        start = date(self.today.year, 1, 1)
        end = date(self.today.year, 12, 31)
        cid = _make_contract(start, end)
        core.regenerate_installments(cid)
        promise = (self.today + timedelta(days=5)).isoformat()
        saved = core.save_followup(cid, "  called twice  ", promise, True, None)
        self.assertEqual(saved["note"], "called twice")
        self.assertEqual(saved["promise_date"], promise)
        self.assertEqual(saved["reminder_count"], 1)
        self.assertTrue(saved["last_contacted_at"])
        again = core.save_followup(cid, "called twice", promise, True, None)
        self.assertEqual(again["reminder_count"], 2)
        rows = [r for r in core.collection_overview(None)["rows"] if r["contract_id"] == cid]
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["property_id"], self.prop)
            self.assertEqual(row["followup"]["note"], "called twice")
            self.assertEqual(row["followup"]["promise_date"], promise)

    def test_followup_rejects_bad_date(self):
        start = date(self.today.year, 1, 1)
        end = date(self.today.year, 12, 31)
        cid = _make_contract(start, end)
        core.regenerate_installments(cid)
        with self.assertRaises(ValueError):
            core.save_followup(cid, "x", "not-a-date", False, None)
        with self.assertRaises(ValueError):
            core.save_followup(99999, "x", "", False, None)

    # ---------- aging
    def test_aging_buckets_match_days_late(self):
        offsets = {20: "1_30", 45: "31_60", 75: "61_90", 120: "90_plus"}
        for days, bucket in offsets.items():
            start = self.today - timedelta(days=days)
            end = self.today + timedelta(days=30)
            cid = _make_contract(start, end, rent=1200, cycle="شهري", no=f"C{days}")
            core.regenerate_installments(cid)
            report = core.aging_report(None)
            rows = [r for r in report["rows"] if r["contract_id"] == cid and r["seq"] == 1]
            self.assertEqual(len(rows), 1, days)
            self.assertEqual(rows[0]["bucket"], bucket, days)
            self.assertEqual(rows[0]["bucket_label"], core.t(f"aging_{bucket}"))
        report = core.aging_report(None)
        self.assertEqual(len(report["buckets"]), 4)
        self.assertEqual(sum(b["count"] for b in report["buckets"]), report["count"])
        self.assertEqual(sum((b["amount"] for b in report["buckets"]), Decimal("0")), report["total"])
        self.assertEqual(report["as_of"], self.today.isoformat())

    def test_aging_xlsx_export(self):
        start = self.today - timedelta(days=20)
        cid = _make_contract(start, self.today + timedelta(days=30), rent=1200, cycle="شهري")
        core.regenerate_installments(cid)
        import export as mobile_export
        path, name = mobile_export.aging_xlsx(self.tmp.name, None)
        self.assertTrue(os.path.exists(path))
        self.assertTrue(name.endswith(".xlsx"))
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
        self.assertIn("Ehab", xml)

    # ---------- opening balances import
    def test_opening_balance_preview_and_apply(self):
        headers = ["اسم المستأجر", "الرصيد الافتتاحي"]
        preview = core.import_preview("opening_balances", headers, [["Ehab", "1500"]])
        self.assertEqual(preview["missing"], [])
        self.assertEqual(preview["row_count"], 1)
        self.assertIn("tenant", preview["mapped"])
        self.assertIn("opening_balance", preview["mapped"])
        missing = core.import_preview("opening_balances", ["اسم المستأجر"], [["Ehab"]])
        self.assertIn("opening_balance", missing["missing"])
        result = core.import_dataset("opening_balances", headers, [["Ehab", "1500"]], None)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["failed"], 0)
        bal = core.q1("SELECT opening_balance FROM tenants WHERE id=?", (self.tenant,))["opening_balance"]
        self.assertAlmostEqual(float(bal), 1500.0)

    # ---------- backups
    def test_daily_auto_backup_and_restore_with_safety_copy(self):
        core.ex("INSERT INTO properties(name,created_at) VALUES(?,?)", ("Original", core.now()))
        first = core.auto_backup()
        self.assertTrue(first and os.path.exists(first))
        self.assertIsNone(core.auto_backup(), "second call same day must be skipped")
        backups = core.list_backups()
        self.assertTrue(any(b["name"] == os.path.basename(first) for b in backups))
        core.ex("INSERT INTO properties(name,created_at) VALUES(?,?)", ("Later", core.now()))
        result = core.restore_backup(os.path.basename(first), None)
        self.assertEqual(result["restored"], os.path.basename(first))
        self.assertTrue(result["safety"].startswith("rpms_pre_restore_"))
        self.assertTrue(os.path.exists(os.path.join(core.backups_dir(), result["safety"])))
        names = [r["name"] for r in core.q("SELECT name FROM properties")]
        self.assertIn("Original", names)
        self.assertNotIn("Later", names)
        kinds = {b["name"]: b["kind"] for b in core.list_backups()}
        self.assertEqual(kinds[result["safety"]], "pre_restore")

    def test_restore_rejects_invalid_and_missing(self):
        bad = os.path.join(self.tmp.name, "bad.db")
        with open(bad, "wb") as fh:
            fh.write(b"not a database" * 200)
        with self.assertRaises(ValueError):
            core.restore_backup(bad, None)
        with self.assertRaises(ValueError):
            core.restore_backup("missing_backup.db", None)


if __name__ == "__main__":
    unittest.main()
