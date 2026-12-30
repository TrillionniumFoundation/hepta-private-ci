"""Compile pinned Rust validators and audit offline research observations. No admission."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
UPSTREAM = "cd79f5edd17f6e50c24c00702c6d1b12644d28ad"
SOURCES = "d38b2b98a3a138254df77d6894f9596c13f66989d1a9762c79a7ca044cb0bfb8"
CARGO = """[package]
name = "role-audit"
edition = "2024"
version = "0.1.0"

[dependencies]
sha2 = "=0.10.9"
"""


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def pinned(path, expected):
    raw = path.read_bytes()
    check(digest(raw) == expected, "changed source or report " + path.name)
    return raw


def variants(raw, name, constant):
    section = raw.split(f"pub enum {name} {{", 1)[1].split("}", 1)[0]
    items = re.findall(r"^    ([A-Za-z0-9_]+),$", section, re.MULTILINE)
    values = ", ".join(f"{name}::{x}" for x in items)
    return f"const {constant}: &[{name}] = &[{values}];\n"


def build(root, tmp):
    manifest = pinned(HERE / "role_audit_sources.sha256", SOURCES)
    src = tmp / "src"
    src.mkdir()
    modules = []
    for line in manifest.decode().splitlines():
        h, file = line.split("  ")
        data = pinned(root / "codex-rs" / file, h)
        if file.startswith("hepta-neuron/"):
            family = "".join(data.decode().splitlines(keepends=True)[24:64])
            continue
        path = src / file.removeprefix("hepta-types/src/")
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        if path.parent == src:
            modules.append(f"mod {path.stem}; pub use {path.stem}::*;")
    code = ("#![allow(dead_code, unused_imports)]\n" + "\n".join(modules) + "\n" + family
            + variants(family,"CellFamilyV1","FAMILIES")
            + variants((src/"cell_role.rs").read_text(),"CellRoleV1","ROLES")
            + variants((src/"cell_role_gates/metric_kind.rs").read_text(),"CellRoleMetricKindV1","KINDS")
            + (HERE / "role_audit.rs").read_text())
    (src / "main.rs").write_text(code)
    lock = (HERE / "native_cell_bundle.lock").read_text().replace("hia-cell-bundle-probe","role-audit")
    (tmp / "Cargo.lock").write_text(lock)
    (tmp / "Cargo.toml").write_text(CARGO)
    subprocess.run(["cargo","build","--locked","--release"], cwd=tmp, check=True)
    output = subprocess.check_output([tmp / "target/release/role-audit"], text=True)
    return output, dict(assembled_main=digest(code.encode()), lock=digest(lock.encode()),
                        native_stdout=digest(output.encode()), manifest=SOURCES)

OBSERVED = {
    "hia_cell_bridge_results.json": "0434c8596f76ead364935f4e994d9804d02ea43741d26a403649393777ef7cae",
    "propose_receipts.json": "17e4872c489730a03ca61a3ae5a793c5e36e2d88644e2e87c0d47d2b7e8d335e",
    "native_q24_results.json": "4d76496df1aa680011e208ed06adce4f2d9c026bda8601a23b9a8d80c5695549",
    "native_cell_bundle_results.json": "00ae3796e6a0cc15627fc99371a126dce23efa6ac07cca31724b5a77b99c44fc",
    "physical_stream_results.json": "09355bdc23aba7456793ae08861eeec5a65d03ab5444c415f3e11175f5e1ea37",
    "physical_refresh_results.json": "f178aab93491da7d4da4333a01a0cf504424b745009d74a400d328a79b1d1b8d",
    "live_summary.json": "7b520ea251849ad25f998eeed79b084448e6de202667751d095c7a055a54b02d",
    "verify_live.py": "07af423bc32f182a00ad45e8e776a0e4086105300002445ddf4cda0d4346c2c2",
}
NATIVE_OUTPUT = "7c126002c16fc81768d2f65dd37363e3bfe0aadfb5ecd23dca79e1d069e0e27c"


def evidence(folder):
    import sys
    docs = {}
    for name, expected in OBSERVED.items():
        raw = pinned(folder/name, expected)
        if name.endswith(".json"):
            docs[name] = json.loads(raw)
    live = docs["live_summary.json"]
    # The existing verifier rechecks all three panel logs, rewards, seeds and frozen code.
    check(subprocess.check_output([sys.executable, "-ISB", folder/"verify_live.py"],
                                  text=True).strip() == live["sha256"], "web evidence")
    bridge = docs["hia_cell_bridge_results.json"]
    probe = docs["propose_receipts.json"]
    native = docs["native_q24_results.json"]
    check(bridge["frozen_receipt_sha256"] == OBSERVED["propose_receipts.json"] and
          bridge["probe_sha256"] == native["probe_sha256"] == probe["cases_sha256"], "cohort mismatch")
    check(native["matched_digests"] == 4*bridge["counts"]["rows"] and
          native["validated_cells"] == bridge["counts"]["hia"], "bridge coverage")
    rows = probe["entries"]
    n = len(rows)
    check(len({r["id"] for r in rows}) == n == bridge["committed"], "replayed operation")
    counts = Counter()
    for row in rows:
        expected, actual = row["expected"], row["actual"]
        if expected is None:
            kind = "correct_reject" if actual is None else "false_action"
        else:
            kind = "missed_action" if actual is None else "correct_action" if actual == expected else "wrong_action"
        check(kind == row["outcome"], "outcome mismatch")
        counts[kind] += 1
    check(counts == bridge["outcomes"] == probe["counts"], "outcome table")
    abstentions = sum(r["actual"] is None for r in rows)
    check(abstentions == bridge["counts"]["pre_vm_abstain"] + bridge["counts"]["vm_abstain"],
          "abstentions")
    baseline = live["summary"]["base_mouse"]["counts"]
    modes = {m: live["summary"][m]["counts"] for m in ("physical_mouse", "physical_touch")}
    check(all(v["tasks"] == baseline["tasks"] and v["matched_control_path"] == baseline["tasks"]
              for v in modes.values()), "panel alignment")

    def signal(panel, numerator, denominator):
        ppm, remainder = divmod(1_000_000*numerator, denominator)
        check(remainder == 0 and 0 <= ppm <= 1_000_000, "no implicit rounding")
        return dict(panel=panel, numerator=numerator, denominator=denominator, ppm=ppm)
    signals = {
        "DecisionCoverage": [signal("proposal",n-abstentions,n)],
        "DecisionAbstention": [signal("proposal",abstentions,n)],
        "DecisionTaskSuccess": [signal(k,v["ok"],v["tasks"]) for k,v in modes.items()],
    }
    bundle = docs["native_cell_bundle_results.json"]
    check(bundle["authority"] == "DENY_ALL" and bundle["verified_streams"] == 2 and
          bundle["native_digests"]["restored_bytes"] == bundle["parent_stream"] and
          bundle["parent_stream"] != bundle["child_stream"], "rollback replay")
    edits = []
    a = docs["physical_stream_results.json"]["scales"]
    b = docs["physical_refresh_results.json"]["scales"]
    for size in ("0.1B","0.5B","1B"):
        old, new = a[size], b[size]
        check(old["parent_id"] == new["parent"] != new["child"] and
              old["input_sha256"] == new["input_sha256"], "edit scope")
        left, right = old["full_65_80"], new["full_65_80"]
        check(left["total"] == right["total"], "edit denominator")
        edits.append([size,left["correct"],right["correct"],right["total"]])
    check({"expired","duplicate_pending","repeat_dispatch"} <= set(bridge["controls"]["rejected"]),
          "control checks")
    return signals, dict(probe_sha256=bridge["probe_sha256"], probe_counts=dict(counts),
                         live_sha256=live["sha256"], live_baseline=[baseline["ok"],baseline["tasks"]],
                         web_head_names=sorted(live["summary"]["physical_mouse"]["roles"]),
                         q24_checks=native["matched_digests"], parent_restored=True,
                         edit_old_new_total=edits, case_controls=["expired","duplicate_pending","repeat_dispatch"])


def audit(root, folder):
    with tempfile.TemporaryDirectory(prefix="role-audit-") as tmp:
        text, builds = build(root, Path(tmp))
    check(builds["native_stdout"] == NATIVE_OUTPUT, "unexpected original enum or validator output")
    signals, context = evidence(folder)
    supporting = {"PlasticityRollback": "local_bundle_restore",
                  "PlasticityUpdateUsefulness": "limited_delayed_cue_pairs",
                  "CommunicationDuplicateSuppression": "local_dispatch_controls",
                  "CommunicationExpiry": "local_lease_control"}
    roles, families, units = {}, {}, Counter()
    lines = text.splitlines()
    check(lines.pop() == "complete", "incomplete validator run")
    for line in lines:
        fields = line.split("\t")
        kind, name = fields[:2]
        if kind == "family":
            families[name] = int(fields[2])
        elif kind == "role":
            roles[name] = dict(tag=int(fields[2]), allowed_families=fields[3].split(","), metrics=[])
        else:
            check(kind == "metric", "native format")
            _, role, metric, tag, unit, signed = fields
            units[unit] += 1
            category = "candidate" if metric in signals else "context" if metric in supporting else "missing"
            roles[role]["metrics"].append([int(tag), metric, unit, signed == "true", category])
    inventory = [m for r in roles.values() for m in r["metrics"]]
    check(len(inventory) == len({m[1] for m in inventory}) == 56, "incomplete inventory")
    check(set(signals) | set(supporting) <= {m[1] for m in inventory}, "invalid signal target")
    check(all(m[2] == "Ppm" for m in inventory if m[1] in signals), "wrong unit for signal")
    return dict(schema="research.hcsn.role-audit.1", upstream=UPSTREAM, builds=builds,
                report_sha256=OBSERVED, families=families, roles=roles, units=dict(units),
                columns=["tag","metric","unit","permits_negative","offline_signal"],
                status_counts=dict(Counter(m[4] for m in inventory)), signals=signals,
                technical_context=supporting, checks=context, independent_metrics=0, qualified_roles=[],
                native_synthetic_controls=dict(per_kind=56, per_role=11, insufficient=11, failed=11,
                                               changed_scope_decision_rejections=44,
                                               changed_scope_split_binding_rejections=44),
                binding_requirements={
                    "profile":["role","required_metrics","objective","no_change_baseline",
                               "acceptance_policy","future_window"],
                    "metric":["kind","unit","value_i64","sample_count_u64","observation_digest"],
                    "receipt":["cell_id","generation","role","proposer","evaluator","profile",
                               "baseline","window","metrics","evidence"],
                    "threshold":["kind","direction","threshold_value","tolerance","minimum_sample_count"],
                    "unverified":["role-bound execution and owner journal","externally frozen policy and objective",
                                  "prospective baseline/window","independent observation and owner authorization",
                                  "role-specific split subject, generation and state migration"]},
                authority="DENY_ALL", admission_issued=False, active=False)


def strict_object(pairs):
    item = dict(pairs)
    check(len(item) == len(pairs), "duplicate JSON member")
    return item


def unchanged(expected, supplied):
    # A repeated offline check is idempotent. A changed source, context,
    # denominator or authority flag never becomes a new verified artifact.
    def canonical(obj):
        return json.dumps(obj, sort_keys=True, separators=(",",":"), allow_nan=False)
    check(canonical(expected) == canonical(supplied), "report disagrees with frozen reconstruction")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    parser.add_argument("--evidence", type=Path, default=HERE)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    report = audit(args.source, args.evidence)
    if args.check:
        unchanged(report, json.loads(args.check.read_bytes(), object_pairs_hook=strict_object))
        print("Reproduced the offline inventory. No admission.")
    else:
        print(json.dumps(report, sort_keys=True, separators=(",",":"), allow_nan=False))
