"""Create a compact, lossless handoff of saved arithmetic and both audit revisions.

This packaging program does not import or execute either arithmetic application.
It only reads their already-completed outputs and verifies saved file identities.
"""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
import gzip
import hashlib
import io
import json
import tarfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "first_application_v2"
REMOTE = "/home/qian-qi/work/ndu-missing-text-raw-law-projection-29c21622-20261227-v1"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path):
    return json.loads(path.read_bytes())


def write(name, value):
    raw = ((json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()
           if not isinstance(value, str) else value.encode())
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)
    if (ROOT / name).read_bytes() != raw:
        raise OSError("Packaging readback mismatch")
    return identity(raw)


def fraction(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def packed(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def decimal(value):
    value = Fraction(value)
    with localcontext() as ctx:
        ctx.prec = 28
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def check_saved_manifest(directory, manifest_name="FILE_MANIFEST.json"):
    manifest = load(directory / manifest_name)
    expected = manifest["files"]
    actual = {str(p.relative_to(directory)): identity(p.read_bytes())
              for p in directory.rglob("*") if p.is_file() and p.name != manifest_name}
    if actual != expected or manifest.get("inventory_errors", []):
        raise ValueError("Saved manifest or exact membership differs: " + str(directory))
    return len(actual)


def main():
    verified = {}
    for version in ("v1", "v2"):
        directory = ROOT / ("first_application_" + version)
        verified[version] = check_saved_manifest(directory)
    for directory in (ROOT / "source", ROOT / "source_v2"):
        manifest = load(directory / "SOURCE_MANIFEST.json")["files"]
        actual = {p.name: identity(p.read_bytes()) for p in directory.iterdir()
                  if p.is_file() and p.name != "SOURCE_MANIFEST.json"}
        if actual != manifest:
            raise ValueError("Source identity or membership changed")
    if (ROOT / "source/interval_math.py").read_bytes() != (ROOT / "source_v2/interval_math.py").read_bytes():
        raise ValueError("Frozen rational interval utility changed")
    for stem in ("SOURCE", "INPUT"):
        if (OUT / (stem + "_BEFORE.json")).read_bytes() != (OUT / (stem + "_AFTER.json")).read_bytes():
            raise ValueError("Before/after identity differs")

    result = load(OUT / "RESULT.json")
    process = load(OUT / "PROCESS.json")
    checks = load(OUT / "CHECKS.json")
    if not result["passed"] or not process["passed"] or process["error"] or process["finalization_errors"]:
        raise ValueError("Application did not finish successfully")
    rows = checks["checks"] if isinstance(checks, dict) else checks
    if len(rows) != 1197 or not all(row["passed"] for row in rows):
        raise ValueError("Actual check set differs")
    reports = {}
    for name, count in (("POLICY_MASS_INTERVALS.json", 44), ("C0_LAW_BINDINGS.json", 20),
                        ("TERMINAL_GAIN_WORDS.json", 42), ("STRICT_STATIC_ADVANTAGE.json", 2)):
        report = load(OUT / name)
        if report["error"] is not None or report["completed_rows"] != count or len(report["complete_prefix"]) != count:
            raise ValueError("Incomplete retained report: " + name)
        reports[name] = report["complete_prefix"]
    laws = reports["C0_LAW_BINDINGS.json"]
    stopping = reports["STRICT_STATIC_ADVANTAGE.json"]
    min_m2 = min(fraction(row["M2_margin"]) for row in laws)
    differing = sum(fraction(value) != 0 for row in laws
                    for step in row["original_native_steps"].values()
                    for value in step["actual_return_minus_exact_raw_normalization"])

    metadata = {
        "schema": "ndu.raw-logmass.application.final-handoff.v2",
        "passed": True,
        "application_root": str(ROOT),
        "source_root": str(ROOT / "source_v2"),
        "output_root": str(OUT),
        "execution": {
            "kind": "Local bounded exact-rational saved-originals application",
            "normal_h_job": None,
            "tool_chunk_id": load(ROOT / "EXECUTION_TOOL_RETURN_V2.json")["chunk_id"],
            "tool_exit_code": load(ROOT / "EXECUTION_TOOL_RETURN_V2.json")["exit_code"],
            "process": process,
            "fixed_work_seconds": 120,
            "fixed_cpu_soft_hard_seconds": [125, 126],
            "fixed_memory_bytes": 1073741824,
            "new_scientific_calls": 0,
            "floating_exp_log_tanh_sqrt_calls": 0,
            "exact_rational_series": "Frozen Taylor k=0..96, outward 2^-200, abs(input)<=16"
        },
        "source_manifest": identity((ROOT / "source_v2/SOURCE_MANIFEST.json").read_bytes()),
        "source_packet": identity((ROOT / "SOURCE_PACKET_V2.json").read_bytes()),
        "source_and_input_unchanged": True,
        "result": {"path": str(OUT / "RESULT.json"), **identity((OUT / "RESULT.json").read_bytes())},
        "file_manifest": {"path": str(OUT / "FILE_MANIFEST.json"), **identity((OUT / "FILE_MANIFEST.json").read_bytes())},
        "counts": {**result["counts"], "passed_checks": len(rows), "v2_manifest_members_excluding_manifest": verified["v2"],
                   "v1_failed_manifest_members_excluding_manifest": verified["v1"], "forced_Emit_policy_rows": 34,
                   "native_normalized_F64_words_different_from_exact_raw_normalization": differing},
        "bounds": {
            "max_abs_logmass_div_eta_upper": result["max_h"],
            "common_interval": result["common_box"]["I"],
            "common_box_lower_margin_after_mass": result["common_box"]["lower_margin_after_logmass"],
            "common_box_upper_margin_after_mass": result["common_box"]["upper_margin_after_logmass"],
            "minimum_M2_margin": packed(min_m2),
            "native_return_max_difference_from_exact_normalization": result["raw_normalization_vs_actual_return"]["maximum_absolute_difference"],
            "gain": result["gain"],
            "strict_ceiling": result["strict_ceiling"],
            "stopping_rows": stopping,
            "global_static_minus_dynamic_real_lower": result["global_static_minus_dynamic_real_lower"]
        },
        "originals": {
            "scientific_head_source_commit": "cac0feac43b44a59ddf8816d1a58485305353564",
            "scientific_head_job": "1a2b5c3c86d-d253-39824",
            "scientific_head_status": "PASSED",
            "original_G_status": "FAILED",
            "original_G_relabelled": False,
            "full_audit_job": "1a2b5ea8c4c-d253-39f7c",
            "full_audit_checks": 11211,
            "projection_job": "1a2b600d0d9-d253-3a42e",
            "projection_checks": 333,
            "projection_saved_original_captures": 169,
            "input_pins": load(ROOT / "source_v2/INPUT_BINDING.json")["inputs"]
        },
        "v1_failure": {
            "retained": True,
            "failure": identity((ROOT / "first_application_v1/FAILURE.json").read_bytes()),
            "process": identity((ROOT / "first_application_v1/PROCESS.json").read_bytes()),
            "cause": "Auditor hashed request LF, but original native client hashes the command before LF; original returned-line digest includes LF.",
            "fix": "Only bind original client and correct the request digest domain; unchanged mathematical profile, intervals, fees and success thresholds.",
            "exact_patch": identity((ROOT / "V1_TO_V2_EXACT.patch").read_bytes()),
            "not_a_scientific_failure_or_replay": True
        },
        "scope": {
            "contexts": "Only already-exposed training rows 8 and 9",
            "model": "Exact real law from raw saved p/q, and action masses exp(saved logwords)",
            "native_F64_normalized_returns": "Independently authenticated and retained, not substituted for exact raw-normalized law",
            "full_IEEE_execution_error_bound": False,
            "population_or_holdout_claim": False,
            "new_model_native_codec_target_or_scoring_calls": 0,
            "normal_authority": "Original scientific and projection normal controls remain separately bound; this arithmetic application is local, not a fabricated h job."
        },
        "remote_transport_proposal": {
            "host": "rog",
            "archive": REMOTE + "/LOGMASS_ACTUAL_APPLICATION_V2.tar.gz",
            "handoff": REMOTE + "/LOGMASS_ACTUAL_APPLICATION_HANDOFF_V2.json",
            "not_yet_confirmed_at_assembly": True
        }
    }
    write("FINAL_HANDOFF_V2.json", metadata)
    h = fraction(result["max_h"])
    report = f"""# 保存原词的质量偏移与递归增益应用 V2

本次仅用已经验收的保存原件完成有理数运算，全部 **1,197 项检查通过**。结果同时闭合两个不同结论：新共享文本头相对旧文本头，在相同策略及物理状态下有严格的实数递归增益；但新头的动态策略仍严格弱于同一新头的静态策略。两者比较基线不同，不矛盾。

## 原件与适用范围

输入限于已暴露训练行 8、9。原科学作业 `1a2b5c3c86d-d253-39824` 成功、原 G 仍为 FAILED；本应用没有改写任何原状态。完整只读审计已保存 11,211 项检查，原词投影已保存 333 项检查和 169 份原 capture。本次逐项绑定这些结果、原源码清单、22 个策略数组、40 份原 native 请求/返回、完整目标函数原字报告和费用原字。

这里的实数模型采用原始概率字的精确有理归一化，以及 `exp(原 logpolicy 字)` 定义的动作质量。它不是实际 native F64 归一化结果的无误差等同，更不是整个 IEEE 执行图的误差证明。没有新 IID 留出、总体泛化或所有 owner 可达状态的结论。

## 已保存的完整结果

| 项目 | 完整数量或下界 |
| --- | --- |
| 策略原数组 / 行 | 22 / 44，其中 34 行是原强制 Emit 字 |
| 动作指数外包 | 132，Taylor 项 k=0..96、首遗漏项 97、向外 dyadic 200 位 |
| 共同 C0 位置 / 原 native 返回 | 20 / 40 |
| 新旧终端收益配对 | 42 |
| 严格同 owner 静态优势行 | 2 |
| 全部 action 质量偏移 h 上界 | {decimal(h)} |
| 共同盒下边界余量 | {decimal(fraction(result['common_box']['lower_margin_after_logmass']))} |
| 共同盒上边界余量 | {decimal(fraction(result['common_box']['upper_margin_after_logmass']))} |
| 全盒 M2 最小严格余量 | {decimal(min_m2)} |

表中小数仅为精确分数的展示值，权威端点保存在各 JSON 的 numerator/denominator 字段。没有调用浮点 exp、log、tanh 或 sqrt。

所有原始 p+q 在这批数据中精确等于 1，但原 native 缩放归一化的 80 个保存 F64 字中有 {differing} 个不等于精确 raw-normalized 值，最大差为 1/18014398509481984。应用保留两者及差值，未把保存的 covariance 强制解释为实数 1，也未用 native 输出替代精确原始 law。

## 递归增益与严格停止界

共同区间为 I=[-7/20,1]，全部 20 个位置都满足精确 M2 门。原系数范围与根范围给出 F'≤21/16，所以同幅 child 增量至少保留 16/21；动作及 context CE 在固定相同质量下平移等变。原 42 个保存 gross 字的新旧差均大于 1/5，因此两层的实数根增益严格大于 **256/2205**，约 0.1160997732426304。保存字的更紧非严格下界为 {decimal(fraction(result['gain']['saved_word_real_root_gain_non_strict_lower']))}；使用原精确质量时为 96509239/802928700。原动作未归一质量的偏移已纳入共同盒，不需要假设保存 log 字的指数和恰好为 1。

另一方面，使用实际保存费用，有 F_min(15/16)=8199/8192>1-cE+h，因此 continuation 的递归根值严格小于 15/16，扣实际 continuation 费后 R*=15/16-cR。逐行采用真实 combined root fee 的差 d、根 continuation 质量下界 sC，以及正的 g-cE-R*，得到同 owner 静态减动态的严格正下界：

| 开发行 | sC 下界（展示值） | g-cE-R*（展示值） | 静态减动态下界（展示值） |
| --- | --- | --- | --- |
| 8 | {decimal(fraction(stopping[0]['s_C_lower']))} | {decimal(fraction(stopping[0]['g_minus_cE_minus_R_star']))} | {decimal(fraction(stopping[0]['static_minus_dynamic_lower']))} |
| 9 | {decimal(fraction(stopping[1]['s_C_lower']))} | {decimal(fraction(stopping[1]['g_minus_cE_minus_R_star']))} | {decimal(fraction(stopping[1]['static_minus_dynamic_lower']))} |

两行实际 d 均为 288230376151711/576460752303423488，略小于名义 1/2000；代码使用这个原字差，而非替换成名义费。固定相同 context CE 保留逐行最小下界，即严格大于约 {decimal(fraction(result['global_static_minus_dynamic_real_lower']))}。这个结论保留动态负结果，不能作为有用 continuation 已经实现的证据。

## V1 原失败与最小修正

V1 已完成 44 行策略质量区间后，在第一个 native 请求摘要校验处失败。原客户端的 request SHA 不包括 framing LF，而 return SHA 包括 LF；V1 审计器误把请求末尾 LF 算入摘要。V2 仅修正这一 ABI、绑定原客户端源码，并使用新输出目录和版本身份；数学计算、阈值、费用及资源均保持。V1 的完整源、失败控制、44 行结果及清单一并保留，没有回填原件或重放科学。

## 执行与复核入口

本次是本机保存原件的有界有理应用，tool chunk `ee11e8`，exit 0；原固定 work 120 秒、CPU 125/126 秒、内存 1 GiB。实际 wall {process['wall_seconds']:.6f} 秒，user {process['cpu_user_seconds']:.6f} 秒、system {process['cpu_system_seconds']:.6f} 秒，最大 RSS {process['max_rss_kib']} KiB。不存在新 h 科学 job，也没有模型、native、codec、评分、encoder 或目标源调用。

先读 `FINAL_HANDOFF_V2.json` 和 `first_application_v2/RESULT.json`；精确端点在 `POLICY_MASS_INTERVALS.json`、`C0_LAW_BINDINGS.json`、`COMMON_BOX_AND_MASS_BRIDGE.json`、`TERMINAL_GAIN_WORDS.json`、`STRICT_STATIC_ADVANTAGE.json`。每行结果也分别保存，输出原清单含 79 个成员加清单自身；源码和全部输入前后身份相等。压缩交接包含两版源码、两次应用的所有已保存输出、请求/返回与本说明；大体积原科学 journal/NPY/ZIP 不重复搬运，由固定原件身份和此前完整只读验收链接追溯。
"""
    write("RESULTS_ZH_V2.md", report)
    write("PACKAGING_READBACK_V2.json", {
        "passed": True,
        "saved_output_members_verified_excluding_manifests": verified,
        "source_members_verified": {"v1": 4, "v2": 4},
        "v2_all1197_checks": True,
        "v2_all_complete_report_rows": [44, 20, 42, 2],
        "source_and_input_before_after_exact": True,
        "interval_math_v1_v2_exact": True,
        "application_reexecuted": False,
        "new_science_or_target_calls": 0
    })

    excluded = {"PUBLICATION_INDEX_V2.json", "COMPLETE_APPLICATION_V2.tar.gz", "TRANSPORT_IDENTITY_V2.json"}
    files = {str(p.relative_to(ROOT)): p.read_bytes() for p in ROOT.rglob("*")
             if p.is_file() and p.name not in excluded and not p.name.startswith("REMOTE_")}
    index = {
        "schema": "ndu.raw-logmass.application.publication-index.v2",
        "application_root": str(ROOT),
        "all_members": {name: identity(raw) for name, raw in sorted(files.items())},
        "authority": "Original local execution outputs; compact archive is lossless transport, not a second execution.",
        "original_science_preserved_remotely": True,
        "duplicate_raw_scientific_archives_included": False
    }
    write("PUBLICATION_INDEX_V2.json", index)
    files["PUBLICATION_INDEX_V2.json"] = (ROOT / "PUBLICATION_INDEX_V2.json").read_bytes()
    with (ROOT / "COMPLETE_APPLICATION_V2.tar.gz").open("xb") as raw_stream:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_stream, mtime=0, compresslevel=9) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
                for name, raw in sorted(files.items()):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(raw)
                    entry.mode = 0o600
                    entry.uid = entry.gid = entry.mtime = 0
                    archive.addfile(entry, io.BytesIO(raw))
    with tarfile.open(ROOT / "COMPLETE_APPLICATION_V2.tar.gz", "r:gz") as archive:
        actual = {entry.name: archive.extractfile(entry).read() for entry in archive.getmembers()}
    if actual != files:
        raise ValueError("Whole archive/membership readback mismatch")
    transport = {
        "schema": "ndu.raw-logmass.application.transport.v2",
        "path": str(ROOT / "COMPLETE_APPLICATION_V2.tar.gz"),
        **identity((ROOT / "COMPLETE_APPLICATION_V2.tar.gz").read_bytes()),
        "members": len(files),
        "all_member_bytes_read_back_equal": True,
        "publication_index": identity((ROOT / "PUBLICATION_INDEX_V2.json").read_bytes()),
        "final_handoff": identity((ROOT / "FINAL_HANDOFF_V2.json").read_bytes()),
        "remote_proposed_path": REMOTE + "/LOGMASS_ACTUAL_APPLICATION_V2.tar.gz"
    }
    write("TRANSPORT_IDENTITY_V2.json", transport)
    print(json.dumps(transport, sort_keys=True))


if __name__ == "__main__":
    main()
