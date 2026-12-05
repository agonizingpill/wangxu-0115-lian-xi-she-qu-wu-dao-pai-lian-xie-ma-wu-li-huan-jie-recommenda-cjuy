CREATE TABLE dance_troupes(
  code TEXT PRIMARY KEY, team_name TEXT NOT NULL
);
CREATE TABLE rehearsal_tracks(
  code TEXT PRIMARY KEY, troupe TEXT NOT NULL REFERENCES dance_troupes(code),
  room TEXT NOT NULL, surface TEXT NOT NULL CHECK(surface IN ('marley','wood')),
  starts INTEGER NOT NULL, ends INTEGER NOT NULL CHECK(ends>starts),
  state TEXT NOT NULL CHECK(state IN ('active','held','closed')), revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE rehearsal_racks(
  code TEXT PRIMARY KEY, troupe TEXT NOT NULL REFERENCES dance_troupes(code),
  room TEXT NOT NULL, reachable INTEGER NOT NULL CHECK(reachable IN (0,1)), revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE rehearsal_shoes(
  pair TEXT PRIMARY KEY, rack TEXT NOT NULL REFERENCES rehearsal_racks(code), model TEXT NOT NULL,
  sole TEXT NOT NULL CHECK(sole IN ('split','suede')), flex TEXT NOT NULL CHECK(flex IN ('soft','firm')),
  width TEXT NOT NULL CHECK(width IN ('narrow','standard','wide')),
  left_tag TEXT NOT NULL UNIQUE, right_tag TEXT NOT NULL UNIQUE, state TEXT NOT NULL CHECK(state IN ('ready','held','borrowed')),
  revision INTEGER NOT NULL DEFAULT 1, CHECK(left_tag<>right_tag)
);
CREATE TABLE shoe_checks(
  code TEXT PRIMARY KEY, pair TEXT NOT NULL REFERENCES rehearsal_shoes(pair),
  observed INTEGER NOT NULL,left_mm INTEGER NOT NULL CHECK(left_mm BETWEEN 120 AND 340),
  right_mm INTEGER NOT NULL CHECK(right_mm BETWEEN 120 AND 340),
  clean INTEGER NOT NULL CHECK(clean IN (0,1)),
  left_tag TEXT NOT NULL,right_tag TEXT NOT NULL
);
CREATE TABLE dancer_measurements(
  code TEXT PRIMARY KEY, troupe TEXT NOT NULL REFERENCES dance_troupes(code), nickname TEXT NOT NULL,
  left_mm INTEGER NOT NULL CHECK(left_mm BETWEEN 120 AND 340),
  right_mm INTEGER NOT NULL CHECK(right_mm BETWEEN 120 AND 340),
  width TEXT NOT NULL CHECK(width IN ('narrow','standard','wide')),
  default_flex TEXT NOT NULL CHECK(default_flex IN ('soft','firm')),
  preferences_ok INTEGER NOT NULL CHECK(preferences_ok IN (0,1)), revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE rehearsal_requests(
  code TEXT PRIMARY KEY, dancer TEXT NOT NULL REFERENCES dancer_measurements(code), track TEXT NOT NULL REFERENCES rehearsal_tracks(code),
  opened INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('matching','borrowed','returned','cancelled')),
  UNIQUE(dancer,track)
);
CREATE TABLE fitting_options(
  code TEXT PRIMARY KEY, request TEXT NOT NULL REFERENCES rehearsal_requests(code), as_of INTEGER NOT NULL,
  signature TEXT NOT NULL, ranked TEXT NOT NULL
);
CREATE TABLE physical_fit_notes(
  code TEXT PRIMARY KEY, request TEXT NOT NULL REFERENCES rehearsal_requests(code),
  pair TEXT NOT NULL REFERENCES rehearsal_shoes(pair), offer TEXT NOT NULL REFERENCES fitting_options(code), observed INTEGER NOT NULL,
  rack TEXT NOT NULL REFERENCES rehearsal_racks(code), pair_revision INTEGER NOT NULL, check_ref TEXT NOT NULL REFERENCES shoe_checks(code),
  outcome TEXT NOT NULL CHECK(outcome IN ('accepted','tight','loose','unusable'))
);
CREATE TABLE fit_feedback(
  code TEXT PRIMARY KEY, dancer TEXT NOT NULL REFERENCES dancer_measurements(code),
  flex TEXT NOT NULL CHECK(flex IN ('soft','firm')), observed INTEGER NOT NULL,
  chosen INTEGER NOT NULL CHECK(chosen IN (0,1)),
  trial TEXT UNIQUE REFERENCES physical_fit_notes(code)
);
CREATE TABLE shoe_loans(
  code TEXT PRIMARY KEY, request TEXT NOT NULL UNIQUE REFERENCES rehearsal_requests(code),
  fit_note TEXT NOT NULL UNIQUE REFERENCES physical_fit_notes(code), pair TEXT NOT NULL REFERENCES rehearsal_shoes(pair),
  handed_at INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('borrowed','returned'))
);
CREATE UNIQUE INDEX one_active_pair ON shoe_loans(pair) WHERE state='borrowed';
CREATE TABLE shoe_returns(
  loan TEXT PRIMARY KEY REFERENCES shoe_loans(code), receipt TEXT NOT NULL UNIQUE,
  observed INTEGER NOT NULL, clean INTEGER NOT NULL CHECK(clean IN (0,1)),
  tray_condition TEXT NOT NULL CHECK(tray_condition IN ('ready','held'))
);
CREATE TABLE rehearsal_desk_events(
  id INTEGER PRIMARY KEY, subject TEXT NOT NULL, transition TEXT NOT NULL, detail TEXT NOT NULL
);
