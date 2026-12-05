from domain import dancer_fit, loan_registry, matching, rehearsal_lines, shoe_store
from domain.seed import PROFILE, RACK, SIDE, TIME, TRACK
from runtime.dispatch import invoke

from tests.support import ShoeCase


class FitRecoveryTest(ShoeCase):
    def test_export_reports_independent_left_right_allowances(self):
        gauge=dancer_fit.allowance_card(self.db,{"dancer":PROFILE})
        keys={row["side"]:row["target_shoe_mm"] for row in gauge["limits"]}
        self.assertEqual(gauge["fit_profile_version"],1)
        self.assertEqual(keys,{"left":245,"right":246})

    def test_queue_updates_only_after_real_fitting_note(self):
        self.open()
        self.options()
        waiting=loan_registry.fitting_queue(self.db,{"track":TRACK})
        self.assertEqual(waiting["fitting_queue"][0]["state"],"requires_trial")
        self.try_pair()
        accepted=loan_registry.fitting_queue(self.db,{"track":TRACK})
        self.assertEqual(accepted["fitting_queue"][0]["state"],"confirmed_fit")
        self.assertEqual(accepted["fitting_queue"][0]["latest_pair"],"PAIR-RIVER")
        self.take()
        self.assertFalse(loan_registry.fitting_queue(self.db,{"track":TRACK})["fitting_queue"])

    def test_physical_recovery_requires_later_clean_gauge_before_reuse(self):
        self.open()
        self.options()
        self.try_pair()
        self.take()
        returned={"loan":"BORROW-1","receipt":"REAL-RETURN","at":33010,"clean":True,
                  "left_tag":"L-PAIR-RIVER","right_tag":"R-PAIR-RIVER"}
        loan_registry.return_pair(self.db,returned)
        self.reject("latest physical return",shoe_store.check,self.sample(revision=3,observed=32000))
        available=shoe_store.check(self.db,self.sample(revision=3,observed=33100))
        self.assertEqual(available["pair"]["state"],"ready")
        card=loan_registry.tray_audit(self.db,{"pair":"PAIR-RIVER"})
        self.assertEqual(card["loan_history"][0]["receipt"],"REAL-RETURN")
        self.assertFalse(card["operations_next"])

    def test_previous_accepted_fit_cannot_be_copied_to_another_rehearsal(self):
        self.open()
        self.options()
        original=self.try_pair()
        different={"request":"REQ-WOOD","dancer":PROFILE,"track":"WOOD-NEXT","opened":33300}
        dancer_fit.begin(self.db,different)
        declined=matching.create(self.db,{"offer":"WOOD-OFFER","request":"REQ-WOOD","as_of":33800,"limit":3})
        self.assertEqual(declined["options"],[])
        self.assertEqual(original["request"],"REQ-ONE")
        self.assertEqual(declined["blocked"]["PAIR-RIVER"],"unreachable_or_wrong_rehearsal_room")

    def test_scene_move_changes_real_access_not_only_cosmetic_room(self):
        self.open()
        self.options()
        shoe_store.move(self.db,{"pair":"PAIR-WOOD","rack":SIDE,"revision":1})
        rehearsal_lines.move_track(self.db,{"track":TRACK,"revision":1,"room":"STUDIO-ALCOVE","surface":"wood"})
        comparison=matching.explain(self.db,{"offer":"START","as_of":TIME})
        self.assertEqual(comparison["new"],["PAIR-WOOD"])
        self.assertFalse(comparison["fresh"])
        self.assertEqual(sorted(row["pair"] for row in comparison["removed"]),["PAIR-BANK","PAIR-RIVER"])

    def test_replay_comparison_rejects_preexisting_unseen_shelf_changes(self):
        self.open()
        self.options(moment=29700)
        self.reject("after the original",matching.explain,{"offer":"START","as_of":29699})

    def test_normal_http_like_dispatch_does_not_bypass_width_or_gauge_rules(self):
        invoke("open-shoe-request",{"request":"REQ-NEW","dancer":PROFILE,"track":TRACK,"opened":29000},
               "operator",self.path)
        card=invoke("fit-coverage",{"request":"REQ-NEW","as_of":TIME},"operator",self.path)
        self.assertEqual(card["by_rack"][RACK]["eligible"],2)
        self.assertEqual(card["holds_by_reason"]["unsupported_width"],1)
        self.assertEqual(card["holds_by_reason"]["length_outside_fit_window"],1)

    def test_rehearsal_return_does_not_erase_physical_left_and_right_custody(self):
        self.open()
        self.options()
        original=self.try_pair()
        signed=self.take()
        receipt={"loan":signed["code"],"receipt":"PAIR-REPORT","at":33100,"clean":False,
                 "left_tag":"L-PAIR-RIVER","right_tag":"R-PAIR-RIVER"}
        loan_registry.return_pair(self.db,receipt)
        paper=loan_registry.paper(self.db,{"loan":signed["code"]})
        self.assertEqual(paper["try_on"]["code"],original["code"])
        self.assertEqual(paper["return"]["tray_condition"],"held")
        self.assertFalse(paper["return"]["clean"])
