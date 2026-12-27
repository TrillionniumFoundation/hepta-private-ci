"""Persist one root draw before invoking an owner-bound native HIA gate.

The trusted caller owns episode/root identity and policy admission. This module
binds those identities and an opaque continuation identity; it does not execute
or qualify the continuation. Owner names, hashes and namespaces are not authority.
An unfinished owned invocation stays UNKNOWN and never receives a new draw.
"""
from __future__ import annotations

from hashlib import sha256
from os import urandom
from pathlib import Path
import time

from .hia_agent_store import decode_data, reject, uint64, wire
from .hia_owned_leases import _identifier


EPISODES = "hia_episode_root_coins_v1"
MANIFEST_FIELDS = {
    "schema", "threshold", "root_sha256", "policy_sha256",
    "continuation_sha256", "quality_record_sha256", "operator",
}


def _hash(value, label):
    if (type(value) is not str or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)):
        reject("E_HIA_ROOT_COIN_ARGUMENT", label + " must be a lowercase SHA256 identity")
    return value


def _manifest(value):
    if type(value) is not dict or set(value) != MANIFEST_FIELDS:
        reject("E_HIA_ROOT_COIN_ARGUMENT", "manifest must have the exact v1 fields")
    value = decode_data(wire(value))
    if value["schema"] != "hepta.ndu.episode-root-coin-manifest.v1":
        reject("E_HIA_ROOT_COIN_ARGUMENT", "unsupported root-coin manifest schema")
    if type(value["threshold"]) is not int or not 0 <= value["threshold"] < 2**32:
        reject("E_HIA_ROOT_COIN_ARGUMENT", "threshold must be an unsigned 32-bit integer")
    for field in ("root_sha256", "policy_sha256", "continuation_sha256", "quality_record_sha256"):
        _hash(value[field], field)
    operator = value["operator"]
    if type(operator) is not dict or set(operator) != {"slot", "generation", "artifact"}:
        reject("E_HIA_ROOT_COIN_ARGUMENT", "operator must bind slot, generation and artifact")
    _identifier(operator["slot"], "operator slot")
    uint64(operator["generation"], "operator generation")
    if type(operator["artifact"]) is not dict or not operator["artifact"]:
        reject("E_HIA_ROOT_COIN_ARGUMENT", "operator artifact must be a complete reference")
    return value


def root_coin_owner_binding(namespace, manifest):
    """Binding to include under ``ndu_root_coin`` when constructing the owner.

    The source identity keeps a changed coordinator from silently taking over a
    retained episode. Recovery must use the original pinned implementation.
    """
    namespace = _identifier(namespace, "episode namespace")
    manifest = _manifest(manifest)
    return {
        "schema": "hepta.ndu.episode-root-coin-owner.v1",
        "namespace": namespace,
        "manifest_sha256": sha256(wire(manifest)).hexdigest(),
        "coordinator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
    }


