"""Write the frozen dataset for one seed: four CSV files and one SQLite file.

    python3 data/generate.py            # writes data/frozen/
    python3 data/generate.py --verify   # rebuilds in memory and compares with data/frozen/
"""
import csv
import hashlib
import io
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario

HERE = Path(__file__).resolve().parent
FROZEN = HERE / "frozen"
STORY_SEED = 101   # the first reporting seed, fixed before anyone looked at its results

COLUMNS = {
    "policy_versions": ["policy_id", "topic", "window_days", "orders_from", "orders_to", "published_on", "note"],
    "tickets": ["ticket_id", "received_on", "channel", "topic", "item", "ordered_on", "question"],
    "decisions": ["ticket_id", "action", "answer"],
    "corrections": ["ticket_id", "corrected_on", "staff", "note"],
}


def tables_for(seed, **changes):
    tickets, decisions, corrections, _truth = scenario.simulate(seed, **changes)
    return {"policy_versions": scenario.POLICIES, "tickets": tickets,
            "decisions": decisions, "corrections": corrections}


def fill(con, tables):
    con.executescript((HERE / "schema.sql").read_text())
    for name, rows in tables.items():
        marks = ",".join("?" * len(COLUMNS[name]))
        con.executemany(f"INSERT INTO {name} VALUES ({marks})", rows)
    con.commit()


def as_csv(name, rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS[name])
    w.writerows([["" if v is None else v for v in r] for r in rows])
    return out.getvalue()


def main():
    tables = tables_for(STORY_SEED)
    texts = {f"{name}.csv": as_csv(name, rows) for name, rows in tables.items()}
    sums = "".join(f"{hashlib.sha256(t.encode()).hexdigest()}  {n}\n" for n, t in sorted(texts.items()))
    if "--verify" in sys.argv:
        bad = [n for n, t in texts.items() if (FROZEN / n).read_text() != t]
        if (FROZEN / "SHA256SUMS").read_text() != sums:
            bad.append("SHA256SUMS")
        print("Frozen files match the generator." if not bad else f"DIFFERENT: {bad}")
        sys.exit(bool(bad))
    FROZEN.mkdir(exist_ok=True)
    for n, t in texts.items():
        (FROZEN / n).write_text(t)
    (FROZEN / "SHA256SUMS").write_text(sums)
    db = FROZEN / "shop.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    fill(con, tables)
    con.close()
    print({n: len(r) for n, r in tables.items()})


if __name__ == "__main__":
    main()
