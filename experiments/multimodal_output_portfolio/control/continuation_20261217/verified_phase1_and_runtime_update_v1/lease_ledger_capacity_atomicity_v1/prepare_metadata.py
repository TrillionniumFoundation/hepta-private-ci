"""Byte-only metadata for the isolated LeaseLedger repair proposal.

No project source import, Rust parser, compiler, test, H call, or ref mutation.
"""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LABELS = []


def need(value, label):
    if not value:
        raise ValueError(label)
    LABELS.append(label)


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def info(path):
    data = path.read_bytes()
    return {
        "bytes": len(data),
        "lines": len(data.splitlines()),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": git_blob(data),
    }


def save(path, value):
    data = value if isinstance(value, bytes) else (
        json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("different existing metadata: " + str(path))
    else:
        with path.open("xb") as handle:
            handle.write(data)


preimages = json.loads((ROOT / "PREIMAGES.json").read_text())
need(preimages["source_commit"] == "9b849ab60cb26677831b3fcac409317093e9585e", "fixed commit")
need(preimages["source_tree"] == "87bc796d1993c52fb13ebd1a45edd7b0cc446af2", "fixed tree")
rows = preimages["files"]
need(len(rows) == 2, "two exact preimages")
paths = {row["repo_path"] for row in rows}
need(
    paths == {
        "codex-rs/hepta-fleet/src/lease_ledger.rs",
        "codex-rs/hepta-fleet/src/lease_ledger_tests.rs",
    },
    "exact repair scope",
)
actual_paths = {
    str(path.relative_to(ROOT / "proposed"))
    for path in (ROOT / "proposed").rglob("*")
    if path.is_file()
}
need(actual_paths == paths, "no extra proposed source")
changes = []
parts = []
for row in rows:
    rel = row["repo_path"]
    old_path = ROOT / "original" / rel
    new_path = ROOT / "proposed" / rel
    old = old_path.read_bytes()
    new = new_path.read_bytes()
    old_info = info(old_path)
    for key in ("bytes", "lines", "sha256", "git_blob"):
        need(old_info[key] == row[key], "original " + key + ": " + rel)
    need(Path(row["source_path"]).read_bytes() == old, "accepted B28 source untouched: " + rel)
    need(old != new, "actual text change: " + rel)
    need(new.endswith(b"\n"), "final newline: " + rel)
    need(b"\r" not in new, "LF source: " + rel)
    old_text = old.decode()
    new_text = new.decode()
    if rel.endswith("/lease_ledger.rs"):
        before_revoke = """            LeaseDisposition::Revoke => {
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.revoked = true;
                grant.lease_generation = grant
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                Ok(receipt(grant, LeaseOutcome::Revoked))
            }"""
        after_revoke = """            LeaseDisposition::Revoke => {
                let next_generation = current
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.revoked = true;
                grant.lease_generation = next_generation;
                Ok(receipt(grant, LeaseOutcome::Revoked))
            }"""
        before_renew = """                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.expires_at_ms = expires_at_ms;
                grant.lease_generation = grant
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                Ok(receipt(grant, LeaseOutcome::Renewed))"""
        after_renew = """                let next_generation = current
                    .lease_generation
                    .checked_add(1)
                    .ok_or(Error::ArithmeticOverflow)?;
                if current.expires_at_ms <= now_ms {
                    // Expired grants are excluded from current commitments.
                    // Re-admit their resources before reactivating the lease.
                    let committed = self.committed_resources(&current.host_id, now_ms)?;
                    if !committed.checked_add(current.resources)?.fits(host.capacity) {
                        return Err(Error::CapacityExceeded);
                    }
                }
                let grant = self
                    .grants
                    .get_mut(allocation_id)
                    .ok_or(Error::AllocationNotFound)?;
                grant.expires_at_ms = expires_at_ms;
                grant.lease_generation = next_generation;
                Ok(receipt(grant, LeaseOutcome::Renewed))"""
        need(old_text.count(before_revoke) == 1, "one revoke preimage")
        need(old_text.count(before_renew) == 1, "one renew preimage")
        expected = old_text.replace(before_revoke, after_revoke).replace(before_renew, after_renew)
        need(new_text == expected, "production only two local branch changes")
        need(
            "?" not in after_revoke[after_revoke.index("                grant.revoked = true;"):],
            "no Result failure after revoke first assignment",
        )
        need(
            "?" not in after_renew[after_renew.index("                grant.expires_at_ms = expires_at_ms;"):],
            "no Result failure after renew first assignment",
        )
        need(
            after_renew.index("if current.expires_at_ms <= now_ms")
            < after_renew.index(".get_mut(allocation_id)"),
            "fresh capacity admission precedes mutable lookup",
        )
    else:
        preserved = old_text.replace(
            "use super::*;\n", "use super::*;\nuse pretty_assertions::assert_eq;\n", 1
        )
        need(old_text.count("use super::*;\n") == 1, "one original import point")
        need(new_text.startswith(preserved), "all original test logic retained")
        suffix = new_text[len(preserved):]
        need(suffix.count("#[test]") == 6, "six appended ordinary test functions")
        need("expect(" not in suffix and "unwrap(" not in suffix, "new tests use Result propagation")
        need(suffix.count("-> Result<(), Error>") == 6, "all new tests return Result")
        need("for now_ms in [800, 801]" in suffix, "exact and post expiry cases")
        need("for resources in replacements" in suffix, "three resource axes covered")
        need("for disposition in [" in suffix, "both generation failure dispositions")
        need(
            suffix.count("assert_eq!((&ledger.hosts, &ledger.grants), (&before.0, &before.1));") == 4,
            "four complete typed-map error/replay assertions",
        )
    parts.append("".join(difflib.unified_diff(
        old_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile="a/" + rel,
        tofile="b/" + rel,
    )))
    changes.append({"repo_path": rel, "original": old_info, "proposed": info(new_path)})

context = json.loads((ROOT / "CONTEXT_IDENTITIES.json").read_text())
need(context["new_semantic_coverage_credit"] == 0, "no new audit credit")
need(context["nested_AGENTS_in_affected_ancestors"] == [], "only root AGENTS in fixed ancestry")
for row in context["entries"]:
    got = info(Path(row["local_path"]))
    for key in ("bytes", "lines", "sha256", "git_blob"):
        need(got[key] == row[key], "context " + key + ": " + row["repo_path"])
patch = "".join(parts).encode()
save(ROOT / "PATCH.diff", patch)
save(ROOT / "CHANGES.json", {
    "schema": "hepta.lease-ledger.capacity-atomicity.changes.v1",
    "source_commit": preimages["source_commit"],
    "files": changes,
    "patch": {"bytes": len(patch), "sha256": hashlib.sha256(patch).hexdigest(), "git_blob": git_blob(patch)},
    "source_execution": False,
})
result = {
    "schema": "hepta.lease-ledger.capacity-atomicity.metadata-result.v1",
    "status": "STATIC_BYTE_AND_MINIMAL_DELTA_VERIFIED",
    "checks": len(LABELS),
    "labels": LABELS,
    "target_files": 2,
    "new_test_functions": 6,
    "fixed_case_menu": 10,
    "new_whole_source_audit_credit": 0,
    "Rust_compile_parse_AST": False,
    "tests_executed": False,
    "H_or_science_or_refs": False,
}
save(ROOT / "METADATA_CHECKS.json", result)
print(json.dumps({key: value for key, value in result.items() if key != "labels"}))
