# B1：真实 owner learner、控制入口与 CellUpdate 剩余接线

## 固定范围与结论

本轮固定研究源 `6da03ecd4a1cb331b45d001d4962c39b4e23fddb`。ROOT 发表实际格式化件后，再从 `890ffefae6da43444034ec6343c2900d4f4b3c74` 取回唯一拟改旧源 owner_terminal.rs，仍为 `ba9f09c6c5a6b16a460dd8121b98676b81263343`，全字节相同。
本次交付第一块真实实现：`FrozenTerminalCellV1::fit_controlled_v2`，使私有 owner 冻结计划进入已有受控 strict learner。完整 `CellUpdatePortV1` adapter 尚未完成，B1 仍 open。
新增生产模块 61 行、父模块 +3 行、三个真实 owner 集成用例 166 行，共 230 行新增 Rust。四个 ROOT 后处理文件均未编辑。
仅源码/文稿与元数据操作；无 Rust 编译、AST、测试、模型、H 或 tree/commit/ref。不得将静态审查记作实跑。

SOURCE_READ_SCOPE.json 逐文件给完整 Git SHA、UTF-8 bytes、SHA256、全文或选段。与旧审计范围存在重叠，不把盘点或重复读取扩大为全仓语义审计。

## 已有真实链，不能误写为 learner 不存在

- AgentdSharedReplayHostV1 通过 Memory 的当前 consumer/Replay purpose 读 source；native runtime 将 await 放在同步 with_writer 外，实际 owner 回调内取数据/fit。[S4,S5]
- LedgerWriter::freeze_dataset 从真实 snapshot 导出 records、correction/revocation cut、frontier、水位，并验 Evaluator 签名。read_dataset_records 重验当前 active projection，再返回最多 4096 个真实借用 records。[S6]
- freeze_terminal_cell_from_owner_v1 核 Decision/Outcome 配对、objective/run/action set、terminality、unit、观察/完成时刻及完整 episode；target 来自原 Outcome。[S3]
- bound 训练逐个验证原 Generator 签的 Decision→Replay 关系；两种 support 承诺不混同，完整签名集进入 source-use identity。[S4,S7]
- strict tabular learner 实际逐样本聚合并逐 cell 求 mean/min/max，生成 artifact，保持 synthetic / DENY_ALL。[S8,S9]
- publish/load/predict 重验 payload、V2 manifest、registry、dataset 与 source；V2 registry support 是 manifest digest，不是 dataset。发布 ACK 后 source 失效会单独保留真实 ACK。[S4,S10]

缺的是把该真实链及其真实成本、Cell 基准参数/owner 绑定接入 non-test CellUpdatePort；不是“没有训练实现”。

## CellUpdate 的现有边界

propose_cell_update 核 owner snapshot、definition、base bundle、相邻 generation、frontier、dataset/credit/mask/预算及参数集合；调用 learner 后再核 owner 身份未变和返回 proposal 的身份、changed 子集、成本上限与 DENY_ALL。[S1,S2]
它不亲自解析真实 dataset、读取基准参数、训练或采样资源。因此复述 caller 的 artifact/hash/cost 不能填上这个缺口。
HCSN shadow readout 是受针的只读 qualification loader，并非该 Rust trait 的实际 trainer。[S11]

## working bytes 的现有含义

S1 只有两个 u64 字段及大小比较，没有把 working bytes 定义为 RSS、allocator bytes 或逻辑工作集。
实际词搜索用于发现路径，默认索引命中 main 009f20254945e6a3b7220c9f43a22a0522d35940，再固定读取相关生产源。它不是研究分支全树无匹配的证明。
因此不能额外规定“必须 RSS”，也不能把未定义口径自行缩成 samples.len()×size_of(sample) 就宣布通过。
本轮没有填 0、没有把粗估写成实测峰值，也没有把 Agentd 进程生命周期 RSS 改名为本次 trainer 工作集。
独立成本附录 6587b56d3134cf380478800ef0f3aa5a7f6756e6 确认：gated inference 的 parameter tensors 明确不是 RSS；microbatch 的资源 sample 由 caller 传入并保留缺测位，二者都没有观察这次 terminal fit。可复用的是 WorkControl 的 Instant deadline、单调取消与 operation checkpoint；它没有 memory/CPU 采样。[S12]

若采用完整内部上界，必须先固定与 V1 兼容的计费口径，覆盖 frozen plan/receipt/IDs、strict evidence Vec、排序 key clone/暂存、全部 BTree nodes、groups/evidence Vec、sample_binding、cell digest 暂存、输出 capacity/IDs、artifact bytes。
如果预算覆盖完整 Agentd proposal，还须覆盖 source 关系校验、owner materialization、payload 编码与 retained candidate 的生命周期。
单个 Vec、payload 长度或其他 inference 回执均不覆盖这些项目。[S8,S9]

## 第一块真实改动

