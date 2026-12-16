"""Follow-up rows expose which installment they show and the whole contract remaining."""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rento_core as core


class FollowupDisplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        core.DB = os.path.join(self.tmp.name, "test.db")
        core.CURRENT_LANG = "ar"
        core.init_db()
        self.prop = core.ex(
            "INSERT INTO properties(name,created_at) VALUES(?,?)", ("Tower", core.now()))
        self.unit = core.ex(
            "INSERT INTO units(property_id,unit_no) VALUES(?,?)", (self.prop, "101"))
        self.tenant = core.ex("INSERT INTO tenants(name) VALUES(?)", ("Ehab",))
        self.start = date(date.today().year, 1, 1)
        self.end = date(date.today().year, 12, 31)
        self.cid = core.ex(
            "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,cycle,"
            "due_timing,status,vat_inclusive,apply_vat,contract_type,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("1010", self.unit, self.tenant, self.start.isoformat(), self.end.isoformat(),
             32000, "نصف سنوي", "بداية الفترة", "نشط", "غير شامل", "لا", "إيراد", core.now()))
        core.regenerate_installments(self.cid)

    def tearDown(self):
        self.tmp.cleanup()

    def _row(self, **filters):
        rows = core.collection_overview(None)["rows"]
        rows = [r for r in rows if r["contract_id"] == self.cid]
        for key, value in filters.items():
            rows = [r for r in rows if r[key] == value]
        return rows

    def test_row_names_installment_and_contract_total(self):
        row = self._row(seq=1)[0]
        self.assertEqual(row["amount"], Decimal("16000.00"))
        self.assertEqual(row["remaining"], Decimal("16000.00"))
        self.assertEqual(row["installment_count"], 2)
        self.assertEqual(row["contract_remaining"], Decimal("32000.00"))
        self.assertEqual(core.t("installment_of") % (row["seq"], row["installment_count"]),
                         "قسط 1 من 2")
        self.assertEqual(core.t("contract_remaining_total"), "إجمالي متبقي العقد")

    def test_partial_payment_reduces_row_and_contract_totals(self):
        first = next(r for r in core.all_installment_rows(contract_id=self.cid) if r["seq"] == 1)
        core.save_payment_record(
            {"contract_id": self.cid, "amount": "5000", "pay_date": date.today().isoformat(),
             "due_date": first["due_date"], "method": "نقدي", "receipt_no": "R-1", "notes": ""},
            1, installment_seq=1, expected_remaining="16000")
        row = self._row(seq=1)[0]
        self.assertEqual(row["remaining"], Decimal("11000.00"))
        self.assertEqual(row["contract_remaining"], Decimal("27000.00"))

    def test_single_installment_contract_needs_no_extra_total(self):
        cid2 = core.ex(
            "INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,cycle,"
            "due_timing,status,vat_inclusive,apply_vat,contract_type,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("1011", self.unit, self.tenant, self.start.isoformat(), self.start.isoformat(),
             5000, "نصف سنوي", "بداية الفترة", "نشط", "غير شامل", "لا", "إيراد", core.now()))
        core.regenerate_installments(cid2)
        rows = [r for r in core.collection_overview(None)["rows"] if r["contract_id"] == cid2]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["installment_count"], 1)
        self.assertEqual(rows[0]["contract_remaining"], rows[0]["remaining"])


if __name__ == "__main__":
    unittest.main()
