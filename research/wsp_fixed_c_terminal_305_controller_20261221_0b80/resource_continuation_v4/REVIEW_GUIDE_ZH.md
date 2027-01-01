# Fixed-C 剩余 145 个任务：资源续接修订 v4

## 科学范围与当前事实

原事件包含已曝光的 305 个世界，按原顺序分为 20 批构造和 20 批独立审计。原 c00–c09 已完成 160 个构造，共 555 个有限 eta 子问题，均记录为 OPTIMAL。这只是固定 C 路径、own law 下构造的状态，不代表已通过双 law 收益或风险门。当前没有全局候选封存，也没有独立 law 审计。

原 `wsp0b80-fixedc-305-v2-c10` 在运行时分配阶段返回未知。正式接口随后完成两次同 scope 的有类型缺席观察，形成 `allocation_absent` / `REJECTED`；运行时提交次数 1、内核提交次数 0。原历史分配结果仍为 unknown，当前缺席不证明未来永远不会出现该资源。旧请求必须保留且不可重放。完整官方记录固定于 `frozen_review/source/C10_RETIREMENT.json`。

本修订建立明确的新资源请求。它不修改科学目标、候选规则、输入世界、概率律、费用定义、风险预算、评价门或算力上限。原 UNKNOWN Tomas full-DAG support preflight 是另一事件，保持原状态，未借用其预算、账户绑定或结果。

## 正式接口依据

当前入口是 ROG 的 `hepta-compute` → `v16-private-stage-absence-v1/bootstrap_fixed.py`。实际 `hepta_compute_adoption.py` 明确依据当前 provider 观察判断资格；新 request ID 经完整源、manifest、当前账户与资源检查后独立建行。旧 request ID 只返回其原记录，同 ID 不允许改变 intent；`Store.save` 禁止终态复活。`execute` 对终态直接返回，不会重放旧请求。

这些接口提供的是通用新请求机制，没有自动承认科学续接的语义。本研究另以本次冻结协议、原失败证明、逐批字节映射和根审阅授权绑定续接。新 plan 必须重新确认固定 sunfo 账户、CPU、0 active runtime、完整私有输入、无既有 effect，以及当前有效租约；不能凭旧缺席记录宣称现在仍有资源。

## 逐批映射

- 科学批次 0–9：继续绑定原 v2 c00–c09 和原输出，禁止重算。新封套中的完整 prepared row 与原封套完全相等。
- 科学批次 10–19：实际 router ID 固定为 `wsp0b80-fixedc-305-r4-c10` 至 `...-c19`。BATCH 只改变 `request_id` 字段；每个原 BATCH 原字、对应原请求、PAYLOAD、CODE、case axis 和新 prepared row 均有独立 pin。
- 审计 a00–a19：保持原未执行请求 ID。只有全部 305 个候选经新封存门确认，才允许准备和释放审计输入。

`RESOURCE_BATCH_MAP.json` 明确列出全部 40 个允许请求，要求唯一且顺序完整。其整文件 SHA 固定在 `resource_continuation.py`；任意缺项、重号、额外 ID、prepared row 变化或 BATCH 其它字段变化都会拒绝。数学计算源码没有环境变量或 fallback 可以绕过该表。

## 原字节保持与新增检查

科学入口 `stage_entry.py`、整个 `CODE.zip` 和六个实际计算模块逐字等于原冻结版本。所有 305 个世界的 PAYLOAD 原字不变，master metadata 不变。仅控制器 `task_id` 查找和 seal 的资源前置检查改变；数学求解、Fraction 语义、完整支付 PMF、风险门、bounded aggregate 均不变。

前 160 个任务的复用清单绑定每批原 VERIFIED、ITEM、完整结果 ZIP、其每个原始成员，以及九类正式回执。控制器在任何新 plan 之前完整核验这些字节。最终 seal 再次独立核验，并继续原有正式 job、私有输入、停止进程组、完整 case 轴和 source 绑定。不能拿旧失败回执冒充一个成功科学批次。

最终 seal 的 `unknown_jobs=[]` 只描述被选入 305 个科学候选的 20 次成功派发。新增 `resource_continuation` 字段明确保存旧 c10 的退休回执、历史 allocation outcome unknown、不可重放规则及前 160 个复用身份，避免丢弃失败历史。

## 资源、失败与成本

每个云科学子进程仍为 45/46 秒 CPU、60 秒 wall、1 GiB AS、4 MiB 单文件、nofile 64、单核、nice 15。每批仍最多 16 个世界；输入最多 16 文件、每个 4 MiB、合计 8 MiB。原数学与输出帽全部保留。元数据 controller 仍经 GNU timeout KILL 90 秒、60/61 秒 CPU 和 1 GiB AS。

每个新请求只允许一次 execute。非零、未知、未确认停止、身份变化或任意检查失败立即停止后续链，保留原日志，恢复同一个请求；不自动换 key、换账户、回放旧请求或在另一主机运行科学替代。原 c10 分配失败、全部新请求的分配/plan/collect 开销和所有元数据核验成本计入交付，不能只报告 LP CPU。

本次本地准备只复制 opaque 输入字节并解析路由/批次元数据，未导入科学模块，未解开候选 inner gzip，未执行 Actor、LP、DP、生成新世界或调用 provider。其 START/END 和冻结收据保留。未来候选保留随机分数控制的理论语义，不宣称已经在有限位 HIA 中精确实现，也不宣称生产 NDU 或原 196 个权重等价。

## 审阅入口

先读冻结协议、`source/RESOURCE_BATCH_MAP.json`、`source/resource_continuation.py` 和 `V3_TO_V4_SOURCE_DIFF.txt`。`diffs/` 包含六个真实机械 helper/driver 的完整差异。原 v3 文件、协议和 498 项聚合合成资格均保留；本次没有重复这些实验。

实际执行顺序固定为：原 prefix 全字核验 → 后 10 批正式 plan/一次 execute/collect/九回执核验 → 所有 305 全局封存 → 原 20 批审计 → 原有界 aggregate。构造负结果、不可行和预算失败均保留，不能因结果不利改变阈值或选择性重算。
