"""Audit new SCAN C shards, refuse to freeze a selection until all 64 cells exist."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE / "../../wsp_joint_20261214/cloud"
sys.path.insert(0, str(PRIOR))
from scan_extension import SOURCES, read
from scan_fixed import audit, summarize
from scan_match import match
from scan_update import run

if not __debug__:
    raise RuntimeError("Checks require normal Python assertion semantics")


def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


class Combined:
    def __init__(self, items):
        self.items = items

    def read_bytes(self):
        return canonical(self.items)


def records(files):
    by_shard = {}
    for j in read("scan_extended_receipts.json") + [j for f in files for j in json.loads(f.read_bytes())]:
        if not j.get("compute_succeeded") or j.get("state") != "COLLECTED":
            continue
        i = j["study"]["shard"]["index"]
        assert i not in by_shard and 2 <= i <= 7
        assert SOURCES[str(i)] == j["source_sha256"]
        by_shard[i] = j
    return Combined([by_shard[i] for i in sorted(by_shard)])


def inspect(files):
    rc = records(files)
    fixed = audit(rc)
    comparison = run(rc)
    result = dict(shards=fixed["shards"], candidates=fixed["candidates"], missing=fixed["missing"],
                  covered_only=comparison["validation_only"], matches=match(rc), frozen=False)
    return result, rc


def freeze(files):
    report, rc = inspect(files)
    if report["missing"] or report["candidates"] != 64:
        raise ValueError(f"Incomplete C, missing shards {report['missing']}. No F readout.")
    cube = read("scan_validation_cube.json")
    receipts = read("scan_receipts.json") + rc.items
    manifest = {}
    options = {}
    for j in receipts:
        r = j.get("study") or {}
        if not r.get("shard") or j.get("state") != "COLLECTED" or not j.get("compute_succeeded"):
            continue
        i = r["shard"]["index"]
        assert i not in manifest and r["device"]["device"] == "cuda"
        manifest[i] = {k:j[k] for k in ("source_sha256","params_sha256","output_sha256")}
        for c in r["candidates"]:
            options[c["key"]] = (c, i, r["parameter_artifact"]["models"].get(c["key"]))
    assert sorted(manifest) == list(range(8)) and len(options) == 64
    groups = {}
    for key, g in sorted(report["covered_only"].items()):
        assert g["n"] == 16 and len(g["shards"]) == 2
        groups[key] = {}
        for role, model in [("C", g["covered_choice"]), ("fixed", key.replace("/",":") + ":0.001:300")]:
            if model == "original":
                groups[key][role] = dict(key=model, params_sha256=cube["base_sha256"])
                continue
            c, i, m = options[model]
            assert m and m["params_sha256"] == c["params_sha256"]
            assert i in g["shards"] and c["dataset"] + "/" + c["scope"] == key
            groups[key][role] = dict(shard=i, prefix=m["prefix"], **summarize(c))
    assert len(groups) == 4
    return dict(schema="wsp.scan.selection.v1", candidates=64,
                sources=manifest, groups=groups, base=cube["base_sha256"], direct=cube["child_sha256"],
                source_commit="297c24db4b63c09a78d3552ac5f90865eaf95c9a",
                fixed_lr=.001, fixed_steps=300, frozen=True, F_evaluated=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("receipts", nargs="*", type=Path)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    if args.freeze is None:
        print(json.dumps(inspect(args.receipts)[0], indent=2))
    else:
        buf = canonical(freeze(args.receipts))
        with args.freeze.open("xb") as f:
            f.write(buf)
        print(hashlib.sha256(buf).hexdigest())
