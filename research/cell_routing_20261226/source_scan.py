"""Recompute fixed-source inventories and exact identifier occurrence maps. No code loading."""
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib

PINS = {
    "hepta": ("da9e4800954dba524804a4e5ad93ca60c29af66e", "codex-rs", "hepta-"),
    "chain": ("660e56ddb933c9a30740599d86ea932d07dc6f5e", "trillionnium", "crates/"),
}
TERMS = (
    "CellCircuitRoutePolicyV1", "evaluate_selected", "CellCircuitDecisionV1",
    "CircuitDefinitionV2", "register_circuit_definition_v2", "start_circuit_run_v2",
    "CircuitDecisionReceiptV2", "WithdrawalBoundArtifactAdmissionV3",
    "HeptaArtifactAdmissionV1", "SignedHeptaAdmissionV2", "HeptaHandoffError",
    "ConsumptionReceiptBodyV1", "ConsumptionSettlementStoreV1",
    "ConsumptionRollupBodyV1", "SharedFeatureBatchV1", "CellHeadV1",
    "admit_manifest_at_withdrawal_head_v3", "AgentdSharedReplayHostV1",
    "AgentdNeuronOwner", "SharedTerminalCandidateV1", "LearningArtifactOwnerHost",
    "PublishedSharedTerminalCandidateV1", "predict_published", "load_published",
    "evaluation_observation", "check_evaluation_observation", "adoption_allowed_with_disqualified",
    "sp27_03_authorization_adapter", "SignedHeptaAdmissionV1", "trnm_service_settlement",
    "native_generation_budget_v2", "native_budget", "verify_for_context",
)
EXACT = re.compile(r"(?<![A-Za-z_0-9])(?:" + "|".join(TERMS) + r")(?![A-Za-z_0-9])")
SECTIONS = ("dependencies", "build-dependencies", "dev-dependencies")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def category(p, workspace):
    if p == workspace+"/Cargo.lock":
        return "workspace_lock"
    if p.endswith("/Cargo.toml") or p == "Cargo.toml":
        return "manifest"
    for suffix in ("rs", "hia", "hepta", "py", "md"):
        if p.endswith("."+suffix):
            return suffix
    return None


def git_index(base, pin):
    tree = subprocess.check_output(["git", "-C", str(base), "ls-tree", "-r", "-z", pin])
    for raw in tree.split(b"\0"):
        if raw:
            header, path = raw.split(b"\t", 1)
            _, item, oid = header.split()
            if item == b"blob":
                yield path.decode(), oid.decode()


def deps(manifest, ws, scope):
    declared = defaultdict(set)
    tables = [("", manifest)] + [("target.", t) for t in manifest.get("target", {}).values()]
    for prefix, table in tables:
        for section in SECTIONS:
            for alias, dep in table.get(section, {}).items():
                dep = dep if isinstance(dep, dict) else {}
                if dep.get("workspace"):
                    base = ws["dependencies"][alias]
                    dep = {**(base if isinstance(base, dict) else {}), **dep}
                name = dep.get("package", alias)
                if name in scope:
                    suffix = ".optional" if dep.get("optional", False) else ""
                    declared[prefix+section+suffix].add(name)
    return {k: sorted(v) for k, v in declared.items()}


def packages(manifests, lock, workspace, prefix):
    ws = manifests[workspace+"/Cargo.toml"]["workspace"]
    members = {f"{workspace}/{m}": m for m in ws["members"]}
    selected = {p: manifests[p+"/Cargo.toml"] for p, path in members.items()
                if path.startswith(prefix)}
    names = {meta["package"]["name"] for meta in selected.values()}
    require(len(names) == len(selected), "package identity")
    locked = {p["name"]: p for p in lock["package"] if "source" not in p and p["name"] in names}
    output = {}
    for path, manifest in sorted(selected.items()):
        pkg = manifest["package"]
        k = pkg["name"]
        version = pkg["version"]
        if isinstance(version, dict) and version.get("workspace"):
            version = ws["package"]["version"]
        require(locked[k]["version"] == version, "package version")
        dep = deps(manifest, ws, names)
        edges = set().union(*dep.values())
        in_lock = {entry.split()[0] for entry in locked[k].get("dependencies", [])} & names
        output[k] = dict(path=path, version=version, internal=dep,
                         only_in_manifest=sorted(edges-in_lock), only_in_lock=sorted(in_lock-edges))
    return len(members), output


def scan(base, project, index, mode):
    pin, workspace, prefix = PINS[project]
    kinds = {"rs", "hia", "hepta", "manifest", "workspace_lock", "py", "md"}
    if mode == "rust":
        kinds -= {"py", "md"}
    require(mode in ("rust", "full"), "scope")
    path_map = {}
    for p, h in index:
        if category(p, workspace) in kinds:
            require(p not in path_map and ".." not in Path(p).parts and
                    not Path(p).is_absolute(), "index path")
            path_map[p] = h
    by_kind = defaultdict(Counter)
    by_blob = defaultdict(set)
    identifiers = {t: {} for t in TERMS}
    manifests, package_rows = {}, defaultdict(Counter)
    fingerprint = sha256()
    lock = None
    for p, h in sorted(path_map.items()):
        kind = category(p, workspace)
        data = (base/p).read_bytes()
        require(sha1(b"blob %d\0"%len(data)+data).hexdigest() == h, "content: "+p)
        fingerprint.update(p.encode()+b"\0"+bytes.fromhex(h))
        by_kind[kind].update(files=1, size=len(data), lines=len(data.splitlines()))
        by_blob[kind].add(h)
        if kind == "manifest":
            # Only read root and member manifests. Auxiliary test fixtures need not be TOML.
            local = p.removeprefix(workspace+"/")
            if p == workspace+"/Cargo.toml" or (local != p and local.startswith(prefix)
                    and local.count("/") == prefix.count("/")+1):
                manifests[p] = tomllib.loads(data.decode())
        elif kind == "workspace_lock":
            lock = tomllib.loads(data.decode())
        elif kind in {"rs", "py", "md", "hia", "hepta"}:
            if kind == "rs" and p.startswith(workspace+"/"+prefix):
                key = "/".join(p.split("/")[:2+prefix.count("/")])
                package_rows[key].update(rust_files=1, rust_lines=len(data.splitlines()))
            for term, n in Counter(EXACT.findall(data.decode())).items():
                identifiers[term][p] = n
    for k in by_kind:
        by_kind[k]["unique_blobs"] = len(by_blob[k])
    members, table = packages(manifests, lock, workspace, prefix)
    for entry in table.values():
        entry.update(package_rows[entry["path"]])
    return dict(pin=pin, profile=mode, tree_selection=fingerprint.hexdigest(),
                files=by_kind, workspace_members=members, packages=table, terms=identifiers)


def main(base, project, mode):
    pin = PINS[project][0]
    print(json.dumps(scan(base, project, git_index(base, pin), mode),
                     separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]), *sys.argv[2:])
