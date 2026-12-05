from concurrent.futures import ThreadPoolExecutor

from domain import dancer_fit, loan_registry, matching, shoe_store
from domain.seed import PROFILE, SIDE, TIME, demo, fit_form, request_form, seed
from runtime.dispatch import invoke
from runtime.errors import BusinessError
from runtime.storage import connect

from tests.support import ShoeCase


class TransactionTest(ShoeCase):
    def test_replay_uses_revised_shelf_and_actual_fit(self):
        result=demo(self.db)
        self.assertEqual(result["earlier_rank"][0]["pair"],"PAIR-RIVER")
        self.assertEqual(result["fresh_rank"][0]["pair"],"PAIR-BANK")
        self.assertIn("refresh",result["stale_error"])
        self.assertEqual(result["return"]["next_state"],"held")

    def test_two_threads_cannot_reserve_the_same_physical_pair(self):
        invoke("open-shoe-request",request_form(),"operator",self.path)
        invoke("create-fit-list",{"offer":"START","request":"REQ-ONE","as_of":TIME,"limit":4},"operator",self.path)
        note=invoke("record-physical-fit",fit_form("PAIR-RIVER","START"),"operator",self.path)

        def sign(key):
            payload={"loan":key,"note":note["code"],"at":29950,"left_tag":"L-PAIR-RIVER","right_tag":"R-PAIR-RIVER"}
            try:
                return invoke("sign-shoe-loan",payload,"admin",self.path)["state"]
            except BusinessError:
                return "rejected"

        with ThreadPoolExecutor(max_workers=2) as racers:
            result=list(racers.map(sign,["SIGN-A","SIGN-B"]))
        self.assertEqual(sorted(result),["borrowed","rejected"])
        with connect(self.path) as inspected:
            self.assertEqual(inspected.execute("SELECT COUNT(*) FROM shoe_loans").fetchone()[0],1)

    def test_actual_negative_try_on_changes_later_posterior(self):
        self.open()
        self.options()
        note=self.try_pair(outcome="loose")
        baseline=matching.preference_card(self.db,{"dancer":PROFILE,"as_of":29950})
        dancer_fit.feedback(self.db,{"trial":note["code"],"feedback":"FEED-1","chosen":False,"observed":29805})
        learned=matching.preference_card(self.db,{"dancer":PROFILE,"as_of":29950})
        self.assertLess(learned["flex"][1]["fit_posterior"],baseline["flex"][1]["fit_posterior"])

    def test_viewer_cannot_sign_checkout(self):
        with self.assertRaisesRegex(BusinessError,"Role"):
            invoke("sign-shoe-loan",{},"viewer",self.path)

    def test_demo_seed_does_not_move_a_relocated_pair_back(self):
        invoke("move-shoes",{"pair":"PAIR-RIVER","rack":SIDE,"revision":1},"operator",self.path)
        with connect(self.path) as fresh:
            seed(fresh)
            self.assertEqual(shoe_store.pair(fresh,"PAIR-RIVER")["rack"],SIDE)

    def test_same_cached_rack_lookup_does_not_hide_actual_changed_stock(self):
        before=invoke("shoe-inventory",{"rack":SIDE},"viewer",self.path,"rack-now")
        invoke("move-shoes",{"pair":"PAIR-BANK","rack":SIDE,"revision":1},"operator",self.path)
        next_view=invoke("shoe-inventory",{"rack":SIDE},"viewer",self.path,"rack-now")
        self.assertFalse(before["pairs"])
        self.assertEqual(next_view["pairs"][0]["pair"],"PAIR-BANK")
