from domain import dancer_fit, shoe_store
from domain.seed import PROFILE, RACK, SIDE, request_form

from tests.support import ShoeCase


class FitProfileTest(ShoeCase):
    def test_request_requires_same_troupe(self):
        self.reject("same troupe",dancer_fit.begin,request_form(dancer="DANCER-C"))

    def test_request_earlier_than_shoe_desk_window_is_rejected(self):
        self.reject("within one hour",dancer_fit.begin,{**request_form(),"opened":25000})

    def test_distinct_width_and_long_pair_are_both_physical_constraints(self):
        for key,reason in (("PAIR-SAND","unsupported_width"),("PAIR-TIDE","length_outside_fit_window")):
            part=shoe_store.pair(self.db,key)
            proof=shoe_store.latest(self.db,key)
            self.assertEqual(dancer_fit.fit_reason(dancer_fit.dancer(self.db,PROFILE),part,proof),reason)

    def test_feedback_requires_actual_positive_fit_result(self):
        self.open()
        self.options()
        note=self.try_pair(outcome="tight")
        self.reject("loose or tight",dancer_fit.feedback,
                    {"trial":note["code"],"feedback":"BAD-SIGNAL","observed":29801,"chosen":True})

    def test_old_shelf_fit_does_not_enter_training(self):
        self.open()
        self.options()
        note=self.try_pair()
        shoe_store.move(self.db,{"pair":"PAIR-RIVER","revision":1,"rack":SIDE})
        self.reject("Old physical shelf",dancer_fit.feedback,
                    {"trial":note["code"],"feedback":"STALE","observed":29801,"chosen":True})

    def test_sample_preferences_opt_out_closes_learning_input(self):
        entry={"dancer":PROFILE,"revision":1,"troupe":"TEAM-WAVE","nickname":"柳湾","left_mm":241,"right_mm":242,
               "width":"standard","default_flex":"soft","preferences_ok":False}
        profile=dancer_fit.set_fit(self.db,entry)
        self.assertEqual(dancer_fit.choices(self.db,profile,31000),[])
