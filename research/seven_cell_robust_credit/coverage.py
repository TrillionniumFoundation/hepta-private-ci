"""Verify blobs and measure typed integration evidence at selected Git tips.

Run in the source repository with all listed objects materialized. Does not
checkout, evaluate tracked code, open historical evidence, or fetch anything.
"""
from collections import Counter
from hashlib import sha1, sha256
import json
import os
import subprocess

TIPS = {
    "main": "c85ff8b89a7111f5deb37e0c42434ab78dac2026",
    "seven": "68d5180bbc9602e38489528eb76b3cc565b6a800",
    "typed": "f42e3301166abb982cf98653c71f2cee1fd436d9",
    "mem": "0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089",
    "native": "0f3d844e0a8caa475af0a57076681a194d5a02e7",
    "joint": "8c1456bad6b6169c68591fece26f2da111d82b06",
    "exec": "f5018b4451fed384a4e84ad205931ce7fb523a99",
    "utility": "485b2e0027682049ffa49a5a799a30f22d10fb7a",
    "numerics": "14b02a5e9d65289e72355922381f9acd878b9716",
    "gate": "7f306261003a8daa5fb63c5041c59c1d090b150f",
}
FEATURES = [
    "CellRoleV1", "CellDefinitionV1", "CellKernelV1", "TemporalTraceConfigV1",
    "LearningIterationCoordinatorV1", "AgentdLearningOwnerV1", "CellMemCredit",
    "FrozenLearningScopeV2", "FileAnchorWitnessStore", "CellPopulation",
    "LearningIterationStageV1", "CellHead", "hia-native",
]


def tree(rev):
    raw = subprocess.check_output(["git", "ls-tree", "-rz", rev])
    result = {}
    for line in raw[:-1].split(b"\0"):
        obj, name = line.split(b"\t", 1)
        mode, kind, oid = obj.split()
        if kind != b"blob":
            raise ValueError("unexpected leaf")
        result[name.decode()] = oid
    return result


def observe(proc, oid, path):
    proc.stdin.write(oid+b"\n")
    proc.stdin.flush()
    header = proc.stdout.readline().split()
    if len(header) != 3 or header[:2] != [oid, b"blob"]:
        raise ValueError(f"missing {oid.decode()} at {path}")
    data = proc.stdout.read(int(header[2]))
    check = sha1(b"blob "+header[2]+b"\0")
    check.update(data)
    if check.hexdigest().encode() != oid or proc.stdout.read(1) != b"\n":
        raise ValueError(path)
    hits = [k for k in FEATURES if k.encode() in data]
    manifest = json.loads(data) if path == "hia/joint_module_roles.json" else None
    return len(data), sha256(data).hexdigest(), hits, manifest


def inventory():
    seen = {}
    rows = {}
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for label, sha in TIPS.items():
            paths = tree(sha)
            full = label in ("main", "seven")
            selected = {p: v for p, v in paths.items()
                        if full or p.startswith(("codex-rs/", "hia/"))}
            packages = set()
            features = Counter()
            manifest = None
            size = 0
            for p, oid in selected.items():
                if oid not in seen:
                    seen[oid] = observe(proc, oid, p)
                n, _, hits, modules = seen[oid]
                size += n
                if p == "hia/joint_module_roles.json":
                    manifest = modules
                if p.startswith("codex-rs/hepta-") and p.endswith(".rs") and "/src/" in p:
                    packages.add(p.split("/")[1])
                    features.update(hits)
            row = dict(sha=sha, paths=len(paths), scope="full" if full else "codex-rs and hia",
                       verified_paths=len(selected), verified_bytes=size, direct_hepta_src=len(packages),
                       rust=sum(p.endswith(".rs") for p in paths),
                       hia=sum(p.endswith((".hia", ".hepta")) for p in paths),
                       src_lexical_files=dict(features))
            if manifest:
                modules = manifest["modules"]
                errors = []
                for m in modules:
                    src = m["hia_source"]
                    if (src not in paths or paths[src].decode() != m["source_git_blob"]
                            or seen[paths[src]][1] != m["source_sha256"]
                            or any(site not in paths for site in m["production_link_sites"])):
                        errors.append(m["module"])
                row.update(roles=Counter(m["role"] for m in modules),
                           module_or_link_path_mismatches=errors)
            rows[label] = row
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("object reader")
    return dict(tips=rows, unique_blobs=len(seen), unique_bytes=sum(v[0] for v in seen.values()))


if __name__ == "__main__":
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    print(json.dumps(inventory(), sort_keys=True, indent=2))
