"""A positive tenant opening balance is settled before any installment."""
import os
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rento_core as core


class OpeningFirstTest(unittest.TestCase):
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

    def make_tenant(self, name, opening, rent=32000, cycle="نصف سنوي"):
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

    def rows(self, tid):
        return [r for r in core.collection_overview(None)["rows"] if r["tenant_id"] == tid]

    def test_unpaid_opening_is_the_only_collectable_row(self):
        tid, cid = self.make_tenant("A", 5000, rent=27000)
        rows = self.rows(tid)
        opening = [r for r in rows if r["kind"] == "opening"]
        self.assertEqual(len(opening), 1)
        self.assertEqual(opening[0]["remaining"], Decimal("5000.00"))
        self.assertTrue(opening[0]["can_collect"])
        insts = [r for r in rows if r["kind"] == "installment"]
        self.assertEqual(len(insts), 2)
        self.assertFalse(any(r["can_collect"] for r in insts))
        self.assertTrue(all(r["opening_first"] for r in insts))
        self.assertEqual(core.tenant_account(tid)["opening_overdue"], Decimal("5000.00"))
        self.assertFalse(any(i["can_collect"] for i in core.tenant_account(tid)["installments"]))

    def test_installment_collection_rejected_while_opening_open(self):
        tid, cid = self.make_tenant("B", 5000, rent=27000)
        first = next(r for r in core.all_installment_rows(contract_id=cid) if r["seq"] == 1)
        with self.assertRaises(ValueError) as ctx:
            self.pay(cid, "13500", due_date=first["due_date"], installment_seq=1,
                     expected_remaining=str(first["remaining"]))
        self.assertEqual(str(ctx.exception), core.t("collect_opening_first"))
        opening = next(r for r in self.rows(tid) if r["kind"] == "opening")
        with self.assertRaises(ValueError):
            self.pay(cid, "6000", installment_seq="opening",
                     expected_remaining=str(opening["remaining"]))
        with self.assertRaises(ValueError):
            self.pay(cid, "5000", installment_seq="opening", expected_remaining="4999")

    def test_opening_paid_first_then_installments(self):
        tid, cid = self.make_tenant("C", 16000)
        self.pay(cid, "16000", installment_seq="opening", expected_remaining="16000.00")
        rows = self.rows(tid)
        self.assertFalse([r for r in rows if r["kind"] == "opening"])
        insts = sorted((r for r in rows if r["kind"] == "installment"), key=lambda r: r["seq"])
        self.assertEqual([r["paid"] for r in insts], [Decimal("0.00"), Decimal("0.00")])
        self.assertEqual([r["remaining"] for r in insts], [Decimal("16000.00"), Decimal("16000.00")])
        self.assertTrue(insts[0]["can_collect"])
        self.assertFalse(insts[1]["can_collect"])
        self.assertFalse(any(r["opening_first"] for r in insts))
        bal = core.contract_balances(with_carried=True)[cid]
        self.assertEqual(bal["remaining"], Decimal("32000.00"))
        self.assertEqual(bal["overdue"], Decimal("32000.00"))
        self.assertEqual(bal["carried"], Decimal("16000.00"))
        self.assertEqual(core.standing_overdue(), Decimal("0.00"))
        acc = core.tenant_account(tid)
        self.assertEqual(acc["opening_overdue"], Decimal("0.00"))
        self.assertEqual(acc["balance"]["remaining"], Decimal("32000.00"))
        # Next payment goes to installment 1, then installment 2.
        self.pay(cid, "9000", due_date=insts[0]["due_date"], installment_seq=1,
                 expected_remaining=str(insts[0]["remaining"]))
        rows = sorted((r for r in self.rows(tid) if r["kind"] == "installment"), key=lambda r: r["seq"])
        self.assertEqual(rows[0]["remaining"], Decimal("7000.00"))
        self.assertTrue(rows[0]["can_collect"])
        self.pay(cid, "7000", due_date=rows[0]["due_date"], installment_seq=1,
                 expected_remaining=str(rows[0]["remaining"]))
        self.assertEqual(core.all_installment_rows(contract_id=cid)[0]["status"], "paid")
        rows = self.rows(tid)
        self.assertEqual([r["seq"] for r in rows], [2])
        self.assertTrue(rows[0]["can_collect"])
        self.assertFalse(rows[0]["opening_first"])

    def test_partial_and_existing_payments_use_opening_first(self):
        # A plain payment recorded before the rule (no seq) also settles the opening first.
        tid, cid = self.make_tenant("D", 5000, rent=27000)
        self.pay(cid, "15000")
        insts = sorted(core.all_installment_rows(contract_id=cid), key=lambda r: r["seq"])
        self.assertEqual([r["paid"] for r in insts], [Decimal("10000.00"), Decimal("0.00")])
        self.assertEqual([r["remaining"] for r in insts], [Decimal("3500.00"), Decimal("13500.00")])
        self.assertEqual(core.standing_overdue(), Decimal("0.00"))
        rows = self.rows(tid)
        self.assertFalse([r for r in rows if r["kind"] == "opening"])
        self.assertEqual(sum(r["remaining"] for r in rows), Decimal("17000.00"))
        self.assertEqual(core.contract_balances(with_carried=True)[cid]["overdue"], Decimal("17000.00"))

    def test_partial_opening_payment_keeps_installments_blocked(self):
        tid, cid = self.make_tenant("E", 10000, rent=27000)
        self.pay(cid, "4000", installment_seq="opening", expected_remaining="10000.00")
        rows = self.rows(tid)
        opening = [r for r in rows if r["kind"] == "opening"]
        self.assertEqual(opening[0]["remaining"], Decimal("6000.00"))
        self.assertTrue(opening[0]["can_collect"])
        insts = [r for r in rows if r["kind"] == "installment"]
        self.assertFalse(any(r["can_collect"] for r in insts))
        with self.assertRaises(ValueError):
            self.pay(cid, "1000", installment_seq="opening", expected_remaining="10000.00")
        self.pay(cid, "6000", installment_seq="opening", expected_remaining="6000.00")
        rows = self.rows(tid)
        self.assertFalse([r for r in rows if r["kind"] == "opening"])
        first = next(r for r in rows if r["kind"] == "installment" and r["seq"] == 1)
        self.assertEqual(first["remaining"], Decimal("13500.00"))
        self.assertTrue(first["can_collect"])

    def test_overview_totals_reconcile(self):
        tid, cid = self.make_tenant("F", 10000, rent=27000)
        self.pay(cid, "6000", installment_seq="opening", expected_remaining="10000.00")
        ov = core.collection_overview(None)
        self.assertEqual(ov["overdue_total"], ov["overdue_sum"])
        self.assertEqual(ov["opening_total"], Decimal("4000.00"))
        self.assertTrue(ov["has_opening"])
        self.assertEqual(ov["opening_total"] + sum(
            r["remaining"] for r in ov["rows"] if r["overdue"] and r["kind"] != "opening"),
            ov["overdue_sum"])


if __name__ == "__main__":
    unittest.main()
