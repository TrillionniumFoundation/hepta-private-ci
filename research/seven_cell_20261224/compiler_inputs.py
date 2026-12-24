"""What rustc listed in per-target dep-info. Use a clean, isolated Cargo target."""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

WATCH = ("hepta-agentd","hepta-neuron","hepta-operations","hepta-learning-artifacts",
         "hepta-infer-worker-host","hepta-automation","hepta-types")
PIN = ("hepta-agentd/src/operations_host.rs","hepta-agentd/src/operations_host_tests.rs",
       "hepta-operations/src/durable_recovery_scan.rs",
       "hepta-operations/src/durable_recovery_scan_tests.rs")


def data_hash(files):
    return sha256(json.dumps(files,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def tree(src):
    files = {}
    for p in src.rglob("*"):
        rel = p.relative_to(src)
        if rel.parts[0]=="target" or "__pycache__" in rel.parts:
            continue
        if p.is_symlink():
            raw = os.fsencode(os.readlink(p))
        elif p.is_file():
            raw = p.read_bytes()
        else:
            continue
        files["codex-rs/"+rel.as_posix()] = sha256(raw).hexdigest()
    return len(files),data_hash(files)


def direct(p,src):
    # Restrict to per-unit dep-info. Top-level link records include transitive
    # dependencies from other crates and are inappropriate for this purpose.
    with p.open() as stream:
        head = stream.readline().rstrip()
    if ": " not in head:
        return []
    names = []
    for item in head.split(": ",1)[1].split():
        if item.endswith(".rs") and "hepta-" in item:
            abs_path = Path(os.path.normpath(src/item))
            if abs_path.is_relative_to(src):
                names.append(abs_path.relative_to(src).as_posix())
    return names


def scan(src,debug):
    paths = sorted(d.name for d in src.glob("hepta-*") if (d/"Cargo.toml").is_file())
    corpus = {p.relative_to(src).as_posix() for k in paths for p in (src/k).rglob("*.rs")
              if p.is_file() and not p.is_symlink()}
    if any(" " in k for k in corpus) or not (debug/"deps").is_dir():
        raise ValueError("unsupported dep-info or wrong target")
    seen = defaultdict(set)
    artifacts = defaultdict(int)
    unit_keys = {k.replace("-","_") for k in paths}
    for category in ("deps","examples"):
        for p in sorted((debug/category).glob("*.d")):
            stem = p.stem
            match = re.fullmatch(r"(.+)-[0-9a-f]{16}",stem)
            if not match:
                continue
            lib = p.with_name("lib"+stem+".rlib")
            binary = p.with_name(stem)
            dynamic = p.with_name("lib"+stem+".so")
            if lib.is_file() or dynamic.is_file():
                label = "library"
            elif binary.is_file():
                if category=="examples":
                    label = "example"
                elif match[1].removeprefix("codex_") in unit_keys:
                    label = "crate_executable"
                else:
                    label = "other_executable"
            else:
                continue
            records = set(direct(p,src)) & corpus
            if not records:
                continue
            artifacts[label] += 1
            for name in records:
                seen[name].add(label)
    libs = {k for k in seen if "library" in seen[k]}
    def summarize(group):
        return dict(rs=len(group),library=len(group & libs),
                    executable_only=len((group & seen.keys())-libs),absent=len(group-seen.keys()))
    per_crate = {}
    for key in paths:
        group = {k for k in corpus if k.startswith(key+"/")}
        normal = {k for k in group if k.startswith(key+"/src/")}
        per_crate[key] = dict(all=summarize(group),under_src=summarize(normal))
        if key in WATCH:
            per_crate[key]["unseen_src"] = sorted(k.removeprefix(key+"/src/") for k in normal-seen.keys())
    roster = {name:sorted(seen.get(name,())) for name in sorted(corpus)}
    source_count,source_hash = tree(src)
    return dict(scope="Linux artifacts in one target/debug directory, direct source dep-info only",
                crates=len(paths),rs=summarize(corpus),per_crate=per_crate,artifacts=dict(artifacts),
                codex_files=source_count,codex_digest=source_hash,roster_digest=data_hash(roster),
                watch={k:roster.get(k) for k in PIN})


if __name__=="__main__":
    print(json.dumps(scan(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:])),
                     indent=2,sort_keys=True))