class OwnedEpisodeRootCoin:
    """One durable decision per (trusted namespace, episode) in this journal.

    The native entry is the qualified ``root_action(u32, u32) -> u8`` operator.
    It returns WAIT=1 for draw<threshold and SUBMIT_0=4 otherwise. The namespace
    must be retained across policy generations. A new owner or manifest cannot
    reinterpret an already recorded episode, even when its threshold is equal.
    """

    def __init__(self, leases, acquire_request_id, namespace, manifest):
        self.leases, self.store = leases, leases.store
        self.acquire_request_id = _identifier(acquire_request_id, "acquisition request_id")
        self.namespace = _identifier(namespace, "episode namespace")
        self._manifest_wire = wire(_manifest(manifest))
        manifest = self.manifest
        self.binding = root_coin_owner_binding(namespace, manifest)
        self.manifest_sha256 = self.binding["manifest_sha256"]
        owner_binding = decode_data(leases.binding)["session"]
        if owner_binding.get("ndu_root_coin") != self.binding:
            reject("E_HIA_ROOT_COIN_BINDING", "owner does not bind this episode coordinator and manifest")
        leases._guard()
        with self.store.transaction():
            leases._owner()
            row = leases._lease_row(self.acquire_request_id)
            request = decode_data(row["request"])
            operator = manifest["operator"]
            if request != {"target_slot": operator["slot"],
                           "expected_generation": operator["generation"],
                           "expected_artifact": operator["artifact"]}:
                reject("E_HIA_ROOT_COIN_BINDING", "root gate lease differs from the frozen operator")
            self.store.db.execute("CREATE TABLE IF NOT EXISTS " + EPISODES + " ("
                                  "namespace TEXT NOT NULL, episode_id TEXT NOT NULL, "
                                  "request TEXT NOT NULL, draw INTEGER NOT NULL CHECK(draw>=0 AND draw<4294967296), "
                                  "state TEXT NOT NULL CHECK(state IN ('prepared','complete','failed')), "
                                  "result TEXT, prepared_ns TEXT NOT NULL, completed_ns TEXT, "
                                  "PRIMARY KEY(namespace,episode_id))")

    @property
    def manifest(self):
        """A detached view; mutation cannot change the retained configuration."""
        return decode_data(self._manifest_wire)

    def _request(self, episode_id, root_sha256):
        episode_id = _identifier(episode_id, "episode_id")
        _hash(root_sha256, "observed root identity")
        if root_sha256 != self.manifest["root_sha256"]:
            reject("E_HIA_ROOT_COIN_ROOT", "observed root differs from the admitted root identity")
        content = {
            "schema": "hepta.ndu.episode-root-coin-request.v1",
            "namespace": self.namespace, "episode_id": episode_id,
            "owner": self.leases.owner, "acquire_request_id": self.acquire_request_id,
            "manifest_sha256": self.manifest_sha256, "root_sha256": root_sha256,
        }
        content["native_request_id"] = "ndu-root/" + sha256(wire(content)).hexdigest()
        return content, wire(content).decode("utf-8")

    def _row(self, episode_id, request):
        row = self.store.db.execute("SELECT * FROM " + EPISODES
                                    + " WHERE namespace=? AND episode_id=?",
                                    (self.namespace, episode_id)).fetchone()
        if row is not None and row["request"] != request:
            reject("E_HIA_ROOT_COIN_CONFLICT", "episode already binds a different owner, manifest or request")
        return row

    def _prepare(self, episode_id, request):
        self.leases._guard()
        with self.store.transaction():
            owner = self.leases._owner()
            row = self._row(episode_id, request)
            if row is None:
                lease = self.leases._lease_row(self.acquire_request_id)
                if owner["state"] != "open" or lease["state"] != "active":
                    reject("E_HIA_ROOT_COIN_CLOSED", "closed owner cannot admit a new episode")
                if self.leases._pending(self.acquire_request_id):
                    reject("E_HIA_OWNED_INVOCATION_UNKNOWN", "unfinished invocation prevents a new root draw")
                # All 2**32 words have one four-byte encoding. No float scaling,
                # modulus or outcome-dependent rejection changes their masses.
                draw = int.from_bytes(urandom(4), "little", signed=False)
                self.store.db.execute("INSERT INTO " + EPISODES
                                      + " VALUES (?,?,?,?,'prepared',NULL,?,NULL)",
                                      (self.namespace, episode_id, request, draw, str(time.time_ns())))
                row = self._row(episode_id, request)
            return dict(row)

    def decide(self, episode_id, root_sha256):
        """Recover the same draw/request, execute once or replay a confirmed result.

        A crash before the draw transaction commits has dispatched no native
        work. After that commit, every attempt uses the saved word and original
        owned invocation key. The owned ledger alone decides whether that key
        is new, complete or UNKNOWN; this coordinator never resets it.
        """
        content, request = self._request(episode_id, root_sha256)
        row = self._prepare(episode_id, request)
        if row["state"] == "complete":
            return decode_data(row["result"])
        if row["state"] == "failed":
            reject("E_HIA_ROOT_COIN_RESULT", "retained native result failed the root-gate contract")
        draw = row["draw"]
        threshold = self.manifest["threshold"]
        native = self.leases.invoke(self.acquire_request_id, content["native_request_id"],
                                    "root_action", [draw, threshold])
        expected = 1 if draw < threshold else 4
        values = native.get("values")
        correct = (native.get("status") == "returned"
                   and native.get("termination_confirmed") is True
                   and type(values) is list and len(values) == 1
                   and type(values[0]) is int and values[0] == expected)
        receipt = {
            **content, "schema": "hepta.ndu.episode-root-coin-result.v1",
            "draw": draw, "threshold": threshold,
            "state": "complete" if correct else "failed", "native_result": native,
        }
        encoded = wire(receipt).decode("utf-8")
        with self.store.transaction():
            self.leases._owner()
            current = self._row(episode_id, request)
            if current is None or current["draw"] != draw:
                reject("E_HIA_ROOT_COIN_BINDING", "episode binding changed before result commit")
            if current["state"] != "prepared":
                if current["result"] != encoded:
                    reject("E_HIA_ROOT_COIN_BINDING", "completed episode has different retained evidence")
            else:
                self.store.db.execute("UPDATE " + EPISODES
                                      + " SET state=?,result=?,completed_ns=? WHERE namespace=? AND episode_id=?",
                                      (receipt["state"], encoded, str(time.time_ns()), self.namespace, episode_id))
        if not correct:
            reject("E_HIA_ROOT_COIN_RESULT", "native result failed the exact unsigned root-gate contract")
        return decode_data(encoded)

    def inspect(self, episode_id, root_sha256):
        """Read retained episode evidence without sampling or invoking native code."""
        _content, request = self._request(episode_id, root_sha256)
        self.leases._guard()
        with self.store.transaction():
            self.leases._owner()
            row = self._row(episode_id, request)
            if row is None:
                return {"namespace": self.namespace, "episode_id": episode_id, "state": "absent"}
            return {"namespace": self.namespace, "episode_id": episode_id,
                    "state": row["state"], "draw": row["draw"],
                    "request": decode_data(row["request"]),
                    "result": decode_data(row["result"]) if row["result"] else None}
