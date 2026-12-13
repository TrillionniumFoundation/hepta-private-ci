"""One SQLite authority per finite series. Every write linearizes in BEGIN IMMEDIATE."""
import sqlite3
from core import CAP, TTL


class Reject(ValueError):
    pass


def require(condition):
    if not condition:
        raise Reject("invalid identity, sequence, time or payload")


class Ledger:
    def __init__(self, native, scope, protected=True, path=":memory:", create=True):
        self.f = native
        self.scope = scope
        self.protected = protected
        self.db = sqlite3.connect(path, timeout=20.0, isolation_level=None)
        if create:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE head(scope TEXT, guarded INTEGER, clock INTEGER, idx INTEGER,
                                  win INTEGER, start INTEGER);
                CREATE TABLE book(win INTEGER PRIMARY KEY, free INTEGER);
                CREATE TABLE ticket(idx INTEGER PRIMARY KEY, win INTEGER, proposed INTEGER,
                                    base INTEGER, choice INTEGER, state TEXT, outcome INTEGER);
                CREATE INDEX pending ON ticket(idx) WHERE state='live';
            """)
            self.db.execute("INSERT INTO head VALUES(?,?,0,0,0,0)", (scope, int(protected)))
            self.db.commit()
        stored = self.db.execute("SELECT scope,guarded FROM head").fetchall()
        if stored != [(scope, int(protected))]:
            self.db.close()
            raise Reject("wrong series or mode")

    def free(self, w):
        return self.db.execute("SELECT free FROM book WHERE win=?", (w,)).fetchone()[0]

    def live(self):
        return self.db.execute("SELECT count(*) FROM ticket WHERE state='live'").fetchone()[0]

    def issue(self, scope, i, w, proposed, base):
        require(scope == self.scope and proposed in (0, 1) and base in (0, 1))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            clock, last, window, first = db.execute("SELECT clock,idx,win,start FROM head").fetchone()
            require(1 <= w <= 6 and 1 <= i <= 1440)
            if i <= last:
                saved = db.execute("SELECT win,proposed,base,choice FROM ticket WHERE idx=?",
                                   (i,)).fetchone()
                require(saved is not None and saved[:3] == (w, proposed, base))
                return saved[3], False
            require(i == last + 1 and clock <= i and window <= w <= window + 1)
            if w > window:
                db.execute("INSERT INTO book VALUES(?,1)", (w,))
                first = i
            require(i - first < 240)
            free, live = self.free(w), self.live()
            if self.protected:
                packed = self.f["reserve"](free, live, proposed, base)
                require(packed >= 0)
                free, hold, choice = packed >> 2, (packed >> 1) & 1, packed & 1
                require(hold == (choice != base))
            else:
                choice = proposed if free > 0 and live < CAP else base
                hold = choice != base
            if hold:
                db.execute("UPDATE book SET free=? WHERE win=?", (free, w))
            db.execute("INSERT INTO ticket VALUES(?,?,?,?,?,?,NULL)",
                       (i, w, proposed, base, choice, "live" if hold else "equal"))
            db.execute("UPDATE head SET clock=?,idx=?,win=?,start=?", (i, i, w, first))
            return choice, True

    def receive(self, scope, i, w, now, label):
        require(scope == self.scope and label in (0, 1, None))
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT win,choice,base,state,outcome FROM ticket WHERE idx=?",
                             (i,)).fetchone()
            require(row is not None and row[0] == w and row[3] != "equal")
            _, choice, base, state, previous = row
            require(choice != base and i <= now and (label is not None or now >= i + TTL))
            active = int(state == "live")
            if active:
                require(now >= db.execute("SELECT clock FROM head").fetchone()[0])
            outcome = 2 if now >= i + TTL else label
            free = self.free(w)
            if self.protected:
                packed = self.f["receipt"](free, active, choice, base, outcome)
                require(packed >= 0 and (packed & 1) == active)
                after = packed >> 1
            else:
                after = free + active * (1 if choice == outcome else -1)
            if not active:
                require(after == free)
                if state == "expired":
                    return "late"
                if label is None:
                    return "closed"
                return "duplicate" if previous == label else "conflict"
            result = "expired" if outcome == 2 else "settled"
            db.execute("UPDATE book SET free=? WHERE win=?", (after, w))
            db.execute("UPDATE ticket SET state=?,outcome=? WHERE idx=?", (result, outcome, i))
            db.execute("UPDATE head SET clock=?", (now,))
            return result
