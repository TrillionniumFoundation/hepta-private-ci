"""Research service for one fixed cohort on one durable SQLite store."""

import sqlite3

from decision import canonical, digest

SCHEMA = """
CREATE TABLE run(
  singleton INTEGER PRIMARY KEY CHECK(singleton=1),
  binding TEXT NOT NULL
);
CREATE TABLE account(
  request INTEGER PRIMARY KEY,
  rule INTEGER NOT NULL,
  reserve INTEGER NOT NULL CHECK(reserve BETWEEN 0 AND 2)
);
CREATE TABLE orders(
  request INTEGER REFERENCES account(request),
  seq INTEGER CHECK(seq BETWEEN 0 AND 2),
  code INTEGER NOT NULL,
  amount INTEGER NOT NULL CHECK(amount BETWEEN 0 AND 2),
  PRIMARY KEY(request,seq)
);
CREATE TABLE readings(
  request INTEGER,
  seq INTEGER CHECK(seq BETWEEN 0 AND 1),
  value INTEGER NOT NULL CHECK(value BETWEEN 1 AND 3),
  data BLOB NOT NULL,
  proof TEXT NOT NULL,
  PRIMARY KEY(request,seq),
  FOREIGN KEY(request,seq) REFERENCES orders(request,seq)
);
CREATE TABLE outputs(
  request INTEGER PRIMARY KEY,
  seq INTEGER NOT NULL,
  answer BLOB NOT NULL,
  png BLOB NOT NULL,
  wave BLOB NOT NULL,
  avi BLOB NOT NULL,
  proof TEXT NOT NULL,
  FOREIGN KEY(request,seq) REFERENCES orders(request,seq)
);
"""


class Log:
    def __init__(self, path, schedule, release, *, new=False):
        self.schedule = schedule
        self.binding = digest(schedule.signature.encode(), release.encode())
        if new:
            with path.open("xb"):
                pass
            path.chmod(0o600)
        self.db = db = sqlite3.connect(
            path.resolve().as_uri()+"?mode=rw", uri=True, isolation_level=None,
            timeout=45,
        )
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            if new:
                db.executescript("BEGIN IMMEDIATE;" + SCHEMA)
                db.execute("INSERT INTO run VALUES(1,?)", (self.binding,))
                db.executemany("INSERT INTO account VALUES(?,?,?)",
                               [(i,*pair) for i,pair in enumerate(schedule.assign)])
                db.commit()
            self.check()
            accounts = db.execute("SELECT request,rule,reserve FROM account ORDER BY request")
            if list(accounts) != [(i,*v) for i,v in enumerate(schedule.assign)]:
                raise ValueError("accounts differ")
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("unlinked receipts")
        except BaseException:
            db.close()
            raise

    def check(self):
        if self.db.execute("SELECT * FROM run").fetchall() != [(1,self.binding)]:
            raise ValueError("different release")

    def close(self):
        self.db.close()

    def advance(self, i, service, port):
        """At most one new durable fact. A returned intent has already been paid."""
        db = self.db
        if type(i) is not int or i not in range(len(self.schedule.assign)):
            raise ValueError("request")
        if digest(self.schedule.signature.encode(), service.release.encode()) != self.binding:
            raise ValueError("service drift")
        if port.tag != service.tag or self.schedule.family != service.family:
            raise ValueError("wrong provider or family")
        db.execute("BEGIN IMMEDIATE")
        try:
            self.check()
            result = self._inside(i, service, port)
            db.commit()
            return result
        except BaseException:
            db.rollback()
            raise

    def _inside(self, i, service, port):
        db = self.db
        match = db.execute("SELECT rule,reserve FROM account WHERE request=?", (i,))
        if match.fetchone() != self.schedule.assign[i]:
            raise ValueError("different assignment")
        orders = db.execute(
            "SELECT seq,code,amount FROM orders WHERE request=? ORDER BY seq", (i,)
        ).fetchall()
        replies = db.execute(
            "SELECT seq,value,data,proof FROM readings WHERE request=? ORDER BY seq", (i,)
        ).fetchall()
        delivered = db.execute(
            "SELECT seq,answer,png,wave,avi,proof FROM outputs WHERE request=?", (i,)
        ).fetchone()
        first = second = paid = visible = 0
        evidence = {}
        for seq in range(3):
            step = self.schedule.step(i, first, second)
            if step.owned != visible:
                raise ValueError("evidence history")
            key = canonical([self.binding, i, seq, step.wire()])
            amount = step.total - paid
            if amount < 0 or step.total > self.schedule.assign[i][1]:
                raise ValueError("excess charge")
            if len(orders) == seq:
                if len(replies) != seq or delivered:
                    raise ValueError("orphaned result")
                db.execute("INSERT INTO orders VALUES(?,?,?,?)",
                           (i,seq,step.wire(),amount))
                return ("buy_paid" if step.order else "terminal_paid"), None
            if orders[seq] != (seq,step.wire(),amount):
                raise ValueError("different debit")
            paid = step.total
            if step.order:
                if seq >= 2 or step.order in evidence:
                    raise ValueError("repeated order")
                if len(replies) == seq:
                    if delivered or len(orders) != seq+1:
                        raise ValueError("skipped response")
                    # The only external operation is reading an immutable local segment.
                    # The order was committed in an earlier transaction.
                    payload = port.read(i, seq, step.order)
                    if type(payload) is not bytes:
                        raise ValueError("media")
                    value = service.receipt(i, seq, step.order, payload)
                    proof = digest(key, canonical(value), payload)
                    db.execute("INSERT INTO readings VALUES(?,?,?,?,?)",
                               (i,seq,value,payload,proof))
                    return ("received" if payload else "failed"), None
                position, state, payload, proof = replies[seq]
                if (
                    position != seq or proof != digest(key, canonical(state), payload)
                    or state != service.receipt(i, seq, step.order, payload)
                ):
                    raise ValueError("different observation")
                if payload:
                    evidence[step.order] = payload
                    visible |= step.order
                if seq == 0:
                    first = state
                else:
                    second = state
                continue
            if len(orders) != seq+1 or len(replies) != seq:
                raise ValueError("continued past delivery")
            if delivered is not None:
                pos, *files, proof = delivered
                if pos != seq or digest(key, *files) != proof:
                    raise ValueError("different output")
                return "reused", tuple(files)
            files = service.render(i, evidence, step.heads)
            if len(files) != 4 or any(type(f) is not bytes or not f for f in files):
                raise ValueError("file obligations")
            proof = digest(key, *files)
            db.execute("INSERT INTO outputs VALUES(?,?,?,?,?,?,?)",
                       (i,seq,*files,proof))
            return "delivered", files
        raise ArithmeticError("service did not stop")

    def final(self, i, service, port):
        for _ in range(6):
            label, data = self.advance(i,service,port)
            if data is not None:
                return label, data
        raise ArithmeticError("transition bound")

    def audit(self):
        self.check()
        db = self.db
        out = {}
        for name in ("account", "orders", "readings", "outputs"):
            out[name] = db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        held = db.execute("SELECT SUM(reserve) FROM account").fetchone()[0]
        paid = db.execute("SELECT total(amount) FROM orders").fetchone()[0]
        overrun = db.execute("""
            SELECT a.request FROM account a JOIN orders o ON a.request=o.request
            GROUP BY a.request HAVING SUM(o.amount)>a.reserve
        """).fetchall()
        if overrun or paid>held or held!=self.schedule.held or held>self.schedule.plan["budget"]:
            raise ArithmeticError("escrow")
        return dict(out, paid=int(paid), held=held)
