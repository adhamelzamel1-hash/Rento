"""Owner payouts: statement math, period boundaries, duplicate guard, sync.

Run: python3 -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rento_core as core


class CalcTest(unittest.TestCase):
    def test_commission_and_deductions(self):
        calc = core.owner_payout_calc(10000, 10, 500)
        self.assertEqual(calc["commission"], Decimal("1000.00"))
        self.assertEqual(calc["net"], Decimal("8500.00"))

    def test_fractional_pct_rounds_half_up(self):
        calc = core.owner_payout_calc("3333.33", "7.5")
        self.assertEqual(calc["commission"], Decimal("250.00"))
        self.assertEqual(calc["net"], Decimal("3083.33"))

    def test_pct_out_of_range(self):
        with self.assertRaises(ValueError):
            core.owner_payout_calc(1000, 101)
        with self.assertRaises(ValueError):
            core.owner_payout_calc(1000, -1)

    def test_period_validation(self):
        first, last = core._valid_period("2026-02")
        self.assertEqual((str(first), str(last)), ("2026-02-01", "2026-02-28"))
        for bad in ("2026-13", "2026/01", "Jan 2026", "", None):
            with self.assertRaises(ValueError):
                core._valid_period(bad)


class DbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        core.DB = os.path.join(self.tmp, "test.db")
        core.init_db()
        self.owner = core.save_owner(
            {"name": "Owner A", "phone": "0500000000", "commission_pct": 10})
        self.other = core.save_owner({"name": "Owner B", "commission_pct": 5})
        self.prop = core.ex(
            "INSERT INTO properties(name,owner_id,created_at) VALUES(?,?,?)",
            ("Tower", self.owner, core.now()))
        self.prop2 = core.ex(
            "INSERT INTO properties(name,owner_id,created_at) VALUES(?,?,?)",
            ("Villa", self.other, core.now()))
        self.unit = core.ex("INSERT INTO units(property_id,unit_no) VALUES(?,?)",
                            (self.prop, "101"))
        self.unit2 = core.ex("INSERT INTO units(property_id,unit_no) VALUES(?,?)",
                             (self.prop2, "1"))
        self.tenant = core.ex("INSERT INTO tenants(name) VALUES(?)", ("Tenant",))
        self.contract = self._contract("C-1", self.unit)
        self.contract2 = self._contract("C-2", self.unit2)
        self.expense = self._contract("C-3", self.unit, ctype="مصروف")

    def _contract(self, no, unit, ctype="إيراد"):
        return core.ex(
            "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,"
            "rent,cycle,status,contract_type,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (no, unit, self.tenant, "2026-01-01", "2026-12-31", 5000, "شهري",
             "نشط", ctype, core.now()))

    def _pay(self, contract, amount, pay_date, voided=0):
        return core.ex(
            "INSERT INTO payments(contract_id,amount,pay_date,method,voided,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (contract, amount, pay_date, "تحويل بنكي", voided, core.now()))

    def test_statement_counts_actual_collected_in_period_only(self):
        self._pay(self.contract, 5000, "2026-01-01")    # first day: in
        self._pay(self.contract, 2500, "2026-01-31")    # partial, last day: in
        self._pay(self.contract, 5000, "2025-12-31")    # before period: out
        self._pay(self.contract, 5000, "2026-02-01")    # after period: out
        self._pay(self.contract, 9999, "2026-01-15", voided=1)  # voided: out
        self._pay(self.expense, 700, "2026-01-10")      # expense contract: out
        self._pay(self.contract2, 4000, "2026-01-10")   # other owner: out
        stmt = core.owner_statement(self.owner, "2026-01")
        self.assertEqual(stmt["gross"], Decimal("7500.00"))
        self.assertEqual(stmt["commission"], Decimal("750.00"))
        self.assertEqual(stmt["net"], Decimal("6750.00"))
        self.assertEqual(len(stmt["payments"]), 2)
        self.assertEqual(stmt["by_property"][0]["collected"], Decimal("7500.00"))

    def test_record_payout_with_deduction_lines(self):
        self._pay(self.contract, 10000, "2026-01-10")
        pid = core.record_owner_payout(
            self.owner, "2026-01",
            deductions=[{"label": "صيانة", "amount": 300},
                        {"label": "رسوم", "amount": "200.50"},
                        {"label": "فارغ", "amount": 0}],
            method="شيك", reference="CHQ-1", pay_date="2026-02-02")
        row = core.q1("SELECT * FROM owner_payouts WHERE id=?", (pid,))
        self.assertEqual(Decimal(str(row["gross"])), Decimal("10000.0"))
        self.assertEqual(Decimal(str(row["commission"])), Decimal("1000.0"))
        self.assertEqual(Decimal(str(row["deductions"])), Decimal("500.5"))
        self.assertEqual(Decimal(str(row["net"])), Decimal("8500.0") - Decimal("0.5"))
        self.assertEqual(row["status"], "قيد الصرف")
        self.assertIn("صيانة", row["deduction_lines"])

    def test_duplicate_payout_blocked_unless_allowed(self):
        self._pay(self.contract, 10000, "2026-01-10")
        core.record_owner_payout(self.owner, "2026-01")
        with self.assertRaises(ValueError):
            core.record_owner_payout(self.owner, "2026-01")
        core.record_owner_payout(self.owner, "2026-01", allow_duplicate=True)
        self.assertEqual(len(core.owner_payouts_list(self.owner)), 2)
        # Different period is fine without the flag.
        core.record_owner_payout(self.owner, "2026-02")

    def test_negative_net_rejected(self):
        self._pay(self.contract, 1000, "2026-01-10")
        with self.assertRaises(ValueError):
            core.record_owner_payout(self.owner, "2026-01", deductions=5000)

    def test_delete_owner_guards(self):
        with self.assertRaises(ValueError):
            core.delete_owner(self.owner)  # has property
        free = core.save_owner({"name": "Free"})
        core.record_owner_payout(free, "2026-01")
        with self.assertRaises(ValueError):
            core.delete_owner(free)  # has payout
        empty = core.save_owner({"name": "Empty"})
        self.assertTrue(core.delete_owner(empty))

    def test_sync_export_includes_owners_and_payouts(self):
        self._pay(self.contract, 10000, "2026-01-10")
        core.record_owner_payout(self.owner, "2026-01")
        records = core.sync_export()
        tbls = {r["tbl"] for r in records}
        self.assertIn("owners", tbls)
        self.assertIn("owner_payouts", tbls)
        payout = next(r for r in records if r["tbl"] == "owner_payouts")
        self.assertTrue(payout["data"]["owner_uid"])
        prop = next(r for r in records
                    if r["tbl"] == "properties" and r["data"]["name"] == "Tower")
        self.assertEqual(prop["data"]["owner_uid"], payout["data"]["owner_uid"])

    def test_sync_apply_owner_and_payout_to_fresh_db(self):
        self._pay(self.contract, 10000, "2026-01-10")
        core.record_owner_payout(self.owner, "2026-01", deductions=100)
        records = [r for r in core.sync_export()
                   if r["tbl"] in ("owners", "properties", "owner_payouts")]
        core.DB = os.path.join(self.tmp, "fresh.db")
        core.init_db()
        stats = core.sync_apply_records(records)
        self.assertEqual(stats["skipped"], 0)
        owner = core.q1("SELECT * FROM owners WHERE name='Owner A'")
        self.assertIsNotNone(owner)
        payout = core.q1("SELECT * FROM owner_payouts WHERE owner_id=?", (owner["id"],))
        self.assertIsNotNone(payout)
        self.assertEqual(Decimal(str(payout["net"])), Decimal("8900.0"))
        prop = core.q1("SELECT owner_id FROM properties WHERE name='Tower'")
        self.assertEqual(prop["owner_id"], owner["id"])


if __name__ == "__main__":
    unittest.main()
