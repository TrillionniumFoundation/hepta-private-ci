"""After-only bytes and saved scalar formatting. Never decode/recompute weights."""
from pathlib import Path
import hashlib
import json
import os
import time
from decimal import Decimal, localcontext

ROOT = Path(__file__).resolve().parent
NAMES = ("INTENT.json", "RUNTIME_START.json", "WORD_ROWS.jsonl",
         "INDEX.json", "RESULT.json", "TERMINAL.json")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = ((json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()
           if not isinstance(value, str) else value.encode())
    with (ROOT / name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    need((ROOT / name).read_bytes() == raw, "complete create-only output")
    return pin(raw)


def main():
    cpu, wall = time.process_time(), time.monotonic()
    raw = {name: (ROOT / "actual" / name).read_bytes() for name in NAMES}
    objects = {name: json.loads(value) for name, value in raw.items() if name.endswith(".json")}
    result, index, terminal = (objects[n] for n in ("RESULT.json", "INDEX.json", "TERMINAL.json"))
    intent, runtime = (objects[n] for n in ("INTENT.json", "RUNTIME_START.json"))
    request_raw = (ROOT / "REQUEST_FROZEN.json").read_bytes()
    execution = json.loads((ROOT / "EXECUTION_REQUEST_FROZEN.json").read_bytes())
    tool = json.loads((ROOT / "TOOL_EXECUTION_RESPONSE.json").read_bytes())
    printed = json.loads(tool["output"])
    need(tool["exit_code"] == terminal["exit_code"] == 0 and printed["scientific_completed"] is True,
         "original unique tool terminal")
    need(result["scientific_completed"] is True and result["error"] is None and
         terminal["scientific_completed"] is True and index["complete"] is True,
         "all complete controls agree")
    need(pin(raw["RESULT.json"]) == terminal["result"] == printed["result"], "original RESULT bytes")
    need(pin(raw["WORD_ROWS.jsonl"]) == index["WORD_ROWS"], "complete WORD_ROWS byte identity")
    need(pin(request_raw) == result["request"] == intent["request"] ==
         {k: execution["request"][k] for k in ("bytes", "sha256")}, "frozen request identity")
    need(result["process"] == terminal["process"] == intent["process"] == runtime["process"],
         "one actual child identity")
    rows = [json.loads(v) for v in raw["WORD_ROWS.jsonl"].splitlines()]
    need(len(rows) == index["rows"] == 196 and [r["index"] for r in rows] == list(range(196)),
         "all 196 saved record identities")
    need(all(r["role"] == ("Q" if i < 147 else "B") for i, r in enumerate(rows)), "Q147 and B49 roles")
    v = result["three_verdicts"]
    failed = [r["index"] for r in rows[:147] if not r["exact_F32_representable"]]
    outside = [r["index"] for r in rows[:147] if not r["inside_original_directed_box"]]
    need(failed == v["nonrepresentable_Q_indices"] and outside == v["out_of_box_Q_indices"],
         "saved per-row logical outcomes match summary")
    need(v["exact_F32_representable_Q_count"] == 147 - len(failed) and
         all(r["F32_exact_representation_witness"] is None for r in rows[:147]),
         "actual zero exact-F32 witnesses, no rounded replacements")
    need(result["runtime_before_verified"] and result["runtime_after_verified"] and
         runtime["actual"]["numpy_loaded"] is False and all(n == 0 for n in result["zero_calls"].values()),
         "runtime and zero-call records")
    # Two formatting divisions from already-computed RESULT scalars; no original words are decoded.
    approximations = {}
    with localcontext() as context:
        context.prec = 24
        for key in ("R3_P196_squared_distance_exact", "remaining_of_16_exact"):
            n, d = v[key].split("/")
            approximations[key] = str(Decimal(n) / Decimal(d))
    collection = {"schema": "r3-preflight-after-only-collection-v84",
        "files": {name: pin(value) for name, value in raw.items()},
        "all_six_original_files_collected": True, "original_tool_exit_code": tool["exit_code"],
        "process": result["process"], "request": pin(request_raw), "rows_checked": 196,
        "saved_Q_logical_records_checked": 147, "new_weight_decodes_or_norm_recomputations": 0,
        "model_solver_or_candidate_calls": 0, "saved_scalar_decimal_formatting_divisions": 2,
        "formatting_approximations": approximations,
        "actual_runtime_files": len(runtime["actual"]["files"]),
        "actual_runtime_bytes": runtime["actual"]["total_bytes"],
        "after_only_cost": {"cpu_seconds": time.process_time() - cpu,
                            "wall_seconds": time.monotonic() - wall}}
    collection_pin = save("AFTER_ONLY_COLLECTION.json", collection)
    summary = {"schema": "r3-preflight-public-aggregate-v84", "scientific_completed": True,
        "original_result": pin(raw["RESULT.json"]), "original_data_rows": index["WORD_ROWS"],
        "source": pin((ROOT / "preflight_once.py").read_bytes()), "request": pin(request_raw),
        "R3_P196_squared_distance_exact": v["R3_P196_squared_distance_exact"],
        "remaining_of_16_exact": v["remaining_of_16_exact"],
        "decimal_approximations_from_saved_result": approximations,
        "original_196_head_radius_passed": v["original_196_head_radius_passed"],
        "strictly_positive_remaining_budget": v["strictly_positive_remaining_budget"],
        "exact_F32_representable_Q_count": v["exact_F32_representable_Q_count"],
        "Q_count": 147, "inside_original_directed_box_count": 147 - len(outside),
        "all_Q_words_are_not_exact_F32_representable": failed == list(range(147)),
        "new_sidecar_budget_approved": False, "new_sidecar_domain_selected": False,
        "parent_quantized_or_modified": False, "full_policy_or_NDU_qualified": False,
        "counts": result["counts"], "zero_calls": result["zero_calls"], "science_cost": result["cost"],
        "after_only_collection": collection_pin,
        "scope": "Saved original parameter words and inherited directed box only; no model or solver."}
    summary_pin = save("PUBLIC_RESULT_AGGREGATE.json", summary)
    distance = approximations["R3_P196_squared_distance_exact"]
    remaining = approximations["remaining_of_16_exact"]
    report = f'''# V84：原 R3 的196字核验实际结果

唯一冻结执行已正常完成，exit 0；三个判定均完整保留。**原 R3 在原196头半径和原有向 Q 盒内，但147个原 Q 字全部不能由 F32 精确表示。** 因而保留原 Q 字的侧车路线仍须作为独立 F_keep 参数家族处理，不能当作统一存储新 Q/F32 的 F_round 子问题。

## 三个实际判定

| 判定 | 实际结果 |
| --- | --- |
| 原 R3 与独立 P196 的完整196头平方距离 | `{v['R3_P196_squared_distance_exact']}`，约 `{distance}` |
| 原数值16减上述距离 | `{v['remaining_of_16_exact']}`，约 `{remaining}`，严格为正 |
| 原 Q147 精确 F32 可表示性 | **0/147**；147个原 F64 字均无同值 F32 字 |
| 原 Q147 的原有向盒成员资格 | **147/147**；无越界坐标 |

前两个小数仅由保存 RESULT 中的精确有理数字符串作事后显示格式转换。未再次解码权重或累加196平方项。原有向盒使用原147行端点，而非 COMMON 内部保留盒；端点的294个 F32/F64 提升及147个 P196 来源身份均在实际运行中通过。

## 对参数家族的含义

F_keep 保留原 R3 的147个 F64 Q字；F_round 要求这147个可编辑 Q坐标统一储存为F32。此次0/147结果使表示性缺口具体化：**任何保留原 Q字的侧车工件，都不能以相同参数值直接落入统一 Q/F32 存储家族。** 对按这两种存储要求定义的候选参数集合，两者的 Q坐标投影不相交。其各自满足全部任务约束的可行集合是否为空，本次没有检验；也没有判断不同参数是否可能给出相同行为。

因此不能从某一条路线的成功或失败直接传递另一条路线的可行性。原 Q若将来量化会是新的父工件，必须另行冻结和评价。本次没有执行 RN32、没有替换任意 Q字，也没有生成量化父或侧车系数。

## 对新增八槽预算的含义

本次排除了“原 R3 已耗尽或超过数值16，因此拟议附加域没有正余量”这一特定前提阻碍；正余量是保存原字下的精确结果。它允许后续明确提出有限研究域，但**不是新增八槽已经获得正式预算**。原196头 owner 合同、零侧车层的相对范数规则及新节点注册/读取机制均未被本次改写。

若后续选择零扩展中心并以八槽原物理单位定义额外平方范数约束，必须在新请求中明确其来源、度量和批准范围。本次没有选平方根半径、没有构造向内盒、没有重标度tap，也没有求任意系数。保存线性系统可行性、实际 Actor/BLAS 返回位型桥接、完整 policy/NDU 质量仍各自未闭合。

## 成本与完整原件

原科学CPU `{result['cost']['cpu_seconds_from_main']}` 秒，wall `{result['cost']['wall_seconds_from_main']}` 秒，最大RSS `{result['cost']['max_rss_KiB']}` KiB；计时从main开始。原工具也保留自己的独立时间字段，不将两种计时直接相减推导开销。

固定计数全返：196个差平方与196次累加、147次表示性检查、147次盒成员检查、294次边界比较、686个F64字解码、147个保存域parent有理数解码。前后实际runtime身份核验均通过。模型、NumPy、solver、训练、RN32 proposal、候选写入、新metadata均为0。

`actual/RESULT.json` 为2,646 B，SHA-256 `625153554161156e85ae780ffd4888426ee55ef7c474e9dd5fd091aa48adc0de`。`actual/WORD_ROWS.jsonl` 为70,561 B，196行，SHA-256 `52e0176a5e310ab6d2a5dc3840a1661c65d4ed1bbc727352c8fff7f28425727c`。六个原工件已在独立 after-only 收集中逐件保存摘要；INDEX、原工具stdout、TERMINAL的RESULT身份及本次pid/start_ticks全部一致。

公开摘要为 `PUBLIC_RESULT_AGGREGATE.json`，字节和逻辑收集为 `AFTER_ONLY_COLLECTION.json`，完整私有原字行仍留在actual目录。源码、协议与原两份请求均保持已批准版本。本结果关闭三个有限前提的未知性，不声称已经改善模型能力或生产收益。
'''
    report_pin = save("RESULT_REPORT_ZH.md", report)
    identity = save("SOURCE_IDENTITY_PUBLIC.json", {"schema": "r3-preflight-public-source-identity-v84",
        "sources": {n: pin((ROOT / n).read_bytes()) for n in (
            "preflight_once.py", "prepare_inputs_and_freeze.py", "collect_saved_results.py", "PROTOCOL_ZH.md")},
        "frozen_request": pin(request_raw),
        "root_source_review": pin((ROOT / "ROOT_SOURCE_REVIEW.json").read_bytes()),
        "original_result": pin(raw["RESULT.json"]), "public_aggregate": summary_pin,
        "result_report": report_pin, "unique_actual_tool_chunk_id": tool["chunk_id"],
        "original_inputs_and_word_rows_excluded_from_publication": True})
    public_names = ("preflight_once.py", "prepare_inputs_and_freeze.py", "collect_saved_results.py",
                    "PROTOCOL_ZH.md", "PUBLIC_RESULT_AGGREGATE.json", "RESULT_REPORT_ZH.md",
                    "SOURCE_IDENTITY_PUBLIC.json", "AFTER_ONLY_COLLECTION.json")
    whitelist = save("PUBLIC_WHITELIST.json", {"schema": "r3-preflight-public-whitelist-v84",
        "files": [{"name": n, "local_path": str(ROOT / n), **pin((ROOT / n).read_bytes())}
                  for n in public_names], "private_inputs_or_raw_word_rows": False,
        "publisher": "root only", "actual_executions": 1})
    print(json.dumps({"report": report_pin, "aggregate": summary_pin,
                      "after_only_collection": collection_pin, "whitelist": whitelist}, sort_keys=True))


if __name__ == "__main__":
    main()
