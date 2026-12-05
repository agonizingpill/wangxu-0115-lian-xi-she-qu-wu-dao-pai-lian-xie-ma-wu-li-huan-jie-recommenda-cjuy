from domain import rehearsal_lines
from domain.seed import RACK, SIDE, TEAM, TRACK

from tests.support import ShoeCase


class RoomTest(ShoeCase):
    def test_physical_room_access_matches_floor_and_troupe(self):
        desk=rehearsal_lines.shelf_path(self.db,{"track":TRACK,"rack":RACK})
        self.assertTrue(desk["reachable"])
        self.assertEqual(desk["expected_sole"],"split")
        other=rehearsal_lines.shelf_path(self.db,{"track":TRACK,"rack":SIDE})
        self.assertFalse(other["reachable"])

    def test_tracks_cannot_both_occupy_same_rehearsal_room(self):
        new={"track":"ECHO","troupe":TEAM,"room":"STUDIO-RED","surface":"marley","starts":30100,"ends":31500}
        self.reject("overlapping session",rehearsal_lines.create_track,new)

    def test_rehearsal_room_move_modifies_surface_and_revision(self):
        proposal={"track":TRACK,"revision":1,"room":"STUDIO-ALCOVE","surface":"wood"}
        moved=rehearsal_lines.move_track(self.db,proposal)
        self.assertEqual(moved["revision"],2)
        self.assertEqual(rehearsal_lines.shelf_path(self.db,{"track":TRACK,"rack":SIDE})["expected_sole"],"suede")

    def test_closing_waiting_track_cancels_unissued_requests(self):
        self.open()
        rehearsal_lines.update_track(self.db,{"track":TRACK,"revision":1,"state":"closed"})
        state=self.db.execute("SELECT state FROM rehearsal_requests WHERE code='REQ-ONE'").fetchone()[0]
        self.assertEqual(state,"cancelled")

    def test_room_change_and_close_require_all_pairs_returned(self):
        self.open()
        self.options()
        self.try_pair()
        self.take()
        self.reject("Collect physical pairs",rehearsal_lines.move_track,
                    {"track":TRACK,"revision":1,"room":"STUDIO-ALCOVE","surface":"wood"})
        self.reject("still physically borrowed",rehearsal_lines.update_track,
                    {"track":TRACK,"revision":1,"state":"closed"})

    def test_access_checkpoint_disallows_previous_room_version(self):
        rehearsal_lines.reachable(self.db,{"rack":RACK,"revision":1,"reachable":False})
        self.reject("already changed",rehearsal_lines.reachable,{"rack":RACK,"revision":1,"reachable":True})
