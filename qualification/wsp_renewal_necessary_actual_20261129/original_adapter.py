"""Authenticated original-member consistency before the unchanged necessary-row filter."""
import hashlib
import io
import json
from pathlib import PurePosixPath
import zipfile
import numpy as np
import bound_audit as audit
import minimum_hit as hit

CAP = 32 << 20


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def archive_members(raw, expected_pin, work, budget=lambda: None):
    """Caller additionally binds the original owned terminal/receipt; no extraction."""
    hit.count(work, budget, "original_archive_bytes_seen", len(raw))
    if len(raw) > CAP or pin(raw) != expected_pin:
        raise ValueError("original complete archive pin")
    hit.count(work, budget, "original_archive_pins_verified")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or "ARTIFACT_MEMBERS.json" not in names:
            raise ValueError("unique complete archive members")
        for name in names:
            parts = PurePosixPath(name)
            if parts.is_absolute() or ".." in parts.parts or str(parts) != name:
                raise ValueError("original bounded member name")
        info = archive.getinfo("ARTIFACT_MEMBERS.json")
        if info.file_size > CAP:
            raise ValueError("bounded original member manifest")
        manifest_raw = archive.read(info)
        manifest = json.loads(manifest_raw)
        rows = manifest["members"]
        if len(rows) > 4096 or len({r["path"] for r in rows}) != len(rows):
            raise ValueError("unique bounded original member manifest")
        if set(names) != {r["path"] for r in rows} | {"ARTIFACT_MEMBERS.json"}:
            raise ValueError("complete original membership")
        if sum(archive.getinfo(row["path"]).file_size for row in rows) > 64 << 20:
            raise ValueError("bounded total original member bytes")
        members = {}
        for row in rows:
            hit.count(work, budget, "original_member_reads_attempted")
            info = archive.getinfo(row["path"])
            if info.file_size > CAP or info.file_size != row["bytes"]:
                raise ValueError("original bounded member size")
            data = archive.read(info)
            hit.count(work, budget, "original_member_bytes_read", len(data))
            if pin(data) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError("original member complete bytes differ")
            members[row["path"]] = data
            hit.count(work, budget, "original_members_verified")
    return members, pin(manifest_raw)


def vectors(raw, keys, work, budget):
    hit.count(work, budget, "original_npz_bytes_read", len(raw))
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        if set(archive.files) != set(keys):
            raise ValueError("complete original vector keys")
        result = {name: archive[name].copy() for name in keys}
    if any(a.dtype != np.dtype("<f8") or a.ndim != 1 or not np.isfinite(a).all()
           for a in result.values()):
        raise ValueError("original finite one-dimensional F64 vectors")
    return result


def proof_fields(value):
    names = ("lower_bound", "original_ball_objective_bound", "recorded_constraint_ball_excluded")
    if set(value).isdisjoint(names) or any(name not in value for name in names):
        raise ValueError("original full exact certificate")
    return {name: value[name] for name in names}


def audit_parent(fit, parent_head, worlds, members, member_names, expected,
                 original_receipt_parent, source_hashes, original_method_sha,
                 work, budget=lambda: None, positive_control=False):
    """Private ownership remains the separately authenticated outer driver's duty."""
    hit.count(work, budget, "original_parent_adapters_attempted")
    if type(fit) is not int or set(member_names) != {"system","rhs","vectors","bound","result"}:
        raise ValueError("fixed original parent/member identities")
    raw = {key: members[name] for key, name in member_names.items()}
    if pin(raw["result"]) != expected["result"] or pin(raw["vectors"]) != expected["vectors"]:
        raise ValueError("original whole result/multiplier archive pins")
    result, system, old_bound = (json.loads(raw[name]) for name in ("result","system","bound"))
    if (original_receipt_parent["raw_result_sha256"] != pin(raw["result"])["sha256"]
            or canonical(original_receipt_parent["raw_result"]) != canonical(result)
            or original_receipt_parent["phase_qualified"] is not True
            or result["status"] != "EXACT_OUTER_CELL_EXCLUDED"
            or result["candidate_created"] is not False):
        raise ValueError("original receipt/result/exclusion identity")
    full = proof_fields(result["certificate"])
    if (full != proof_fields(old_bound) or full != expected["original"]
            or full["recorded_constraint_ball_excluded"] is not True):
        raise ValueError("three original exact fraction records differ")
    parent = np.asarray(parent_head)
    if parent.dtype != np.dtype("<f8") or parent.shape != (4,49) or not np.isfinite(parent).all():
        raise ValueError("complete original F64 parent head")
    if (type(system["fit"]) is not int or system["fit"] != fit
            or system["dimensions"] != 147 or system["method_sha256"] != original_method_sha
            or system["parent_head_sha256"] != audit.array_digest(parent)
            or pin(raw["rhs"]) != system["rhs_archive"]):
        raise ValueError("original complete system/head/method binding")
    rhs = vectors(raw["rhs"], ("inner","outer"), work, budget)
    data = vectors(raw["vectors"], ("point","multipliers"), work, budget)
    rows = system["rows"]
    if (type(rows) is not int or not 0 <= rows <= 200000
            or any(a.shape != (rows,) for a in rhs.values())
            or data["point"].shape != (147,) or data["multipliers"].shape != (rows,)
            or np.any(data["multipliers"] < 0)
            or len(system["identities"]) != rows
            or audit.array_digest(rhs["inner"]) != system["inner_rhs_sha256"]
            or audit.array_digest(rhs["outer"]) != system["outer_rhs_sha256"]
            or result["work"]["solvers"]["inner"]["returned_vectors_artifact"] != expected["vectors"]
            or proof_fields(result["work"]["solvers"]["inner"]["outer_bound"]) != full):
        raise ValueError("original RHS/multipliers/solver record differs")
    q = parent[:3].tolist()
    expected_binding = dict(family_sha256=audit.digest(dict(worlds=worlds,parent_q=q)),
        matrix_sha256=system["matrix_sha256"], outer_rhs_sha256=system["outer_rhs_sha256"],
        row_identity_sha256=audit.digest(system["identities"]),
        multiplier_sha256=audit.array_digest(data["multipliers"]), rows=rows,
        source_sha256=source_hashes)
    checked = audit.audit(worlds,q,data["multipliers"],expected_binding,work,budget,
                          expected_original=full)
    original_support = [int(i) for i in np.flatnonzero(data["multipliers"])]
    if positive_control and (checked["retained_rows"] != original_support
                             or checked["filtered"] != checked["original"]):
        raise ValueError("original unique-support positive control differs")
    checked.update(fit=fit, original_member_pins={k:pin(v) for k,v in raw.items()},
        original_complete_multiplier_sha256=expected_binding["multiplier_sha256"],
        original_system_identity_verified=True, original_full_fraction_identity_verified=True,
        recorded_inner_rhs_hash_verified=True, inner_rhs_reconstructed=False,
        source_owned_authority=False, original_point_used_as_candidate=False,
        positive_control_passed=True if positive_control else None)
    hit.count(work, budget, "original_parent_adapters_completed")
    return checked
