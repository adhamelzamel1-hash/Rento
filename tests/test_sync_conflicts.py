"""Sync conflict handling: deletes vs edits, dirty overwrites, push/pull.

Run: python3 -m unittest discover -s tests -v
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rento_core as core

T = lambda s: core.parse_ts(f"2026-01-{s}T00:00:00Z")  # noqa: E731


class DecideTest(unittest.TestCase):
    def test_delete_older_than_local_edit_keeps_local(self):
        self.assertEqual(core.sync_decide_delete(T("03"), T("02"), T("01")), "keep_local")

    def test_delete_newer_than_clean_local_applies(self):
        self.assertEqual(core.sync_decide_delete(T("02"), T("03"), T("02")), "apply")

    def test_delete_over_dirty_local_is_conflict(self):
        self.assertEqual(core.sync_decide_delete(T("02"), T("03"), T("01")), "apply_conflict")

    def test_delete_without_timestamp_never_applies(self):
        self.assertEqual(core.sync_decide_delete(T("02"), None, T("01")), "skip")

    def test_live_remote_newer_over_dirty_is_conflict(self):
        self.assertEqual(core.sync_decide_live(T("02"), T("03"), T("01")), "apply_conflict")

    def test_live_remote_newer_over_clean_applies(self):
        self.assertEqual(core.sync_decide_live(T("02"), T("03"), T("02")), "apply")

    def test_live_local_newer_or_equal_skips(self):
        self.assertEqual(core.sync_decide_live(T("03"), T("02"), T("01")), "skip")
        self.assertEqual(core.sync_decide_live(T("02"), T("02"), T("01")), "skip")

    def test_never_pushed_local_counts_as_dirty(self):
        self.assertEqual(core.sync_decide_live(T("02"), T("03"), None), "apply_conflict")


class FilterPushTest(unittest.TestCase):
    def test_only_strictly_newer_than_server_is_pushed(self):
        records = [
            {"tbl": "properties", "uid": "a", "updated_at": "2026-01-03T00:00:00Z"},
            {"tbl": "properties", "uid": "b", "updated_at": "2026-01-01T00:00:00Z"},
            {"tbl": "properties", "uid": "c", "updated_at": "2026-01-02T00:00:00Z"},
            {"tbl": "tenants", "uid": "d", "updated_at": "2026-01-01T00:00:00Z"},
        ]
        versions = {("properties", "a"): T("02"), ("properties", "b"): T("02"),
                    ("properties", "c"): T("02")}
        to_push, skipped = core.sync_filter_push(records, versions)
        self.assertEqual([r["uid"] for r in to_push], ["a", "d"])
        self.assertEqual(skipped, 2)


class PullSinceTest(unittest.TestCase):
    def test_no_watermark_means_full_pull(self):
        self.assertIsNone(core.sync_pull_since("", ""))

    def test_recent_full_pull_uses_watermark_minus_overlap(self):
        now = datetime(2026, 1, 10, tzinfo=timezone.utc)
        since = core.sync_pull_since("2026-01-09T00:00:00Z", "2026-01-09T00:00:00Z", now)
        self.assertEqual(since, "2026-01-07T00:00:00.000Z")

    def test_stale_full_pull_forces_full(self):
        now = datetime(2026, 1, 20, tzinfo=timezone.utc)
        self.assertIsNone(core.sync_pull_since(
            "2026-01-19T00:00:00Z", "2026-01-09T00:00:00Z", now))


class DbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        core.DB = os.path.join(self.tmp, "test.db")
        core.init_db()
        core.setting_set("sync_last_push", "2026-01-01T00:00:00Z")

    def add_property(self, uid="u1", name="Local", updated="2026-01-03T00:00:00Z"):
        con = sqlite3.connect(core.DB)
        con.execute("INSERT INTO properties(name, uid, updated_at) VALUES(?,?,?)",
                    (name, uid, updated))
        con.commit(); con.close()

    def property_name(self, uid="u1"):
        row = core.q1("SELECT name FROM properties WHERE uid=?", (uid,))
        return row["name"] if row else None

    def conflicts(self):
        return core.q("SELECT * FROM sync_conflicts ORDER BY id")

    def test_old_delete_does_not_erase_newer_local_edit(self):
        self.add_property()
        stats = core.sync_apply_records([{
            "tbl": "properties", "uid": "u1", "data": {},
            "updated_at": "2026-01-02T00:00:00Z", "deleted": True}])
        self.assertEqual(self.property_name(), "Local")
        self.assertEqual(stats["deleted"], 0)
        self.assertEqual(stats["resurrect"], [("properties", "u1")])
        self.assertEqual(stats["conflicts"], 1)
        self.assertEqual(self.conflicts()[0]["reason"], "delete_vs_edit")
        # Resurrected record is force-collected for push even though its
        # timestamp predates a later last-push watermark.
        outgoing = core.sync_collect_push("2026-01-10T00:00:00Z", force=stats["resurrect"])
        self.assertIn("u1", [r["uid"] for r in outgoing if not r["deleted"]])

    def test_newer_delete_over_dirty_edit_backs_it_up(self):
        self.add_property()
        stats = core.sync_apply_records([{
            "tbl": "properties", "uid": "u1", "data": {},
            "updated_at": "2026-01-04T00:00:00Z", "deleted": True}])
        self.assertIsNone(self.property_name())
        self.assertEqual(stats["deleted"], 1)
        self.assertEqual(stats["conflicts"], 1)
        backup = self.conflicts()[0]
        self.assertEqual(backup["reason"], "delete_over_dirty")
        self.assertEqual(json.loads(backup["local_data"])["name"], "Local")

    def test_remote_overwrite_of_dirty_edit_backs_it_up_once(self):
        self.add_property()
        rec = {"tbl": "properties", "uid": "u1",
               "data": {"name": "Remote"}, "updated_at": "2026-01-04T00:00:00Z",
               "deleted": False}
        stats = core.sync_apply_records([rec])
        self.assertEqual(self.property_name(), "Remote")
        self.assertEqual((stats["applied"], stats["overwritten"], stats["conflicts"]), (1, 1, 1))
        self.assertEqual(json.loads(self.conflicts()[0]["local_data"])["name"], "Local")
        # Re-pulling the same record (overlap window) is a no-op.
        stats = core.sync_apply_records([rec])
        self.assertEqual((stats["applied"], stats["conflicts"]), (0, 0))
        self.assertEqual(len(self.conflicts()), 1)

    def test_clean_overwrite_and_local_newer_have_no_conflict(self):
        self.add_property(updated="2026-01-01T00:00:00Z")
        stats = core.sync_apply_records([{
            "tbl": "properties", "uid": "u1", "data": {"name": "Remote"},
            "updated_at": "2026-01-02T00:00:00Z", "deleted": False}])
        self.assertEqual((stats["applied"], stats["conflicts"]), (1, 0))
        stats = core.sync_apply_records([{
            "tbl": "properties", "uid": "u1", "data": {"name": "Older"},
            "updated_at": "2026-01-01T12:00:00Z", "deleted": False}])
        self.assertEqual((stats["applied"], stats["conflicts"]), (0, 0))
        self.assertEqual(self.property_name(), "Remote")

    def test_incremental_pull_and_watermark_not_advanced_on_skip(self):
        now = core.utc_now()
        core.setting_set("sync_pull_watermark", now)
        core.setting_set("sync_last_full_pull", now)
        seen = {}

        class Client:
            def pull(self, token, since=None):
                seen["since"] = since
                # Unit whose parent property does not exist locally: skipped.
                return [{"tbl": "units", "uid": "unit1",
                         "data": {"unit_no": "1", "property_uid": "missing"},
                         "updated_at": now, "deleted": False}]

            def push(self, token, records):
                return len(records), 0

        result = core.cloud_sync_with_token(Client(), "tok")
        self.assertIsNotNone(seen["since"])
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(core.setting_get("sync_pull_watermark"), now)


class SchemaUpgradeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        core.DB = os.path.join(self.tmp.name, "test.db")
        core.CURRENT_LANG = "ar"
        core.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_marker_clears_watermarks_once(self):
        core.setting_set("sync_pull_watermark", "2026-01-10T00:00:00.000Z")
        core.setting_set("sync_last_full_pull", "2026-01-10T00:00:00.000Z")
        core.setting_set("sync_last_push", "2026-01-10T00:00:00.000Z")
        core.ex("DELETE FROM settings WHERE key='sync_schema_tables'")
        core.ensure_sync_schema()
        self.assertEqual(core.setting_get("sync_pull_watermark"), "")
        self.assertEqual(core.setting_get("sync_last_full_pull"), "")
        self.assertEqual(core.setting_get("sync_last_push"), "2026-01-10T00:00:00.000Z")
        self.assertEqual(core.setting_get("sync_schema_tables"), ",".join(core.SYNC_TABLES))
        core.setting_set("sync_pull_watermark", "2026-01-11T00:00:00.000Z")
        core.setting_set("sync_last_full_pull", "2026-01-11T00:00:00.000Z")
        core.ensure_sync_schema()
        self.assertEqual(core.setting_get("sync_pull_watermark"), "2026-01-11T00:00:00.000Z")
        self.assertEqual(core.setting_get("sync_last_full_pull"), "2026-01-11T00:00:00.000Z")

    def test_changed_table_set_clears_watermarks(self):
        core.setting_set("sync_pull_watermark", "2026-01-10T00:00:00.000Z")
        core.setting_set("sync_last_full_pull", "2026-01-10T00:00:00.000Z")
        core.setting_set("sync_schema_tables", "owners,properties")
        core.ensure_sync_schema()
        self.assertEqual(core.setting_get("sync_pull_watermark"), "")
        self.assertEqual(core.setting_get("sync_last_full_pull"), "")

    def test_upgrade_database_full_pulls_old_discounts(self):
        prop = core.ex("INSERT INTO properties(name,created_at) VALUES(?,?)", ("Tower", core.now()))
        unit = core.ex("INSERT INTO units(property_id,unit_no) VALUES(?,?)", (prop, "101"))
        tid = core.ex("INSERT INTO tenants(name,created_at) VALUES(?,?)", ("A", core.now()))
        cid = core.ex(
            "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,cycle,"
            "due_timing,status,vat_inclusive,apply_vat,contract_type,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("C-1", unit, tid, "2026-01-01", "2026-12-31", 1000, "شهري",
             "بداية الفترة", "نشط", "غير شامل", "لا", "إيراد", core.now()))
        contract_uid = core.q1("SELECT uid FROM contracts WHERE id=?", (cid,))["uid"]
        old = "2026-01-05T00:00:00.000Z"
        remote = [{"tbl": "discounts", "uid": "disc-old", "deleted": False,
                   "updated_at": old,
                   "data": {"amount": 3000, "discount_date": "2026-01-03",
                            "reason": "تسوية", "notes": "", "created_at": old,
                            "voided": 0, "void_reason": "", "voided_at": None,
                            "contract_uid": contract_uid}}]
        # Old build: watermark already past the discount, schema marker missing.
        core.setting_set("sync_pull_watermark", "2026-02-01T00:00:00.000Z")
        core.setting_set("sync_last_full_pull", core.utc_now())
        core.setting_set("sync_last_push", "2026-02-01T00:00:00.000Z")
        core.ex("DELETE FROM settings WHERE key='sync_schema_tables'")
        core.ensure_sync_schema()
        seen = {}

        class Client:
            def pull(self, token, since=None):
                seen["since"] = since
                return remote if since is None else []

            def push(self, token, records):
                return 0, 0

        core.cloud_sync_with_token(Client(), "tok")
        self.assertIsNone(seen["since"])
        self.assertEqual(core.tenant_account(tid)["discounts"][0]["amount"], core.D("3000.00"))
        self.assertEqual(core.setting_get("sync_pull_watermark"), old)


class CollectPushTest(unittest.TestCase):
    def test_live_and_tombstone_for_same_uid_deduped_to_newest(self):
        original = core.sync_export
        core.sync_export = lambda: [
            {"tbl": "fiscal_years", "uid": "2026", "data": {}, "deleted": True,
             "updated_at": "2026-01-02T00:00:00Z"},
            {"tbl": "fiscal_years", "uid": "2026", "data": {}, "deleted": False,
             "updated_at": "2026-01-03T00:00:00Z"},
        ]
        try:
            outgoing = core.sync_collect_push("")
        finally:
            core.sync_export = original
        self.assertEqual(len(outgoing), 1)
        self.assertFalse(outgoing[0]["deleted"])


class FakeClient(core.CloudClient):
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def _request(self, method, path, body=None, token=None, extra_headers=None):
        self.calls.append((method, path, body))
        return self.handler(method, path, body)


class PushTest(unittest.TestCase):
    RECORDS = [
        {"tbl": "properties", "uid": "a", "data": {}, "deleted": False,
         "updated_at": "2026-01-03T00:00:00Z"},
        {"tbl": "properties", "uid": "b", "data": {}, "deleted": False,
         "updated_at": "2026-01-01T00:00:00Z"},
    ]

    def test_rpc_push_reports_server_skips(self):
        client = FakeClient(lambda m, p, b: 1)
        self.assertEqual(client.push("tok", self.RECORDS), (1, 1))
        self.assertIn("/rpc/rento_sync_push", client.calls[0][1])

    def test_fallback_checks_server_versions_first(self):
        posted = []

        def handler(method, path, body):
            if "rpc" in path:
                raise core.CloudError("function not found", 404)
            if method == "GET":
                return [{"tbl": "properties", "uid": "a",
                         "updated_at": "2026-01-02T00:00:00Z"},
                        {"tbl": "properties", "uid": "b",
                         "updated_at": "2026-01-02T00:00:00Z"}]
            posted.extend(body)
            return None

        client = FakeClient(handler)
        self.assertEqual(client.push("tok", self.RECORDS), (1, 1))
        self.assertEqual([r["uid"] for r in posted], ["a"])


if __name__ == "__main__":
    unittest.main()
