#!/usr/bin/env python3
"""Metadata only: pin, hash and queue already-received files; no scientific imports or execution."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/"
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
BASE_PINS = {
    "QUEUE.json": {"bytes": 252875, "sha256": "4a4b731ff1d77c87dddbd35098ad1be099a2a34e3c12dd9ea0554448a1df7e74", "git_blob": "742d73d7ba6b0e3025459b4bfbf9c48364942ce3"},
    "DELIVERY.json": {"bytes": 5855, "sha256": "b3615ea1707d161398e8c82b481a08ea0e39b9ac6ee1785f593ef6a223893af1", "git_blob": "f4a3f94107529e104e7bf33e6b8e96cb1bac9ba0"},
}
CHECKER = "continuous_policy_recursive_cubic_tangent_independent_v1"
TREE = "recursive_event_promise_real_tree_v1"
T_NAMES = ("RESULT.json", "ARTIFACT_MANIFEST.json", "process_receipt.json", "runtime_resources.json", "verification.json")
NATIVE_NAMES = ("ROOT_SMALL_SCIENCE_NATIVE_SDK_RESULT.json", "ROOT_SMALL_SCIENCE_NATIVE_RESULT_PAGES.json", "ROOT_RESULT_BINARY_READS.json")
NORMAL_SHA = "6231232ae51a4df687178e0833cc744b222e7c229f3c04051a55665e486d48f6"

def signature(p):
    s = p.stat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read_stable(path):
    p = Path(path).resolve(strict=True)
    p.relative_to(BASE)
    before = signature(p)
    b = p.read_bytes()
    if before != signature(p) or len(b) != before[4]:
        raise ValueError("local file changed during read: " + str(p))
    b.decode("utf-8", errors="strict")
    pin = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
           "git_blob": hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()}
    return p, b, pin

def require_pin(got, expected):
    for key in ("bytes", "sha256", "git_blob"):
        if key in expected and got[key] != expected[key]:
            raise ValueError("identity mismatch: " + key)

def fixed_base():
    result = {}
    for name, pin in BASE_PINS.items():
        _, data, got = read_stable(HERE / name)
        require_pin(got, pin)
        result[name] = json.loads(data)
    return result

def write_new(name, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    p = HERE / name
    if p.exists():
        if p.read_bytes() != data:
            raise ValueError("refuse changing already-created metadata: " + name)
    else:
        p.write_bytes(data)
    return read_stable(p)[2]

def prepare():
    original = fixed_base()
    forbidden = {e["repo_path"] for e in original["QUEUE.json"]["entries"]}
    rows = []
    by_path = {}
    def add(path, role, expected=None, reuse=None, corroboration=None):
        p, data, pin = read_stable(path)
        rel = p.relative_to(BASE).as_posix()
        dest = PREFIX + rel
        if dest in forbidden or dest in by_path or p.suffix == ".gz":
            raise ValueError("duplicate, base overwrite, or excluded gzip: " + rel)
        if expected is not None:
            require_pin(pin, expected)
        row = {"repo_path": dest, "local_path": str(p), **pin, "role": role,
               "requires_new_create_full_fetch": reuse is None}
        if reuse is not None:
            row["reused_proof"] = reuse
        if corroboration is not None:
            row["local_identity_corroboration"] = corroboration
        rows.append(row)
        by_path[dest] = row
        return data, pin

    del_path = BASE / CHECKER / "DELIVERY.json"
    _, del_bytes, del_pin = read_stable(del_path)
    delivery = json.loads(del_bytes)
    files = delivery["files"]
    if len(files) != 8 or sum(f["bytes"] for f in files) != 63720:
        raise ValueError("unexpected complete independent DEL payload")
    for index, f in enumerate(files):
        p = Path(f["path"]).resolve(strict=True)
        rel = p.relative_to(BASE).as_posix()
        allowed = rel.startswith(CHECKER + "/") or rel == "continuous_policy_variance_floor_research_v1/RATIO21_VARIANCE_FLOOR_ZH.md"
        if not allowed or f.get("normal_full_Git_readback_equal") is not True:
            raise ValueError("DEL payload or explicit normal readback proof mismatch")
        add(p, "DEL_payload", f, {
            "kind": "explicit_DEL_normal_full_Git_readback_equal",
            "DEL_local_path": str(del_path), "DEL_identity": del_pin,
            "files_index": index, "normal_full_Git_readback_equal": True,
            "full_local_identity_rechecked": True,
        })
    add(del_path, "DELIVERY", del_pin)

    normal_path = BASE / CHECKER / "ROOT_NORMAL.json"
    _, normal_bytes, normal_pin = read_stable(normal_path)
    require_pin(normal_pin, {"bytes": 4845, "sha256": NORMAL_SHA})
    normal = json.loads(normal_bytes)
    if normal["state"] != "NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" or normal["terminal"]["exit_code"] != 0:
        raise ValueError("normal terminal evidence mismatch")
    actual = normal["artifacts"]
    if len(actual) != 8 or sum(f["bytes"] for f in actual) != 132621:
        raise ValueError("independent actual artifact count/bytes mismatch")
    actual_dir = (BASE / CHECKER / "actual_one").resolve()
    for f in actual:
        if Path(f["path"]).resolve().parent != actual_dir:
            raise ValueError("unexpected independent artifact path")
        add(f["path"], "independent_actual", f, corroboration={"ROOT_NORMAL_identity": normal_pin})
    add(normal_path, "independent_ROOT_NORMAL", normal_pin)

    carrier_path = BASE / TREE / "actual_carrier/COLLECTION.json"
    carrier_data, carrier_pin = None, None
    _, carrier_data, carrier_pin = read_stable(carrier_path)
    base_carrier = next(e for e in original["QUEUE.json"]["entries"] if e["local_path"] == str(carrier_path))
    require_pin(carrier_pin, base_carrier)
    collection = json.loads(carrier_data)
    if collection["complete"] is not True or collection["service_client_exit"] != 0:
        raise ValueError("fixed collection metadata mismatch")
    manifest = json.loads(read_stable(BASE / TREE / "actual_run_01/ARTIFACT_MANIFEST.json")[1])
    manifest_rows = {f["name"]: f for f in manifest["files"]}
    for name in T_NAMES:
        expected = collection["files"][name]
        data, got = add(BASE / TREE / "actual_run_01" / name, "T_received_actual",
                        expected, corroboration={"COLLECTION_identity": carrier_pin, "name": name})
        if name in manifest_rows:
            require_pin(got, manifest_rows[name])
    current_native = sorted(p.name for p in (BASE / TREE).glob("ROOT_SMALL_SCIENCE_NATIVE*") if p.is_file())
    if current_native != sorted(NATIVE_NAMES[:2]):
        raise ValueError("native evidence scope changed; review before selecting")
    for name in NATIVE_NAMES:
        add(BASE / TREE / name, "T_received_native_read_evidence")
    add(Path(__file__), "publication_metadata")
    fixed_base()
    rows.sort(key=lambda r: r["repo_path"])
    if len(rows) != 27:
        raise ValueError("unexpected addendum path count")
    selection = {"schema": "hepta.tangent-runtime-audit.addendum-selection.v1",
                 "repository": REPOSITORY, "repo_prefix": PREFIX,
                 "base_documents_unchanged": BASE_PINS, "entries": rows,
                 "T_received_actual_names": list(T_NAMES),
                 "T_full_44_payload_reception_claimed": False,
                 "all_gzip_payloads_excluded": True,
                 "original_DEL_status_is_preserved_as_preparation_history": True}
    pin = write_new("ADDENDUM_SELECTION.json", selection)
    print(json.dumps({"paths": len(rows), "bytes": sum(r["bytes"] for r in rows),
                      "new_unique_blobs": len({r["git_blob"] for r in rows if r["requires_new_create_full_fetch"]}),
                      "selection": pin}))

def finalize():
    fixed_base()
    _, selection_bytes, selection_pin = read_stable(HERE / "ADDENDUM_SELECTION.json")
    selection = json.loads(selection_bytes)
    _, proof_bytes, proof_pin = read_stable(HERE / "ADDENDUM_NEW_BLOB_READBACKS.json")
    evidence = json.loads(proof_bytes)
    if evidence["repository"] != REPOSITORY or evidence["normal_create_then_full_fetch"] is not True:
        raise ValueError("wrong readback evidence scope")
    evidence_rows = evidence["rows"]
    proofs = {r["git_blob"]: r for r in evidence_rows}
    needed = {r["git_blob"] for r in selection["entries"] if r["requires_new_create_full_fetch"]}
    if len(proofs) != len(evidence_rows) or set(proofs) != needed:
        raise ValueError("missing/extra/duplicate new readback proof")
    output = []
    for row in selection["entries"]:
        _, _, got = read_stable(row["local_path"])
        require_pin(got, row)
        entry = {k: row[k] for k in ("repo_path", "local_path", "bytes", "sha256", "git_blob", "role")}
        if row["requires_new_create_full_fetch"]:
            proof = proofs[row["git_blob"]]
            require_pin(proof, row)
            require_pin(proof["fetched_identity"], row)
            if proof["create_ack_sha"] != row["git_blob"] or proof["normal_complete_fetch"] is not True or proof["whole_UTF8_content_equal"] is not True:
                raise ValueError("incomplete normal readback proof")
            entry["proof"] = {"kind": "normal_create_then_complete_Git_UTF8_fetch", **proof}
        else:
            entry["proof"] = row["reused_proof"]
        if "local_identity_corroboration" in row:
            entry["local_identity_corroboration"] = row["local_identity_corroboration"]
        output.append(entry)
    fixed_base()
    queue = {"schema": "hepta.tangent-runtime-audit.addendum-queue.v1",
             "state": "ALL_LOCAL_BYTES_AND_NORMAL_GIT_BLOBS_VERIFIED",
             "repository": REPOSITORY, "repo_prefix": PREFIX,
             "base_documents_unchanged": BASE_PINS,
             "entries": output, "path_count": len(output),
             "unique_blobs": len({r["git_blob"] for r in output}),
             "total_path_bytes": sum(r["bytes"] for r in output),
             "counts_by_role": dict(Counter(r["role"] for r in output)),
             "explicit_DEL_reused_blob_count": len(output) - len(needed),
             "new_normal_readback_blob_count": len(needed),
             "selection_identity": selection_pin, "new_readbacks_identity": proof_pin,
             "T_received_actual_names": list(T_NAMES),
             "T_full_44_payload_reception_claimed": False,
             "all_gzip_payloads_excluded": True,
             "original_preparation_DEL_not_rewritten": True,
             "CURRENT_or_research_conclusion_written": False,
             "ROOT_only_tree_commit_ref_writer": True,
             "publication_success_not_inferred_from_file_presence": True,
             "queue_delivery_selection_readbacks_excluded_from_own_entries": True,
             "H_science_tree_commit_ref_calls": 0}
    pin = write_new("ADDENDUM_QUEUE.json", queue)
    print(json.dumps({"queue": pin, "paths": queue["path_count"],
                      "bytes": queue["total_path_bytes"], "new_readbacks": len(needed)}))

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("prepare", "finalize"):
        raise SystemExit("usage: prepare_addendum_metadata.py prepare|finalize")
    (prepare if sys.argv[1] == "prepare" else finalize)()
