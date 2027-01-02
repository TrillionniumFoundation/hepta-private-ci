# R5 包装关键载体的独立静审

审阅者为 `/root/ndu_theory`。当前绑定包装清单 SHA256 为 `eb555f4fb3ba4db360e806962089861d645b0cbb44942eed3293b99e68a53298`，9 成员 74,400 B；科学仍为 `d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8`。

## 实际审阅范围

独立代理完整读了 R5 的 response_contract、live_session、qualification_cases、run_qualification、dominance_predictor、live_adapter、law_witness、boundary_checks，并核对 frozen artifact_contract 的 verify_supplied_bytes、Meter 和 owner inspect/event 构造。

包装侧完整读了 public_projection、collect_evidence、review_result、run_once；本轮没有逐行重审 stage/common/supervisor。因此本文件是关键载体、公开边界、恢复原件与时间声明的静审，不能称完整 wrapper 或 H 服务实现认证。

## 载体与恢复边界

直接私有 row 载体为 PAID_VALUE 根 law_witness.rows、各 RESULT.value、CRASH_BOUNDARY.value。嵌入载体包括 decision.payload.value_json 这个 JSON 字符串，以及持久 snapshot/SQLite。semantic_value 只消除 host_seconds，绝不是公开脱敏函数。

当前 paid_work_receipt_json / PAID_WORK_RECEIPT 的 record 仅保存 witness_digest；full_bank_validation.rows 为整数计数，没有 loss rows。owner.inspect 只返回 process/operations/events metadata，complete_state 事件仅带 payload 摘要和字节数。

递归 JSON 字符串 projection 与闭合公共白名单覆盖上述 paired-row 载体。私有完整 value/receipt 是恢复和比较的唯一依据；公共 non-executable projection 无权回填。未知内容或解析失败不会回退为原字节公开。独审未发现该冻结生产者范围中的 paired-row 泄漏阻断。

四层时间声明为 child 120 秒、science 240 秒、subreaper 300 秒、H 360 秒；实际 H360 仍需外层运行回执兑现。静审不证明目标环境当前可用或科学运行成功。

## 根审修正与追加核对

根代理指出旧 ee0baf... 包装检查 public_key，却可能实际写 public_key+'_omitted'，遇已有同名键时会覆盖。新版本先算 target_key，检查和两分支写入统一使用该键。独立代理只读核了四处最小差异、两种插入顺序拒绝用例，以及 PROJECTION_QUALIFICATION_V3.json；确认碰撞均按 ProjectionBound 失败，不落原文公开 fallback。

22 项 pass 是实现代理已经实际产生的纯合成资格回执，独立代理没有重跑资格或科学。双方均无 R5 科学、模型或逆求解调用；科学 116 源没有修改。
