"""Freeze extracted pre-existing row witnesses and declarations; no audit run."""

import copy
import gzip
import hashlib
import json
from pathlib import Path

import identity_audit as ia


def decode_words(values, rows, columns):
    if len(values) != rows*columns:
        raise ValueError("flat shape")
    decoded = []
    for value in values:
        if not isinstance(value, str) or str(int(value)) != value:
            raise ValueError("canonical integer encoding")
        decoded.append(int(value))
    return [decoded[i*columns:(i+1)*columns] for i in range(rows)]


def write_new(path, data):
    with path.open("xb") as handle:
        handle.write(gzip.compress(ia.canonical(data)+b"\n",mtime=0))


def decode_rhs(values, dimension, actions):
    # Native wire stores all features for action 0, then action 1, etc.
    action_major = decode_words(values, actions, dimension)
    return [list(column) for column in zip(*action_major)]


def main():
    root = Path(__file__).resolve().parent
    parent = root.parent
    named = {"row_witness":"peer_native_compile/fixture/native_input.json",
             "stats_only":"stats_only_import/fixture/native_input.json"}
    expected = {"row_witness":(162125,"0447f369153a3111f84a60a5c28a3e2b56a282e859e0e5e98b1beb6debd01307"),
                "stats_only":(57164,"a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead")}
    sources, loaded = {}, {}
    for label, relative in named.items():
        data = (parent/relative).read_bytes()
        if (len(data),hashlib.sha256(data).hexdigest()) != expected[label]:
            raise ValueError("previously frozen source identity: "+label)
        sources[label] = {"relative_path":relative,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        loaded[label] = json.loads(data)
    witness, stats = loaded["row_witness"], loaded["stats_only"]
    if witness["contract"] != stats["contract"] or witness["provenance"] != stats["provenance"]:
        raise ValueError("prior actual provenance mismatch")
    width = witness["contract"]["feature_width"]
    actions = len(witness["contract"]["action_ids"])
    dimension = width+1
    rows = {r["sample_id"]:r for r in witness["canonical_rows"]}
    if len(rows) != len(witness["canonical_rows"]):
        raise ValueError("duplicate witness rows")
    cases = []
    seen = set()
    for index, shard in enumerate(stats["shards"]):
        ids = shard["sample_ids"]
        if seen.intersection(ids) or len(set(ids)) != len(ids) or not set(ids) <= rows.keys():
            raise ValueError("shard allocation mismatch")
        seen.update(ids)
        data = {"feature_width":width,"action_width":actions,"rows":[rows[s] for s in ids],
                "gram":decode_words(shard["gram_q48_decimal"],dimension,dimension),
                "rhs":decode_rhs(shard["rhs_q48_decimal"],dimension,actions)}
        ia.validate_data(data)
        cases.append({"name":f"actual_shard_{index}","expected_accept":True,"data":data})
    if seen != rows.keys():
        raise ValueError("full witness coverage")
    merged = {"feature_width":width,"action_width":actions,"rows":witness["canonical_rows"],
              "gram":decode_words(witness["expected_statistics"]["gram_q48_decimal"],dimension,dimension),
              "rhs":decode_rhs(witness["expected_statistics"]["rhs_q48_decimal"],dimension,actions)}
    for key in ["gram","rhs"]:
        summed = [[sum(case["data"][key][i][j] for case in cases) for j in range(len(merged[key][0]))]
                  for i in range(dimension)]
        if summed != merged[key]:
            raise ValueError("already declared shard sum")
    ia.validate_data(merged)
    cases.append({"name":"actual_merged","expected_accept":True,"data":merged})
    for name in ["gram_diagonal_plus_q48","rhs_plus_one","row_word_plus_one"]:
        changed = copy.deepcopy(merged)
        if name.startswith("gram"):
            changed["gram"][0][0] += ia.Q**2
        elif name.startswith("rhs"):
            changed["rhs"][0][0] += 1
        else:
            changed["rows"][0]["features_q24"][0] += 1
        ia.validate_data(changed)
        cases.append({"name":name,"expected_accept":False,"data":changed})
    frozen = {"schema":"hepta.owner-row-moment-identity.fixed-inputs.v1",
              "sources":sources,"rounds":3,"challenge_bits":48,
              "cases":cases,"challenge_generated":False,
              "scope":"Trusted for this qualification means previously fixed synthetic row witness; no new data authority."}
    write_new(root/"fixed_inputs.json.gz",frozen)
    print(json.dumps({"cases":len(cases),"source_identities":sources,"audit_executed":False}))


if __name__ == "__main__":
    main()
