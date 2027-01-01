"""Shared-DB research Cell journal with independent children and externally anchored frontiers.

This is a narrow host bridge, not the production Cell owner or an authenticated
external outcome service. Pure native calls can execute before a failed SQL
commit. Unresolved attempts fence this entire bridge and are never replayed.
"""
from contextlib import contextmanager
import sqlite3
from .common import canonical, decode, digest, identifier, integer, sha
from .calls import validate_call


class CellOwner:
    def __init__(self, path, catalog, runtime, kernels=None):
        self.catalog, self.runtime, self.kernels = catalog, digest(runtime), kernels
        self.fenced = False
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
CREATE TABLE IF NOT EXISTS metadata(singleton INTEGER PRIMARY KEY CHECK(singleton=1), payload BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS cells(id TEXT PRIMARY KEY, root BLOB NOT NULL, root_sha TEXT NOT NULL,
 sequence INTEGER NOT NULL, state BLOB NOT NULL, expression TEXT NOT NULL, frontier TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(cell TEXT NOT NULL, sequence INTEGER NOT NULL, request TEXT UNIQUE NOT NULL,
 body BLOB NOT NULL, commit_sha TEXT NOT NULL, PRIMARY KEY(cell,sequence), FOREIGN KEY(cell) REFERENCES cells(id));
CREATE TABLE IF NOT EXISTS attempts(request TEXT PRIMARY KEY, cell TEXT NOT NULL, payload BLOB NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('pending','committed')), event_commit TEXT);
""")
        expected = canonical(dict(schema="hepta.dual-native-cell-journal.v1",
            runtime=self.runtime, genome=self.catalog.document))
        try:
            with self.transaction():
                row = self.db.execute("SELECT payload FROM metadata WHERE singleton=1").fetchone()
                if row is None:
                    self.db.execute("INSERT INTO metadata VALUES (1,?)", (expected,))
                elif bytes(row["payload"]) != expected:
                    raise ValueError("persisted complete genome or runtime differs")
        except BaseException as error:
            try:
                self.db.close()
            except BaseException as cleanup:
                error.add_note("constructor close also failed: "+repr(cleanup))
            raise

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException as error:
            if self.db.in_transaction:
                try:
                    self.db.execute("ROLLBACK")
                except BaseException as cleanup:
                    error.add_note("rollback also failed: "+repr(cleanup))
            raise

    def close(self):
        self.fenced = True
        self.db.close()

    def _ready(self):
        if self.fenced:
            raise RuntimeError("owner fenced")
        if self.db.execute("SELECT 1 FROM attempts WHERE status='pending' LIMIT 1").fetchone():
            raise RuntimeError("unresolved attempt fences this bridge; inspect original key")

    def _insert_root(self, cell, state, expression, origin):
        identifier(cell)
        self.catalog.state(state)
        self.catalog.expression(expression)
        root = canonical(dict(schema="hepta.dual-native-cell-root.v1", cell=cell,
            runtime=self.runtime, genome=self.catalog.identity, origin=origin,
            state_hex=state.hex(), expression=expression))
        root_sha = sha(root)
        self.db.execute("INSERT INTO cells VALUES (?,?,?,0,?,?,?)",
                        (cell, root, root_sha, state, expression, root_sha))
        return root_sha

    def create(self, cell):
        with self.transaction():
            self._ready()
            self._insert_root(cell, self.catalog.initial(), self.catalog.base_expression, None)
        return self.checkpoint(cell)

    def _read(self, cell, upto=None, seen=()):
        identifier(cell)
        if cell in seen or len(seen) > 32:
            raise ValueError("cyclic or excessive Cell ancestry")
        row = self.db.execute("SELECT * FROM cells WHERE id=?", (cell,)).fetchone()
        if row is None:
            raise ValueError("unknown Cell")
        root_bytes = bytes(row["root"])
        root = decode(root_bytes, 8192)
        if (type(root) is not dict or set(root) != {"schema", "cell", "runtime", "genome",
                "origin", "state_hex", "expression"} or root["schema"] != "hepta.dual-native-cell-root.v1"
                or root["cell"] != cell or root["runtime"] != self.runtime
                or root["genome"] != self.catalog.identity or row["root_sha"] != sha(root_bytes)):
            raise ValueError("Cell root binding differs")
        if type(root["state_hex"]) is not str or len(root["state_hex"]) > 8192:
            raise ValueError("bounded root state required")
        state, expression, frontier = bytes.fromhex(root["state_hex"]), root["expression"], sha(root_bytes)
        if state.hex() != root["state_hex"]:
            raise ValueError("canonical root state required")
        self.catalog.state(state)
        self.catalog.expression(expression)
        origin = root["origin"]
        if origin is None:
            if state != self.catalog.initial() or expression != self.catalog.base_expression:
                raise ValueError("canonical root genesis differs")
        else:
            if type(origin) is not dict or set(origin) != {"cell", "sequence", "frontier", "request"}:
                raise ValueError("complete division origin required")
            parent = self._read(origin["cell"], integer(origin["sequence"], 1, 100000), (*seen, cell))
            edge = parent["last"]
            if (parent["frontier"] != origin["frontier"] or edge["kind"] != "division"
                    or edge["request"] != origin["request"] or cell not in edge["input"]["children"]
                    or parent["state"] != state or parent["expression"] != expression):
                raise ValueError("child state is not the exact committed parent division frontier")
        rows = self.db.execute("SELECT * FROM events WHERE cell=? ORDER BY sequence", (cell,)).fetchall()
        if len(rows) > 100000:
            raise ValueError("finite journal budget exceeded")
        target = len(rows) if upto is None else integer(upto, 0, len(rows))
        last = None
        fees = {}
        for sequence, event in enumerate(rows[:target], 1):
            body_raw = bytes(event["body"])
            body = decode(body_raw)
            if (type(body) is not dict or set(body) != {"schema", "cell", "sequence", "request", "kind",
                    "previous", "before_sha", "after_hex", "expression_before", "expression_after",
                    "input", "evidence", "fee"} or body["schema"] != "hepta.dual-native-cell-event.v1"
                    or body["cell"] != cell or type(body["sequence"]) is not int or body["sequence"] != sequence
                    or type(event["sequence"]) is not int or event["sequence"] != sequence
                    or body["request"] != event["request"] or sha(body_raw) != event["commit_sha"]
                    or body["previous"] != frontier or body["before_sha"] != sha(state)
                    or body["expression_before"] != expression):
                raise ValueError("complete event/sequence/input/frontier binding differs")
            identifier(body["request"])
            state, expression = self._validate_event(body, state, expression)
            if body["kind"] in ("observe", "differentiate"):
                attempt = self.db.execute("SELECT * FROM attempts WHERE request=?", (body["request"],)).fetchone()
                expected = canonical(dict(cell=cell, kind=body["kind"], previous=body["previous"],
                    input=body["input"], expression_before=body["expression_before"]))
                if (attempt is None or attempt["cell"] != cell or bytes(attempt["payload"]) != expected
                        or attempt["status"] != "committed" or attempt["event_commit"] != event["commit_sha"]):
                    raise ValueError("event has no matching committed numerical attempt")
            if body["fee"] != [0, 1]:
                objective = self.catalog.expression(expression)[1]["objective"]
                fees.setdefault(objective, []).append(body["fee"])
            frontier, last = event["commit_sha"], body
        if upto is None and (row["sequence"] != target or bytes(row["state"]) != state
                or row["expression"] != expression or row["frontier"] != frontier):
            raise ValueError("persisted frontier differs from its full retained prefix")
        return dict(cell=cell, root=sha(root_bytes), sequence=target, state=state,
                    expression=expression, frontier=frontier, last=last, own_model_fees=fees)

    def _validate_event(self, body, before, expression):
        kind, supplied = body["kind"], body["input"]
        evidence = body["evidence"]
        if type(evidence) is not list or len(evidence) > 2:
            raise ValueError("bounded complete numerical evidence required")
        after_expression = body["expression_after"]
        self.catalog.expression(after_expression)
        if kind == "observe":
            if type(supplied) is not dict or set(supplied) != {"event", "event_id"}:
                raise ValueError("complete observation input required")
            event = supplied["event"]
            event_id = sha(canonical(dict(cell=body["cell"], request=body["request"],
                previous=body["previous"], expression=expression, event=event)))
            if supplied["event_id"] != event_id or after_expression != expression or len(evidence) != 2:
                raise ValueError("event identity or expression changed")
            args_m = self.catalog.memory_request(before, event, event_id)
            args_s = self.catalog.stopping_request(expression, before, event["value"])
            memory = validate_call(evidence[0], role="memory", runtime=self.runtime,
                key=body["request"]+"/memory", arguments=args_m)
            stop = validate_call(evidence[1], role="stopping", runtime=self.runtime,
                key=body["request"]+"/stopping", arguments=args_s)
            expected = self.catalog.observe_result(expression, before, event, event_id, memory, stop)
            fee = self.catalog.cost(expression)
        elif kind == "differentiate":
            if (type(supplied) is not dict or set(supplied) != {"to_expression", "objective_parent"}
                    or expression != self.catalog.base_expression
                    or after_expression != self.catalog.differentiated_expression
                    or supplied["to_expression"] != after_expression
                    or supplied["objective_parent"] != self.catalog.expression(expression)[1]["objective"]
                    or len(evidence) != 1):
                raise ValueError("explicit expression/objective lineage required")
            args = self.catalog.stopping_request(after_expression, before)
            stop = validate_call(evidence[0], role="stopping", runtime=self.runtime,
                key=body["request"]+"/stopping", arguments=args)
            self.catalog.validate_stopping(after_expression, before, stop)
            expected, fee = before, [0, 1]
        elif kind == "division":
            if (type(supplied) is not dict or set(supplied) != {"children"}
                    or type(supplied["children"]) is not list or len(supplied["children"]) != 2
                    or len(set(supplied["children"])) != 2 or body["cell"] in supplied["children"]
                    or expression != after_expression or evidence):
                raise ValueError("exactly two independent children required")
            for child in supplied["children"]:
                identifier(child)
            expected, fee = before, [0, 1]
        else:
            raise ValueError("unknown event kind")
        if (type(body["after_hex"]) is not str or body["after_hex"] != expected.hex()
                or canonical(body["fee"]) != canonical(fee)):
            raise ValueError("complete returned state or stipulated fee differs")
        return expected, after_expression

    @contextmanager
    def read_snapshot(self):
        if self.db.in_transaction:
            yield
        else:
            self.db.execute("BEGIN")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException as error:
                if self.db.in_transaction:
                    try:
                        self.db.execute("ROLLBACK")
                    except BaseException as cleanup:
                        error.add_note("read rollback also failed: "+repr(cleanup))
                raise

    def view(self, cell):
        with self.read_snapshot():
            return self._read(cell)

    def checkpoint(self, cell):
        with self.read_snapshot():
            row = self._read(cell)
            return canonical(dict(schema="hepta.dual-native-cell-external-anchor.v1",
                cell=cell, runtime=self.runtime, genome=self.catalog.identity, root=row["root"],
                sequence=row["sequence"], frontier=row["frontier"], state_sha=sha(row["state"]),
                expression=row["expression"]))

    def restore(self, anchor):
        obj = decode(anchor, 4096)
        if type(obj) is not dict or type(obj.get("cell")) is not str:
            raise ValueError("complete external anchor required")
        with self.read_snapshot():
            if self.checkpoint(obj["cell"]) != anchor:
                raise ValueError("external latest frontier differs; stale/rollback state rejected")
            return self._read(obj["cell"])

    def _body(self, row, request, kind, supplied, evidence, after, expression, fee):
        return dict(schema="hepta.dual-native-cell-event.v1", cell=row["cell"],
            sequence=row["sequence"]+1, request=request, kind=kind,
            previous=row["frontier"], before_sha=sha(row["state"]), after_hex=after.hex(),
            expression_before=row["expression"], expression_after=expression,
            input=supplied, evidence=evidence, fee=fee)

    def _append(self, body):
        raw = canonical(body)
        commit = sha(raw)
        self.db.execute("INSERT INTO events VALUES (?,?,?,?,?)",
            (body["cell"], body["sequence"], body["request"], raw, commit))
        self.db.execute("UPDATE cells SET sequence=?,state=?,expression=?,frontier=? WHERE id=?",
            (body["sequence"], bytes.fromhex(body["after_hex"]), body["expression_after"], commit, body["cell"]))
        return commit

    def _fault(self, stage):
        """Overridden only by explicit mechanical fault doubles."""

    def divide(self, anchor, request, children):
        identifier(request)
        with self.transaction():
            self._ready()
            row = self.restore(anchor)
            supplied = dict(children=children)
            body = self._body(row, request, "division", supplied, [], row["state"], row["expression"], [0, 1])
            self._validate_event(body, row["state"], row["expression"])
            if self.db.execute("SELECT 1 FROM attempts WHERE request=?", (request,)).fetchone():
                raise ValueError("historical request cannot be reused")
            commit = self._append(body)
            origin = dict(cell=row["cell"], sequence=body["sequence"], frontier=commit, request=request)
            for index, child in enumerate(children):
                self._insert_root(child, row["state"], row["expression"], origin)
                self._fault("child_"+str(index))
        return {cell:self.checkpoint(cell) for cell in [row["cell"], *children]}

    def execute(self, anchor, request, kind, supplied):
        identifier(request)
        if kind not in ("observe", "differentiate"):
            raise ValueError("explicit numerical operation required")
        # Canonical copy freezes caller dictionaries before any admission or execution.
        supplied = decode(canonical(supplied), 8192)
        with self.transaction():
            self._ready()
            row = self.restore(anchor)
            if (self.db.execute("SELECT 1 FROM attempts WHERE request=?", (request,)).fetchone()
                    or self.db.execute("SELECT 1 FROM events WHERE request=?", (request,)).fetchone()):
                raise ValueError("request already exists; execution replay is rejected")
            if kind == "observe":
                self.catalog.observe_input(row["state"], supplied)
                event_id = sha(canonical(dict(cell=row["cell"], request=request, previous=row["frontier"],
                                             expression=row["expression"], event=supplied)))
                supplied = dict(event=supplied, event_id=event_id)
                expression = row["expression"]
            else:
                expression = self.catalog.differentiated_expression
                if (row["expression"] != self.catalog.base_expression
                        or canonical(supplied) != canonical(dict(to_expression=expression,
                            objective_parent=self.catalog.expression(row["expression"])[1]["objective"]))):
                    raise ValueError("declared allowed objective/expression lineage required")
            pending = canonical(dict(cell=row["cell"], kind=kind, previous=row["frontier"],
                                     input=supplied, expression_before=row["expression"]))
            if self.kernels is None:
                raise RuntimeError("actual numerical component is required")
            self.db.execute("INSERT INTO attempts VALUES (?,?,?,'pending',NULL)",
                            (request, row["cell"], pending))
        try:
            if kind == "observe":
                event, event_id = supplied["event"], supplied["event_id"]
                args_m = self.catalog.memory_request(row["state"], event, event_id)
                m = self.kernels.invoke("memory", args_m, request+"/memory")
                args_s = self.catalog.stopping_request(expression, row["state"], event["value"])
                s = self.kernels.invoke("stopping", args_s, request+"/stopping")
                memory = validate_call(m, role="memory", runtime=self.runtime, key=request+"/memory", arguments=args_m)
                stop = validate_call(s, role="stopping", runtime=self.runtime, key=request+"/stopping", arguments=args_s)
                after = self.catalog.observe_result(expression, row["state"], event, event_id, memory, stop)
                evidence, fee = [m, s], self.catalog.cost(expression)
            else:
                args = self.catalog.stopping_request(expression, row["state"])
                s = self.kernels.invoke("stopping", args, request+"/stopping")
                stop = validate_call(s, role="stopping", runtime=self.runtime, key=request+"/stopping", arguments=args)
                self.catalog.validate_stopping(expression, row["state"], stop)
                after, evidence, fee = row["state"], [s], [0, 1]
            body = self._body(row, request, kind, supplied, evidence, after, expression, fee)
            self._validate_event(body, row["state"], row["expression"])
            with self.transaction():
                if self.checkpoint(row["cell"]) != anchor:
                    raise ValueError("Cell changed after numerical attempt")
                attempt = self.db.execute("SELECT * FROM attempts WHERE request=?", (request,)).fetchone()
                if attempt is None or attempt["status"] != "pending" or bytes(attempt["payload"]) != pending:
                    raise ValueError("original pending attempt changed")
                commit = self._append(body)
                self.db.execute("UPDATE attempts SET status='committed',event_commit=? WHERE request=?",
                                (commit, request))
                self._fault("before_commit")
            return self.checkpoint(row["cell"])
        except BaseException:
            self.fenced = True
            raise
