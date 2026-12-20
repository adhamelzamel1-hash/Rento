"""Tenant discounts lower what is owed (opening first, then oldest installments) without cash."""
import os
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rento_core as core


class TenantDiscountTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        core.DB = os.path.join(self.tmp.name, "test.db")
        core.CURRENT_LANG = "ar"
        core.init_db()
        self.prop = core.ex("INSERT INTO properties(name,created_at) VALUES(?,?)", ("Tower", core.now()))
        self.unit = core.ex("INSERT INTO units(property_id,unit_no) VALUES(?,?)", (self.prop, "101"))
        self.today = date.today().isoformat()

    def tearDown(self):
        self.tmp.cleanup()

    def make_tenant(self, name, opening, rent=27000, cycle="نصف سنوي"):
        tid = core.ex("INSERT INTO tenants(name,opening_balance) VALUES(?,?)", (name, opening))
        cid = core.ex(
            "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,cycle,"
            "due_timing,status,vat_inclusive,apply_vat,contract_type,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (f"C-{tid}", self.unit, tid, "2025-01-01", "2025-12-31", rent, cycle,
             "بداية الفترة", "نشط", "غير شامل", "لا", "إيراد", core.now()))
        core.regenerate_installments(cid)
        return tid, cid

    def pay(self, cid, amount, **kw):
        core.save_payment_record(
            {"contract_id": cid, "amount": str(amount), "pay_date": self.today,
             "due_date": kw.get("due_date", ""), "method": "نقدي", "receipt_no": "R", "notes": ""},
            None, **{k: v for k, v in kw.items() if k != "due_date"})

    def discount(self, cid, amount, **kw):
        return core.save_discount_record(
            {"contract_id": cid, "amount": str(amount), "discount_date": kw.get("discount_date", self.today),
             "due_date": kw.get("due_date", ""), "reason": kw.get("reason", "تسوية"), "notes": ""},
            None, **{k: v for k, v in kw.items() if k not in ("discount_date", "due_date", "reason")})

    def rows(self, tid):
        return [r for r in core.collection_overview(None)["rows"] if r["tenant_id"] == tid]

    def test_discount_on_opening_keeps_installments_blocked_until_settled(self):
        tid, cid = self.make_tenant("A", 5000)
        opening = next(r for r in self.rows(tid) if r["kind"] == "opening")
        did = self.discount(cid, "2000", installment_seq="opening",
                            expected_remaining=str(opening["remaining"]))
        self.assertTrue(did)
        rows = self.rows(tid)
        opening = [r for r in rows if r["kind"] == "opening"]
        self.assertEqual(opening[0]["remaining"], Decimal("3000.00"))
        self.assertTrue(opening[0]["can_collect"])
        insts = [r for r in rows if r["kind"] == "installment"]
        self.assertFalse(any(r["can_collect"] for r in insts))
        self.assertTrue(all(r["opening_first"] for r in insts))
        self.assertEqual(core.tenant_account(tid)["opening_overdue"], Decimal("3000.00"))
        # Installment discount refused while the opening is open.
        first = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 1)
        with self.assertRaises(ValueError) as ctx:
            self.discount(cid, "500", due_date=first["due_date"], installment_seq=1,
                          expected_remaining=str(first["remaining"]))
        self.assertEqual(str(ctx.exception), core.t("collect_opening_first"))
        # Discount bigger than the opening left is refused, and stale expected is refused.
        with self.assertRaises(ValueError) as ctx:
            self.discount(cid, "3500", installment_seq="opening", expected_remaining="3000.00")
        self.assertEqual(str(ctx.exception), core.t("opening_balance_stale"))
        with self.assertRaises(ValueError):
            self.discount(cid, "1000", installment_seq="opening", expected_remaining="5000.00")
        # Settle the rest of the opening by discount: installments become collectable, untouched.
        self.discount(cid, "3000", installment_seq="opening", expected_remaining="3000.00")
        rows = self.rows(tid)
        self.assertFalse([r for r in rows if r["kind"] == "opening"])
        insts = sorted((r for r in rows if r["kind"] == "installment"), key=lambda r: r["seq"])
        self.assertEqual([r["remaining"] for r in insts], [Decimal("13500.00"), Decimal("13500.00")])
        self.assertEqual([r["discount"] for r in insts], [Decimal("0.00"), Decimal("0.00")])
        self.assertTrue(insts[0]["can_collect"])
        self.assertFalse(any(r["opening_first"] for r in insts))

    def test_installment_discount_oldest_first_and_amount_checks(self):
        tid, cid = self.make_tenant("B", 0)
        first = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 1)
        second = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 2)
        # Too much: refused.
        with self.assertRaises(ValueError) as ctx:
            self.discount(cid, "14000", due_date=first["due_date"], installment_seq=1,
                          expected_remaining=str(first["remaining"]))
        self.assertEqual(str(ctx.exception), core.t("discount_exceeds_remaining"))
        # Stale expected balance: refused.
        with self.assertRaises(ValueError) as ctx:
            self.discount(cid, "1000", due_date=first["due_date"], installment_seq=1,
                          expected_remaining="99999")
        self.assertEqual(str(ctx.exception), core.t("discount_stale"))
        # Not the oldest open installment: refused.
        with self.assertRaises(ValueError):
            self.discount(cid, "1000", due_date=second["due_date"], installment_seq=2,
                          expected_remaining=str(second["remaining"]))
        # Zero or negative: refused.
        with self.assertRaises(ValueError) as ctx:
            self.discount(cid, "0", due_date=first["due_date"], installment_seq=1,
                          expected_remaining=str(first["remaining"]))
        self.assertEqual(str(ctx.exception), core.t("discount_positive"))
        # 13,500 clears installment 1 fully; the next discount goes to installment 2.
        self.discount(cid, "13500", due_date=first["due_date"], installment_seq=1,
                      expected_remaining=str(first["remaining"]))
        insts = core.all_installment_rows(contract_id=cid)
        self.assertEqual(insts[0]["status"], "paid")
        self.assertEqual(insts[0]["discount"], Decimal("13500.00"))
        self.assertEqual(insts[0]["paid"], Decimal("0.00"))
        self.assertEqual(insts[1]["remaining"], Decimal("13500.00"))
        self.discount(cid, "1500", due_date=second["due_date"], installment_seq=2,
                      expected_remaining=str(second["remaining"]))
        insts = core.all_installment_rows(contract_id=cid)
        self.assertEqual(insts[1]["discount"], Decimal("1500.00"))
        self.assertEqual(insts[1]["remaining"], Decimal("12000.00"))
        bal = core.contract_balances()[cid]
        self.assertEqual(bal["paid"], Decimal("0.00"))
        self.assertEqual(bal["discount"], Decimal("15000.00"))
        self.assertEqual(bal["remaining"], Decimal("12000.00"))
        self.assertEqual(bal["overdue"], Decimal("12000.00"))
        acc = core.tenant_account(tid)
        self.assertEqual(acc["balance"]["paid"], Decimal("0.00"))
        self.assertEqual(acc["balance"]["discount"], Decimal("15000.00"))
        self.assertEqual(acc["balance"]["remaining"], Decimal("12000.00"))
        self.assertEqual(len(acc["discounts"]), 2)
        self.assertEqual(acc["discounts"][0]["amount"], Decimal("13500.00"))
        self.assertEqual(acc["discounts"][0]["reason"], "تسوية")
        # Only the second installment is left, and it is the collectable one.
        rows = [r for r in self.rows(tid)]
        self.assertEqual([r["seq"] for r in rows], [2])
        self.assertTrue(rows[0]["can_collect"])

    def test_combined_payment_and_discount(self):
        tid, cid = self.make_tenant("C", 0)
        first = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 1)
        with self.assertRaises(ValueError) as ctx:
            self.pay(cid, "13000", due_date=first["due_date"], installment_seq=1,
                     expected_remaining=str(first["remaining"]), discount="1000")
        self.assertEqual(str(ctx.exception), core.t("payment_discount_exceeds"))
        self.pay(cid, "10000", due_date=first["due_date"], installment_seq=1,
                 expected_remaining=str(first["remaining"]), discount="2000",
                 discount_reason="خصم عقد")
        insts = core.all_installment_rows(contract_id=cid)
        self.assertEqual(insts[0]["paid"], Decimal("10000.00"))
        self.assertEqual(insts[0]["discount"], Decimal("2000.00"))
        self.assertEqual(insts[0]["remaining"], Decimal("1500.00"))
        self.assertEqual(insts[0]["status"], "overdue")
        self.assertEqual(insts[1]["remaining"], Decimal("13500.00"))
        # Cash totals only see the cash payment; discounts are reported separately.
        tot = core.financial_totals(None)
        self.assertEqual(tot["cash_in"], Decimal("10000.00"))
        self.assertEqual(tot["discounts"], Decimal("2000.00"))
        life = core.lifetime_totals()
        uid = core.q1("SELECT uid FROM contracts WHERE id=?", (cid,))["uid"]
        self.assertEqual(life[uid][1], Decimal("12000.00"))
        self.assertEqual(life[uid][2], Decimal("15000.00"))
        rep = core.scoped_report("tenant", tid, None)
        self.assertEqual(rep["discount"], Decimal("2000.00"))
        self.assertEqual(rep["paid"], Decimal("10000.00"))
        self.assertEqual(rep["remaining"], Decimal("15000.00"))
        self.assertEqual(len(rep["discounts"]), 1)

    def test_discount_plus_cash_on_opening(self):
        tid, cid = self.make_tenant("D", 5000)
        opening = next(r for r in self.rows(tid) if r["kind"] == "opening")
        with self.assertRaises(ValueError) as ctx:
            self.pay(cid, "4000", installment_seq="opening",
                     expected_remaining=str(opening["remaining"]), discount="2000")
        self.assertEqual(str(ctx.exception), core.t("opening_balance_stale"))
        self.pay(cid, "4000", installment_seq="opening",
                 expected_remaining=str(opening["remaining"]), discount="1000")
        rows = self.rows(tid)
        self.assertFalse([r for r in rows if r["kind"] == "opening"])
        insts = sorted((r for r in rows if r["kind"] == "installment"), key=lambda r: r["seq"])
        self.assertEqual([r["remaining"] for r in insts], [Decimal("13500.00"), Decimal("13500.00")])
        self.assertEqual(core.standing_overdue(), Decimal("0.00"))
        self.assertEqual(core.financial_totals(None)["cash_in"], Decimal("4000.00"))
        self.assertEqual(core.financial_totals(None)["discounts"], Decimal("1000.00"))

    def test_void_discount_restores_remaining(self):
        tid, cid = self.make_tenant("E", 0)
        first = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 1)
        did = self.discount(cid, "5000", due_date=first["due_date"], installment_seq=1,
                            expected_remaining=str(first["remaining"]))
        self.assertEqual(core.all_installment_rows(contract_id=cid)[0]["remaining"], Decimal("8500.00"))
        with self.assertRaises(ValueError):
            core.void_discount_record(did, "", None)
        with self.assertRaises(ValueError):
            core.void_discount_record(did, "   ", None)
        core.void_discount_record(did, "خطأ إدخال", None)
        insts = core.all_installment_rows(contract_id=cid)
        self.assertEqual(insts[0]["remaining"], Decimal("13500.00"))
        self.assertEqual(insts[0]["discount"], Decimal("0.00"))

        acc = core.tenant_account(tid)
        self.assertEqual(acc["balance"]["discount"], Decimal("0.00"))
        self.assertEqual(acc["balance"]["remaining"], Decimal("27000.00"))
        self.assertTrue(acc["discounts"][0]["voided"])
        self.assertEqual(acc["discounts"][0]["void_reason"], "خطأ إدخال")
        with self.assertRaises(ValueError) as ctx:
            core.void_discount_record(did, "مرة أخرى", None)
        self.assertEqual(str(ctx.exception), core.t("voided_no_edit"))

    def test_discount_does_not_change_other_tenants_and_opening_totals(self):
        tid_a, cid_a = self.make_tenant("F", 10000)
        tid_b, cid_b = self.make_tenant("G", 0)
        before = core.collection_overview(None)["overdue_total"]
        opening = next(r for r in self.rows(tid_a) if r["kind"] == "opening")
        self.discount(cid_a, "4000", installment_seq="opening",
                      expected_remaining=str(opening["remaining"]))
        ov = core.collection_overview(None)
        self.assertEqual(ov["overdue_total"], before - Decimal("4000.00"))
        self.assertEqual(ov["overdue_total"], ov["overdue_sum"])
        self.assertEqual(ov["opening_total"], Decimal("6000.00"))
        self.assertEqual(core.tenant_account(tid_b)["balance"]["remaining"], Decimal("27000.00"))

    def test_discounts_sync_export_and_apply(self):
        tid, cid = self.make_tenant("H", 5000)
        opening = next(r for r in self.rows(tid) if r["kind"] == "opening")
        self.discount(cid, "2000", installment_seq="opening",
                      expected_remaining=str(opening["remaining"]))
        records = core.sync_export()
        disc = [r for r in records if r["tbl"] == "discounts" and not r["deleted"]]
        self.assertEqual(len(disc), 1)
        self.assertEqual(disc[0]["data"]["amount"], 2000.0)
        self.assertEqual(disc[0]["data"]["reason"], "تسوية")
        self.assertTrue(disc[0]["data"].get("contract_uid"))
        # Apply the same export into a fresh database.
        other = tempfile.TemporaryDirectory()
        try:
            core.DB = os.path.join(other.name, "other.db")
            core.init_db()
            core.sync_apply_records(records)
            rows = core.all_installment_rows()
            # Opening 5000 - discount 2000 = 3000 still unpaid, installments untouched.
            self.assertEqual(sum(r["remaining"] for r in rows), Decimal("27000.00"))
            self.assertEqual(core.standing_overdue(), Decimal("3000.00"))
            self.assertEqual(core.financial_totals(None)["discounts"], Decimal("2000.00"))
        finally:
            other.cleanup()

    def test_fiscal_year_overview_and_overdue_include_discounts(self):
        tid, cid = self.make_tenant("F", 5000)
        core.ex("INSERT INTO fiscal_years(year,start_date,end_date,created_at) VALUES(?,?,?,?)",
                (2026, "2026-01-01", "2026-12-31", core.now()))
        core.ex("INSERT OR REPLACE INTO settings(key,value) VALUES('active_year','2026')")
        self.assertEqual(core.get_active_year(), 2026)
        ov = core.collection_overview(2026)
        self.assertEqual(ov["overdue_total"], Decimal("27000.00"))
        self.assertEqual(core.year_overdue_total(2026), Decimal("27000.00"))
        self.assertEqual(ov["overdue_total"], ov["overdue_sum"])
        opening = next(r for r in self.rows(tid) if r["kind"] == "opening")
        self.discount(cid, "2000", installment_seq="opening",
                      expected_remaining=str(opening["remaining"]))
        ov = core.collection_overview(2026)
        self.assertEqual(ov["overdue_total"], Decimal("25000.00"))
        self.assertEqual(core.year_overdue_total(2026), Decimal("25000.00"))
        self.assertEqual(ov["overdue_total"], ov["overdue_sum"])


if __name__ == "__main__":
    unittest.main()
