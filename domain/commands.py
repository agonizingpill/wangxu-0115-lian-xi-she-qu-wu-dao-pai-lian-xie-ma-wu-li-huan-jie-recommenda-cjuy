"""Expose rehearsal placement, actual fit and serialized pair circulation."""
from domain import dancer_fit, loan_registry, matching, rehearsal_lines, shoe_store

ANY=("admin","operator","viewer")
STAFF=("admin","operator")
ADMIN=("admin",)


def wrap(fn,roles):
    def action(conn,body,_role):
        return fn(conn,body)
    return action,roles


OPERATIONS={
    "rehearsal-calendar":wrap(rehearsal_lines.calendar,ANY),"create-rehearsal":wrap(rehearsal_lines.create_track,ADMIN),
    "create-rack":wrap(rehearsal_lines.create_rack,ADMIN),"update-rehearsal":wrap(rehearsal_lines.update_track,ADMIN),
    "move-rehearsal":wrap(rehearsal_lines.move_track,ADMIN),"rack-access":wrap(rehearsal_lines.reachable,STAFF),
    "pickup-map":wrap(rehearsal_lines.shelf_path,ANY),"rehearsal-reservations":wrap(rehearsal_lines.reservations,ANY),
    "register-shoes":wrap(shoe_store.add,ADMIN),"measure-shoes":wrap(shoe_store.check,STAFF),
    "move-shoes":wrap(shoe_store.move,STAFF),"shoe-inventory":wrap(shoe_store.inventory,ANY),
    "shoe-inspection-table":wrap(shoe_store.risk_review,STAFF),"shoe-fit-witness":wrap(shoe_store.witness_comparison,STAFF),
    "fit-allowances":wrap(dancer_fit.allowance_card,STAFF),"fitting-queue":wrap(loan_registry.fitting_queue,STAFF),"set-fit-profile":wrap(dancer_fit.set_fit,STAFF),"open-shoe-request":wrap(dancer_fit.begin,STAFF),
    "record-fit-feedback":wrap(dancer_fit.feedback,STAFF),"request-fit-progress":wrap(dancer_fit.session_request,STAFF),
    "withdraw-shoe-request":wrap(dancer_fit.withdraw,STAFF),"create-fit-list":wrap(matching.create,STAFF),
    "compare-fit-list":wrap(matching.explain,STAFF),"fit-eligibility":wrap(matching.simulate_fit,STAFF),
    "preference-card":wrap(matching.preference_card,STAFF),"fit-coverage":wrap(matching.station_coverage,STAFF),
    "record-physical-fit":wrap(loan_registry.fit_pick,STAFF),"sign-shoe-loan":wrap(loan_registry.collect,ADMIN),
    "file-shoe-return":wrap(loan_registry.return_pair,STAFF),"loan-paper":wrap(loan_registry.paper,ANY),
    "pending-shoe-returns":wrap(loan_registry.pending_returns,STAFF),"tray-audit":wrap(loan_registry.tray_audit,STAFF),
}
NO_REPLAY=frozenset({
    "rehearsal-calendar","pickup-map","rehearsal-reservations","shoe-inventory","shoe-inspection-table",
    "shoe-fit-witness","fit-allowances","fitting-queue","request-fit-progress","compare-fit-list","fit-eligibility","preference-card",
    "fit-coverage","loan-paper","pending-shoe-returns","tray-audit",
})
