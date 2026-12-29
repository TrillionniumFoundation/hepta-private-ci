"""Verify a generated restoration package without executing the embedded script."""
import ast
import base64
from hashlib import sha256
import json
import lzma
from pathlib import Path
import sys

from assemble import BASE, TARGET, git, check
from build import TRIAL, EXPECTED, BASE_CONFIG, PROFILE


def read(path):
    return json.loads(path.read_bytes())


def verify(script, report):
    identity, result = read(report/"assembly.json"), read(report/"recovery.json")
    raw = script.read_bytes()
    check(len(raw) == identity["bytes"] and sha256(raw).hexdigest() == identity["artifact"])
    assignments = {x.targets[0].id:x.value.value for x in ast.parse(raw).body
                   if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name)
                   and isinstance(x.value, ast.Constant)}
    check(assignments["PUBLIC"] == TARGET and assignments["BASE"] == BASE
          and assignments["CANDIDATE"] == TRIAL)
    bundle = json.loads(lzma.decompress(base64.b64decode(assignments["PAYLOAD"], validate=True)))
    blobs = bundle["blobs"]
    restored = result["restore"]
    check(len(blobs) == restored["attached_blobs"] == identity["attached"] == 292)
    for h, text in blobs.items():
        check(git("blob", base64.b64decode(text, validate=True)) == h)
    check(len(bundle["changes"]) == restored["changed"] == identity["delta"] == 282)
    check(len(set(row[0] for row in bundle["changes"])) == 282)
    check(all(h in blobs for _, _, h in bundle["changes"]))
    check(sorted(bundle["patch"]) == identity["improved_paths"])
    check(len(bundle["patch"]) == restored["candidate_files"] == 2)
    check(restored["source_files"] == identity["source_files"] == 10633)
    check(restored["candidate"] == identity["trial"] == TRIAL)
    check(restored["public"] == identity["public"] == TARGET)
    check(restored["base"] == identity["base"] == BASE)
    check(len(bundle["extra"]) == identity["extra_files"] == 32)
    for path, h in EXPECTED.items():
        src = base64.b64decode(bundle["extra"][path][1], validate=True)
        check(sha256(src).hexdigest() == h)
    config = base64.b64decode(bundle["extra"][".cargo/config.toml"][1], validate=True)
    check(sha256(config).hexdigest() == BASE_CONFIG)
    check(sha256(config + PROFILE).hexdigest() == result["profile"]["profile"])
    check(not restored["qualified"] and not result["profile"]["package_gate"])
    check(result["profile"]["candidate"] == TRIAL)
    check(set(result["probe"]) == {"scope", "workspace", "cargo", "rustc", "nextest", "just"})
    check(all(row["exit"] == 0 for row in result["probe"].values()))
    return dict(blob_checks=len(blobs), config_matches=True, probe_checks=6,
                trial=TRIAL, package_pass_not_inferred=True)


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))
