"""Exact joins to two already-admitted local actuals. No parent code is imported."""
import os
from pathlib import Path
import stat
import ce_exact as E

Q4_MF = "b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e"
ORACLE_MF = "72cf520e49bdc6e67238fb0134ab892c9ed3d4070c4dce544ab8a013cb31851a"
OWNER_SHA = "01376d5b916d430ee3a279d2e3403454514c9264af818353a27eb1ce580a7885"
INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
ADMISSIONS = {
    "q4": {"bytes": 3434, "sha256": "13a8d22e8ee85fb559efb65abe4b73b09e313af35d9c1f868c16956d2d63fdd3"},
    "oracle": {"bytes": 21410, "sha256": "c28462575cbb234c9342f1bb1985c551e1697e9529a77d2993b3b576b949a1f7"}
}
READ_CAP = 256 << 20


def validate_parent_paths(binding, source, out):
    """Read-only admission; callable before any output mkdir or emit."""
    E.fields(binding, ("schema", "q4_root", "oracle_root"), "input_binding")
    E.equal(binding["schema"], "ndu.q4.candidate-parent-paths.v1", "input_binding.schema")
    roots = {}
    for kind, key in (("q4", "q4_root"), ("oracle", "oracle_root")):
        E.need(type(binding[key]) is str, "PARENT_ROOT_STRING", kind)
        p = Path(binding[key])
        E.need(p.is_absolute() and binding[key] == str(p) == str(p.resolve()) and
               p.is_dir() and not p.is_symlink(), "CANONICAL_PARENT_ROOT", kind)
        for other in (out, source):
            E.need(p != other and p not in other.parents and other not in p.parents,
                   "PARENT_OUTPUT_SOURCE_DISJOINT", kind)
        roots[kind] = p
    a, b = roots.values()
    E.need(a != b and a not in b.parents and b not in a.parents,
           "TWO_DISTINCT_PARENT_ROOTS", "parents")
    return roots


