# 一次 HIA u32 乘积比较实际链协议

## 冻结对象与范围

根任务已授权本目录独立的四 `u32` 输入完整乘积比较；完整四 `u64` 方案保留为未接通机器核验的另一对象。源码 `COMPARE_U32_PRODUCTS.core.json` 由 `build_sources.py` 产生；`WORKLOAD_U32_V1.json` 包含 96 条固定输入与任意精度期望。所有 JSON 文本直接作为 UTF-8 artifact，避免跨工具数值解析改变字节。

正式远端链前冻结作者源、生成的五份 JSON、本文、理论、一次本地控制结果和全部读取的契约身份。执行每步保存完整实际参数与原始返回；使用唯一稳定 request_key。accepted / unknown 只沿相同参数、同 key、同 host/job 观察，不另开键重复计算。拒绝保留原件，不为了通过降低 objective。

## 服务步骤

1. 使用当前 manifest 发行的 `hia-artifact-v1`，分别保留 source、workload、objective、cost-policy 四份文本。每份返回 SHA 必须等于冻结本地 SHA。
2. `hia_context` 使用发行的 compiler 与 target 引用，baseline_program=null，max_candidates=1，max_memory_bytes=`536870912`，max_native_wall_ms=120000，max_total_wall_ms=900000，max_model_tokens=0。max_model_tokens 是该上下文内已登记模型调用限额；本次对话模型成本在外部成本中仍是未知，不能计作零。context 不视为资源预留或执行权限。
3. 只 import 此 source 一次，不 patch，不创建第二个实现。保留 candidate 及完整 admission diagnostics。
4. 使用普通 validation profile、subject=`core`、base_program=null、claims=`["core_admission"]`，取得实际 scoped 回执。
5. `hia_emit` 使用 canonical direct lowering，output_kind=`shared`，只提供上一步 admission 回执；保存实际 native artifact 与 build receipt。没有 LLVM、外部 assembler、Agent plan 或额外 typed-module profile。
6. `hia_verify` 使用发行的 `validation_scalar_calls`，恰好 claims=`["lowering_refinement"]`、base_program=null，native_artifact subject 绑定同一 candidate/context/build receipt/ELF。不得把 `artifact_layout` 加到 wire subject。完整保留每项 obligation、checker/solver 身份、查询引用、假设及未证明范围。
7. 只有步骤 6 实际返回 proved 且身份绑定满足，才 `hia_evaluate`；baseline_artifact=candidate_artifact=步骤 5 同一引用，提供 admission 与 native refinement 两份回执。required_claims 已冻结为两者。允许 unchanged，不要求净收益，不采用结果或变更 slot。
8. 取回 measurement、完整费用账、所有状态与错误。报告区分计划的 96 条 workload 和服务实际执行次数、baseline/candidate 两侧次数、重验证成本。未返回的实际次数或资源量写 unknown/null。

## 成本与终止

本地控制独立计量，不混入远端原生执行耗时。外部模型 token / wall、从最初研究开始的 discovery wall 没有完整计量，cost-policy 如实留 null，external_costs_complete=false。expected_invocations=0，故不声称摊销净收益。服务内部建置、证明、加载、调用、失败/慢尝试及轮询成本按实际账保留。

上下文总时限 15 分钟、单次 native 限额 120 秒、内存 512 MiB 是本协议的请求上界；实际有效资源必须看服务回执，不能称已独立实测 cgroup。若某个工具拒绝、不支持、unknown、超时或绑定变化，停止后续实际步骤，沿原身份取得可用终态；没有成功原生执行就不写成功。

这是原生链能力实验，不是分布式效率实验。0 model / NPZ / weights / training / adoption；未来多 limb rational 仍需新的算术组合、截断/舍入定义、成本与全输入核验。
