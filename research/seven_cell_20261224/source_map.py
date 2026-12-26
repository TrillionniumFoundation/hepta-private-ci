"""Fixed-tip static coverage. Reads code only, never labels, credentials or archives."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib

MAIN = "fd736034772fe27e3b7717aca8883909eea30843"
CREDIT = "daf747f89c32a3937db88c599522ef5842b191f0"
WORDS = """CellRoleV1 CellDefinitionV2 CellStepReceiptV1 CellPopulationRunV1
CellOwnerJournalV1 CellDefinitionV1 CellMemCreditOwnerV1
CellMemCreditReadRequestV1 SharedTerminal LearningIterationCoordinatorV1
collect_neural_signal sparse_tick SparseCheckpoint SparseConfig CellSplitPlanV1
MemDirectParameterV1 SequenceReader CellExecutionError CellKernelV1 HNMF""".split()
RE = re.compile(rb"\b(?:" + b"|".join(w.encode() for w in WORDS) + rb")\b")


def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", *args])


def role(path):
    parts = path.split("/")
    if parts[0] != "codex-rs" or len(parts) < 3:
        return parts[0] if len(parts)>1 else "."
    return parts[1]


def kind(path):
    p = path.split("/")
    if "examples" in p or "benches" in p:
        return "examples_benches"
    if "tests" in p or p[-1].startswith("test_") or p[-1].endswith(("_tests.rs","tests.rs")):
        return "test_path"
    return "other_source"


def source(raw, path, ident):
    check = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if check != ident:
        raise ValueError(("wrong blob", path))


def dependencies(d):
    found = set()
    for key, value in d.items():
        if key == "dependencies":
            for name, dep in value.items():
                if isinstance(dep, dict):
                    name = dep.get("package", name)
                if name.startswith("codex-hepta-"):
                    found.add(name.removeprefix("codex-"))
        elif key=="target":
            for platform in value.values():
                found.update(dependencies(platform))
    return sorted(found)


def scan(oid):
    proc = subprocess.Popen(["git","--no-lazy-fetch","cat-file","--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    raw_tree = git("ls-tree","-r","-z",oid)
    hits = defaultdict(lambda: defaultdict(Counter))
    path_sets = defaultdict(list)
    summary = defaultdict(Counter)
    counts = defaultdict(Counter)
    deps = {}
    for row in raw_tree.split(b"\0")[:-1]:
        header, name = row.split(b"\t",1)
        path = name.decode()
        mode, t, ident = header.decode().split()
        if t!="blob" or mode=="120000":
            continue
        ext = Path(path).suffix
        pkg = role(path)
        manifest = path == f"codex-rs/{pkg}/Cargo.toml" and pkg.startswith("hepta-")
        lang = {".rs":"rust",".py":"python",".hia":"hia",".hepta":"hia",".ts":"typescript"}.get(ext)
        if not (manifest or lang):
            continue
        proc.stdin.write(ident.encode()+b"\n")
        proc.stdin.flush()
        obj = proc.stdout.readline().split()
        if len(obj)!=3 or obj[1]!=b"blob":
            raise ValueError(("missing",path))
        raw = proc.stdout.read(int(obj[-1]))
        if proc.stdout.read(1)!=b"\n":
            raise ValueError("EOF")
        source(raw, path, ident)
        if manifest:
            deps[pkg]=dependencies(tomllib.loads(raw.decode()))
            continue
        lines = raw.count(b"\n")+int(bool(raw) and not raw.endswith(b"\n"))
        summary[lang].update(paths=1,bytes=len(raw),lines=lines)
        if pkg.startswith("hepta-") and path.startswith("codex-rs/") and lang=="rust":
            counts[pkg].update(paths=1,lines=lines)
        if lang=="rust":
            for name in set(RE.findall(raw)):
                word=name.decode()
                hits[word][pkg][kind(path)] += 1
                path_sets[word].append(path)
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("git cat-file")
    if set(counts)-set(deps):
        raise ValueError("crate manifests")
    return {"commit":oid,"tree":git("rev-parse",oid+"^{tree}").decode().strip(),
            "scope":"code paths, excluding symlinks. Lexical counts include comments and cfg blocks.",
            "summary":summary, "crates":counts, "manifest_edges":deps,
            "rust_files_per_symbol":{w:hits[w] for w in WORDS},
            "sparse_symbol_paths":{k:v for k,v in path_sets.items() if len(v)<=16}}


if __name__=="__main__":
    print(json.dumps([scan(MAIN),scan(CREDIT)],sort_keys=True,indent=2))
