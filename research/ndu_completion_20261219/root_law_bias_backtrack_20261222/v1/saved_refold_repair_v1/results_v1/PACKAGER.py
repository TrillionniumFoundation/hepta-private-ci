"""One immutable saved-byte package and scalar audit; no scientific module imports."""
import decimal
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import sys
import tarfile
import time
import traceback
cfg = json.load(sys.stdin)
wall, cpu = time.perf_counter_ns(), time.process_time_ns()
out = Path(cfg["output"])
out.mkdir(mode=0o700, exist_ok=False)
written, byte_total = {}, 0
outcome = dict(schema="hepta.saved-backtrack.core-package.v1", passed=False, model_calls=0,
    new_reverse_API_calls=0, new_LP_solves=0, new_reward_evaluations=0, new_qplus_compilations=0,
    new_history_law_evaluations=0, new_exp_log_calls=0, original_H_exit_code=1,
    saved_recheck_H_exit_code=0, full_original_included=False)
decimal.getcontext().prec = 70
def need(ok, name):
    if not ok:
        raise ValueError(name)
def checkpoint(closing=False):
    need(time.perf_counter_ns() - wall < (300 if closing else 270) * 10**9, "package_deadline")
def alarm(signum, frame):
    raise TimeoutError("package_signal_deadline")
signal.signal(signal.SIGTERM, alarm)
signal.signal(signal.SIGALRM, alarm)
signal.setitimer(signal.ITIMER_REAL, 270)
def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
def put(name, raw, closing=False):
    global byte_total
    checkpoint(closing)
    if name.startswith("public/") and not name.endswith(".gz"):
        need(b"/home/" not in raw and b"ssh_target" not in raw and b"idempotency_key" not in raw,
             "public_projection_has_no_host_paths_or_raw_receipts")
    need(type(raw) is bytes and name not in written and ".." not in Path(name).parts
         and not Path(name).is_absolute(), "create_only_package_member")
    need(len(raw) <= 32 << 20 and byte_total + len(raw) <= 64 << 20, "package_output_caps")
    byte_total += len(raw)
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    need(identity(target.read_bytes()) == identity(raw), "package_write_readback")
    written[name] = identity(raw)
def record(name, value, closing=False):
    put(name, encoded(value), closing)
def fixed(path, wanted):
    raw = path.read_bytes()
    need(identity(raw) == wanted, "fixed_input_bytes:" + str(path))
    return raw
def frac(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))
def fraction(value):
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))
def display(value):
    return format(decimal.Decimal(value.numerator) / decimal.Decimal(value.denominator), ".18E")
def gzip_bytes(raw):
    need(b"/home/" not in raw and b"ssh_target" not in raw and b"idempotency_key" not in raw,
         "public_stream_has_no_host_paths_or_raw_receipts")
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0, compresslevel=6) as archive:
        archive.write(raw)
    return stream.getvalue()
def source_inventory(boot, root, sha):
    freeze_id = boot.identity(root / "SOURCE_FREEZE.json")
    need(freeze_id["sha256"] == sha, "frozen_source_identity")
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_bytes())
    actual = boot.inventory(root)
    need(actual == freeze["files"] | {"SOURCE_FREEZE.json": freeze_id}, "all_frozen_source_bytes")
    return actual
