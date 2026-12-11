"""Pure formatting of completed fixed48 receipts; no verifier/model/DP imports."""
from pathlib import Path
from fractions import Fraction
import collections
import gzip
import hashlib
import json
import math
import shutil
import zipfile

ROOT = Path(__file__).parent


def pin(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fraction(record):
    return Fraction(int(record["numerator_hex"], 16), int(record["denominator_hex"], 16))


def main():
    actual = ROOT / "actual_v1"
    result_path = actual / "scientific" / "RESULT.json"
    owner_path = actual / "EXTERNAL_COST.json"
    result = json.loads(result_path.read_text())
    owner = json.loads(owner_path.read_text())
    assert owner["accepted_complete"] and owner["result"] == pin(result_path)
    assert result["work"]["certified_worlds"] == 48 and result["work"]["unpassed_Q_comparisons"] == 0
    out = ROOT / "safe_publication"
    out.mkdir(exist_ok=False)
    arms = []
    for arm in result["arms"]:
        worlds = arm["worlds"]
        rebuilt = json.loads(gzip.decompress(Path(arm["rebuilt_certificate"]["path"]).read_bytes()))
        rho = fraction(worlds[0]["rho_squared"])
        arms.append({
            "arm": arm["arm"], "teacher": arm["teacher"], "model": arm["model"],
            "rebuilt_certificate": arm["rebuilt_certificate"],
            "root_count": len(worlds),
            "root_gain_sign_counts": dict(collections.Counter(w["root_gain_sign"] for w in worlds)),
            "certified_fixed_root_values": sum(w["certified_root_value_constant_on_same_J_nonincreasing_sublevel"] for w in worlds),
            "certified_negative_root_ids": [w["world"] for w in worlds if w["certified_negative_root_cannot_be_repaired_by_same_J_nonincrease"]],
            "rho_squared_exact": worlds[0]["rho_squared"],
            "rho_squared_approximate_display": float(rho),
            "rho_approximate_display": math.sqrt(float(rho)),
            "per_world": [{k: w[k] for k in ("world", "status", "states", "root", "root_closure_size", "root_value", "root_gain_from_KEEP", "root_gain_sign", "variable_Q_comparisons", "fixed_terminal_comparisons", "unpassed_comparisons", "full_margin_evidence")} for w in worlds],
            "no_greater_J_domain_is_relative_to_this_teacher": True,
        })
    summary = {
        "schema": "hepta-fixed48-sublevel-safe-summary-v1",
        "summary_operation": "Read-only receipt formatting after unique completed verifier; no verifier functions called.",
        "original_result": pin(result_path), "original_owner": pin(owner_path),
        "frozen_protocol": pin(ROOT / "PROTOCOL_FROZEN.json"),
        "scientific_source": result["source"], "work": result["work"], "arms": arms,
        "whole_CPU_seconds": owner["whole_CPU_seconds"],
        "waited_child_CPU_seconds": owner["waited_child_CPU_seconds"],
        "whole_owner_CPU_seconds": owner["whole_owner_CPU_seconds"],
        "whole_wall_seconds": owner["owner_entry_wall_seconds"],
        "scope": result["scope"],
        "complete_archive": owner["archive"],
        "complete_archive_library_file_id": "libfile_fde3_f-067886b382f88191ab19238422a09c57_2a707b49f4e88191b36ca8a6f555e3a2",
        "complete_owner_library_file_id": "libfile_fde3_f-932c5a5d014881918c64c6e2b5b1488e_2a707b49f4e88191b36ca8a6f555e3a2",
        "not_a_claim_about_changed_loss_lambda_radius_trunk_B_or_new_worlds": True,
        "new_scientific_evaluations_in_this_formatter": 0,
    }
    (out / "FIXED48_SUMMARY.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    for name in ("verify.py", "run_once.py", "METHOD_ZH.md", "PROTOCOL_FROZEN.json", "ROOT_APPROVAL.json", "TARGET_MEMBER_SCHEMA_ONLY.diff", "METHOD_SCOPE_WORDING_ONLY.diff", "METADATA_SCHEMA_AUDIT.json", "summarize_stored_result.py"):
        shutil.copyfile(ROOT / name, out / name)
    shutil.copyfile(owner_path, out / "EXTERNAL_COST.json")
    shutil.copyfile(actual / "scientific" / "COMPLETE_COST.json", out / "COMPLETE_COST.json")
    text = '''# 同一训练目标继续下降，能否修复收益：48 项精确证书

**全部 48 项通过。** 对三个已封定 direct 端点各自的训练目标，在原 Q147 范数球、固定 H49/B49/trunk 和 source49 舍入语义下，任何存储参数若把同一目标 J 降到不高于该 direct 端点，都保持这 16 个旧开发图的根值不变。每个目标的 9 个负根因此不能靠继续优化这个相同目标来修复。

这为避免无效重复训练给出了有条件的严格依据。它不排除改目标、lambda、表示、Belief 或允许编辑半径后的修复，也不把有限旧图的结论推广到真实市场或新的 holdout。

## 证明连接

先独立重建原 12 个 train 世界的有理权重、完整 J、147 维梯度和已存 direct 参数的后验 gap 上界 B。J 的正则系数 λ=1/64 保证强凸。原球内任意 J(x)≤J(direct) 的参数满足 ||x−direct||²≤8B/λ。这个界使用实际序列化参数，而非求解器 RAM 中的近似向量。

随后采用预注册的保守 gamma98、完整 underflow 绝对项和原球统一幅度域，核验每个原根的正权边闭包。所有可能改变动作的 Q 比较都通过严格有理平方门；固定终止通道的 tie 保持原样。因此闭包里的全部动作保持，有限加权 DAG 的精确根值也保持。证明不要求原边权和严格等于 1。

## 全量结果与成本

三个目标分别是 FULL_RAW、FIXED_B_RAW、FIXED_B_CALIBRATED；每个目标的 16 根均为 3 正、4 零、9 负，没有筛选负根或挑目标。全部 48 根通过；合计 1,810 个根闭包状态，4,366 个可变 Q 比较及 1,256 个固定终止比较，0 未定项。

唯一执行完整成本为 **2.527294 CPU 秒**（child 2.172994、owner 0.354300），**2.529098 wall 秒**。本次新工作是 3 份 exact objective 证书重建和 48 次 Boolean 正边可达性扫描；没有模型前向、source49 RN 重算、策略价值 DP、优化器步骤、新参数或新世界。

`FIXED48_SUMMARY.json` 保留全部目标和全部世界的结论、根值/收益符号、原件身份以及完整私有 margin 证据定位。完整原运行数据独立保存，当前安全目录不包含原 H、原模型权重或逐状态私有图。

## 解释限制

“同目标更低”指最终参数满足 J 不高于对应 direct 端点；不是任何中间训练步都会保持动作。PGD 端点与 direct 的目标值仍有极小差异，不能将本命题不加条件套在任意 PGD 中间状态上。三个不同 teacher 的子水平集合也不能互相替换。

这不是一般 NDU 全局不可优化证明。它只说明：在本次已经严格匹配的 head-only 目标和原编辑域内，进一步追求该 MSE/ridge 目标的最优性不能改变这些已见图的根收益。
'''
    (out / "README_ZH.md").write_text(text)
    archive = ROOT / "Fixed48_Sublevel_Safe_Publication_v1.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(out.iterdir()):
            z.write(f, f.name)
    print(json.dumps({"summary": pin(out / "FIXED48_SUMMARY.json"), "readme": pin(out / "README_ZH.md"), "archive": pin(archive)}, sort_keys=True))


if __name__ == "__main__":
    main()
