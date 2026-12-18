"""Exact empirical joint-observation reference; no Rust or authority emulation."""
from dataclasses import dataclass, replace
from fractions import Fraction
import hashlib
import json
import re

SCALE = 1 << 32
MAX_SAMPLES = 16_384
MAX_ATOMS = 1_024
BITS = 4_096
ID = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
ROW_KEYS = frozenset(("sample_id", "state_id", "action_id", "next_state_id",
                      "outcome", "evidence_digest"))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sid(value):
    need(type(value) is str and len(value) <= 128 and ID.fullmatch(value),
         "StableId stable-v1")
    return value


def digest(value):
    need(type(value) is str and len(value) == 64 and HEX.fullmatch(value)
         and value != "0" * 64, "nonzero Digest32")
    return value


def integer(value, lower, upper, label):
    need(type(value) is int and lower <= value <= upper, label)
    return value


def rational(value):
    need(type(value) in (int, Fraction), "exact rational required")
    result = Fraction(value)
    need(result.numerator.bit_length() <= BITS
         and result.denominator.bit_length() <= BITS, "rational bit cap")
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def seal(domain, value):
    return hashlib.sha256(domain.encode("ascii") + b"\0" + canonical(value)).hexdigest()


@dataclass(frozen=True)
class Atom:
    next_state_id: str
    outcome: int
    count: int


@dataclass(frozen=True)
class Cell:
    state_id: str
    action_id: str
    sample_count: int
    atoms: tuple
    sample_digests: tuple


@dataclass(frozen=True)
class Model:
    model_id: str
    dataset_digest: str
    contract_digest: str
    cells: tuple
    identity: str


def payload(model):
    return [model.model_id, model.dataset_digest, model.contract_digest,
            [[c.state_id, c.action_id, c.sample_count,
              [[a.next_state_id, a.outcome, a.count] for a in c.atoms],
              list(c.sample_digests)] for c in model.cells]]


def row_digest(row):
    framed = bytearray(b"hepta.bellman-operator.world-model-sample.v2")
    for key in ("sample_id", "state_id", "action_id", "next_state_id"):
        raw = row[key].encode("ascii")
        framed.extend(len(raw).to_bytes(4, "big"))
        framed.extend(raw)
    framed.extend(row["outcome"].to_bytes(8, "big", signed=True))
    framed.extend(bytes.fromhex(row["evidence_digest"]))
    return hashlib.sha256(framed).hexdigest()


def fit(model_id, dataset_digest, contract_digest, rows):
    sid(model_id)
    digest(dataset_digest)
    digest(contract_digest)
    need(type(rows) in (list, tuple) and 0 < len(rows) <= MAX_SAMPLES,
         "sample count")
    rows = tuple(rows)
    need(0 < len(rows) <= MAX_SAMPLES, "sample count")
    admitted, seen_ids, seen_evidence = [], set(), set()
    for source in rows:
        need(type(source) is dict and len(source) == len(ROW_KEYS),
             "WorldModelSampleV1 fields")
        row = dict(source)
        need(row.keys() == ROW_KEYS, "WorldModelSampleV1 fields")
        for key in ("sample_id", "state_id", "action_id", "next_state_id"):
            sid(row[key])
        integer(row["outcome"], -SCALE, SCALE, "outcome raw domain")
        digest(row["evidence_digest"])
        need(row["sample_id"] not in seen_ids, "duplicate sample")
        need(row["evidence_digest"] not in seen_evidence, "duplicate evidence")
        seen_ids.add(row["sample_id"])
        seen_evidence.add(row["evidence_digest"])
        admitted.append(row)
    groups = {}
    for row in sorted(admitted, key=lambda r: r["sample_id"]):
        counts, evidence = groups.setdefault((row["state_id"], row["action_id"]),
                                            ({}, []))
        key = (row["next_state_id"], row["outcome"])
        counts[key] = counts.get(key, 0) + 1
        need(len(counts) <= MAX_ATOMS, "joint atom cap")
        evidence.append(row_digest(row))
    cells = tuple(Cell(state, action, len(evidence),
                       tuple(Atom(nxt, out, count) for (nxt, out), count
                             in sorted(counts.items())), tuple(evidence))
                  for (state, action), (counts, evidence) in sorted(groups.items()))
    model = Model(model_id, dataset_digest, contract_digest, cells, "")
    return replace(model, identity=seal("research.joint-model.v1", payload(model)))

def validate(model, expected_identity):
    digest(expected_identity)
    need(type(model) is Model, "model type")
    sid(model.model_id)
    digest(model.dataset_digest)
    digest(model.contract_digest)
    need(type(model.cells) is tuple and 0 < len(model.cells) <= MAX_SAMPLES,
         "model cell cap")
    previous, total = None, 0
    for cell in model.cells:
        need(type(cell) is Cell, "cell type")
        key = (sid(cell.state_id), sid(cell.action_id))
        need(previous is None or previous < key, "canonical cells")
        previous = key
        integer(cell.sample_count, 1, MAX_SAMPLES, "cell sample count")
        total += cell.sample_count
        need(total <= MAX_SAMPLES, "total sample cap")
        need(type(cell.atoms) is tuple and 0 < len(cell.atoms) <= MAX_ATOMS,
             "atom cap")
        need(type(cell.sample_digests) is tuple
             and len(cell.sample_digests) == cell.sample_count, "row identity count")
        for value in cell.sample_digests:
            digest(value)
        old_key, assigned = None, 0
        for atom in cell.atoms:
            need(type(atom) is Atom, "atom type")
            atom_key = (sid(atom.next_state_id),
                        integer(atom.outcome, -SCALE, SCALE, "outcome raw domain"))
            need(old_key is None or old_key < atom_key, "canonical atoms")
            old_key = atom_key
            assigned += integer(atom.count, 1, cell.sample_count, "atom count")
        need(assigned == cell.sample_count, "exact row mass")
    need(model.identity == expected_identity
         == seal("research.joint-model.v1", payload(model)), "model identity")


