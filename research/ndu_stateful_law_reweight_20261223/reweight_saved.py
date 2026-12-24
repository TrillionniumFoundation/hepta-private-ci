"""One posthoc saved-byte analysis. Execute only after the exact source/request GO."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile

RAW_CAP = 32 << 20
FILE_CAP = 512
MEMBER_CAP = 4 << 20


def need(ok, why):
    if not ok:
        raise ValueError(why)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, "Absolute nonsymlink input path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             "Bounded single-link regular input")
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    need(len(raw) <= cap and (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "Stable original read")
    return raw


def file_id(path, cap):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, "Absolute nonsymlink file identity")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    h, size = hashlib.sha256(), 0
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             "Bounded single-link original")
        for chunk in iter(lambda: f.read(1 << 20), b""):
            size += len(chunk)
            need(size <= cap, "Input streaming cap")
            h.update(chunk)
        after = os.fstat(f.fileno())
    need((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "Stable whole-file hash")
    return {"bytes": size, "sha256": h.hexdigest()}


def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        need(f.write(raw) == len(raw), "Complete create-only write")
        f.flush()
        os.fsync(f.fileno())


class Store:
    def __init__(self, root):
        self.root, self.files, self.total = Path(root), {}, 0

    def save(self, name, raw):
        p = PurePosixPath(name)
        need(not p.is_absolute() and ".." not in p.parts and str(p) == name and name not in self.files,
             "Unique normalized output member")
        need(len(self.files) < FILE_CAP and self.total + len(raw) <= RAW_CAP, "Complete raw evidence budget")
        put(self.root / name, raw)
        self.files[name] = ident(raw)
        self.total += len(raw)

    def json(self, name, value):
        self.save(name, core.canonical(core.exact(value)))


def source_snapshot(root, manifest_raw, expected_sha):
    need(ident(manifest_raw)["sha256"] == expected_sha, "Externally frozen source manifest")
    manifest = json.loads(manifest_raw)
    expected = {"reweight_core.py", "reweight_inputs.py", "reweight_saved.py",
                "PROTOCOL.json", "INPUT_BINDINGS.json", "README_ZH.md"}
    need(set(manifest["files"]) == expected, "Exact six-file source closure")
    result = {"SOURCE_MANIFEST.json": manifest_raw}
    for name, pin in manifest["files"].items():
        raw = read(root / name, 1 << 20)
        need(ident(raw) == pin, "Frozen source changed: " + name)
        result[name] = raw
    return result


def check_prior(inputs, pins):
    p = {name: core.parse(raw) for name, raw in inputs.items()
         if name not in ("configuration",)}
    terminal, gate, result = p["audit_terminal"], p["audit_gate"], p["audit_result"]
    request = p["audit_request"]
    need(terminal["schema"] == "stateful-saved-audit-terminal-v1" and terminal["passed"] is True
         and terminal["error_count"] == 0 and terminal["model_or_gradient_replayed"] is False,
         "Actual prior independent audit completion")
    need(terminal["result"] == pins["audit_result"] and gate["terminal"] == pins["audit_terminal"],
         "Prior exact result/terminal bindings")
    need(result["numerical_checks_passed"] is True and result["errors"] == []
         and result["pending_terminal"] is True and result["passed"] is False,
         "Do not mistake the prior pending RESULT for its successful terminal")
    need(gate["passed"] is True and gate["all_original_file_sha_and_namespace_checked"] is True
         and gate["source_manifest_sha256"] ==
         "1b4ffd1c4e11f69d17d39608153b6fd1be62c12837f37c310fc17cd9f4a1ff70",
         "Prior complete independent audit byte gate")
    need(gate["request_sha256"] == pins["audit_request"]["sha256"], "Prior exact request")
    for name in ("archive", "configuration"):
        need({k: request[name][k] for k in ("bytes", "sha256")} == pins[name],
             "Prior audit covers this exact source archive/configuration")
    for role, status_key, read_key in (("audit_native", "terminal_status", "terminal_read"),
                                       ("gate_native", "status", "read")):
        observation = p[role]
        launch = core.parse(observation["launch"]["content"][0]["text"])
        status = core.parse(observation[status_key]["content"][0]["text"])
        stream = core.parse(observation[read_key]["content"][0]["text"])
        need(launch["reused"] is False and launch["job"]["id"] == status["job_id"] == stream["job_id"],
             "Actual original once-process identity")
        need(type(status["exit_code"]) is int and status["exit_code"] == 0 and status["state"] == "succeeded"
             and status["output_complete"] is True and status["output_durable"] is True
             and status["timed_out"] is False and status["cancelled"] is False
             and not any(status["log_truncated"].values()), "Actual native exit0 and full original logs")
        argv = launch["job"]["args"]
        need(argv[argv.index("--request-sha256") + 1] == pins["audit_request"]["sha256"]
             and argv[argv.index("--source-manifest-sha256") + 1] == gate["source_manifest_sha256"],
             "Original native request and reader source bindings")
        if role == "gate_native":
            need(bytes.fromhex(stream["stdout"]["bytes_hex"]) == inputs["audit_gate"],
                 "Byte gate is the actual original native stdout")
        for channel in ("stdout", "stderr"):
            r = stream[channel]
            need(r["offset"] == 0 and r["eof"] is True
                 and len(bytes.fromhex(r["bytes_hex"])) == r["size"] == r["next_offset"],
                 "Whole original native log")
    return result


class Archive:
    def __init__(self, path, binding, store):
        self.z = zipfile.ZipFile(path)
        self.store, self.binding, self.reads = store, binding, {}
        info = self.z.infolist()
        names = [x.filename for x in info]
        need(len(info) == 1672 and len(names) == len(set(names)), "Original complete archive directory")
        need(sum(x.file_size for x in info) == 130263906, "Original complete raw-byte count")
        for x in info:
            p = PurePosixPath(x.filename)
            need(not p.is_absolute() and ".." not in p.parts and str(p) == x.filename and not x.is_dir()
                 and not x.flag_bits & 1 and x.file_size <= MEMBER_CAP and x.compress_type in (0, 8),
                 "Bounded normalized unencrypted ZIP member")
        self.info = {x.filename: x for x in info}
        self.allowed = set(binding["zip_member_whitelist"])
        need(len(self.allowed) == 1257 and self.allowed <= set(names), "Fixed selected-member whitelist")
        raw = self.z.read("FILE_MANIFEST.json")
        need(len(raw) <= 1 << 20, "Bounded original file manifest")
        self.manifest = core.parse(raw)
        need(self.manifest["schema"] == "stateful-joint-complete-original-files-v1"
             and set(self.manifest["files"]) | {"FILE_MANIFEST.json"} == set(names),
             "Original full namespace manifest")
        for name, pin in self.manifest["files"].items():
            need(pin["bytes"] == self.info[name].file_size, "Every original header length")
        self.accept("FILE_MANIFEST.json", raw)

    def accept(self, name, raw):
        pin = ident(raw)
        if name != "FILE_MANIFEST.json":
            need(pin == self.manifest["files"][name], "Selected original full SHA/size: " + name)
        if name in self.binding["source_member_pins"]:
            need(pin == self.binding["source_member_pins"][name], "Original source provenance pin")
        previous = self.reads.setdefault(name, pin)
        need(previous == pin, "Repeated selected read identity")
        if name in self.binding["retain_original_metadata"] and "selected_originals/" + name not in self.store.files:
            self.store.save("selected_originals/" + name, raw)
        return raw

    def read(self, name):
        need(name in self.allowed, "Semantic read outside prospective member whitelist")
        raw = self.z.read(name)
        need(len(raw) <= MEMBER_CAP, "Selected member size")
        return self.accept(name, raw)


def calculate(trees, store, progress, prior):
    resolutions = {}
    node_changes = {family: 0 for family in core.FAMILIES}
    word_changes = 0
    errors = {family: [] for family in ("m16", "m256")}
    for context in range(8, 16):
        before, after = trees["before", context], trees["after", context]
        for i in range(9):
            word_changes += before["law_records"][i]["policy_f32_le_hex"] != after["law_records"][i]["policy_f32_le_hex"]
            for family in core.FAMILIES:
                node_changes[family] += before["laws"][i][family] != after["laws"][i][family]
        for tree in (before, after):
            for law in tree["laws"]:
                for family in errors:
                    errors[family].append(sum((abs(a-b) for a, b in zip(law[family], law["continuous_floor"])), core.F(0)))
    for family in core.FAMILIES:
        cells, per_context, compatibility = {}, {}, {}
        for payload_stage in core.STAGES:
            for law_stage in core.STAGES:
                label = payload_stage + "_" + law_stage
                binding = saved.public_compatibility(trees, payload_stage, law_stage, family)
                compatibility[label] = {k: v for k, v in binding.items() if k not in ("assignments", "mismatches")}
                store.json("public_law/%s/%s.json" % (family, label), binding)
                expectations, ces, pooled_rewards, pooled_probabilities = [], [], [], []
                local = []
                for context in range(8, 16):
                    progress.update(phase="reweight", current={"family": family, "cell": label, "context": context})
                    target, donor = trees[payload_stage, context], trees[law_stage, context]
                    probabilities, occupancy, edge_ledger = core.flow(target["edges"], [x[family] for x in donor["laws"]])
                    expected = core.expectation(target, probabilities)
                    rewards = tuple(row["net_reward"] for row in target["rows"])
                    value = core.ce(rewards, probabilities)
                    expectations.append(expected)
                    ces.append(value)
                    local.append(dict(expected, CE_represented_exact=core.F.from_float(value)))
                    pooled_rewards.extend(rewards)
                    pooled_probabilities.extend(p/8 for p in probabilities)
                    leaves = [dict(row, reweighted_probability=p) for row, p in zip(target["rows"], probabilities)]
                    record = {"schema": "stateful-four-cell-saved-path-v1", "family": family,
                              "payload_stage": payload_stage, "law_stage": law_stage, "context": context,
                              "payload_generation_sha256": target["generation_sha256"],
                              "law_generation_sha256": donor["generation_sha256"],
                              "payload_scores_sha256": target["scores_sha256"],
                              "law_binding": "same context and canonical action/innovation prefix; no actor execution",
                              "finite_saved_public_support_consistent": binding["finite_saved_public_support_consistent"],
                              "expected": expected, "conditional_CE": core.f64(value),
                              "node_occupancy": occupancy, "edge_ledger": edge_ledger, "leaves": leaves}
                    store.json("cells/%s/%s/context_%02d.json" % (family, label, context), record)
                    progress["completed_cells"] += 1
                mean_ce, pooled_ce = __import__("math").fsum(ces)/8, core.ce(pooled_rewards, pooled_probabilities)
                cells[label] = {"expected": core.average(expectations),
                                "mean_conditional_CE": core.f64(mean_ce), "pooled_CE": core.f64(pooled_ce)}
                per_context[label] = local
        represented = {name: dict(c["expected"],
                         mean_conditional_CE_represented_exact=core.rat(c["mean_conditional_CE"]["represented_exact"]),
                         pooled_CE_represented_exact=core.rat(c["pooled_CE"]["represented_exact"]))
                       for name, c in cells.items()}
        attribution = core.shapley(represented)
        for key in ("fee", "explicit_STOP_probability", "refinement_depth", "depth_probabilities"):
            item = attribution[key]
            check = item if not isinstance(item, list) else None
            if check is not None:
                need(check["payload_and_feedback"] == 0, "Path-only quantity has no payload term")
            else:
                need(all(x["payload_and_feedback"] == 0 for x in item), "Path-only depth partition")
        context_attribution = [core.shapley({name: rows[i] for name, rows in per_context.items()}) for i in range(8)]
        store.json("attribution/%s_contexts.private.json" % family,
                   {"contexts": list(range(8, 16)), "shapley": context_attribution})
        resolutions[family] = {"cells": cells, "shapley": attribution, "public_law": compatibility}
    need(progress["completed_cells"] == 96, "All three resolutions, four cells, eight contexts")
    old, new = resolutions["m16"]["cells"]["before_before"], resolutions["m16"]["cells"]["after_after"]
    inherited = prior["summary"]["actual_raw_codec"]
    fields = {"mean_raw_joint_quality": "joint_quality", "mean_research_fee": "fee",
              "mean_net_reward": "net_reward", "mean_modal_quality": "modal_quality",
              "mean_all_payloads_valid_probability": "all_payloads_valid_probability",
              "mean_text_valid_nonempty_probability": "text_valid_nonempty_probability",
              "mean_explicit_STOP_probability": "explicit_STOP_probability", "mean_refinement_depth": "refinement_depth"}
    for external, internal in fields.items():
        a, b = old["expected"][internal], new["expected"][internal]
        delta = [v-u for u, v in zip(a, b)] if isinstance(a, list) else b-a
        need(core.exact(delta) == inherited["exact_after_minus_before"][external],
             "Exact original diagonal difference matches the completed independent audit")
    ce_checks = {}
    for name, key in (("mean_conditional_CE", "mean_conditional_CE_after_minus_before_f64"),
                      ("pooled_CE", "pooled_CE_after_minus_before_f64")):
        computed = new[name]["value"]-old[name]["value"]
        observed = inherited[key]
        error = abs(computed-observed)
        ce_checks[name] = {"computed": core.f64(computed), "inherited": core.f64(observed),
                           "absolute_difference": error, "allowed_absolute_difference": 1e-12}
        need(error <= 1e-12, "Original stable-F64 diagonal check at the prospectively fixed tolerance")
    return {"schema": "stateful-saved-law-payload-reweight-summary-v1", "resolutions": resolutions,
            "original_diagonal_exact_checks_passed": True, "original_diagonal_CE_checks": ce_checks,
            "policy_panel": {"paired_nodes": 72, "stored_node_records": 144,
                             "policy_word_changes": word_changes, "law_changes": node_changes,
                             "maximum_L1_from_same_floor_center": {k: max(v) for k, v in errors.items()}},
            "counts": {"original_trees": 16, "original_payload_occurrences": 1216, "original_leaf_scores": 1168,
                       "resolutions": 3, "aggregate_cells": 12, "context_cells": 96, "weighted_leaf_records": 7008},
            "scope": {"posthoc_source_after_observed_result": True, "model_calls": 0, "target_payload_reads": 0,
                      "codec_decodes_or_quality_recomputations": 0, "optimizer_or_DP_calls": 0,
                      "original_codec_arithmetic_inherited_from_bound_independent_audit": True,
                      "CE_is_stable_F64_not_a_certified_real_interval": True,
                      "Shapley_CE_uses_exact_rationals_of_the_computed_F64_words": True,
                      "counterfactual_is_saved_path_reweighting_not_regeneration_or_causal_generalization": True,
                      "no_law_or_checkpoint_selected_or_adopted": True}}


def inventory_files(root):
    def scan_error(error):
        raise error
    need(stat.S_ISDIR(root.lstat().st_mode), "Original output root remains a real directory")
    paths = []
    for base, directories, names in os.walk(root, topdown=True, followlinks=False, onerror=scan_error):
        for name in directories:
            need(stat.S_ISDIR((Path(base)/name).lstat().st_mode),
                 "No symlink or non-directory in complete raw namespace")
        for name in names:
            p = Path(base)/name
            observed = p.lstat()
            need(stat.S_ISREG(observed.st_mode) and observed.st_nlink == 1,
                 "No symlink, special file or hardlink in complete raw namespace")
            paths.append(p)
            need(len(paths) <= FILE_CAP, "Complete raw file-count bound")
    return sorted(paths)


def pack(root, target, receipt_path, passed):
    paths = inventory_files(root)
    need(len(paths) <= FILE_CAP-1, "Bounded complete raw namespace")
    files = {p.relative_to(root).as_posix(): file_id(p, RAW_CAP) for p in paths}
    need("FILE_MANIFEST.json" not in files and sum(x["bytes"] for x in files.values()) <= RAW_CAP,
         "Complete originals including any failed prefix")
    raw = core.canonical({"schema": "stateful-reweight-complete-originals-v1", "files": files})
    put(root/"FILE_MANIFEST.json", raw)
    files["FILE_MANIFEST.json"] = ident(raw)
    need(sum(x["bytes"] for x in files.values()) <= RAW_CAP, "Raw cap includes the manifest")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
        for name, pin in files.items():
            value = read(root/name, RAW_CAP)
            need(ident(value) == pin, "Original output changed during archival")
            z.writestr(name, value)
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    archive_pin = file_id(target, RAW_CAP)
    with zipfile.ZipFile(target) as z:
        need(set(z.namelist()) == set(files) and len(z.infolist()) == len(files) and z.testzip() is None,
             "Complete original ZIP CRC and exact namespace")
        for name, pin in files.items():
            need(ident(z.read(name)) == pin, "Every archived original SHA")
    current = {p.relative_to(root).as_posix(): file_id(p, RAW_CAP) for p in inventory_files(root)}
    need(current == files, "Complete raw namespace and every byte unchanged after packing")
    record = {"schema": "stateful-reweight-archive-receipt-v1", "analysis_passed": passed,
              "requires_actual_native_exit_zero": True, "original_archive": archive_pin,
              "members": len(files), "raw_bytes": sum(x["bytes"] for x in files.values()),
              "all_member_SHA_CRC_namespace_checked": True}
    put(receipt_path, core.canonical(record))
    return record


def main():
    global core, saved
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    started, usage0 = time.monotonic(), resource.getrusage(resource.RUSAGE_SELF)
    source_root = Path(__file__).absolute().parent
    source = source_snapshot(source_root, read(source_root/"SOURCE_MANIFEST.json", 1 << 20),
                             args.source_manifest_sha256)
    import types
    for name in ("reweight_core", "reweight_inputs"):
        module = types.ModuleType(name)
        module.__file__ = str(source_root/(name+".py"))
        sys.modules[name] = module
        exec(compile(source[name+".py"], module.__file__, "exec"), module.__dict__)
    core, saved = sys.modules["reweight_core"], sys.modules["reweight_inputs"]
    request_raw = read(args.request, 1 << 20)
    need(ident(request_raw)["sha256"] == args.request_sha256, "Frozen exact private request")
    request = core.parse(request_raw)
    need(set(request) == {"schema", "inputs", "output", "archive", "archive_receipt"}
         and request["schema"] == "stateful-reweight-once-request-v1", "Exact request schema")
    binding = core.parse(source["INPUT_BINDINGS.json"])
    pins = binding["external_input_pins"]
    need(set(request["inputs"]) == set(pins), "Only the frozen external inputs")
    for name, desc in request["inputs"].items():
        need(set(desc) == {"path", "bytes", "sha256"} and {k: desc[k] for k in ("bytes", "sha256")} == pins[name],
             "Exact original input descriptor " + name)
    output, archive, receipt = (Path(request[k]) for k in ("output", "archive", "archive_receipt"))
    protected = [source_root, Path(args.request).parent] + [Path(x["path"]).parent for x in request["inputs"].values()]
    for target in (output, archive, receipt):
        need(target.is_absolute() and target.resolve() == target and not target.exists(),
             "Fresh create-only output/archive/receipt")
        need(all(not target.is_relative_to(p) and not p.is_relative_to(target) for p in protected),
             "Output must not overlap any source or original-input directory")
    need(archive.parent == output.parent == receipt.parent and archive != receipt
         and archive != output and receipt != output, "Separate sibling result paths")
    output.mkdir(mode=0o700)
    store = Store(output)
    store.save("REQUEST.original.json", request_raw)
    for name, raw in source.items():
        store.save("source_before/" + name, raw)
    progress = {"phase": "input_identity", "completed_trees": 0, "completed_cells": 0}
    inputs_before, inputs_after, input_raw, errors = {}, {}, {}, []
    original = None
    try:
        for name, descriptor in request["inputs"].items():
            observed = file_id(descriptor["path"], 128 << 20)
            inputs_before[name] = observed
            need(observed == pins[name], "Original input hash: " + name)
            if name != "archive":
                raw = read(descriptor["path"], 1 << 20)
                input_raw[name] = raw
                store.save("inherited_originals/" + name + ".json", raw)
        store.json("INPUTS_BEFORE.json", inputs_before)
        prior = check_prior(input_raw, pins)
        original = Archive(request["inputs"]["archive"]["path"], binding, store)
        config_raw = original.read("provenance/CONFIGURATION.json")
        need(config_raw == input_raw["configuration"], "Exact original execution configuration")
        for name in binding["source_member_pins"]:
            original.read(name)
        trees = {}
        for stage in core.STAGES:
            for context in range(8, 16):
                progress.update(phase="validate_saved_tree", current={"stage": stage, "context": context})
                tree = saved.validate_tree(original.read, stage, context)
                trees[stage, context] = tree
                store.json("node_laws/%s_context_%02d.json" % (stage, context),
                           {"generation_sha256": tree["generation_sha256"], "nodes": tree["law_records"]})
                progress["completed_trees"] += 1
        need(set(original.reads) == original.allowed, "Exact complete prospective semantic read set")
        store.json("SELECTED_MEMBER_READS.json", original.reads)
        summary = calculate(trees, store, progress, prior)
        summary["source_manifest_sha256"] = args.source_manifest_sha256
        summary["original_archive"] = pins["archive"]
        summary["prior_independent_audit_terminal"] = pins["audit_terminal"]
        summary["prior_independent_reader_source_manifest_sha256"] = binding["prior_reader_source_manifest_sha256"]
        store.json("SUMMARY.private.json", summary)
        store.json("PUBLIC_AGGREGATE.candidate.json", summary)
    except BaseException:
        errors.append(traceback.format_exc())
        traceback.print_exc()
    finally:
        if original is not None:
            original.z.close()
        after = {}
        for name, before in source.items():
            try:
                raw = read(source_root/name, 1 << 20)
                after[name] = ident(raw)
                store.save("source_after/" + name, raw)
                need(raw == before, "Source changed after readonly analysis: " + name)
            except BaseException:
                errors.append(traceback.format_exc())
        for name, desc in request["inputs"].items():
            try:
                inputs_after[name] = file_id(desc["path"], 128 << 20)
                need(inputs_after[name] == pins[name], "Original input changed after analysis: " + name)
            except BaseException:
                errors.append(traceback.format_exc())
        try:
            need(read(args.request, 1 << 20) == request_raw, "Private request changed")
        except BaseException:
            errors.append(traceback.format_exc())
        usage = resource.getrusage(resource.RUSAGE_SELF)
        store.json("POSTCHECK.json", {"source_after": after, "inputs_before": inputs_before,
                   "inputs_after": inputs_after, "progress": progress, "errors": errors,
                   "passed": not errors, "analysis_wall_seconds_before_packing": time.monotonic()-started,
                   "process_CPU_seconds_delta": (usage.ru_utime+usage.ru_stime)-(usage0.ru_utime+usage0.ru_stime),
                   "process_peak_RSS_native_units": usage.ru_maxrss,
                   "requires_actual_native_exit_zero": True, "native_stdout_stderr_retained_by_operator": True})
    passed = not errors and progress["completed_trees"] == 16 and progress["completed_cells"] == 96
    store.json("COMPLETION_BEFORE_PACKING.json", {"analysis_passed": passed,
               "archive_not_yet_completed": True, "errors": errors,
               "incomplete_RAM_work_not_claimed_retained": bool(errors), "progress": progress})
    packing_started = time.monotonic()
    receipt_record = pack(output, archive, receipt, passed)
    print(json.dumps({"analysis_passed": passed, "archive": receipt_record["original_archive"],
                      "members": receipt_record["members"], "raw_bytes": receipt_record["raw_bytes"],
                      "packing_wall_seconds": time.monotonic()-packing_started,
                      "whole_process_wall_seconds": time.monotonic()-started}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
