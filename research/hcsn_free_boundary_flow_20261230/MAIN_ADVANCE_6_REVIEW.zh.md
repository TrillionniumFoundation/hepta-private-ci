# 固定主线第六次差量：完整树核查与专项简审

2026-12-30。审查固定于
[f5b7b54de08d62d6868f820bd35f1e54392d781a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f5b7b54de08d62d6868f820bd35f1e54392d781a)
至
[82165fa95b6b703256419d9e8ec070bcde0c8c90](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/82165fa95b6b703256419d9e8ec070bcde0c8c90)，没有继续追踪后来 main。PR 的旧 base 字段没有被当作当前主线。

## 1. 集成结论与完整性

**完整差量为 311 个新增 blob、0 修改、0 删除。与本任务 381 个发布路径的精确交集及文件／目录前缀冲突均为 0。** 新增字节合计 17,465,184 B，最大单件 3,145,471 B，均为 100644 普通文件。

基点树为 `41ce1ca9aab3e105fe555a47f6c212a1083e6b79`，目标树为 `2835a3fd38466bfa6b37009f46fef65a6f7c426d`；两项 commit→tree 已读取核准。根目录只有 research 改变，其余 55 项相同；research 只有 ndu_portfolio_continuation_20261229 改变，其余 172 项相同。该目录新增 6 个子树，natural_inputs 再新增 3 个子树，原有条目保持原 SHA。

本轮使用相同树跳过、不同祖先展开的 Merkle 差量，9 份新子树递归响应均未截断；没有把 GitHub compare 的 300 文件上限当作完整清单。恢复后重新核对 232 个不同 Git 树对象（152 个来自前次缓存，80 个为本次新树），0 身份不一致。[MAIN_ADVANCE_6_MANIFEST.json](MAIN_ADVANCE_6_MANIFEST.json)包含 311 条完整叶子清单、8 个祖先目录的直接树证据和 9 个新增子树的完整递归元数据，可复算这些结论。

381 路径来自固定 payload `joint_clock_cost_publication_payload.json`，SHA256 `4d342c8057815cae16e4f221cf0b6f54dc886ddd7a2fca7b598d7d168f433f60`，对应已发布 PR head `8f4a85aa196938a98a9f2102226dab86675f3032`。没有旧路径改变，故既有冻结复用依赖不受本差量替换；tools 目录本身的树 SHA 完全相同。补核现有 theta_memory_20261229/memory.py 为 13,747 B、SHA256 `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b`。AST 将两个 namespace package 错当作同名 .py 文件的条目，不计作缺失依赖。

**就本次完整路径与冻结依赖身份而言，可对该固定 main 做普通双父同步合并。** 本审查不执行合并、不替代 hosted CI，也不宣称已审完新增源码的全部行为。

## 2. 正文覆盖

三名审查者共读取 23 件新增内容，200,148 B：**20 件全文、3 件指定结构字段**；其余 **288 件仅核路径、类型、模式、大小和 Git blob 身份**。逐件身份、审查者和范围列入 manifest。

结构字段审阅限于：HCSN 均值模型的两份历史 review JSON 的状态、检查／限制、执行和身份字段；Copy retained-storage 结果的终态、计数、codec、资源、容量、费用和资格范围。没有逐一读取其全部嵌套依赖来源。完整科学 journal、大型原始结果、私有夹具、原模型／adapter／配置正文和背景论文没有在本轮全面重审。

| 新子树 | 新增文件 | 本轮确认的范围 |
|---|---:|---|
| compute_choice_ndu_theory_v1 | 18 | V2 计算选择理论与 README |
| controlled_lumping_ndu_theory_v1 | 17 | V2 状态聚合理论与 README |
| finite_benchmark_census_ndu_v1 | 16 | 固定有限总体数学与 README |
| finite_state_jump_ndu_qualification_v1 | 92 | 实际摘要、协议、README 与出版门 |
| hcsn_mean_generator_theory_v1 | 9 | 均值／生成元理论、README、历史审阅范围 |
| natural_inputs/b07_testdev2017_acquisition_v2 | 41 | 获取 README 与安全摘要 |
| natural_inputs/shared_capture_copy_pruning_v1 | 10 | 条件支配正文与 README |
| natural_inputs/shared_capture_copy_retained_storage_v1 | 98 | 实际摘要、协议、README 与出版门 |
| theory_reviews | 10 | 本轮仅元数据 |

