from domain import matching, rehearsal_lines, shoe_store
from domain.seed import PROFILE, RACK, SIDE, TIME, TRACK

from tests.support import ShoeCase


class MatchingTest(ShoeCase):
    def setUp(self):
        super().setUp()
        self.open()

    def test_hard_focus_removes_wrong_size_and_floor_families(self):
        stock=self.options()
        self.assertEqual([row["pair"] for row in stock["options"]],["PAIR-RIVER","PAIR-BANK"])
        self.assertEqual(stock["blocked"]["PAIR-WOOD"],"wrong_rehearsal_surface")
        self.assertEqual(stock["blocked"]["PAIR-TIDE"],"length_outside_fit_window")

    def test_recent_signal_outweighs_stale_signal_and_future_excluded(self):
        observations=[{"flex":"soft","observed":1000,"chosen":True},{"flex":"soft","observed":29000,"chosen":False},
                      {"flex":"soft","observed":31000,"chosen":True}]
        fitted,_=matching.learn(observations,"soft",30000)
        self.assertLess(fitted,.5)

    def test_collectable_pair_use_excludes_other_shelves(self):
        self.options()
        shoe_store.move(self.db,{"pair":"PAIR-RIVER","revision":1,"rack":SIDE})
        report=matching.explain(self.db,{"offer":"START","as_of":TIME})
        self.assertFalse(report["fresh"])
        self.assertEqual(report["removed"],[{"pair":"PAIR-RIVER","reason":"unreachable_or_wrong_rehearsal_room"}])

    def test_post_rehearsal_request_cannot_issue_matching_list(self):
        self.reject("during an open",matching.create,{"request":"REQ-ONE","offer":"LATE","as_of":33500,"limit":4})

    def test_time_dependent_eligibility_contains_per_pair_witness(self):
        card=matching.simulate_fit(self.db,{"request":"REQ-ONE","pair":"PAIR-RIVER","as_of":TIME})
        self.assertTrue(card["eligible"])
        self.assertEqual(card["rank_evidence"]["measurement"],"BASE-PAIR-RIVER")

    def test_rack_unreachable_invalidates_fingerprint_and_all_options(self):
        self.options()
        rehearsal_lines.reachable(self.db,{"rack":RACK,"revision":1,"reachable":False})
        fresh=self.options("NO-ROUTE")
        self.assertFalse(fresh["options"])
        self.assertTrue(fresh["blocked"])
