from domain import dancer_fit, loan_registry, rehearsal_lines, shoe_store
from domain.seed import RACK, SIDE, TIME, TRACK, fit_form
from runtime.errors import BusinessError

from tests.support import ShoeCase


class LoanTest(ShoeCase):
    def setUp(self):
        super().setUp()
        self.open()
        self.options()

    def test_physical_try_on_requires_the_current_shelf(self):
        self.reject("actual source rack",loan_registry.fit_pick,{**fit_form("PAIR-RIVER","START"),"rack":SIDE})

    def test_old_fit_offer_rejects_relocated_pair(self):
        shoe_store.move(self.db,{"pair":"PAIR-RIVER","rack":SIDE,"revision":1})
        self.reject("refresh",loan_registry.fit_pick,fit_form("PAIR-RIVER","START"))

    def test_later_tight_fit_invalidates_prior_approved_try_on(self):
        self.try_pair()
        self.try_pair(note="FOLLOW-UP",outcome="tight",observed=29810)
        with self.assertRaisesRegex(BusinessError,"unsuccessful"):
            self.take()

    def test_actual_checkout_refuses_swapped_shoe_tags(self):
        fit=self.try_pair()
        self.reject("left and right",loan_registry.collect,{"loan":"MISREAD","note":fit["code"],"at":29950,
                    "left_tag":"R-PAIR-RIVER","right_tag":"L-PAIR-RIVER"})

    def test_return_requires_unique_checkout_and_new_hygiene(self):
        self.try_pair()
        self.take()
        data={"loan":"BORROW-1","receipt":"TRACE","at":33010,"clean":True,
              "left_tag":"L-PAIR-RIVER","right_tag":"R-PAIR-RIVER"}
        result=loan_registry.return_pair(self.db,data)
        self.assertEqual(result["next_state"],"held")
        self.reject("outstanding loan",loan_registry.return_pair,data)

    def test_rehearsal_shelf_change_invalidates_previously_accepted_trial(self):
        self.try_pair()
        rehearsal_lines.reachable(self.db,{"rack":RACK,"revision":1,"reachable":False})
        with self.assertRaisesRegex(BusinessError,"room path changed"):
            self.take()

    def test_outstanding_physical_pair_raises_late_return_queue(self):
        self.try_pair()
        self.take()
        active=loan_registry.pending_returns(self.db,{"track":TRACK,"as_of":33030})
        self.assertEqual(active["late_returns"],1)
        self.assertEqual(active["still_out"][0]["pair"],"PAIR-RIVER")