## 3. 对 HCSN／PFT／HIA 的增量与限制

**计算选择和状态聚合是条件性理论。** compute-choice V2 给出 N+1 层费用传播及停止的充分条件，必须覆盖当前条件 law 下允许的终端和失败结果。controlled-lumping V2 给出逐动作奖励与跨类速率的闭合条件，近似界保留双终端盒、方差修正及策略差常数。它们提供计算分配与状态压缩的数学接口；尚不是新控制器实测，也不能由七种 cell 名称推得七态 Markov 闭合。选读正文未见明显必修数学错误，未重审全部原源码。参见相邻目录两份 V2 theorem 与 README。

**均值流没有识别风险。** HCSN mean-generator 稿给出固定输入的均值流、单通道收缩及近共振展开；不同有限人口 K 的模型可以有相同一阶矩而有不同二次场和方差。该反例明确限制了从均值推风险的做法。事件期望也不能替代观察到的 spike 或 owner 实计费用。此包仍为 SOURCE_ONLY，没有新整网校准、PFT 权重编辑或 HIA 浮点训练资格。

**有限状态跳跃已有一次小模型实际资格。** 所读记录报告 108 案、3,725 次 backup、2,553 次 nonlinear solve、1,172 次 closed solve；科学墙钟为 51.62576297699991 秒。对象是固定 1–3 态、有限动作例，16 个策略仅为两态两层 Markov 范围。历史 ROOT 的 4,218 项是保存记录复核，本轮没有重算。`roundoff_bound=null` 保留；Decimal96 和观测余量不是累计舍入包含界，N64 的连续参考误差也非零。没有新模型调用、native、训练或质量优势。参见 finite_state_jump_ndu_qualification_v1 的 README、RESULT_SUMMARY 和原协议。

**Copy 存储有实际进展，剪枝仍是提案。** retained-storage V2 记录 210 条（166 正例、44 拒绝）、3 个隔离 JointOwner 夹具和 6 次真实 Torch CPU F32 位往返。它支持所声明方法的存储和 codec 范围；producer guard、decoder 执行和五计划 selector 仍未资格，authority 保持 DENY_ALL。理论 Copy15→5 的严格支配需共同 owner、费用、视频轨迹和真实可行 copy；absent 可行不自动保证 copy 可行。该剪枝包为 SOURCE_ONLY，不能把计划调用上限下降当成实际 W／墙钟下降。旧 Copy15 四项完整净差仍为负。参见两个 shared_capture_copy 新目录的正文和 README。

**有限总体与媒体取得不等于生成质量。** census 定义 30 个固定 capture、权重 1/30 的有限总体，保留缺失行的原权重、联合方差和数值包含义务；尚未执行新 census。后续 acquisition 单次取得 240 个原始 JPEG 成员，记录 30/30 完整序列，但没有 JPEG 像素解码、模型、评分或训练。获取、收取和源修订阶段的零调用字段不能混用；来源条款文字差异及逐序列归属未闭合仍保留。新名字不证明 IID、条件律校准或独立泛化。

这些新增材料没有使本任务的冻结结果失效，也没有替代真实 payoff／checkpoint 身份、相关网络风险计算、独立泛化与完整成本比较等剩余项。

## 4. 环境中断、操作与发布边界

审计中共享盘出现 ENOSPC，随后执行环境重连清空 /tmp。早期完整差量已算出；最终从会话中保留的原响应和幸存 main5 缓存恢复。一个中间目录由已核基树与已核差量重建，SHA 与原目标一致；仅丢失的三份递归响应按**相同固定 SHA**补读，均重新核准未截断与树身份。没有更换审计端点。选读内容的身份在取回时均验证；两个 peer 从相同原工具字节恢复，未再次取正文。

本轮没有导入科学项目、重跑既有资格、调用模型／oracle／HIA ELF、训练或修改 checkpoint。提交、分支、PR 和合并均由 root 处理。root 后续单独授权可为这两份交付创建 Git blob；该对象存储操作不等于已完成分支同步或 CI。
