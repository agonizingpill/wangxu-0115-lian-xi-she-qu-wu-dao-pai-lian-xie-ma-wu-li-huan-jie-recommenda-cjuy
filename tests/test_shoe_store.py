from domain import shoe_store
from domain.seed import RACK, SIDE, TIME

from tests.support import ShoeCase


class ShoeStoreTest(ShoeCase):
    def test_serial_cannot_repeat_even_on_opposite_side(self):
        proposed={"pair":"NEW-PAIR","rack":RACK,"left_tag":"R-PAIR-RIVER","right_tag":"UNIQUE",
                  "sole":"split","flex":"firm","model":"TRIAL","width":"standard"}
        self.reject("physical shoe tag",shoe_store.add,proposed)

    def test_stock_size_witness_rejects_swapped_physical_tags(self):
        self.reject("left and right",shoe_store.check,
                    self.sample(left_tag="R-PAIR-RIVER",right_tag="L-PAIR-RIVER"))

    def test_mismatched_physical_lengths_require_manual_check(self):
        self.reject("Mismatched",shoe_store.check,self.sample(left_mm=230,right_mm=250))

    def test_held_dirty_shoe_is_not_offered(self):
        card=shoe_store.check(self.db,self.sample(clean=False))
        self.assertEqual(card["pair"]["state"],"held")
        seen=shoe_store.risk_review(self.db,{"rack":RACK,"as_of":TIME})
        self.assertTrue(any(item.get("blocker")=="pair_held" for item in seen["condition_table"]))

    def test_foreign_troupe_move_is_blocked(self):
        requested={"pair":"PAIR-RIVER","revision":1,"rack":"RACK-GUEST"}
        self.reject("same registered troupe",shoe_store.move,requested)

    def test_relocate_revision_changes_while_measurement_evidence_stays(self):
        stock=shoe_store.move(self.db,{"pair":"PAIR-RIVER","revision":1,"rack":SIDE})
        self.assertEqual(stock["revision"],2)
        self.assertEqual(shoe_store.latest(self.db,"PAIR-RIVER")["code"],"BASE-PAIR-RIVER")

    def test_pair_comparison_uses_per_foot_difference(self):
        shoe_store.check(self.db,self.sample(left_mm=247,right_mm=246))
        report=shoe_store.witness_comparison(self.db,{"pair":"PAIR-RIVER","as_of":TIME})
        self.assertEqual(report["latest_change_mm"],{"left_mm":2,"right_mm":0})
