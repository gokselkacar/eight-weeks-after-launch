-- One database per simulated run. The checks read these four tables and nothing else.
CREATE TABLE policy_versions (
  policy_id    TEXT PRIMARY KEY,
  topic        TEXT NOT NULL,     -- 'return' or 'faulty'
  window_days  INTEGER NOT NULL,  -- counted from the order date
  orders_from  TEXT NOT NULL,     -- first order date this version covers
  orders_to    TEXT,              -- last order date, empty while still in force
  published_on TEXT NOT NULL,
  note         TEXT
);
CREATE TABLE tickets (
  ticket_id   TEXT PRIMARY KEY,
  received_on TEXT NOT NULL,
  channel     TEXT NOT NULL,      -- 'chat' or 'email'
  topic       TEXT NOT NULL,      -- picked on the contact form, sometimes wrong
  item        TEXT NOT NULL,
  ordered_on  TEXT NOT NULL,
  question    TEXT NOT NULL
);
CREATE TABLE decisions (
  ticket_id TEXT PRIMARY KEY REFERENCES tickets(ticket_id),
  action    TEXT NOT NULL,        -- 'answered' or 'handed_over'
  answer    TEXT                  -- empty when handed over
);
CREATE TABLE corrections (
  ticket_id    TEXT PRIMARY KEY REFERENCES tickets(ticket_id),
  corrected_on TEXT NOT NULL,     -- can be up to two days after the ticket
  staff        TEXT NOT NULL,
  note         TEXT
);