def archive(name, members):
    tape = io.BytesIO()
    with tarfile.open(fileobj=tape, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for member in sorted(members):
            checkpoint()
            raw = fixed(out / member, written[member])
            info = tarfile.TarInfo(member)
            info.size, info.mtime, info.mode = len(raw), 0, 0o600
            info.uid = info.gid = 0
            tar.addfile(info, io.BytesIO(raw))
    tar_raw = tape.getvalue()
    need(len(tar_raw) <= 48 << 20, "bounded_core_tar")
    packed = lzma.compress(tar_raw, preset=1)
    put(name, packed)
    decoded = lzma.decompress(fixed(out / name, identity(packed)))
    need(decoded == tar_raw, "complete_archive_stream_readback")
    with tarfile.open(fileobj=io.BytesIO(decoded), mode="r:") as tar:
        entries = tar.getmembers()
        need([m.name for m in entries] == sorted(members) and all(m.isfile() for m in entries),
             "exact_archive_member_inventory")
        for member in entries:
            need(identity(tar.extractfile(member).read()) == written[member.name], "every_archive_member_equal")
    return dict(archive=written[name], tar_bytes=len(tar_raw), members=len(members),
                members_manifest={n: written[n] for n in sorted(members)}, every_member_equal=True)

try:
    path = Path(cfg["original_source"]) / "execution/bootstrap.py"
    need(hashlib.sha256(path.read_bytes()).hexdigest() ==
         "d720b2e635b16c253481bcb08beab6cf8459c1f82c107b6779e4d7d5531f4242", "original_bootstrap_identity")
    spec = importlib.util.spec_from_file_location("package_bootstrap", path)
    boot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(boot)
    sources = {}
    for label, root, sha in cfg["sources"]:
        sources[label] = source_inventory(boot, Path(root), sha)
    original, recheck = Path(cfg["original_output"]), Path(cfg["recheck_output"])
    need(boot.inventory(original) == cfg["original_files"], "all_260_original_files_before")
    need(boot.inventory(recheck) == cfg["recheck_files"], "all_103_recheck_files_before")
    receipt = json.loads(fixed(Path(cfg["new_actual_path"]), cfg["new_actual_identity"]))
    job, status, logs = receipt["start"]["job"], receipt["status"], receipt["read"]
    need(job["id"] == status["job_id"] == logs["job_id"] == cfg["new_job_id"]
         and job["request_digest"] == cfg["new_request_digest"]
         and status["exit_code"] == 0 and status["timed_out"] is status["cancelled"] is False
         and all(status[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
         "actual_successful_saved_recheck_terminal")
    for stream in ("stdout", "stderr"):
        row = logs[stream]
        need(row["offset"] == 0 and row["next_offset"] == row["size"] and row["eof"] is True
             and bytes.fromhex(row["bytes_hex"]) == row["text"].encode()
             and len(row["text"].encode()) == row["size"] and status["log_synced"][stream] is True
             and status["log_truncated"][stream] is False and status["log_errors"][stream] is None
             and status["log_bytes"][stream] == dict(seen=row["size"], stored=row["size"]), "complete_recheck_log")
    terminal_summary = json.loads(logs["stdout"]["text"])
    result = json.loads(fixed(recheck / "RESULT.json", cfg["recheck_files"]["RESULT.json"]))
    comparison = json.loads(fixed(recheck / "WORK_COMPARISON.json", cfg["recheck_files"]["WORK_COMPARISON.json"]))
    need(result["passed"] is terminal_summary["passed"] is True and result["failure"] is None
         and terminal_summary["finalization_failure"] is None
         and result["original_run_passed"] is False and result["original_H_exit_code"] == 1
         and result["completed_trials"] == 6 and result["acceptance"] == {"7103": True, "8207": True, "9301": True}
         and terminal_summary["files"] == 103 and terminal_summary["bytes"] == 842064
         and comparison["all_checks_pass"] is True and not comparison["differences"]
         and len(comparison["checks"]) == 89
         and [k for k, v in comparison["original_gate_conditions"].items() if not v] == ["proof_keys_subset"],
         "completed_recheck_with_only_original_registry_defect")
    put("PACKAGER.py", cfg["script"].encode())
    record("PACKAGE_INPUT.private.json", {k: v for k, v in cfg.items() if k != "script"})
    for name, wanted in cfg["original_core"].items():
        put("core_private/original/" + name, fixed(original / name, wanted))
    for name, wanted in cfg["recheck_files"].items():
        put("core_private/recheck/" + name, fixed(recheck / name, wanted))
    for item in cfg["extras"]:
        put("core_private/provenance/" + item["name"], fixed(Path(item["path"]), item["identity"]))
    record("public/FULL_ORIGINAL_260_MANIFEST.json", cfg["original_files"])
    record("public/FULL_RECHECK_103_MANIFEST.json", cfg["recheck_files"])
    child = json.loads((original / "science/RESULT.json").read_bytes())
    search = json.loads((original / "science/SEARCH_RESULT.json").read_bytes())
    ids = json.loads((original / "science/INPUT_ORDER.json").read_bytes())["ids"]
    trial_metrics, scalar_rows, cost_rows, stream_identity = [], [], [], []
    cost_totals = {}
    for trial in child["trials"]:
        seed, k, prefix = trial["seed"], trial["k"], trial["prefix"]
        summary, proposal, decision = [json.loads((original / "science" / prefix / name).read_bytes())
            for name in ("SUMMARY.json", "PROPOSAL.json", "DECISION.json")]
        prediction = frac(proposal["actual_directional_products"][0])
        gain = summary["root_net_CE_gain"]
        lo, hi = F(int(gain["lo"]), 1 << 160), F(int(gain["hi"]), 1 << 160)
        need(prediction > 0 and gain["denominator_power"] == 160, "saved_strict_gain_representation")
        entry = dict(seed=seed, k=k, selected=search["seeds"][str(seed)]["selected_k"] == k,
            decision=decision, gain_interval=gain, actual_over_prediction=dict(lower=fraction(lo / prediction),
            upper=fraction(hi / prediction)), mean_delta=summary["mean_delta"],
            negative_counts=summary["negative_counts"], negative_rows=summary["negative_rows"],
            actual_step={n: proposal[n] for n in ("step", "beta", "actual_radius", "scaled_radius",
                "actual_directional_products", "actual_guard_slack", "LP_prediction_loss", "relative_LP_prediction_loss",
                "original_bias_hex", "proposed_bias_hex", "actual_steps")},
            decimal_display=dict(root_gain_lower=display(lo), root_gain_upper=display(hi),
                quality=display(frac(summary["mean_delta"]["quality"])), pixel_error=display(frac(summary["mean_delta"]["pixel_error"])),
                expected_MAC=display(frac(summary["mean_delta"]["macs"])), prediction=display(prediction),
                actual_over_prediction_lower=display(lo / prediction)),
            original_trial_cost={n: trial[n] for n in ("wall_before_trial_result_ns", "cpu_before_trial_result_ns")})
        trial_metrics.append(entry)
        negatives = {name: [] for name in summary["negative_counts"]}
        stats = dict(rows=0, positive_MAC_rows=0, exact_cost_identity_rows=0, positive_actor2_T_changes=0,
                     zero_actor2_T_changes=0, negative_actor2_T_changes=0, zero_weight_prefixes=0)
        cost_totals[str(seed) + "/k" + str(k)] = stats
        for start in range(0, 512, 32):
            checkpoint()
            relative = prefix + "TRACE_" + str(start).zfill(3) + ".jsonl.gz"
            compressed = fixed(original / "science" / relative, cfg["original_files"]["science/" + relative])
            observed, raw_bytes = 0, 0
            with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as stream:
                while True:
                    raw = stream.readline((1 << 24) + 1)
                    if not raw:
                        break
                    raw_bytes += len(raw)
                    need(len(raw) <= 1 << 24 and raw.endswith(b"\n") and raw_bytes <= 1 << 27
                         and observed < 32, "bounded_complete_saved_pair")
                    row = json.loads(raw)
                    index = start + observed
                    need(row["seed"] == seed and row["input_index"] == index and row["identifier"] == ids[index]
                         and row["complete"] is True, "complete_saved_projection_order")
                    scalar = {name: row[name] for name in
                              ("seed", "input_index", "identifier", "complete", "paired", "root_mixture_row_moments")}
                    scalar["k"], scalar["endpoints"] = k, {}
                    nodes, ledgers, residuals = {}, {}, {}
                    for role in ("baseline", "candidate"):
                        endpoint = row["endpoints"][role]
                        metrics = endpoint["metrics"]
                        scalar["endpoints"][role] = {name: metrics[name] for name in
                            ("qplus_CE", "expected", "qplus_denominator_power", "quality_threshold", "fee_binary64_hex")}
                        families = {}
                        for node in endpoint["nodes"]:
                            counts = node["compiled"]["counts"]
                            need(node["returned"] is True and all(type(v) is int and 0 <= v <= 1 << 52 for v in counts)
                                 and sum(counts) == 1 << 52, "saved_integer_node_table")
                            family = families.setdefault(node["family"], {})
                            need(node["position"] not in family, "unique_saved_node_position")
                            family[node["position"]] = dict(counts=counts, probability_hex=node["probability_f64_le_hex"])
                        need({name: len(values) for name, values in families.items()} ==
                             dict(physical_p0=1, physical_pt=10, physical_pit=10, actor_0=10, actor_1=100, actor_2=10),
                             "all_saved_node_families")
                        nodes[role] = families
                        dense = endpoint["dense"]
                        need(len(dense["calls"]) == 384 and dense["returned_macs"] == dense["attempted_macs"] == 646432
                             and dense["generator_macs"] == 611872 and dense["actor_macs"] == 34560
                             and all(c["operation_returned"] is c["returned"] is True for c in dense["calls"]),
                             "saved_fixed_enumeration_cost")
                        ledgers[role] = dict(dense_calls=384, returned_MAC=dense["returned_macs"],
                            generator_MAC=dense["generator_macs"], actor_MAC=dense["actor_macs"])
                        means = metrics["expected"]
                        fee = F.from_float(float.fromhex(metrics["fee_binary64_hex"]))
                        need(fee == F.from_float(5e-6), "same_stored_fee_unit")
                        residuals[role] = frac(means["reward"]) - frac(means["quality"]) + fee * frac(means["macs"])
                    frozen_families = ("physical_p0", "physical_pt", "actor_0", "actor_1")
                    need(all(nodes["baseline"][family] == nodes["candidate"][family] for family in frozen_families),
                         "unchanged_saved_upstream_cost_tables")
                    Q, contributions, weighted = 1 << 52, [], 0
                    for i in range(10):
                        p0 = nodes["baseline"]["physical_p0"][0]["counts"][i]
                        first = nodes["baseline"]["actor_0"][i]["counts"][2]
                        before = nodes["baseline"]["actor_2"][i]["counts"]
                        after = nodes["candidate"]["actor_2"][i]["counts"]
                        need(before[2] == after[2] == 0, "I_already_used_at_actor2")
                        delta_count = after[1] - before[1]
                        contribution = p0 * first * delta_count
                        weighted += contribution
                        contributions.append(dict(position=i, initial_count=p0, actor0_I_count=first,
                            actor2_T_before=before[1], actor2_T_after=after[1], delta_actor2_T=delta_count,
                            weighted_delta_hex=hex(contribution), zero_prefix_weight=p0 * first == 0))
                        stats["positive_actor2_T_changes"] += delta_count > 0
                        stats["zero_actor2_T_changes"] += delta_count == 0
                        stats["negative_actor2_T_changes"] += delta_count < 0
                        stats["zero_weight_prefixes"] += p0 * first == 0
                    mac_delta = frac(row["paired"]["expected_deltas"]["macs"])
                    formula = F(3200 * weighted, Q ** 3)
                    need(mac_delta == formula, "exact_saved_I_to_IT_expected_MAC_identity")
                    flags = row["paired"]["negative_or_unresolved"]
                    need(set(flags) == set(negatives) and all(type(v) is bool for v in flags.values()), "all_seven_flags")
                    for name, flag in flags.items():
                        if flag:
                            negatives[name].append(dict(input_index=index, identifier=ids[index]))
                    stats["rows"] += 1
                    stats["positive_MAC_rows"] += mac_delta > 0
                    stats["exact_cost_identity_rows"] += 1
                    cost = dict(seed=seed, k=k, input_index=index, identifier=ids[index],
                        expected_MAC_delta=fraction(mac_delta), I_to_IT_formula=fraction(formula), contributions=contributions,
                        fixed_family_identity=identity(encoded({n: nodes["baseline"][n] for n in frozen_families})),
                        unchanged_saved_upstream_tables=True, endpoint_enumeration=ledgers,
                        fee_rounding_residual={n: fraction(v) for n, v in residuals.items()},
                        delta_fee_rounding_residual=fraction(residuals["candidate"] - residuals["baseline"]),
                        scope="Saved-node scalar identity, not a new law compilation or endpoint evaluation.")
                    a, b = encoded(scalar), encoded(cost)
                    need(len(a) <= 65536 and len(b) <= 65536, "bounded_public_scalar_line")
                    scalar_rows.append(a); cost_rows.append(b)
                    observed += 1
            need(observed == child["io_before_final_result"]["records_written"][relative] == 32
                 and raw_bytes == child["io_before_final_result"]["raw_reserved_bytes"][relative], "complete_stream_projection")
            stream_identity.append(dict(relative=relative, compressed=cfg["original_files"]["science/" + relative],
                                        rows=observed, uncompressed_bytes=raw_bytes))
        need(negatives == summary["negative_rows"] and
             {name: len(values) for name, values in negatives.items()} == summary["negative_counts"],
             "all_negative_and_unresolved_rows_retained")
    need(len(trial_metrics) == 6 and len(scalar_rows) == len(cost_rows) == 3072, "all_six_trials_all_3072_pairs")
    for name, rows in (("ALL_PAIR_SCALARS.jsonl.gz", scalar_rows), ("ALL_PAIR_COST_IDENTITIES.jsonl.gz", cost_rows)):
        raw = b"".join(rows)
        need(len(raw) <= 32 << 20, "bounded_complete_scalar_stream")
        packed = gzip_bytes(raw)
        put("public/" + name, packed)
        need(gzip.decompress(packed) == raw, "complete_scalar_gzip_readback")
    record("public/TRIAL_METRICS.json", trial_metrics)
    record("public/COST_IDENTITIES_SUMMARY.json", dict(
        formula="3200 / 2^156 * sum_i c_p0[i] * c_actor0_I[i] * delta_c_actor2_T[i]",
        per_trial=cost_totals, new_history_law_evaluations=0, new_reward_evaluations=0,
        inference_cost_is_expected_selected_path_registered_MAC=True,
        endpoint_enumeration_cost_per_role=646432, role_copy_is_not_in_leaf_MAC=True,
        root_reward_fee_binary64_hex=float(5e-6).hex(), cost_rounding_residuals_preserved=True))
    record("public/PROJECTION_INDEX.json", dict(rows=3072, trial_order=cfg["trial_order"], streams=stream_identity,
        no_row_filter=True, metrics_subset=["qplus_CE", "expected", "qplus_denominator_power", "quality_threshold",
        "fee_binary64_hex"], omitted_large_metrics=["Pstar_history"], full_original_preserved_in_durable_source=True))
    costs = dict(original=result["original_cost_scopes"], saved_recheck_closed_tool_stdout={
        name: terminal_summary[name] for name in ("cpu_ns", "wall_ns", "files", "bytes")},
        saved_recheck_before_result={name: result[name] for name in
            ("cpu_before_result_ns", "wall_before_result_ns", "max_rss_KiB")},
        original_run_exit_code=1, saved_recheck_exit_code=0, scopes_are_not_interchangeable=True)
    record("public/COST_SCOPES.json", costs)
    record("public/SOURCE_BINDINGS.json", dict(original_source_commit=cfg["original_commit"],
        checker_source_commit=cfg["checker_commit"], original_source_freeze_sha256=cfg["sources"][0][2],
        checker_source_freeze_sha256=cfg["sources"][1][2], original_files=260, original_bytes=716760290,
        retained_original_core_files=68, retained_original_core_bytes=4746843,
        all_new_recheck_files=103, all_new_recheck_bytes=842064,
        original_H_exit_code=1, new_saved_recheck_H_exit_code=0,
        full_original_716MB_is_not_embedded=True, private_raw_receipts_excluded_from_publication=True,
        real_holdout_qualified=False, production_adopted=False, upstream_reverse_API_calls=4608,
        new_backtrack_reverse_API_calls=0, new_package_model_calls=0))
    lines = ["# 固定训练域有限回溯：完整保存结果",
        "", "三个 seed 的首次接受位置为 7103/k0、8207/k0、9301/k3。共完成六次真实 trial。原科学父过程 exit 1 保留；新保存结果检查器实际 exit 0，89 个逐字段检查无差异。",
        "旧拒绝来自未登记的 new_reward_exp_keys；新读取96个保存 volume、3072个 pair 得到86016个精确缓存键。该修复不重跑模型或端点。",
        "", "|seed/k|接受|实际步长 t|实际半径|root CE增益下界约值|g0·actual_s|实测/预测|",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for item in trial_metrics:
        d, a = item["decimal_display"], item["actual_step"]
        lines.append("|" + str(item["seed"]) + "/k" + str(item["k"]) + "|" + str(item["decision"]["accepted"])
            + "|" + str(frac(a["step"])) + "|" + str(frac(a["actual_radius"])) + "|" + d["root_gain_lower"]
            + "|" + d["prediction"] + "|" + d["actual_over_prediction_lower"] + "|")
    lines += ["", "完整严格区间均以下列整数区间除以 2^160；十进制只是显示。"]
    for item in trial_metrics:
        g = item["gain_interval"]
        lines.append("- " + str(item["seed"]) + "/k" + str(item["k"]) + "：[" + g["lo"] + ", " + g["hi"] + "] / 2^160。")
    lines += ["", "|seed/k|CE上界<0|CE下界≤0|quality下降|pixel上升|reward下降|correct下降|MAC增加|",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for item in trial_metrics:
        n = item["negative_counts"]
        lines.append("|" + str(item["seed"]) + "/k" + str(item["k"]) + "|" + "|".join(str(n[key]) for key in
            ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases", "pixel_error_increases",
             "reward_decreases", "correctness_decreases", "MAC_increases")) + "|")
    lines += ["", "接受门只约束训练根 CE 严格提升、均值 quality 不降、均值 pixel 不增与参考预测的1/4 Armijo门。所有负行与未决标记保留；这些均值门不要求每个输入同时改善。",
        "", "## 成本的精确含义", "",
        "每个端点的完整评价枚举固定384次Dense调用、646432个注册MAC；这不是抽样走一条路径的推理成本。MODEL_ROLES中的复制次数也不计入 leaf_macs。",
        "单次所选路径的注册MAC为 STOP6080、T9568、TI14496、I11296、IT14496。保存的 expected.macs 是q+对这些路径成本的期望。",
        "逐保存行核得 ΔE[M]=3200/2^156·Σ_i c_p0[i] c_actor0_I[i] Δc_actor2_T[i]。p0/actor0/pt/actor1的保存概率字与计数未变，physical_pit的归一化消去。",
        "所有每i贡献、零权前缀与正/负变化均在成本投影中；不能只从正的加权和断言每个i都增加。",
        "root CE中的reward使用同一 leaf_macs，费用系数是保存的binary64(5e-6)。F64乘法与减法舍入余项逐行保留；不能无余项写成精确ΔR=ΔG−λΔM，也不能把λΔE[M]直接称为非线性root CE的损失。",
        "", "## 原件与公开投影", "",
        "私有核心包包含原68件核心（4746843字节）、全部103件新复核原件（842064字节）及完整私有工具回包。原全260件、716760290字节的内容继续按全量manifest保留，没有全部内嵌。",
        "公开包包含全部3072行的标量/负行与成本投影、六次实际步与严格区间、两份完整身份manifest和分层费用。大的Pstar_history仍在原完整TRACE中，投影只复制已声明标量字段。所有实际尝试均保留。",
        "本结果只覆盖固定训练域；原梯度使用过4608次reverse API，不能宣称整个方法BP-free。没有新holdout/USPS、生产采用或一般八步必成功的结论。"]
    put("public/REPORT_ZH.md", ("\n".join(lines) + "\n").encode())
    need(boot.inventory(original) == cfg["original_files"] and boot.inventory(recheck) == cfg["recheck_files"],
         "all_original_and_recheck_outputs_unchanged")
    for label, root, sha in cfg["sources"]:
        need(source_inventory(boot, Path(root), sha) == sources[label], "all_frozen_sources_unchanged")
    need(not any(n.split(".")[0] in {"torch", "numpy", "scipy", "interval_math", "exact_law"} for n in sys.modules),
         "no_scientific_imports")
    public_members = [name for name in written if name.startswith("public/")]
    public_archive = archive("PUBLIC_RESULTS.tar.xz", public_members)
    record("PUBLIC_ARCHIVE_VERIFICATION.json", public_archive)
    private_members = [name for name in written if name.startswith("core_private/") or name.startswith("public/")]
    private_archive = archive("CORE_EVIDENCE.private.tar.xz", private_members)
    record("PRIVATE_ARCHIVE_VERIFICATION.private.json", private_archive)
    record("public/PACKAGE_COST.json", dict(cpu_before_final_ns=time.process_time_ns()-cpu,
        wall_before_final_ns=time.perf_counter_ns()-wall, max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        source_scope="After stdlib imports/config parse through both archive validations; final writes/H stdout follow.",
        original_compressed_trace_bytes=sum(s["compressed"]["bytes"] for s in stream_identity),
        original_uncompressed_trace_bytes=sum(s["uncompressed_bytes"] for s in stream_identity),
        original_core_raw_bytes=4746843, recheck_raw_bytes=842064, output_bytes_before_final=byte_total))
    publish = ["PACKAGER.py", "PUBLIC_RESULTS.tar.xz", "PUBLIC_ARCHIVE_VERIFICATION.json"]
    publish += [name for name in written if name.startswith("public/")]
    groups, current, count = [], [], 0
    for name in publish:
        raw = (out / name).read_bytes()
        try:
            added = len(raw.decode("utf-8").splitlines())
        except UnicodeDecodeError:
            added = 0
        need(added < 500, "bounded_whole_publish_file:" + name)
        if count + added >= 500:
            groups.append(dict(files=current, changed_text_lines=count))
            current, count = [], 0
        current.append(name); count += added
    groups.append(dict(files=current, changed_text_lines=count))
    record("PUBLISH_GROUPS.json", dict(groups=groups, private_archives_and_raw_receipts_must_not_be_pushed=True))
    outcome.update(passed=True, original_core_files=68, original_core_bytes=4746843,
        recheck_files=103, recheck_bytes=842064, scalar_rows=3072, cost_identity_rows=3072,
        public_archive=public_archive["archive"], private_archive=private_archive["archive"],
        all_archive_members_equal=True, public_files=publish, publication_groups=groups)
except BaseException:
    outcome.update(passed=False, failure=traceback.format_exc())
finally:
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 300-(time.perf_counter_ns()-wall)/1e9))
    try:
        outcome.update(cpu_before_result_ns=time.process_time_ns()-cpu, wall_before_result_ns=time.perf_counter_ns()-wall,
            max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        record("RESULT.json", outcome, closing=True)
        record("MANIFEST.json", dict(written), closing=True)
    except BaseException:
        outcome.update(passed=False, finalization_failure=traceback.format_exc())
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps(dict(passed=outcome["passed"], failure=outcome.get("failure"),
        finalization_failure=outcome.get("finalization_failure"), files=len(written), bytes=byte_total,
        cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall,
        public_archive=outcome.get("public_archive"), private_archive=outcome.get("private_archive")),
        sort_keys=True, allow_nan=False), flush=True)
raise SystemExit(0 if outcome["passed"] else 1)