class Originals:
    def __init__(self, runtime, binding):
        self.rt, self.total, self.records = runtime, 0, {}
        self.roots = validate_parent_paths(binding, runtime.source, runtime.out)
        self.manifests, self.receipts, self.processes, self.summaries = {}, {}, {}, {}
        self.admissions = {}
        os.mkdir(runtime.out / "originals", 0o700)

    def read(self, kind, relative, expected=None):
        E.need(kind in self.roots and type(relative) is str and
               1 <= len(relative.split("/")) <= 4 and
               all(x not in ("", ".", "..") for x in relative.split("/")), "FIXED_RELATIVE_ORIGINAL", relative)
        path = self.roots[kind] / relative
        E.need(str(path) == str(path.resolve()), "NO_PARENT_SYMLINK_COMPONENT", str(path))
        E.fields(expected, ("bytes", "sha256"), "expected/" + relative)
        E.need(type(expected["bytes"]) is int and 0 <= expected["bytes"] <= self.rt.FILE_CAP,
               "PINNED_INPUT_SIZE", relative)
        E.need(self.total + expected["bytes"] <= READ_CAP,
               "COMPLETE_INPUT_BYTE_BUDGET", str(path))
        self.total += expected["bytes"]  # Before read; failed/partial reads never refund.
        raw, token = self.rt.read_file(path, expected["bytes"])
        pin = self.rt.pin(raw)
        E.equal(pin, expected, "input_pin/" + relative)
        key = kind + "/" + relative
        if key in self.records:
            E.equal(self.records[key]["pin"], pin, key + ".reread_pin")
            E.equal(self.records[key]["token"], token, key + ".reread_identity")
        else:
            E.need(len(self.records) < 128, "INPUT_FILE_COUNT", key)
            output_name = "originals/" + kind + "__" + relative.replace("/", "__")
            self.rt.emit(output_name, raw)
            self.records[key] = {"path": str(path), "relative": relative, "kind": kind,
                                 "pin": pin, "token": token, "retained_file": output_name}
        return raw, pin

    def obj(self, kind, relative, expected=None):
        raw, pin = self.read(kind, relative, expected)
        return self.rt.parsed(raw), pin

    def role_file(self, kind, role, relative):
        manifest = self.manifests[(kind, role)]
        E.need(relative in manifest["files"], "DECLARED_PARENT_ARTIFACT", kind + "/" + role + "/" + relative)
        return self.obj(kind, role + "_v1/" + relative, manifest["files"][relative])

    def admit(self):
        for kind, mf in (("q4", Q4_MF), ("oracle", ORACLE_MF)):
            admission, apin = self.obj(kind, "ROOT_COMPLETE_ACTUAL.json", ADMISSIONS[kind])
            self.admissions[kind] = admission
            E.equal(admission["source_manifest_sha256"], mf, kind + ".source")
            E.equal(admission["status"], (
                "PASSED_REGISTERED_PHYSICAL_CONTROL_AND_SAVED_READER" if kind == "q4" else
                "PASSED_REGISTERED_LOCAL_ORACLE_AND_INDEPENDENT_READER"), kind + ".actual_status")
            E.need(type(admission["roles"]) is dict and set(admission["roles"]) == {"producer", "reader"},
                   "COMPLETE_TWO_PARENT_ROLES", kind)
            if kind == "q4":
                E.equal(admission["H_execution"], False, kind + ".not_H")
                E.equal(admission["training_update_executed"], False, kind + ".not_training")
                E.equal(admission["full_graphs"], 13, kind + ".graphs")
                E.equal(admission["value_tables"], 18, kind + ".tables")
                E.equal(admission["complete_negative_cases"], 16, kind + ".negative_count")
                E.equal(admission["saved_new_root_calls"], 0, kind + ".reader_roots")
            else:
                E.equal(admission["owner_sha256"], OWNER_SHA, kind + ".owner")
                E.equal(admission["scope"]["fixed_policy_only"], True, kind + ".fixed_policy")
                E.equal(admission["scope"]["training_update_executed"], False, kind + ".not_training")
                E.equal(admission["scope"]["H_execution"], False, kind + ".not_H")
            for role in ("producer", "reader"):
                kept = admission["roles"][role]
                E.equal(kept["exit_code"], 0, kind + "." + role + ".external_exit")
                mkey = "manifest" if kind == "q4" else "output_manifest"
                manifest, mpin = self.obj(kind, role + "_v1/OUTPUT_MANIFEST.json", kept[mkey])
                E.fields(manifest, ("schema", "files", "total_bytes") if kind == "q4" else
                         ("schema", "files"), kind + "." + role + ".manifest")
                E.equal(manifest["schema"], "ndu.q4.local-outputs.v1" if kind == "q4" else
                        "ndu.q128.local-outputs.v1", kind + "." + role + ".manifest_schema")
                E.need(type(manifest["files"]) is dict, "PARENT_MANIFEST_FILES", kind)
                for name, pin in manifest["files"].items():
                    E.need(type(name) is str and all(x not in ("", ".", "..") for x in name.split("/")),
                           "PARENT_MANIFEST_NAME", kind)
                    E.fields(pin, ("bytes", "sha256"), name)
                    E.need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= self.rt.FILE_CAP and
                           type(pin["sha256"]) is str and len(pin["sha256"]) == 64 and
                           all(c in "0123456789abcdef" for c in pin["sha256"]),
                           "STRICT_PARENT_PIN", name)
                self.manifests[(kind, role)] = manifest
                receipt, _ = self.obj(kind, role + "_v1/RECEIPT.json", kept["receipt"])
                rfields = (("schema", "mode", "passed", "source_manifest_sha256", "output_manifest",
                            "process", "result", "external_exit_and_full_logs_required") if kind == "q4" else
                           ("schema", "mode", "passed", "source_manifest_sha256", "output_manifest",
                            "process", "summary", "owner_sha256", "runtime", "H_execution"))
                E.fields(receipt, rfields, kind + "." + role + ".receipt")
                E.equal(receipt["schema"], "ndu.q4.local-receipt.v1" if kind == "q4" else
                        "ndu.q128.local-receipt.v1", kind + "." + role + ".receipt_schema")
                E.equal(receipt["mode"], role, kind + "." + role + ".receipt_mode")
                E.equal(receipt["passed"], True, kind + "." + role + ".receipt_success")
                E.equal(receipt["source_manifest_sha256"], mf, kind + "." + role + ".receipt_source")
                E.equal(receipt["output_manifest"], mpin, kind + "." + role + ".manifest_join")
                process, ppin = self.role_file(kind, role, "PROCESS.json")
                E.equal(process, kept["process"], kind + "." + role + ".root_process_original")
                E.equal(receipt["process"], ppin, kind + "." + role + ".process_pin")
                E.equal(process["status"], "COMPLETE", kind + "." + role + ".complete")
                E.equal(process["source_manifest_sha256"], mf, kind + "." + role + ".process_source")
                if kind == "q4":
                    E.equal(process["preservation_errors"], [], kind + "." + role + ".preservation")
                    E.equal(receipt["external_exit_and_full_logs_required"], True, kind + ".external_gate")
                    summary, spin = self.role_file(kind, role, "RESULT.json")
                    E.equal(receipt["result"], spin, kind + "." + role + ".result_pin")
                    E.equal(summary["passed"], True, kind + "." + role + ".result_success")
                else:
                    E.equal(receipt["owner_sha256"], OWNER_SHA, kind + "." + role + ".receipt_owner")
                    E.equal(receipt["runtime"], "local", kind + ".runtime")
                    E.equal(receipt["H_execution"], False, kind + ".H")
                    summary, spin = self.role_file(kind, role, "SUMMARY.json")
                    E.equal(receipt["summary"], spin, kind + "." + role + ".summary_pin")
                    E.equal(summary, kept["summary"], kind + "." + role + ".complete_root_summary")
                self.receipts[(kind, role)] = receipt
                self.processes[(kind, role)] = process
                self.summaries[(kind, role)] = summary
        q4_reader = self.summaries[("q4", "reader")]
        E.equal(q4_reader["producer_manifest"], self.receipts[("q4", "producer")]["output_manifest"],
                "q4.reader_producer_manifest")
        E.equal(q4_reader["producer_result"], self.receipts[("q4", "producer")]["result"],
                "q4.reader_producer_result")
        E.equal(q4_reader["new_root_constructions"], 0, "q4.reader.no_roots")
        E.equal(q4_reader["producer_or_physical_model_imports"], 0, "q4.reader.no_parent_imports")
        q128_reader = self.summaries[("oracle", "reader")]
        E.equal(q128_reader["status"], "VERIFIED_SAVED_ENCLOSURES", "oracle.reader.status")
        for field in ("central_difference_error_bounds_checked", "fraction_arithmetic_and_square_witnesses_checked",
                      "full_symbolic_d09_operation_graph_checked"):
            E.equal(q128_reader[field], True, "oracle.reader." + field)
        E.equal(q128_reader["new_root_solver_calls"], 0, "oracle.reader.no_roots")
        E.equal(q128_reader["producer_or_graph_imports"], False, "oracle.reader.no_parent_imports")
        return {
            "q4_actual": ADMISSIONS["q4"], "oracle_actual": ADMISSIONS["oracle"],
            "q4_source_manifest": Q4_MF, "oracle_source_manifest": ORACLE_MF,
            "oracle_owner_sha256": OWNER_SHA,
            "qualification": "Exact root admissions are dependencies; no parent verifier is rerun here"
        }

    def recheck(self):
        before = dict(self.records)
        for key, record in before.items():
            size = record["pin"]["bytes"]
            E.need(self.total + size <= READ_CAP, "COMPLETE_INPUT_BYTE_BUDGET", key)
            self.total += size
            raw, current_token = self.rt.read_file(record["path"], size)
            E.equal(self.rt.pin(raw), record["pin"], key + ".after_pin")
            E.equal(current_token, record["token"], key + ".after_identity")
        return {"schema": "ndu.q4.candidate-input-stability.v1", "files": before,
                "complete_reread_equal": True, "charged_read_bytes": self.total,
                "declared_read_cap": READ_CAP}

