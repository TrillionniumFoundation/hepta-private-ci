# 固定锚点 campaign 的只读权重制品

日期：2026-12-30（America/New_York）。本变更基于统一研究源 4ac2d09906ff2420afc82dfc72af1489fba6ba70。新增独立 schema hepta.cell-head.fixed-anchor-payload.v1，旧 ridge v1 的单步 generation 规则保持原义。

## 接口与约束

encode_cell_head_campaign_payload_v1 只接受真实 AnchoredCellHeadCampaignV1 的非初始 revision。LoadedAnchoredCellHeadPayloadV1 从外部 owner 保留的精确 payload digest 冷载，提供只读 head 和已校验的 partition_source_bindings 映射，authority 为 DENY_ALL。

制品包含原 anchor 数值、原始 declaration/λ、实际当前 head、有序 partition 身份、窗口 revision/parent、campaign parent、solver candidate 身份（存在时）、anchor/step 预算及实际 revision 记录的 step 范数。它不包含训练行和 Gram/RHS，不能恢复训练窗口或重新证明最优解。

解码检查 256 KiB 字节界、无未知字段、规范编码和外部 pin；重建数值 prior 身份；以 checked arithmetic 核对 current generation = anchor generation + window revision；重算 partition、window、solver candidate 和 campaign 身份；核对真实 anchor 数值位移和非 action 行/阈值不变。保留的 step 范数必须在预算内，但冷载不重新证明其与父 head 的关系。

全撤回时 statistics/solver 和 partition 来源映射为空，参数精确恢复 anchor，输出 generation 保持推进。初始 revision 不能作为此次更新制品导出。

## 来源与持久化

非零 source binding 是身份记录，宿主仍须检查真实来源许可、评价、CURRENT、父制品与撤回。空窗不自动意味着 DatasetIndependent，原 anchor 来源依赖必须保留。推理制品不替代训练窗口 checkpoint、原捕获到 owner 记录的 admission 桥或实际采用的 CAS。

下游正在接入真实 artifact owner 的多来源发布、冷载和撤回路径，本提交尚不声称该集成已验证。

## 验证状态

新增六个 Rust 回归函数：第二代冷载、全撤回、外部 pin/规范编码/字节界、21 个独立字段变更、重算 head 摘要后仍拒绝非 action 修改，以及 64-feature/16-action 实际更新中大于 u64 的 u128 step 范数。最后一例独立参照为 A=I+11ᵀ、C=0，action 解为零。

已做源码检查和 git diff --check；原生 Rust 编译/测试等待统一执行环境，尚未报告通过。既有 fixture helper 仅扩大测试期 crate 内可见性，原计算不变。