新 owner_terminal_controlled.rs 是原 owner 模块的私有子模块；关联方法消耗既有 freeze_terminal_cell_from_owner_v1 从真实 records 产生的私有 plan，没有公开 sample/plan 构造权限。
receipt 的 active-record 重验不独立证明任意公有同构 receipt 是原 Evaluator freeze 返回物；完整 adapter 仍须从真实 freeze 链保留其来源。
顺序是：live control 检查 → freeze clock 检查 → 私有 plan 所需 N+S×A 结构工作量准入 → owner revalidate → checkpoint → 原 strict_controlled fit → owner revalidate → 最终 checkpoint。
成功路径确实完成 N 个 sample 和 S×A 个输出 cell。已知不足预算在 owner traversal/fit 前拒绝；最终检查位于真实 artifact 构造之后。
这些单位不是 CPU 指令、排序比较数、I/O 总行数或内存。合作式 checkpoint 不会硬中断排序、签名校验或哈希。
now 延续原 evidence-clock 语义，control 自己的 Instant 不被刷新。旧 convenience fit、算法、artifact 格式和 DENY_ALL 不变。
本方法不返回 CellUpdateCandidate，不报告未测 elapsed_micros/peak_working_bytes；native TrainBound 也尚未自动迁移，不能把新增入口说成已接完整 runtime adapter。

## 继续接通所需最小依赖

| 依赖 | 实际需要 | 不可替代物 |
|---|---|---|
| 工作集 | 固定口径及覆盖完整生命周期的观测/证明上界；私有结果绑定本次执行 | caller u64、单个 Vec、旧进程回执 |
| 基准参数 | 验 owner 的实际 base bundle/weights/generation，冻结参数到真实字节的映射并比较实际变化 | 任意 StableId 或只比较 request digest |
| Dataset/frontier | 真实 receipt/records；明确 dataset bytes 的编码/计费，派生并匹配真实 Cell frontier | 32×digest 个数、复制 caller frontier |
| Credit 目标 | 先固定“观测 terminal unit value 的条件均值”、unit/minimum/action set；NDU 改目标另建身份 | 将 Outcome.value 自动称为全局净 NDU |
| 同步/异步 | Memory await 在锁外，真实 fit 在 owner 内，成功后重验 source/relation 才交出私有 candidate | 预训练 caller artifact 后补 receipt |
| 更新 provenance | owner 生成 update binding、由受检发布路径要求签名 lineage；区分 semantic artifact 与 payload digest | caller 在 lineage Vec 自行添加任意 hash |

Cell config 的 weights/head/native schema 不自动等于 tabular artifact。要把该窄 profile 用作 Cell learner，仍需真正受检的 head/参数映射，不能默认任意 table 就可替换 HCSN weights。[S2,S13]
native runtime 现持 learning/artifacts/models；与真实 Cell owner/definition 的组合是下一段具体接线。无需开放 signer、grant 或私有 plan。

## 验证候选与适用指令

三个 integration 用例复用已有 durable LedgerWriter 与 qualification-only 签名 fixture：
1. 完整 artifact 与原真实 fit 相等、ledger 不变，并从实际 artifact 预测 read/abstain。
2. 私有 plan N+A 的不足预算与单调取消返回原 work 错误，ledger 不变。
3. 真实 signed correction 使旧 frozen cut 失效，早于 freeze 的证据时刻也拒绝。

尚未执行，不能写 passed。ROOT 可用已有 just test → scoped just fix → just fmt；不得把 fix/fmt 后字节沿用为测试前源码已测。
root AGENTS 完整读取；相关 crate/src/tests 的嵌套 AGENTS 普通路径均未返回文件。
Agentd 没有 pretty_assertions dev dependency；本块沿现有 owner integration 的 assert_eq，不为此增加依赖/锁文件。
BUILD.bazel 使用 codex_rust_crate；defs.bzl 按 tests/*.rs 建 integration target，tests/** 已作为 compile_data，故本 sibling fixture 不需新增 Bazel 数据入口（该宏仅相关段阅读）。

## 直接源码索引

完整 path/bytes/read-scope 在 SOURCE_READ_SCOPE.json；以下均为 6da03 固定源 Git blobs。
- S1 cell_update.rs: 98450a43ac2306f79dfe309628be23108f020094。
- S2 cell_owner.rs: 71b69648a67b768e62dd9321e9ec14a43c4651a2；cell_types.rs: 712fe850d16abeea3dc859827e0082bf3343c780。
- S3 owner_terminal.rs: ba9f09c6c5a6b16a460dd8121b98676b81263343。
- S4 shared_terminal_cell.rs: cf41ee70b14473f8c590e3b593b0021642268709；bound_training: 50621d381ddb58eb795039694fb776761f164855。
- S5 shared_terminal_runtime.rs: 6a265ec0890e4b8abc2e9facfd485a4b05428c58；protocol: e0c0e264320d166ecc1d90fba2ab394e95baa24c。
- S6 production.rs: 9b45e099134fb06df367fd13eac87f06f26f4980（选段）；dataset_receipt_v3.rs: 342c645e29b6b525df447c8971a24f4fcd69e5c2。
- S7 shared_terminal_source_binding.rs: 3ba1e4ceaf696293b124931baeb001e7accae34e。
- S8 learned.rs: d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22。
- S9 learned_strict.rs: 9b14f10b9296a14e5a9fb8bde2e5ac69805f3abf。
- S10 shared_terminal_publication.rs: 4874812018a376e582a6644accd0a3924ccd7c43。
- S11 hcsn_shadow_readout.rs: a7baf65fc51e0bf8e1920d0521c825bc3541e1a0。
- S12 work_control.rs: e5d070ea8162e98353961aa133636c5d965bbfdc。
- S13 runtime_types.rs: 79eb64c6dbbcb8cf09f6178352fc73c626eae2f4（1–270 选段）。
