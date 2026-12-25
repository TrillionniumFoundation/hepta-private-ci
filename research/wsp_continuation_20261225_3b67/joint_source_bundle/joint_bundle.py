# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Finite first-world policy bundles on the original HIA owned journal.

The administrator supplies one qualified service and its adopted operators.
This is not a Runtime provider or an authentication boundary. The only runtime
inputs are bound episode requests and trusted observations of the fixed source
graph. No caller-selected function, parameter, feature, mask or native buffer is
accepted. Immutable parameters, control, gate and evidence publish together.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
from functools import wraps
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import threading
import time
import uuid

from hepta.hia_agent_assembly import assemble_program
from hepta.hia_agent_store import AgentRejected, decode_data, wire
from hepta import hia_episode_root_coin as gate_module
from hepta import hia_owned_leases as owned_module
from hepta.hia_episode_root_coin import OwnedEpisodeRootCoin, root_coin_owner_binding
from hepta.hia_owned_leases import OwnedSlotLeases, _identifier
from reference import codec


CATALOG_SHA256 = "c2468a79eb8fbb2b306154f6251345f57de2e8bd98ac4c74106b122c25a540ab"
PREFIX = "hia_joint_source_policy_v1_"
META, STAGES, GENERATIONS, HEAD, OPERATIONS, EPISODES, CALLS = (
    PREFIX + name for name in ("meta", "stages", "generations", "head", "operations", "episodes", "calls"))
TERMINAL_ACTIONS = (0, 4, 5)


