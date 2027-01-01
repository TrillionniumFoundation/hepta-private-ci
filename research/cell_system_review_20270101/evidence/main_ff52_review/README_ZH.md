# 固定 ff52 的 Cell 增量审查

审查对象为 `ff52f085d221f648186fbedeae70999da33e1626`，比较基准为 `57c7b86a93a38bf70923f0cdc548aec957c2a6b6`。官方 compare 报告新增 1,803 个提交，但只返回 300 个文件；本轮以真实 Git tree 得到完整 1,088 路径清单，避免把 API 的前一页当成全量。

## 全树结构重新清点

固定 ff52 有 55,333 个受跟踪 blob 路径、40 个登记模块、54 个登记 Cargo 绑定；所有声明源根、证据路径、技术文档和依赖模块 ID 均可达。根 HIA 源 192 个，HCSN 有文件的子目录 206 个。重新抓取的远端 head 仍为 6,480 个。相同 blob 有 3,243 组和 10,495 个额外路径，保留 fixture 与冻结证据原件，未按重复统计自动删除。

结构清点实际运行原 `audit_inventory.py`，没有改变工作树或运行 Rust。完整清单见 [STRUCTURAL_INVENTORY.json](STRUCTURAL_INVENTORY.json)；这不表示对 55,333 文件或 6,480 分支逐一完成语义审查。

## 已读实现带来的进度修正

| 具体实现 | 已存在的机制 | 对下一阶段的影响 |
| --- | --- | --- |
| `CellCompositeHeadV1` | 最多 16 个 immutable head block；共用同一 feature batch；共同 encoder/feature/objective/prior/unit 合同；动作集合互斥；任一 block 拒绝则不返回决策；全局顺序固定并在相等分数时选择最先动作；1 MiB 整数 JSON artifact 与独立字节摘要 | 已有组合读出，后续应复用其完整向量与比较单位，避免另做无法对齐分值的专家拼接。当前 `CellHeadV1::evaluate` 仍为 Rust 算术；名称 native 不证明 HIA。 |
| `SelectedCellCompositeV1` | 从原 artifact owner CURRENT 加载已独立选择的完整 V2 参数；每次计算前后复核 CURRENT、selector、withdrawal 与 host clock；失败永久关闭该缓存；完整读出绑定最终 registry head | 消费者已落地，不能继续描述为只有离线 bytes reader。它尚未接通本轮 signed parameter proposal 到实际物化的缺段。 |
| `HcsnPenReadoutPairV1` | 两个独立 digest-pinned 完整模型必须具有相同 encoder 前缀，先共享一次编码再分别计算两个读出；任一路失败不返回部分结果 | 可作为固定 encoder 的 paired evaluation 接点；调用者仍须独立授权两份模型并保存 pin 与位置对应。不能把两个读出算成两次独立任务或自动训练收益。 |
| `PreparedNeuronTickV1` | 原不可克隆 owner-bound token 的准备、预览和提交 API 公开；准备已执行模型，丢弃不退还成本；提交复核当前 frontier/witness；已知容量不足先拒绝 | 可以在已有 owner 上组合 prepare/commit；候选成本和取消后的已付计算必须入账。 |
| `SparseMemorySourceV1` / receiver | 固定 7 源、40 tick 的 Q24 hold/事件/heartbeat profile；只消费自身当前输入，先按旧状态发射再更新；接收方独立维护两个链接的序号、作用域、完整性和时间约束 | 是明确的新表示与数值消息 profile；它不是一般多事件可靠通道，也未证明 HCSN 或真实长期记忆收益。 |
| NDU `derive_scalarization` | 将独立 `[0,1]` Objective 权重映射为精确单位质量 Q32 权重，按最大余数及 axis ID 决定舍入；拒绝全零和越界 | 应保留该 Objective/NDU 单位转换，不能继续把原权重直接当作已归一分布。 |

以上判断来自固定源阅读；本轮没有在 ff52 重新运行这些模块的测试。20 个选取产品文件及 diff 的固定摘要见 [CELL_PRODUCT_DELTA_MANIFEST.json](CELL_PRODUCT_DELTA_MANIFEST.json)，它记录取得的材料，不把取得材料数量等同深度审阅数量。

## retained admission 没有被新接口自动补齐

独立复核确认，新 `AgentdPlasticityProposalContextV1` 只集合一次调用的借用参数；`AgentdPlasticitySubmissionClientV1` 提供 weak State／generation 绑定入口；`retained_selection.rs` 复核已有 Selection 并等待 NextTask。它们均不保存原 ParameterProposal signed request、baseline manifest 与 CURRENT 作为后继物化上下文。

Git 888 到 ff52 的 `plasticity_product.rs` 和 `shared_terminal_parameter_plasticity.rs` 原件逐字未变。本轮 working overlay 中的 anchored `get_v2` 尚未进入 main；不能把它与 main 的差异误报成主线删除保护。移植必须保留新 host context 签名与 callsites、snapshot 的直接 verifier import，以及 intelligence 的 composite current exports。新增 signed request 的重验证继续使用原 verifier 与原 artifact owner。

## 构建与验证身份

ff52 改变了 Cargo workspace、execution-core/native-journal 接点和依赖。其 Cargo.lock 为 SHA256 `4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39`，MODULE.bazel.lock 为 `c7f79fbc5eb3b15d46ef9c7bac7174d19723f8935560da26917cc495fb187f6a`。此前固定 888 的 gate v6、fa4 Phase native 资格和单独 zbus 验证都保持原范围；不能转记为这组新锁和新源的通过。

当前控制层仍保持两秒 deadline，generation tokenizer 与资格 factory/helper 没有进入本段差异。原超时诊断因此继续在固定源进行，保留因果可比性；在完成最小 fixture 修复后，先验证该组合，再对 ff52 移植组合另立源清单。

## 实际同步结果

固定 ff52 已作为第二父提交合入 `3e92ded377c71eb9626cdbd530b0ced05c495a7e`，另一父为 `f8efdab237fd320a182a9a927658064a92c8c5c5`。独立计算和 GitHub 创建的树均为 `b6109b918b50245140c5895d107d543ae97c2272`，54 个本轮独立路径全部按 Git blob 回读。唯一双方修改的测试文件自动合并成功，新主线原检查器配合合并测试实际运行 60 项、全部通过。完整主线源与锁得到保留；本轮 Rust 候选仍另行移植和验证。PR 未合入 main。见 [发布回读](PUBLISHED_READBACK.json) 与[合并测试原结果](CODESPELL_MERGE_VALIDATION.json)。
