"""Use the real local store and the fictional rehearsal inventory in every test."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from domain import dancer_fit, loan_registry, matching
from domain.seed import PROFILE, TIME, fit_form, request_form, seed
from runtime.errors import BusinessError
from runtime.storage import connect


class ShoeCase(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"tray.sqlite"
        self.db=connect(self.path)
        self.addCleanup(self.db.close)
        seed(self.db)
        self.db.commit()

    def reject(self,pattern,fn,body):
        with self.assertRaisesRegex(BusinessError,pattern):
            fn(self.db,body)

    def open(self,key="REQ-ONE",profile=PROFILE):
        return dancer_fit.begin(self.db,request_form(key,profile))

    def options(self,key="START",request="REQ-ONE",moment=TIME):
        return matching.create(self.db,{"offer":key,"request":request,"as_of":moment,"limit":5})

    def try_pair(self,pair="PAIR-RIVER",offer="START",**changes):
        return loan_registry.fit_pick(self.db,{**fit_form(pair,offer),**changes})

    def take(self,pair="PAIR-RIVER",note="ACTUAL-FIT",name="BORROW-1"):
        return loan_registry.collect(self.db,{"loan":name,"note":note,"at":29950,
                                              "left_tag":f"L-{pair}","right_tag":f"R-{pair}"})

    def sample(self,**changes):
        return {"pair":"PAIR-RIVER","check":"RECHECK-001","revision":1,"observed":29100,
                "left_tag":"L-PAIR-RIVER","right_tag":"R-PAIR-RIVER","left_mm":245,"right_mm":246,
                "clean":True,**changes}