def predict(model, expected_identity, state_id, action_id):
    validate(model, expected_identity)
    key = (sid(state_id), sid(action_id))
    for cell in model.cells:
        if (cell.state_id, cell.action_id) == key:
            return cell
    raise ValueError("unsupported state/action")


def legacy_projection(model, expected_identity, state_id, action_id):
    """Numeric view only: preserves the old Q32 mean/probability convention."""
    cell = predict(model, expected_identity, state_id, action_id)
    numerator = sum(a.outcome * a.count for a in cell.atoms)
    quotient, remainder = divmod(abs(numerator), cell.sample_count)
    quotient += (2 * remainder > cell.sample_count
                 or (2 * remainder == cell.sample_count and quotient % 2 == 1))
    mean = quotient if numerator >= 0 else -quotient
    counts = {}
    for atom in cell.atoms:
        counts[atom.next_state_id] = counts.get(atom.next_state_id, 0) + atom.count
    rows = [[key, count, *divmod(count * SCALE, cell.sample_count)]
            for key, count in sorted(counts.items())]
    leftover = SCALE - sum(row[2] for row in rows)
    for i in sorted(range(len(rows)), key=lambda j: (-rows[j][3], rows[j][0]))[:leftover]:
        rows[i][2] += 1
    return {"sample_count": cell.sample_count, "mean_outcome_raw": mean,
            "branches": [[row[0], row[1], row[2]] for row in rows]}


@dataclass(frozen=True)
class Targets:
    kind: str
    contract_digest: str
    continuation_digest: str
    operator_digest: str
    bounds: tuple
    identity: str


def target_payload(table):
    return [table.kind, table.contract_digest, table.continuation_digest,
            table.operator_digest,
            [[nxt, raw, str(lo.numerator), str(lo.denominator),
              str(hi.numerator), str(hi.denominator)]
             for nxt, raw, lo, hi in table.bounds]]


def freeze_targets(kind, contract_digest, continuation_digest, operator_digest, bounds):
    need(type(kind) is str and kind in ("phi_expectation", "entropic_partition"),
         "operator kind")
    for value in (contract_digest, continuation_digest, operator_digest):
        digest(value)
    need(type(bounds) in (list, tuple) and 0 < len(bounds) <= MAX_ATOMS,
         "target atom count")
    bounds = tuple(bounds)
    need(0 < len(bounds) <= MAX_ATOMS, "target atom count")
    records, seen = [], set()
    for record in bounds:
        need(type(record) in (list, tuple) and len(record) == 4, "target fields")
        record = tuple(record)
        need(len(record) == 4, "target fields")
        nxt, raw, lower, upper = record
        key = (sid(nxt), integer(raw, -SCALE, SCALE, "target outcome"))
        need(key not in seen, "duplicate target atom")
        seen.add(key)
        lower, upper = rational(lower), rational(upper)
        need(lower <= upper, "ordered target bounds")
        if kind == "entropic_partition":
            need(lower > 0, "positive partition target")
        records.append((nxt, raw, lower, upper))
    table = Targets(kind, contract_digest, continuation_digest, operator_digest,
                    tuple(sorted(records)), "")
    return replace(table, identity=seal("research.joint-targets.v1", target_payload(table)))


def backup(model, expected_model, state_id, action_id, table, expected_targets):
    cell = predict(model, expected_model, state_id, action_id)
    need(type(table) is Targets, "target table type")
    digest(expected_targets)
    rebuilt = freeze_targets(table.kind, table.contract_digest,
                             table.continuation_digest, table.operator_digest, table.bounds)
    need(table == rebuilt and table.identity == expected_targets, "target identity")
    need(table.contract_digest == model.contract_digest, "semantic contract mismatch")
    values = {(nxt, raw): (lo, hi) for nxt, raw, lo, hi in table.bounds}
    need(set(values) == {(a.next_state_id, a.outcome) for a in cell.atoms},
         "exact continuation/atom coverage")
    lower, upper = Fraction(0), Fraction(0)
    for atom in cell.atoms:
        lo, hi = values[(atom.next_state_id, atom.outcome)]
        weight = Fraction(atom.count, cell.sample_count)
        lower = rational(lower + weight * lo)
        upper = rational(upper + weight * hi)
    return {"model_identity": expected_model, "targets_identity": expected_targets,
            "operator_kind": table.kind, "sample_count": cell.sample_count,
            "lower": lower, "upper": upper, "synthetic": True, "authority_mask": 0}
