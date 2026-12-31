# 手机回执 → 数值 stem 的历史合同候选

## 已完成的范围

这是只在 HOST 运行的历史数据适配器和拒绝测试，未接入 Android App、HIA 输入守卫或业务调度器。它读取固定摘要的原始 Notes018 / JD019 历史文件，验证原文件字节、任务身份、时间、GPU 数组及效果回执连接，然后导出不含原始 UI 文本和用户指令的数值事件。

资格结果为 qualification-r1/RESULT.json：101 项检查，其中 61 个拒绝反例；同一源码的真实 CLI 导出也成功。原 Notes 独立历史审计的 312 项检查是前置证据，没有重新计数为本候选检查。该历史审计保留了 cleanup-only capture 无当前输入权限的原始拒绝，不把历史业务效果证明改写为当前授权。

## 输入和事实槽

feature_abi = hepta.phone-stem.candidate32-effect-events.v1。

对旧业务模型的 candidate32，保留 x[1..31] 的原 F32 数值，强制 x[0]=0。旧 x[0] 表示 intent_known，不表示已经发生效果。候选的 selected 标志、模型分数、previousEffect 特征均不能签发新事实。各兄弟候选只属于同一观察的分支；本适配器不执行 stem，不采纳其下一状态。

另行产生已验证效果事件：
- VERIFIED_SUCCESS：x=[+1,0,...,0]。
- VERIFIED_FAILURE：合同支持 x=[-1,0,...,0]，当前原始语料没有这样的已执行负效果；测试中的负值只是明确标注的私有测试夹具。
- RETIRED_UNCLAIMED：receipt_input=0、无数值输入，不推进数值状态。未认领提案不是已执行失败。
- UNKNOWN：receipt_input=0、无数值输入，不把任务未完成当动作负标签。

中立事件保留 ledger 中最近一次已验证事实。它不清空事实，也不调用数值核。每条输出明确 historical_only=true、grants_action_authority=false、numeric_state_commit_allowed=false、kernel_execution_performed=false。

## 原始可用单位

当前仅两条独立任务：
1. Notes018 完整成功轨迹：6 次候选决策 /12 个原 GPU 候选、5 个实际效果回执和1个独立最终目标回执。内部 BACK 有效果事实，但它不是模型 CLICK 决策，不能伪造 CLICK 监督。
2. JD019 部分轨迹：2 次候选决策 /4 个原 GPU 候选、认证浮层关闭的1个实际效果回执。后续提案在输入前退役，新观察停止，没有查询提交；终态为 UNKNOWN。

总计导出17个事件、16候选、7正事实、0已执行负事实、1次未认领退役和1个未知终态。只有1条完整成功轨迹；独立完整成功留出为0。不能把同一 Notes 轨迹的多个步骤拆成独立成功任务来报告泛化。

6条监督注释来自4个 Notes 模型动作效果、Notes 已验证目标以及JD关闭认证效果；只记录原语义动作和原效果源摘要。它们不定义完整28维目标。未执行候选没有正负标签。

## API

source/historical_sources.py 的 load_corpus(root, manifest_path) 只接受固定 corpus manifest SHA，逐个重新读取固定原件，返回受信历史验证器签发的 VerifiedCorpus。

source/phone_stem_contracts.py：
- VerifiedCorpus.episodes()/events() 返回不可变事件。
- ledger(episode_id,historical_only=True) 创建同线程、单任务、按序、一次性的导出账本。
- encode(event) 只接受本 corpus 内的原事件对象；JSON verified=true、跨任务对象、重复/乱序/原期限外事件均拒绝。
- authorize_dispatch() 始终拒绝。
- edit_admission() 是本历史 codec 的完整模型采纳拒绝接口；当前缺新stem特征重放、完整目标和独立成功留出。
- validate_readout_matrix() 只验证完整28维矩阵的形状/存储，不授予证据或训练许可；部分坐标需独立 masked solver，不能用假目标填满。

Python 私有对象是受信代码边界，不是对同解释器内任意恶意代码的隔离机制。线上输入授权须由未来 App 内原 HIA/currentness/owner/VD 守卫独立完成，本候选没有替代这些守卫。

## 数值核和动作读出的边界

底层输入维度同为32，不意味着旧手机语义等同新研究 encoder。新数值 stem 的原输出合同仍为 typed-receipt-memory-v1;other-six-families-numeric-v1，输出标记为 UNADAPTED。原 ACT 四坐标是回执事实规则，不能改名为手机动作预测。

本候选没有运行数值核、生成新的71维特征、编辑权重或报告训练准确率。后续单独授权的 masked readout 候选可对有真实执行效果的部分动作坐标进行离线编辑，但必须采用独立动作 head ABI，并分别报告 F32 残差、保护约束和独立留出不足；不能借本合同声称业务通过。

## 复跑

在原 HOST 根下，选择不存在的新输出目录：

    python3 -I -B source/export_audited_phone_episodes.py \
      --root /home/qq/hepta-razr-final-e20-20261229 \
      --manifest corpus-pins.private.json --out <new-export-dir>

    python3 -I -B tests/test_typed_adapter.py \
      --root /home/qq/hepta-razr-final-e20-20261229 \
      --candidate <this-directory> --out <new-qualification-dir>

固定 corpus manifest 和 source pins 是私有历史证据定位。公开源码时不发布 manifest、原 UI/用户文字、完整回执或原始状态数组；测试使用明确传入的私有目录。缺私有固定原件应拒绝，不补造数据。

初版 export-r1 的源快照和报告保留；最终资格使用 qualification-r1-run/source-snapshot 的最新源码，二者不可混称同一源码。所有原始生产源码、模型、App 和手机状态均未修改。