class JointRejected(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def need(value, code, message):
    if not value:
        raise JointRejected(code, message)


def encoded(value):
    return wire(value).decode("utf-8")


def digest(value):
    return sha256(wire(value)).hexdigest()


def detached(value):
    return decode_data(wire(value))


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def mutating(function):
    @wraps(function)
    def locked(self, *args, **kwargs):
        with self._mutation_scope():
            return function(self, *args, **kwargs)
    return locked


class SourcePolicyBundles:
    """A single publication head and episode lineage on one physical journal.

    Create is explicit. Open requires the original authority digest and never
    creates a missing authority. Hashes and owner names are identity, not grants.
    Active, closing, terminal-unacknowledged and UNKNOWN episodes all block CAS.
    """

    def __init__(self, service, *, catalog, namespace, operators=None, create=False,
                 expected_authority_sha256=None):
        self.service, self.store = service, service.store
        self.namespace = _identifier(namespace, "joint policy namespace")
        need(type(catalog) is bytes and sha256(catalog).hexdigest() == CATALOG_SHA256,
             "CATALOG", "only the frozen first-world catalog is admitted")
        self._catalog = wire(json.loads(catalog))
        self._source_identity = {
            "coordinator": pin(Path(__file__).read_bytes()), "codec": pin(Path(codec.__file__).read_bytes()),
            "owned": pin(Path(owned_module.__file__).read_bytes()), "root_gate": pin(Path(gate_module.__file__).read_bytes()),
            "service": detached(service.identities),
        }
        value = self.catalog
        need(self._source_identity["codec"] == value["references"]["codec.py"], "CODEC", "fixed codec required")
        need(self._source_identity["root_gate"] == {"bytes": 11193, "sha256": "a530de8e9d1c44cbd7f8af9476659f3106a431e372f3975ed882957d2d55be61"},
             "IMPLEMENTATION", "actually imported root coordinator differs from its qualified source")
        need(self._source_identity["owned"] == {"bytes": 25434, "sha256": "fd698d6609ec02df5fc2bcd3e6378d04d2bffb00c3e768bf287cbcfe4e7217bc"},
             "IMPLEMENTATION", "actually imported owned ledger differs from its qualified source")
        self._programs = {}
        for role, name in (("root", "root_coin.hia"), ("affine", "affine159.hia")):
            raw = (Path(__file__).parent / "reference" / name).read_bytes()
            need(pin(raw) == value["references"][name], "PROGRAM", "frozen operator source differs")
            self._programs[role] = assemble_program(raw).sha256
        service._reject_hosted_execution()
        service._check_journal_replay_identity()
        self._mutation_threads = threading.RLock()
        self._mutation_depth = 0
        self._lock_path = Path(str(self.store.database) + ".joint-policy.lock")
        self._lock_fd = None
        try:
            flags = os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC
            self._lock_fd = os.open(self._lock_path, flags | (os.O_CREAT if create else 0), 0o600)
            self._lock_identity = self._lock_physical()
            if create:
                os.fsync(self._lock_fd)
                directory = os.open(self._lock_path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                need(expected_authority_sha256 is None and type(operators) is dict,
                     "CREATE", "new authority needs an explicit operator plan")
                with self._mutation_scope():
                    operators = self._validate_operators(operators)
                    with self.store.transaction():
                        present = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (META,)).fetchone()
                        need(present is None, "EXISTS", "authority already exists; open by its original identity")
                        self._schema()
                        authority = {"schema": "hepta.joint-source-authority.v1", "identity": uuid.uuid4().hex,
                                     "namespace": self.namespace, "physical": self._physical(),
                                     "mutation_contract": "single active mutator; nonblocking journal-bound flock; read-only observers allowed",
                                     "catalog_sha256": CATALOG_SHA256, "implementation": self._source_identity,
                                     "operators": operators}
                        self.store.db.execute("INSERT INTO " + META + " VALUES(1,?)", (encoded(authority),))
            else:
                need(operators is None and type(expected_authority_sha256) is str,
                     "OPEN", "recovery requires the original authority digest")
                with self.store.lock:
                    present = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (META,)).fetchone()
                    need(present is not None, "MISSING_AUTHORITY", "missing authority cannot be recreated by recovery")
                    row = self.store.db.execute("SELECT value FROM " + META + " WHERE id=1").fetchone()
                    need(row is not None, "MISSING_AUTHORITY", "missing authority cannot be recreated by recovery")
                    authority = decode_data(row[0])
                    need(digest(authority) == expected_authority_sha256, "AUTHORITY", "original authority differs")
            self._authority = wire(authority)
            self._authority_sha256 = digest(authority)
            self._guard()
        except BaseException as error:
            if self._lock_fd is not None:
                os.close(self._lock_fd)
                self._lock_fd = None
            if isinstance(error, OSError):
                raise JointRejected("PHYSICAL", "original private journal lock is missing or inaccessible") from error
            raise

    @property
    def catalog(self):
        return decode_data(self._catalog)

    @property
    def authority(self):
        return decode_data(self._authority)

    @property
    def authority_sha256(self):
        return self._authority_sha256

    def _lock_physical(self):
        need(self._lock_fd is not None, "PHYSICAL", "controller handle is closed")
        descriptor = os.fstat(self._lock_fd)
        path = self._lock_path.lstat()
        need(stat.S_ISREG(descriptor.st_mode) and stat.S_ISREG(path.st_mode)
             and descriptor.st_nlink == path.st_nlink == 1 and descriptor.st_size == path.st_size == 0
             and descriptor.st_uid == path.st_uid == os.geteuid()
             and stat.S_IMODE(descriptor.st_mode) == stat.S_IMODE(path.st_mode) == 0o600
             and (descriptor.st_dev, descriptor.st_ino) == (path.st_dev, path.st_ino),
             "PHYSICAL", "journal lock must remain the original private ordinary single-link file")
        return {"device": descriptor.st_dev, "inode": descriptor.st_ino,
                "path_sha256": sha256(str(self._lock_path.resolve()).encode()).hexdigest()}

    @contextmanager
    def _mutation_scope(self):
        # Threads sharing this controller serialize; another controller/process
        # fails BUSY before SQL mutation, owner acquisition, RNG or user native.
        with self._mutation_threads:
            need(self._lock_physical() == self._lock_identity, "PHYSICAL", "journal lock identity changed")
            outer = self._mutation_depth == 0
            if outer:
                try:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise JointRejected("BUSY", "another controller owns the complete journal mutation") from error
            self._mutation_depth += 1
            try:
                need(self._lock_physical() == self._lock_identity, "PHYSICAL", "journal lock changed while acquiring")
                yield
            finally:
                self._mutation_depth -= 1
                if outer:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)

    def close_handle(self):
        """Detach only this lock descriptor; never release owned leases."""
        with self._mutation_threads:
            need(self._mutation_depth == 0, "BUSY", "cannot detach a running mutator")
            if self._lock_fd is not None:
                os.close(self._lock_fd)
                self._lock_fd = None

    def _physical(self):
        path = Path(self.store.database)
        need(not path.is_symlink(), "PHYSICAL", "journal cannot be replaced by a symlink")
        observed = path.stat()
        paths = [row[2] for row in self.store.db.execute("PRAGMA database_list") if row[1] == "main"]
        need(len(paths) == 1 and Path(paths[0]).resolve() == path.resolve(), "PHYSICAL", "connection differs from journal path")
        need((observed.st_dev, observed.st_ino) == self.store.database_identity,
             "PHYSICAL", "journal inode changed while the service was open")
        lock = self._lock_physical()
        need(lock == self._lock_identity, "PHYSICAL", "original lock inode changed")
        return {"device": observed.st_dev, "inode": observed.st_ino,
                "path_sha256": sha256(str(path.resolve()).encode()).hexdigest(), "lock": lock}

    def _guard(self):
        self.service._reject_hosted_execution()
        self.service._check_journal_replay_identity()
        authority = self.authority
        need(authority["namespace"] == self.namespace and authority["physical"] == self._physical(),
             "PHYSICAL", "namespace or physical journal differs from original authority")
        need(authority["catalog_sha256"] == CATALOG_SHA256 and authority["implementation"] == self._source_identity,
             "IMPLEMENTATION", "source-bound authority differs")
        row = self.store.db.execute("SELECT value FROM " + META + " WHERE id=1").fetchone()
        need(row is not None and row[0].encode() == self._authority, "AUTHORITY", "retained authority changed")

    def _validate_operators(self, operators):
        need(set(operators) == {"root", "affine"}, "OPERATORS", "exactly two executed operators required")
        operators = detached(operators)
        for role, descriptor in operators.items():
            need(type(descriptor) is dict and set(descriptor) == {"slot", "generation", "artifact", "adoption_receipt"},
                 "OPERATORS", "operator must bind its complete adoption and generation")
            _identifier(descriptor["slot"], "operator slot")
            adopted, _ = self.store.get_json(descriptor["adoption_receipt"], kind="adoption-receipt")
            need(adopted["target_slot"] == descriptor["slot"] and adopted["current"]["generation"] == descriptor["generation"]
                 and adopted["active_artifact"] == descriptor["artifact"], "OPERATORS", "adoption does not bind operator")
            _image, _metadata, program = self.service._native(descriptor["artifact"])
            need(program.sha256 == self._programs[role], "OPERATORS", "adopted Core differs from the frozen source")
            snapshot = self.service._slot_snapshot(descriptor["slot"])
            need(snapshot["current"]["generation"] == descriptor["generation"] and snapshot["active_artifact"] == descriptor["artifact"],
                 "OPERATORS", "initial slot differs from the frozen operator")
        return operators

    def _schema(self):
        statements = [
            "CREATE TABLE " + META + "(id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL)",
            "CREATE TABLE " + STAGES + "(body_sha TEXT PRIMARY KEY,body TEXT NOT NULL,request_id TEXT NOT NULL UNIQUE,"
            "state TEXT NOT NULL,record TEXT NOT NULL,bundle_sha TEXT,bundle TEXT)",
            "CREATE TABLE " + GENERATIONS + "(generation INTEGER PRIMARY KEY,bundle_sha TEXT NOT NULL,"
            "body_sha TEXT NOT NULL,parent INTEGER,restored_from INTEGER,request_id TEXT NOT NULL UNIQUE)",
            "CREATE TABLE " + HEAD + "(id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL)",
            "CREATE TABLE " + OPERATIONS + "(request_id TEXT PRIMARY KEY,request TEXT NOT NULL,state TEXT NOT NULL,result TEXT)",
            "CREATE TABLE " + EPISODES + "(episode_id TEXT PRIMARY KEY,record TEXT NOT NULL,state TEXT NOT NULL,"
            "last_step INTEGER NOT NULL,last_node INTEGER NOT NULL,last_action INTEGER,last_result TEXT,finish_request TEXT)",
            "CREATE TABLE " + CALLS + "(request_id TEXT PRIMARY KEY,episode_id TEXT NOT NULL,step INTEGER NOT NULL,"
            "request TEXT NOT NULL,state TEXT NOT NULL,result TEXT,UNIQUE(episode_id,step))",
        ]
        for statement in statements:
            self.store.db.execute(statement)

    def make_body(self, label):
        self._guard()
        catalog = self.catalog
        need(type(label) is str and label in catalog["candidates"], "CANDIDATE", "candidate outside the frozen finite catalog")
        candidate = catalog["candidates"][label]
        return detached({"schema": "hepta.joint-source-policy-body.v1", "label": label,
                "catalog_sha256": CATALOG_SHA256, "authority_sha256": self.authority_sha256,
                "namespace": self.namespace, "physical": self.authority["physical"],
                "parameters": candidate["parameters"], "threshold": candidate["threshold"],
                "control": catalog["control"], "control_sha256": catalog["control_sha256"],
                "root_sha256": catalog["root_sha256"], "rows_sha256": digest(catalog["rows"]),
                "quality_policy": {"evidence": catalog["evidence"], "scope": catalog["quality_scope"]},
                "operators": self.authority["operators"], "implementation": self._source_identity})

    def _body(self, body):
        need(type(body) is dict and type(body.get("label")) is str, "BODY", "complete policy body required")
        expected = self.make_body(body["label"])
        need(wire(body) == wire(expected), "BODY", "parameters, control, gate, evidence or physical binding differs")
        return detached(expected)

    def _plan(self, roles):
        return {role: {"target_slot": descriptor["slot"], "expected_generation": descriptor["generation"],
                       "expected_artifact": descriptor["artifact"]}
                for role, descriptor in self.authority["operators"].items() if role in roles}

    def _request_scope(self, request_id, own_table):
        for table in (STAGES, OPERATIONS, CALLS):
            if table != own_table:
                used = self.store.db.execute("SELECT 1 FROM " + table + " WHERE request_id=?", (request_id,)).fetchone()
                need(used is None, "CONFLICT", "request key already belongs to a different operation class")

    def _open_owner(self, name, binding, roles):
        owner = self.service.owned_slot_leases(name, binding)
        for role, plan in self._plan(roles).items():
            try:
                known = owner.lookup(role)
            except AgentRejected as error:
                if error.code != "E_HIA_OWNED_LEASE_UNKNOWN":
                    raise
                owner.acquire(role, plan["target_slot"], expected_generation=plan["expected_generation"],
                              expected_artifact=plan["expected_artifact"])
            else:
                need(known["request"] == plan, "LEASE", "original acquisition changed")
        return owner

    def _pending(self, owner):
        return self.store.db.execute("SELECT request_id FROM " + owned_module.CALLS
                                     + " WHERE owner=? AND state='pending'", (owner,)).fetchall()

    def _no_unknown_work(self):
        unknown = self.store.db.execute("SELECT episode_id FROM " + EPISODES + " WHERE state='unknown' LIMIT 1").fetchone()
        need(unknown is None, "UNKNOWN", "an UNKNOWN episode fences fresh native work")
        present = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (owned_module.CALLS,)).fetchone()
        if present is not None:
            records = self.store.db.execute("SELECT record FROM " + EPISODES + " WHERE state!='closed'").fetchall()
            records += self.store.db.execute("SELECT record FROM " + STAGES + " WHERE state='checking'").fetchall()
            for item in records:
                need(not self._pending(decode_data(item[0])["owner"]), "UNKNOWN", "retained owned intent fences fresh native work")

    def _native_affine(self, owner, key, body, row):
        candidate = self.catalog["candidates"][body["label"]]
        parameters = bytes.fromhex(candidate["words_hex"])
        need(pin(parameters) == body["parameters"], "PARAMETERS", "immutable parameter words differ")
        raw = codec.pack(parameters, bytes.fromhex(row["features_hex"]), bytes.fromhex(row["base_hex"]),
                         row["observation"]["tick"], row["mask"])
        native = owner.invoke("affine", key, codec.TARGET,
                              [{"bytes_hex": raw.hex()}, {"byte_length": 232, "fill_byte": 165}])
        need(native.get("status") == "returned" and native.get("values") == [0]
             and native.get("termination_confirmed") is True, "NATIVE", "affine did not return a confirmed success")
        buffers = native.get("buffers", [])
        need([(item["argument"], item["kind"]) for item in buffers] == [(0, "readbuf"), (1, "mutbuf")],
             "NATIVE", "affine result buffer shape differs")
        before, after = [self.store.get(item["artifact"])[0] for item in buffers]
        need(before == raw and len(after) == 232, "NATIVE", "affine input or output extent differs")
        need(after[:200] == bytes.fromhex(row["semantic_outputs"][body["label"]]),
             "QUALITY", "one of the complete six exact scores differs from saved source evidence")
        action, ties, _scores = codec.decode(after)
        need(action == row["target"], "QUALITY", "native decision differs from fixed source action")
        return {"node": row["observation"]["node"], "action": action, "ties": ties,
                "input": pin(raw), "semantic_output": pin(after[:200]), "native_result": native}

    @mutating
    def stage(self, request_id, body):
        """Qualify an exact catalog body through eight real owned affine calls.

        Staging is invisible to episode selection. Interrupted work retains its
        original keys. Pending owned calls are UNKNOWN and are never repeated.
        """
        request_id = _identifier(request_id, "stage request")
        with self.store.lock:
            body = self._body(body)
            body_sha = digest(body)
            owner_name = "joint-stage/" + body_sha
            binding = {"schema": "hepta.joint-source-stage-owner.v1", "authority": self.authority_sha256,
                       "body_sha256": body_sha, "stage_request": request_id, "roles": self._plan(("affine",))}
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, STAGES)
                row = self.store.db.execute("SELECT * FROM " + STAGES + " WHERE body_sha=?", (body_sha,)).fetchone()
                if row is None:
                    conflict = self.store.db.execute("SELECT 1 FROM " + STAGES + " WHERE request_id=?", (request_id,)).fetchone()
                    need(conflict is None, "CONFLICT", "stage request already names different content")
                    record = {"owner": owner_name, "binding": binding, "created_ns": str(time.time_ns())}
                    self.store.db.execute("INSERT INTO " + STAGES + " VALUES(?,?,?,'checking',?,NULL,NULL)",
                                          (body_sha, encoded(body), request_id, encoded(record)))
                else:
                    need(row["body"] == encoded(body) and row["request_id"] == request_id,
                         "CONFLICT", "body already belongs to its original stage request")
                    if row["state"] == "qualified":
                        return decode_data(row["bundle"])
                    need(row["state"] == "checking", "STAGE", "rejected stage cannot be restaged")
                head = self._head()
                need(head is None or head["state"] == "ready", "FENCED", "fenced publication prohibits new candidate execution")
                self._no_unknown_work()
            owner = self._open_owner(owner_name, binding, ("affine",))
            need(not self._pending(owner_name), "UNKNOWN", "unfinished stage invocation must remain retained")
            results = []
            try:
                for row in self.catalog["rows"]:
                    key = "joint-quality/" + str(row["observation"]["node"])
                    results.append(self._native_affine(owner, key, body, row))
            except JointRejected as error:
                if error.code in ("QUALITY", "NATIVE", "PARAMETERS") and not self._pending(owner_name):
                    with self.store.transaction():
                        existing = self.store.db.execute("SELECT record FROM " + STAGES + " WHERE body_sha=?", (body_sha,)).fetchone()
                        failure = {**decode_data(existing[0]), "rejection": {"code": error.code, "message": str(error)},
                                   "completed_checks": results, "publication_changed": False}
                        self.store.db.execute("UPDATE " + STAGES + " SET state='rejected',record=? WHERE body_sha=?", (encoded(failure), body_sha))
                    try:
                        close = owner.close(expected_acquisitions=self._plan(("affine",)))
                    except BaseException as cleanup:
                        error.add_note("stage cleanup also failed: " + type(cleanup).__name__)
                        raise error from cleanup
                    with self.store.transaction():
                        failure["close"] = close
                        self.store.db.execute("UPDATE " + STAGES + " SET record=? WHERE body_sha=?", (encoded(failure), body_sha))
                raise
            close = owner.close(expected_acquisitions=self._plan(("affine",)))
            need(close["closed"], "UNKNOWN", "stage owner cleanup is unresolved")
            quality = {"schema": "hepta.joint-source-quality.v1", "body_sha256": body_sha,
                       "catalog_sha256": CATALOG_SHA256, "scope": self.catalog["quality_scope"],
                       "prior_evidence": self.catalog["evidence"], "native_checks": results,
                       "checks": "all eight complete six-score exact outputs and target decisions", "close": close}
            root_operator = self.authority["operators"]["root"]
            root_manifest = {"schema": "hepta.ndu.episode-root-coin-manifest.v1", "threshold": body["threshold"],
                "root_sha256": body["root_sha256"], "policy_sha256": body_sha,
                "continuation_sha256": digest({"parameters": body["parameters"], "control": body["control_sha256"],
                                               "rows": body["rows_sha256"], "operator": body["operators"]["affine"]}),
                "quality_record_sha256": digest(quality),
                "operator": {key: root_operator[key] for key in ("slot", "generation", "artifact")}}
            bundle = {"schema": "hepta.joint-source-policy-bundle.v1", "body": body,
                      "body_sha256": body_sha, "quality": quality, "root_manifest": root_manifest}
            with self.store.transaction():
                self._guard()
                current = self.store.db.execute("SELECT * FROM " + STAGES + " WHERE body_sha=?", (body_sha,)).fetchone()
                need(current["state"] == "checking" and current["request_id"] == request_id,
                     "STAGE", "stage changed before quality record commit")
                self.store.db.execute("UPDATE " + STAGES + " SET state='qualified',bundle_sha=?,bundle=? WHERE body_sha=?",
                                      (digest(bundle), encoded(bundle), body_sha))
            return detached(bundle)

    def _bundle(self, bundle_sha):
        row = self.store.db.execute("SELECT * FROM " + STAGES + " WHERE bundle_sha=?", (bundle_sha,)).fetchone()
        need(row is not None and row["state"] == "qualified", "BUNDLE", "complete qualified source bundle is missing")
        bundle = decode_data(row["bundle"])
        need(digest(bundle) == bundle_sha and digest(bundle["body"]) == row["body_sha"] == bundle["body_sha256"],
             "BUNDLE", "retained complete bundle identity differs")
        self._body(bundle["body"])
        need(bundle["quality"]["body_sha256"] == bundle["body_sha256"]
             and bundle["root_manifest"]["quality_record_sha256"] == digest(bundle["quality"])
             and bundle["root_manifest"]["policy_sha256"] == bundle["body_sha256"]
             and bundle["root_manifest"]["threshold"] == bundle["body"]["threshold"],
             "BUNDLE", "quality, continuation or gate is detached from the body")
        stage = decode_data(row["record"])
        owner = self.store.db.execute("SELECT binding,state FROM " + owned_module.OWNERS + " WHERE owner=?", (stage["owner"],)).fetchone()
        need(owner is not None and owner["state"] == "closed", "BUNDLE", "quality owner has no completed cleanup")
        expected_binding = {"schema": "hepta.hia.owned-slot-leases.v1", "owner": stage["owner"],
                            "session": stage["binding"], "implementation": self.service.identities}
        need(owner["binding"] == encoded(expected_binding), "BUNDLE", "quality owner lost its actual implementation/body binding")
        calls = self.store.db.execute("SELECT request_id,state,result,acquire_request_id FROM " + owned_module.CALLS
                                      + " WHERE owner=? ORDER BY request_id", (stage["owner"],)).fetchall()
        checked = {"joint-quality/" + str(item["node"]): item["native_result"] for item in bundle["quality"]["native_checks"]}
        need(len(calls) == len(checked) == 8 and all(item["request_id"] in checked and item["state"] == "complete"
             and item["acquire_request_id"] == "affine" and item["result"] == encoded(checked[item["request_id"]]) for item in calls),
             "BUNDLE", "quality record is detached from eight actual complete owned calls")
        return bundle

    def _head(self):
        row = self.store.db.execute("SELECT value FROM " + HEAD + " WHERE id=1").fetchone()
        if row is None:
            return None
        head = decode_data(row[0])
        generation = self.store.db.execute("SELECT * FROM " + GENERATIONS + " WHERE generation=?", (head["generation"],)).fetchone()
        need(generation is not None and generation["bundle_sha"] == head["bundle_sha256"],
             "HEAD", "head generation does not bind its complete bundle")
        self._bundle(head["bundle_sha256"])
        return head

    def inspect(self):
        """Read-only status; this never creates ownership or performs cleanup."""
        with self.store.lock:
            self._guard()
            blockers = [dict(row) for row in self.store.db.execute(
                "SELECT episode_id,state,last_step,last_node,last_action FROM " + EPISODES + " WHERE state!='closed' ORDER BY episode_id")]
            return {"authority_sha256": self.authority_sha256, "head": self._head(), "blocking_episodes": blockers,
                    "native_execution_performed": False, "read_only": True}

    def _operation(self, request_id, request):
        row = self.store.db.execute("SELECT * FROM " + OPERATIONS + " WHERE request_id=?", (request_id,)).fetchone()
        if row is not None:
            need(row["request"] == encoded(request), "CONFLICT", "original operation key has different content")
        return row

    def _drained(self):
        row = self.store.db.execute("SELECT episode_id FROM " + EPISODES + " WHERE state!='closed' LIMIT 1").fetchone()
        need(row is None, "ACTIVE_EPISODE", "active, UNKNOWN or unacknowledged terminal episode blocks publication")
        rows = self.store.db.execute("SELECT record FROM " + STAGES + " WHERE state='checking'").fetchall()
        for row in rows:
            record = decode_data(row[0])
            tables = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (owned_module.CALLS,)).fetchone()
            need(tables is None or not self._pending(record["owner"]), "UNKNOWN", "UNKNOWN candidate work blocks publication")

    @mutating
    def publish(self, request_id, bundle_sha256, *, expected_head):
        """One SQLite CAS selects every policy field. No weights mutate here."""
        request_id = _identifier(request_id, "publication request")
        expected_head = detached(expected_head)
        request = {"kind": "publish", "bundle_sha256": bundle_sha256, "expected_head": detached(expected_head)}
        with self.store.transaction():
            self._guard()
            self._request_scope(request_id, OPERATIONS)
            operation = self._operation(request_id, request)
            if operation is not None:
                need(operation["state"] == "complete", "UNKNOWN", "publication lacks its atomic complete record")
                return decode_data(operation["result"])
            current = self._head()
            need(wire(current) == wire(expected_head), "STALE_HEAD", "publication expected head is stale")
            need(current is None or current["state"] == "ready", "FENCED", "fenced head permits only original recovery")
            self._drained()
            bundle = self._bundle(bundle_sha256)
            generation = 0 if current is None else current["generation"] + 1
            epoch = 0 if current is None else current["epoch"] + 1
            need(generation < 2**63 and epoch < 2**63, "EXHAUSTED", "publication counters exhausted")
            head = {"generation": generation, "epoch": epoch, "bundle_sha256": bundle_sha256,
                    "state": "ready", "reservation": None}
            self.store.db.execute("INSERT INTO " + GENERATIONS + " VALUES(?,?,?,?,NULL,?)",
                                  (generation, bundle_sha256, bundle["body_sha256"], None if current is None else current["generation"], request_id))
            if current is None:
                self.store.db.execute("INSERT INTO " + HEAD + " VALUES(1,?)", (encoded(head),))
            else:
                self.store.db.execute("UPDATE " + HEAD + " SET value=? WHERE id=1", (encoded(head),))
            receipt = {"schema": "hepta.joint-source-publication.v1", "request_id": request_id,
                       "previous": current, "head": head, "complete_bundle_selected": True,
                       "parameter_bytes_mutated": False, "external_action_authorized": False}
            self.store.db.execute("INSERT INTO " + OPERATIONS + " VALUES(?,?,'complete',?)", (request_id, encoded(request), encoded(receipt)))
            return detached(receipt)

    @mutating
    def rollback(self, request_id, ancestor_generation, *, expected_head):
        """Fence, then restore a complete ancestor as a new monotonic generation.

        Missing ancestry leaves the fence retained. A crash after fencing resumes
        only the original operation. Parameter inverse and publication are
        separate: this method selects immutable bytes; it does not mutate them.
        """
        request_id = _identifier(request_id, "rollback request")
        expected_head = detached(expected_head)
        need(type(ancestor_generation) is int and 0 <= ancestor_generation < 2**63, "ANCESTOR", "typed ancestor generation required")
        request = {"kind": "rollback", "ancestor_generation": ancestor_generation, "expected_head": detached(expected_head)}
        with self.store.lock:
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, OPERATIONS)
                operation = self._operation(request_id, request)
                if operation is not None:
                    if operation["state"] == "complete":
                        return decode_data(operation["result"])
                    need(operation["state"] == "fenced", "UNKNOWN", "rollback operation cannot be restarted")
                    fenced = self._head()
                    need(fenced["state"] == "fenced" and fenced["reservation"] == request_id,
                         "FENCED", "rollback fence belongs to a different operation")
                else:
                    current = self._head()
                    need(current is not None and wire(current) == wire(expected_head), "STALE_HEAD", "rollback expected head is stale")
                    need(current["state"] == "ready", "FENCED", "head already has another recovery fence")
                    self._drained()
                    need(ancestor_generation < current["generation"], "ANCESTOR", "rollback must select an earlier ancestor")
                    fenced = {**current, "epoch": current["epoch"] + 1, "state": "fenced", "reservation": request_id}
                    need(fenced["epoch"] < 2**63, "EXHAUSTED", "publication counters exhausted")
                    self.store.db.execute("UPDATE " + HEAD + " SET value=? WHERE id=1", (encoded(fenced),))
                    self.store.db.execute("INSERT INTO " + OPERATIONS + " VALUES(?,?,'fenced',NULL)", (request_id, encoded(request)))
            ancestry = self.store.db.execute("SELECT * FROM " + GENERATIONS + " WHERE generation=?", (ancestor_generation,)).fetchone()
            need(ancestry is not None, "ANCESTOR", "ancestor metadata is missing; fence retained")
            cursor = fenced["generation"]
            while cursor != ancestor_generation:
                link = self.store.db.execute("SELECT parent FROM " + GENERATIONS + " WHERE generation=?", (cursor,)).fetchone()
                need(link is not None and link[0] is not None and 0 <= link[0] < cursor,
                     "ANCESTOR", "ancestry is missing or corrupt; fence retained")
                cursor = link[0]
            bundle = self._bundle(ancestry["bundle_sha"])
            need(bundle["body_sha256"] == ancestry["body_sha"], "ANCESTOR", "ancestor body differs; fence retained")
            with self.store.transaction():
                self._guard()
                need(self._head() == fenced, "STALE_HEAD", "head changed while rollback was fenced")
                self._drained()
                head = {"generation": fenced["generation"] + 1, "epoch": fenced["epoch"] + 1,
                        "bundle_sha256": ancestry["bundle_sha"], "state": "ready", "reservation": None}
                need(head["generation"] < 2**63 and head["epoch"] < 2**63, "EXHAUSTED", "publication counters exhausted")
                self.store.db.execute("INSERT INTO " + GENERATIONS + " VALUES(?,?,?,?,?,?)",
                                      (head["generation"], head["bundle_sha256"], bundle["body_sha256"],
                                       fenced["generation"], ancestor_generation, request_id))
                self.store.db.execute("UPDATE " + HEAD + " SET value=? WHERE id=1", (encoded(head),))
                receipt = {"schema": "hepta.joint-source-rollback.v1", "request_id": request_id,
                           "previous": expected_head, "fence": fenced, "head": head, "restored_from": ancestor_generation,
                           "complete_bundle_restored": True, "parameter_bytes_mutated": False,
                           "external_action_authorized": False}
                self.store.db.execute("UPDATE " + OPERATIONS + " SET state='complete',result=? WHERE request_id=?",
                                      (encoded(receipt), request_id))
                return detached(receipt)

    def _episode(self, episode_id):
        row = self.store.db.execute("SELECT * FROM " + EPISODES + " WHERE episode_id=?", (episode_id,)).fetchone()
        need(row is not None, "EPISODE", "episode has no original bundle binding")
        record = decode_data(row["record"])
        need(record["namespace"] == self.namespace and record["episode_id"] == episode_id,
             "EPISODE", "episode namespace or identity changed")
        bundle = self._bundle(record["head"]["bundle_sha256"])
        generation = self.store.db.execute("SELECT bundle_sha FROM " + GENERATIONS + " WHERE generation=?",
                                           (record["head"]["generation"],)).fetchone()
        need(generation is not None and generation[0] == record["head"]["bundle_sha256"],
             "EPISODE", "episode no longer binds its original published bundle")
        identity = {"authority": self.authority_sha256, "episode_id": episode_id, "head": record["head"]}
        expected_name = "joint-episode/" + digest(identity)
        expected_binding = {"schema": "hepta.joint-source-episode-owner.v1", **identity,
            "roles": self._plan(("root", "affine")),
            "ndu_root_coin": root_coin_owner_binding(self.namespace, bundle["root_manifest"])}
        need(record["owner"] == expected_name and record["binding"] == expected_binding,
             "EPISODE", "episode owner or actual role plan changed")
        return row, record, bundle

    def _eligible(self, record):
        head = self._head()
        need(head == record["head"] and head["state"] == "ready", "STALE_EPISODE", "episode cannot execute under a different head")
        self._no_unknown_work()

    def _call(self, request_id, request):
        row = self.store.db.execute("SELECT * FROM " + CALLS + " WHERE request_id=?", (request_id,)).fetchone()
        if row is not None:
            need(row["request"] == encoded(request), "CONFLICT", "episode request key has different frozen content")
        return row

    def _unknown(self, episode_id, request_id, owner):
        if self._pending(owner):
            with self.store.transaction():
                self.store.db.execute("UPDATE " + EPISODES + " SET state='unknown' WHERE episode_id=?", (episode_id,))
                self.store.db.execute("UPDATE " + CALLS + " SET state='unknown' WHERE request_id=? AND state='pending'", (request_id,))
            raise JointRejected("UNKNOWN", "unfinished owned call retains episode, original draw and both role plans")

    def _complete_call(self, request_id, request, action, native_evidence):
        receipt = {"schema": "hepta.joint-source-decision.v1", "request_id": request_id, **request,
                   "action": action, "evidence": native_evidence, "external_action_authorized": False,
                   "terminal_action": action in TERMINAL_ACTIONS}
        with self.store.transaction():
            self._guard()
            row, record, _bundle = self._episode(request["episode_id"])
            current = self._call(request_id, request)
            need(current is not None and current["state"] == "pending", "CALL", "original pending call changed")
            self._eligible(record)
            need(row["last_step"] == request["step"] - 1, "ORDER", "episode cursor advanced before decision commit")
            self.store.db.execute("UPDATE " + CALLS + " SET state='complete',result=? WHERE request_id=?", (encoded(receipt), request_id))
            self.store.db.execute("UPDATE " + EPISODES + " SET state=?,last_step=?,last_node=?,last_action=?,last_result=? WHERE episode_id=?",
                                  ("terminal" if action in TERMINAL_ACTIONS else "active", request["step"], request["node"],
                                   action, encoded(receipt), request["episode_id"]))
        return detached(receipt)

    @mutating
    def begin_episode(self, request_id, episode_id, *, expected_head, root_observation):
        """Commit episode lineage before the existing root coordinator draws."""
        request_id = _identifier(request_id, "episode root request")
        expected_head = detached(expected_head)
        episode_id = _identifier(episode_id, "episode_id")
        root_observation = detached(root_observation)
        need(wire(root_observation) == wire(self.catalog["root_observation"]), "OBSERVATION", "root state, fee or source identity differs")
        request = {"kind": "root", "episode_id": episode_id, "head": detached(expected_head),
                   "step": 0, "node": 0, "root_observation": root_observation}
        with self.store.lock:
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, CALLS)
                call = self._call(request_id, request)
                if call is not None:
                    if call["state"] == "complete":
                        self._episode(episode_id)
                        return decode_data(call["result"])
                    need(call["state"] != "cancelled", "CANCELLED", "unstarted episode remains consumed after explicit abort")
                    need(call["state"] == "pending", "UNKNOWN", "root invocation cannot be repeated or redrawn")
                    row, record, bundle = self._episode(episode_id)
                    need(row["last_step"] == -1 and row["state"] == "prepared", "ORDER", "root is advanced or being closed")
                else:
                    need(expected_head is not None and wire(self._head()) == wire(expected_head) and expected_head["state"] == "ready",
                         "STALE_HEAD", "new episode requires current complete ready head")
                    existing = self.store.db.execute("SELECT 1 FROM " + EPISODES + " WHERE episode_id=?", (episode_id,)).fetchone()
                    need(existing is None, "CONFLICT", "episode is permanently bound to its original root request")
                    need(self.store.db.execute("SELECT COUNT(*) FROM " + EPISODES).fetchone()[0] < 32,
                         "LIMIT", "finite component authority is limited to 32 retained episodes")
                    bundle = self._bundle(expected_head["bundle_sha256"])
                    identity = {"authority": self.authority_sha256, "episode_id": episode_id, "head": detached(expected_head)}
                    binding = {"schema": "hepta.joint-source-episode-owner.v1", **identity,
                        "roles": self._plan(("root", "affine")),
                        "ndu_root_coin": root_coin_owner_binding(self.namespace, bundle["root_manifest"])}
                    record = {"namespace": self.namespace, "episode_id": episode_id, "head": detached(expected_head),
                              "owner": "joint-episode/" + digest(identity), "binding": binding,
                              "root_request_id": request_id, "created_ns": str(time.time_ns())}
                    self.store.db.execute("INSERT INTO " + EPISODES + " VALUES(?,?,'prepared',-1,0,NULL,NULL,NULL)",
                                          (episode_id, encoded(record)))
                    self.store.db.execute("INSERT INTO " + CALLS + " VALUES(?,?,0,?,'pending',NULL)", (request_id, episode_id, encoded(request)))
                self._eligible(record)
            owner = self._open_owner(record["owner"], record["binding"], ("root", "affine"))
            self._unknown(episode_id, request_id, owner.owner)
            gate = OwnedEpisodeRootCoin(owner, "root", self.namespace, bundle["root_manifest"])
            try:
                result = gate.decide(episode_id, bundle["body"]["root_sha256"])
                return self._complete_call(request_id, request, result["native_result"]["values"][0], result)
            except BaseException:
                self._unknown(episode_id, request_id, owner.owner)
                raise

    @mutating
    def continue_episode(self, request_id, episode_id, *, node, emission, observation):
        """Execute the fixed row only after a source-graph successor is observed."""
        request_id = _identifier(request_id, "continuation request")
        episode_id = _identifier(episode_id, "episode_id")
        need(type(node) is int and type(emission) is int, "OBSERVATION", "typed source node and emission required")
        source_rows = {row["observation"]["node"]: row for row in self.catalog["rows"]}
        need(node in source_rows, "OBSERVATION", "row outside the original positive-support continuation")
        source = source_rows[node]
        observation = detached(observation)
        need(wire(observation) == wire(source["observation"]), "OBSERVATION", "state, fee, features, decoder or control differs")
        with self.store.lock:
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, CALLS)
                row, record, bundle = self._episode(episode_id)
                request = {"kind": "continuation", "episode_id": episode_id, "head": record["head"],
                           "step": source["observation"]["tick"], "node": node, "emission": emission, "observation": observation}
                call = self._call(request_id, request)
                if call is not None:
                    if call["state"] == "complete":
                        return decode_data(call["result"])
                    need(call["state"] == "pending", "UNKNOWN", "unknown continuation cannot be replayed")
                self._eligible(record)
                need(row["state"] == "active" and row["last_step"] == request["step"] - 1,
                     "ORDER", "row is not the next active episode step")
                successors = (self.catalog["root_wait_successors"] if row["last_node"] == 0
                              else source_rows[row["last_node"]]["target_successors"])
                need({"child": node, "emission": emission} in successors, "ORDER", "observed emission is not a source policy successor")
                if call is None:
                    prior = self.store.db.execute("SELECT request_id FROM " + CALLS + " WHERE episode_id=? AND step=?",
                                                  (episode_id, request["step"])).fetchone()
                    need(prior is None, "CONFLICT", "episode step already binds its original request key")
                    self.store.db.execute("INSERT INTO " + CALLS + " VALUES(?,?,?,?,'pending',NULL)",
                                          (request_id, episode_id, request["step"], encoded(request)))
            owner = self._open_owner(record["owner"], record["binding"], ("root", "affine"))
            self._unknown(episode_id, request_id, owner.owner)
            try:
                evidence = self._native_affine(owner, "joint-step/" + str(request["step"]), bundle["body"], source)
                return self._complete_call(request_id, request, evidence["action"], evidence)
            except BaseException:
                self._unknown(episode_id, request_id, owner.owner)
                raise

    @mutating
    def finish_episode(self, request_id, episode_id, *, terminal_receipt_sha256):
        """Acknowledge the current returned terminal decision and safely close.

        This is an administrator's source-episode completion acknowledgement,
        not evidence that a broker consumed an action exactly once. UNKNOWN and
        nonterminal decisions cannot be acknowledged into a publishable state.
        A failed close raises and leaves its original intent; it never emits a
        false successful terminal receipt or discards a pending native call.
        """
        request_id = _identifier(request_id, "finish request")
        episode_id = _identifier(episode_id, "episode_id")
        request = {"kind": "finish", "episode_id": episode_id, "terminal_receipt_sha256": terminal_receipt_sha256}
        with self.store.lock:
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, OPERATIONS)
                operation = self._operation(request_id, request)
                if operation is not None and operation["state"] == "complete":
                    return decode_data(operation["result"])
                row, record, _bundle = self._episode(episode_id)
                need(row["state"] in ("terminal", "closing") and row["last_action"] in TERMINAL_ACTIONS,
                     "NOT_TERMINAL", "active or UNKNOWN episode has no completed terminal decision")
                need(type(terminal_receipt_sha256) is str and digest(decode_data(row["last_result"])) == terminal_receipt_sha256,
                     "TERMINAL_BINDING", "acknowledgement does not bind the last returned decision and bundle")
                pending = self.store.db.execute("SELECT request_id FROM " + CALLS + " WHERE episode_id=? AND state!='complete'",
                                                (episode_id,)).fetchone()
                need(pending is None and not self._pending(record["owner"]), "UNKNOWN", "unfinished episode cannot close")
                if operation is None:
                    need(row["finish_request"] is None, "CONFLICT", "episode has an original close request")
                    self.store.db.execute("INSERT INTO " + OPERATIONS + " VALUES(?,?,'closing',NULL)", (request_id, encoded(request)))
                    self.store.db.execute("UPDATE " + EPISODES + " SET state='closing',finish_request=? WHERE episode_id=?",
                                          (request_id, episode_id))
                else:
                    need(operation["state"] == "closing" and row["finish_request"] == request_id,
                         "CONFLICT", "close recovery must retain the original request")
            close = OwnedSlotLeases.close_existing(self.service, record["owner"], record["binding"],
                                                   expected_acquisitions=self._plan(("root", "affine")))
            if not close["closed"]:
                with self.store.transaction():
                    self.store.db.execute("UPDATE " + OPERATIONS + " SET result=? WHERE request_id=?", (encoded({"incomplete_close": close}), request_id))
                raise JointRejected("UNKNOWN", "episode cleanup is unresolved; publication remains blocked")
            with self.store.transaction():
                self._guard()
                row, current_record, _bundle = self._episode(episode_id)
                need(row["state"] == "closing" and row["finish_request"] == request_id and current_record == record,
                     "EPISODE", "episode binding changed during close")
                result = {"schema": "hepta.joint-source-episode-closed.v1", "request_id": request_id,
                          "episode_id": episode_id, "head": record["head"], "terminal_receipt_sha256": terminal_receipt_sha256,
                          "closed": True, "owner_close": close, "external_action_consumption_verified": False}
                self.store.db.execute("UPDATE " + EPISODES + " SET state='closed' WHERE episode_id=?", (episode_id,))
                self.store.db.execute("UPDATE " + OPERATIONS + " SET state='complete',result=? WHERE request_id=?", (encoded(result), request_id))
                return detached(result)

    def inspect_episode(self, episode_id):
        """Return retained lineage and original call states without recovery."""
        episode_id = _identifier(episode_id, "episode_id")
        with self.store.lock:
            self._guard()
            row, record, bundle = self._episode(episode_id)
            calls = [dict(item) for item in self.store.db.execute(
                "SELECT request_id,step,state FROM " + CALLS + " WHERE episode_id=? ORDER BY step", (episode_id,))]
            pending_owned = [item[0] for item in self._pending(record["owner"])]
            return {"episode_id": episode_id, "state": row["state"], "record": record,
                    "effective_state": "unknown" if pending_owned else row["state"], "pending_owned": pending_owned,
                    "threshold": bundle["body"]["threshold"], "parameters": bundle["body"]["parameters"],
                    "last_step": row["last_step"], "last_node": row["last_node"], "last_action": row["last_action"],
                    "last_result": decode_data(row["last_result"]) if row["last_result"] else None, "calls": calls,
                    "read_only": True, "native_execution_performed": False}

    @mutating
    def abort_unstarted_episode(self, request_id, episode_id):
        """Close a partial acquisition only with durable proof of zero dispatch.

        No root draw, no owned invocation of any state, and no completed source
        step may exist. The episode and original request remain consumed. This
        cannot clear UNKNOWN or convert a missing owner into a cleanup success.
        """
        request_id = _identifier(request_id, "unstarted abort request")
        episode_id = _identifier(episode_id, "episode_id")
        request = {"kind": "abort_unstarted", "episode_id": episode_id}
        with self.store.lock:
            with self.store.transaction():
                self._guard()
                self._request_scope(request_id, OPERATIONS)
                operation = self._operation(request_id, request)
                if operation is not None and operation["state"] == "complete":
                    return decode_data(operation["result"])
                row, record, _bundle = self._episode(episode_id)
                need(row["state"] in ("prepared", "aborting") and row["last_step"] == -1,
                     "STARTED", "episode cannot prove absence of execution")
                native = self.store.db.execute("SELECT 1 FROM " + owned_module.CALLS + " WHERE owner=? LIMIT 1", (record["owner"],)).fetchone()
                need(native is None, "STARTED", "owned invocation history cannot be discarded")
                gate_table = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (gate_module.EPISODES,)).fetchone()
                draw = (self.store.db.execute("SELECT 1 FROM " + gate_module.EPISODES + " WHERE namespace=? AND episode_id=?",
                                              (self.namespace, episode_id)).fetchone() if gate_table else None)
                need(draw is None, "STARTED", "committed draw prevents unstarted abort")
                if operation is None:
                    need(row["finish_request"] is None, "CONFLICT", "episode already has a close request")
                    self.store.db.execute("INSERT INTO " + OPERATIONS + " VALUES(?,?,'aborting',NULL)", (request_id, encoded(request)))
                    self.store.db.execute("UPDATE " + EPISODES + " SET state='aborting',finish_request=? WHERE episode_id=?", (request_id, episode_id))
                else:
                    need(operation["state"] == "aborting" and row["finish_request"] == request_id,
                         "CONFLICT", "abort recovery must retain its original key")
            close = OwnedSlotLeases.close_existing(self.service, record["owner"], record["binding"],
                                                   expected_acquisitions=self._plan(("root", "affine")))
            need(close["closed"], "UNKNOWN", "partial acquisition cleanup remains blocked")
            with self.store.transaction():
                self._guard()
                row, current, _bundle = self._episode(episode_id)
                need(current == record and row["state"] == "aborting" and row["finish_request"] == request_id,
                     "EPISODE", "partial acquisition binding changed during abort")
                need(self.store.db.execute("SELECT 1 FROM " + owned_module.CALLS + " WHERE owner=? LIMIT 1", (record["owner"],)).fetchone() is None,
                     "STARTED", "owned history appeared during abort; no successful abort receipt")
                gate_table_now = self.store.db.execute("SELECT name FROM sqlite_master WHERE name=?", (gate_module.EPISODES,)).fetchone()
                if gate_table_now:
                    need(self.store.db.execute("SELECT 1 FROM " + gate_module.EPISODES + " WHERE namespace=? AND episode_id=?",
                                               (self.namespace, episode_id)).fetchone() is None,
                         "STARTED", "root draw appeared during abort; no successful abort receipt")
                result = {"schema": "hepta.joint-source-unstarted-abort.v1", "episode_id": episode_id,
                          "request_id": request_id, "closed": True, "zero_owned_invocations": True,
                          "no_committed_draw": True, "original_request_consumed": True, "owner_close": close}
                self.store.db.execute("UPDATE " + EPISODES + " SET state='closed' WHERE episode_id=?", (episode_id,))
                self.store.db.execute("UPDATE " + CALLS + " SET state='cancelled' WHERE episode_id=? AND state='pending'", (episode_id,))
                self.store.db.execute("UPDATE " + OPERATIONS + " SET state='complete',result=? WHERE request_id=?", (encoded(result), request_id))
                return detached(result)

    def selected_parameters(self):
        """Read exact immutable bytes selected by the whole-bundle head."""
        with self.store.lock:
            self._guard()
            head = self._head()
            need(head is not None and head["state"] == "ready", "FENCED", "no ready complete policy selected")
            bundle = self._bundle(head["bundle_sha256"])
            candidate = self.catalog["candidates"][bundle["body"]["label"]]
            raw = bytes.fromhex(candidate["words_hex"])
            need(pin(raw) == bundle["body"]["parameters"], "PARAMETERS", "selected parameter bytes differ")
            return raw, detached(bundle["body"])
