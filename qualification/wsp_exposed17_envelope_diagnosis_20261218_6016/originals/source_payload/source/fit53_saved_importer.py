"""Read saved Fit53 policies and adapt its raw finite laws exactly.

No model is loaded or executed. All saved values are directly substituted in
the original Bellman equations by the unchanged attribution primitive.
"""
import gzip
import hashlib
import io
import json
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from saved_policy_defect_decomposition import first_divergence

LAWS = ("independent", "learned")
TERMINAL = (0, 4, 5)
EXPECTED_MANIFEST_SHA256 = "08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stored_word(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite stored numeric word")
    converted = float(value)
    need(type(value) is not int or int(converted) == value, "exact integer conversion")
    return F.from_float(converted)


def import_law(world, name):
    """Normalize each raw mass row and fold the edge-specific fees into reward.

    The original evaluator uses sum(p * (V[child] - fee)), with p equal to
    the stored binary64 mass divided by its exact row sum. Therefore its
    graph adapter is r=-sum(p*fee), P[child]=p. Rounding a normalized float
    first or subtracting a single unweighted fee changes the saved law.
    """
    need(name in LAWS and set(world["raw_laws"]) == set(LAWS), "two fixed laws")
    raw = world["raw_laws"][name]
    need(set(raw) == {"posterior", "terminal_rewards", "edges", "probability_sum_error_max"},
         "complete original four-key raw law")
    states, masks = world["states"], world["masks"]
    n = len(states)
    need(0 < n <= 4096 and all(len(raw[k]) == n for k in ("posterior", "terminal_rewards", "edges"))
         and len(masks) == n, "bounded complete graph extent")
    need(type(world["root"]) is int and 0 <= world["root"] < n, "legal root")
    stored_word(raw["probability_sum_error_max"])
    graph = []
    edge_count = 0
    for i, state in enumerate(states):
        need(type(state["tick"]) is int and 0 <= state["tick"] <= 6, "frozen clock domain")
        need(len(masks[i]) == 6 and all(type(x) is bool for x in masks[i]) and any(masks[i]),
             "complete legal mask")
        need(0 <= stored_word(raw["posterior"][i]) <= 1, "posterior domain")
        need(len(raw["terminal_rewards"][i]) == 6 and len(raw["edges"][i]) == 3,
             "six rewards and three continuation rows")
        rewards = tuple(map(stored_word, raw["terminal_rewards"][i]))
        row = {a: (rewards[a], []) for a in TERMINAL if masks[i][a]}
        for a in (1, 2, 3):
            edges = raw["edges"][i][a - 1]
            need(type(edges) is list, "stored continuation list")
            if not masks[i][a]:
                need(not edges, "illegal action has no edges")
                continue
            need(0 < len(edges) <= 64, "complete bounded continuation")
            words = []
            for item in edges:
                need(type(item) is list and len(item) == 3, "mass child fee triple")
                mass, child, fee = item
                need(type(child) is int and i < child < n
                     and type(states[child]["tick"]) is int
                     and states[child]["tick"] == state["tick"] + 1,
                     "strict one-tick finite DAG")
                mass, fee = stored_word(mass), stored_word(fee)
                need(mass >= 0 and fee >= 0, "nonnegative mass and fee")
                words.append((mass, child, fee))
            total = sum((mass for mass, _, _ in words), F(0))
            need(total > 0, "positive total mass")
            reward = -sum((mass * fee / total for mass, _, fee in words), F(0))
            transitions = [(child, mass / total) for mass, child, _ in words]
            need(sum((p for _, p in transitions), F(0)) == 1, "exact normalized mass")
            row[a] = reward, transitions
            edge_count += len(words)
            need(edge_count <= 16384, "existing attribution edge bound")
        graph.append(row)
    return graph, {"states": n, "legal_action_rows": sum(map(len, graph)),
                   "raw_edge_records": edge_count, "normalization": "exact binary64 word fractions"}


def decode_values(obj, n):
    need(type(obj) is dict and set(obj) == {"encoding", "table", "indices"}
         and obj["encoding"] == "hex rational table and full integer indices", "value-table schema")
    need(type(obj["table"]) is list and 0 < len(obj["table"]) <= 2 * n,
         "bounded exact value table")
    table = []
    for pair in obj["table"]:
        need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
             "hex numerator denominator pair")
        numerator, denominator = (int(x, 16) for x in pair)
        need(denominator > 0, "positive saved denominator")
        table.append(F(numerator, denominator))
    need(set(obj["indices"]) == set(LAWS), "exact law index keys")
    result = {}
    for name in LAWS:
        indices = obj["indices"][name]
        need(type(indices) is list and len(indices) == n
             and all(type(i) is int and 0 <= i < len(table) for i in indices),
             "complete valid exact value indices")
        result[name] = [table[i] for i in indices]
    return result


def validate_forward(world, arrays):
    n = len(world["states"])
    q, actions = arrays["q"], arrays["actions"]
    need(q.shape == (n, 6) and actions.shape == (n,) and np.isfinite(q).all(),
         "complete finite saved scores/actions")
    need(np.issubdtype(actions.dtype, np.integer) and not np.issubdtype(actions.dtype, np.bool_),
         "stored integral actions")
    policy = actions.tolist()
    for i, action in enumerate(policy):
        legal = [a for a in range(6) if world["masks"][i][a]]
        need(legal and type(action) is int and action == max(legal, key=lambda a: float(q[i, a])),
             "saved first-legal-argmax agreement")
    return policy


class Reader:
    """Read only exact relative files declared in the original science manifest."""
    def __init__(self, root, manifest, expected_sha256=EXPECTED_MANIFEST_SHA256):
        self.root = Path(root).resolve()
        raw = Path(manifest).read_bytes()
        need(sha(raw) == expected_sha256, "original science manifest identity")
        items = json.loads(raw)["files"]
        self.rows = {}
        for item in items:
            rel = item["path"]
            need(type(rel) is str and rel and not Path(rel).is_absolute()
                 and ".." not in Path(rel).parts and rel not in self.rows,
                 "unique contained manifest path")
            need(type(item["bytes"]) is int and 0 <= item["bytes"] <= 128 * 1024 * 1024
                 and type(item["sha256"]) is str and len(item["sha256"]) == 64,
                 "bounded original manifest entry")
            self.rows[rel] = item
        self.manifest_sha256 = sha(raw)
        self.ledger = []

    def raw(self, rel):
        need(rel in self.rows, "read declared original science file")
        path = (self.root / rel).resolve()
        need(path.is_relative_to(self.root) and path.is_file(), "contained regular file")
        before = path.stat()
        raw = path.read_bytes()
        after = path.stat()
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stamp(before) == stamp(after), "stable original file read")
        pin = self.rows[rel]
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "exact input bytes: " + rel)
        self.ledger.append({"path": rel, "bytes": len(raw), "sha256": sha(raw)})
        return raw

    def obj(self, rel):
        raw = self.raw(rel)
        return json.loads(gzip.decompress(raw) if rel.endswith(".gz") else raw)

    def arrays(self, rel):
        with np.load(io.BytesIO(self.raw(rel)), allow_pickle=False) as arrays:
            return {key: arrays[key].copy() for key in arrays.files}


def analyze_world(reader, item):
    key = item["key"]
    need(type(key) is str and Path(key).name == key and key not in ("", ".", ".."), "world key")
    need(item["stratum"] in ("old33", "new128"), "only exposed design worlds")
    world = reader.obj("inputs/worlds/" + key + "/WORLD.private.json.gz")
    n = len(world["states"])
    need(n == item["states"] and world["root"] == item["root"], "indexed complete world")
    records, values, actions = {}, {}, {}
    paths = {"A3": "output/same_platform_directA3/replay/", "BP4": "output/candidate_04/replay/"}
    for role, prefix in paths.items():
        records[role] = reader.arrays(prefix + key + ".npz")
        values[role] = decode_values(reader.obj(prefix + key + ".values.private.json.gz"), n)
        actions[role] = validate_forward(world, records[role])
    laws, counts = {}, {"saved_argmax_checks": 2 * n, "raw_graph_action_rows": 0,
                        "raw_graph_edge_records": 0, "saved_bellman_substitutions": 0,
                        "new_shared_prefix_mass_updates": 0}
    for name in LAWS:
        graph, receipt = import_law(world, name)
        result = first_divergence(graph, actions["A3"], actions["BP4"],
                                  values["A3"][name], values["BP4"][name], world["root"])
        for row in result["frontier"]:
            row["tick"] = world["states"][row["state"]]["tick"]
        laws[name] = {"direction": "BP4 minus A3", "graph": receipt, **result}
        counts["raw_graph_action_rows"] += receipt["legal_action_rows"]
        counts["raw_graph_edge_records"] += receipt["raw_edge_records"]
        for field in ("saved_bellman_substitutions", "new_shared_prefix_mass_updates"):
            counts[field] += result[field]
    return {"world": key, "stratum": item["stratum"], "states": n, "root": world["root"],
            "laws": laws, "counts": counts}
