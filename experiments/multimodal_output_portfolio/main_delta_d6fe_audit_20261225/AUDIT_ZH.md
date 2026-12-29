# main 增量独立审计：联合发布、整回合法混合、ACT 与记录复放

## 结论与审读边界

固定审读 `TrillionniumFoundation/hepta-private-ci` 从 `ccc1d00d19d3edfd3f722c28decc024612b4d7cf` 到 `d6fe5ded0b7c7e4f018f4d1b359e344b790a3783` 的三个提交。结论是：这些增量形成了可复核的有限工程资格和已有结果分析，未发现使其已声明结论失效的公式或接线阻断；它们没有关闭两法收益非退化、真实 ACT 改善、全模态生成训练、完整生产装配或一般 NDU 全局最优性。

这里的“通过”须分别读：联合包通过固定候选和来源图的工程资格；ACT 通过既有缓存上原真实输出层的无改动复现；F32 通过旧运行档案的补丁和恢复核对；WSP4VLA 通过公开记录重算；law mixture 通过继承精确风险几何后的代数核验。五者不是同一种模型质量证据。

本轮独立审阅覆盖全部 51 个变更路径，合计 673,168 字节：49 个非空文件和两个零字节文件。完整读取新增 Python、HIA、理论、协议、结果和审计说明；15 个 Python 仅作 AST 解析，17 个 JSON 完整解析。每个取回文件均按不可变 Git blob 身份及 SHA256 核对。没有执行这些研究目录中的科学入口，没有导入 Torch，没有模型、原生、训练、采样、部署或 Git 写入。

本轮进一步执行的是独立只读摘要核对器：核对来源 pin、保存计数、84 条已发布有理数的规范值、摘要与 Q64 外包，十个已保存矩形结论，以及 WSP4VLA 32 个已保存方法行的保持恒等式。它没有重建 PMF、读取原私有 Fraction 台账、ACT 标签/数组、joint SQLite 或 F32 私有档案；相关底层独审是仓库已经保存的他人审计，本报告明确引用，不能改称本轮再次独立验证。核对器、标准输出和结果均随本报告保留。

## 1. 不可变对象与可合入范围

三个提交依次为：

| 提交 | 根 tree |
| --- | --- |
| `f348cb5e9c961934d0e9f62cce83e5fa49aa9b49` | `eddef1a67323c3f6b018274fb7756b2837142250` |
| `4daa7c3083592494327a8cef566092b056c7711c` | `367ebc4c77391d940d6a4aa34060a2946d3adb43` |
| `d6fe5ded0b7c7e4f018f4d1b359e344b790a3783` | `4cf2519d02f85ac8674d54d25eccd34ebc6b3a46` |

比较 API 返回 ahead 3、behind 0，merge base 为上面的 `ccc1…`。全部变化位于 `research/wsp_continuation_20261225_3b67`；该目录最终 tree 为 `140f2c42efa8be3e99eb2cd545f5d6bd5b9cbe4f`，上级 research tree 为 `1ae382098e867ed00b5569dec4bc9d3fccd3208c`。

| 新目录/修改文件 | 最终 Git 对象 |
| --- | --- |
| `joint_source_bundle/` | tree `43cfef49a558db1524334713f8bc83018f8dea47` |
| `law_mixture_robustness/` | tree `30c999bb6c1edb94034fb52962490f40b67b726b` |
| `act_head_real_noop/` | tree `a6cd9943d709d8830ecd4885dbfc71bd65c48963` |
| `wsp4vla_record_replay/` | tree `57b9e9761b3587099c08cc7140219878b402bfcc` |
| `f32_mcp_independent_audit/` | tree `1928a3fb8676ccc8e5180a38d9427564bd8d190c` |
| `README.zh.md` | blob `8cb543eeeb92557f760cf21dd1da7c6cbc3088fe` |

这些对象和逐文件 manifest 足以供根代理保持原字节合入。应保留研究分支上其他并行提交和目录，不能用整个 main 根 tree 覆盖工作分支。本审读没有执行合并。

## 2. 联合策略发布与恢复：真实关闭的工程片

核心 `joint_bundle.py` 把完整参数对象、根阈值 K、η、特征/动作映射、质量记录、原生算子 artifact/generation、实现身份和物理 journal 绑定成一个不可变 bundle；head CAS 选择整个对象。episode 在抽样前绑定原 head，因此后续不能把同一个 episode 悄悄解释为另一组参数或根策略。调用身份在 stage、publication 和 episode 类之间也不能重复借用。

七个公开 mutator 在合作式跨进程锁内运行；私有 lock 的权限、类型、单链接、零长度及 descriptor/path inode 都有检查。此处处理的是按约定使用本组件的控制器竞争，不是管理员安全边界，也不证明任意 fork 后共享对象或绕过组件的底层调用安全。

rollback 先提交 fence，再验证并选择完整祖先，以新单调 generation 完成恢复。祖先缺失时 fence 保留。它没有逆改当前权重，也没有把已发生的物理调用费用抹除。UNKNOWN 保留原 request 和已提交的 draw，拒绝重抽和重执行；外围看见内核返回，不足以补造 owned terminal。

已保存 q3 结果记录 53 次 owned dispatch：主 journal 44 complete、0 active lease；独立 UNKNOWN journal 8 complete、1 pending，并保留一个 root lease。这个 lease 是故障合同的预期保留，不得写成全部资源已关闭。八个真实 SIGKILL 窗口、39 条检查和九代 publication 均有记录；主 journal 最终 generation 8、epoch 11，恢复完整 K0 祖先。K0 动作是 `SUBMIT_0=4`，不能与 `STOP=0` 混淆。

仓库的独立只读审计连接原 SQL、dispatch 日志及实际 artifact：报告 42 行 affine、252 个完整 Q192 分数、84 个 buffer、10 条已确认 root 返回和全部 53 个 dispatch。此次核对了其源码、公开原件身份和计数一致性，但没有再次打开那些私有 SQL/缓冲区。

两个先行实际失败均发生于用户内核执行前：q1 workload schema 不含要求的 export；q2 root 汇编 v2 被声明为 v1。另一个 v3 候选静态拒绝、未运行。q3 仅修 driver 准入标签，产品 core 和两候选参数未改。失败原件身份和费用保留，因此不能把 q3 的成功叙述为第一次尝试即成功。

**仍开放：** 此资格只有两个固定候选、八个来源状态和三条来源路径，host 提供真实 observation/branch 的责任仍在外部；没有完整 encoder、环境概率、模型 backward、生产 Runtime dispatch 或外部动作 exactly-once。K32 的 secondary J 低于 K0，`two_law_quality_non_degradation_passed=false`。实际物理成本也没有回填原 NDU。

此外，当前八个故障窗口没有覆盖所有内部语句，例如 stage 清理/质量提交之间的所有窗口。源码使用原 key 恢复，不等于已执行了全故障点资格；本报告没有在缺少底层 owned 源验证时把该未测窗口判为已证实 bug。

来源：[核心](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/joint_source_bundle/joint_bundle.py)、[实际报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/joint_source_bundle/POST_RUN_REPORT.zh.md)、[派生结果及范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/joint_source_bundle/PUBLICATION_SCOPE.zh.md)。

## 3. 整回合 law 混合：公式正确，适用域必须保持

隐藏 law 在 episode 开始时只抽一次，根 WAIT 概率 q 对 law 和未来随机性独立，continuation 固定。这给出完整路径分布的混合；不能换成每个节点重新选择 law，亦不能在观测隐藏 law 后使用不同控制。

两个来源 law 在共同可行区间内都有 CVaR 最小化阈值 η=1。因此对任意阈值的加权下界，在 η=1 同时取等，得到混合 CVaR 的等式。一般情形下只有 infimum of affine functions 对**分布混合**的凹性方向，不得与固定概率空间上风险对随机变量的凸性混淆。报告关于 E6 的结论也正确保留端点预算必须为对应 E6 真实风险或其下界的条件。

这里的目标明确是来源合同的

\[
J=\mathbb E[R]-\tfrac14\operatorname{CVaR}(-R)-\tfrac1{100}\mathbb E[N].
\]

它不是本项目另一条非熵递归 cubic NDU，也不能自动充当连续时间 Merton/HJB 解。固定策略射线上的差为

\[
\Delta J=q\,[a-\theta(a-b)],\qquad a>0>b.
\]

保存的精确分数给出 `θ*=0.23508549459785802…`，严格落在相邻 Q64 两点 `4336561954288116260/2^64` 与 `4336561954288116261/2^64` 之间。它是两个已曝光来源 law 的敏感性分界，不是现实 law 比例的估计或置信区间。风险仍可行而收益已经退化，两者不可互换。

额外每逻辑调用费用 δ 给出 `q[a−θ(a−b)−6δ]`；在固定矩形的不确定集合内，最坏系数为 `C=a−hi(a−b)−6dhi`。继承整数区间 `0≤K≤427465620` 上的端点规则来自线性差值：C 正时 Kmax、负时 0、零时全部持平。没有选择或采用新的 K，没有重新核验私有源 PMF 的全部几何，也没有测量 δ 对应的硬件或交易成本。

本轮独立读取已保存 RESULT，核对 84 条 Fraction 记录的规范值、摘要、Q64 外包与显示值，并重新连接已保存 a、b、θ* 和十个矩形摘要；全部一致。原一次科学核验记录为 26 个来源有理身份、35/140/50/50 个固定代数检查、程序墙钟约 0.412 秒。此次没有执行原 SOURCE 或新增代数矩阵。

小的文案单位问题：推导开头出现“159 字节”，实际合同是 159 个 F64 参数、1,272 字节。实现和 pin 均使用正确长度，不影响上述公式。

来源：[推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/law_mixture_robustness/DERIVATION.zh.md)、[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/law_mixture_robustness/SOURCE.py)、[保存结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/law_mixture_robustness/RESULT.json)。

## 4. ACT：真实输出层的复现，不是新编辑或训练收益

源码使用旧运行的 72 行 256 维真实激活、原 F16 基座头、原 rank-one A/B 和原 `MaskedActionLinear`，执行 72 次 batch-one 真实头调用及 72 次既有 v2 inference。保持原先未合并的两层线性计算，全部 72 行两类 F32 logits 与历史缓存逐字一致；参数字未改，encoder/backward/optimizer/broker 调用均为零。

这里读取基座 header 和选定 1,028 字节参数，总读取 18,540 字节，没有重新哈希整个约 644 MB 基座。输入和环境依据旧固定合同关联，报告没有把局部读取冒称完整 checkpoint 重审。

输出校验完成后才读取既有标签：ACT40 是原索引 32–71，20 正确 ACT、20 应升级；PRICE32 没有被当作 ACT 标签。原 raw 分类 40/40 都为 ACT，因此仅 20/40 正确。固定温度下概率约 0.719–0.733，低于原 `5/6` 推荐阈值，所以全部建议升级。诊断费用由 1.5 降到 0.5 是统一升级规则的结果，不是新训练收益、真实交易 NDU 或泛化改善。

实测环境恢复的失败和下载费用保留；最终一次头部科学运行约 1.651 秒墙钟、1.484 秒自身 CPU。外层环境核验约 2.386 秒发生在 exec 前，失败准备阶段另列，不能把某一段当完整任务成本或由此宣称相对 BP 的速度优势。此增量没有 BP 对照、新权重编辑或完整 encoder 复跑；既有旧 Pythia/其他编辑研究不能与这些时间拼成新的同条件对照。

现有已保存审计核对七个原始数组和启动/耐久终态。这次仅读其源码、公开摘要和 pin，没有再次取回原私有 ACT 数据。原始 72 行是已曝光材料，不能称新 holdout。

**一个确切的后续保全缺口：** `NOOP_SOURCE.py` 的 head 返回先累积到局部 `rows/base_words/replay_words`，全部循环和参数不变断言之后才写原数组。若未来在中途形状/非有限检查或参数不变检查失败，已返回前缀不保证已落盘。成功本次的七数组和全部字节比较不受影响；若将此入口用于新实验，应以新版本补逐返回保全，不能把旧成功收据当作任意失败前缀都保存的资格。

来源：[真实头源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/act_head_real_noop/NOOP_SOURCE.py)、[实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/act_head_real_noop/RESULTS.zh.md)、[公开复现边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/act_head_real_noop/PUBLICATION_SCOPE.zh.md)。

## 5. WSP4VLA：逐样本保持比总体均值更严格

保存程序固定上游 commit 与十个文件，原 `reproduce.py --check` 执行一次，再按 model/condition/task/start/seed/input 连接 592 条 transfer 记录，得到 296 对 clean/perturbed、八个设置、四种方法。报告明确这是作者已发布记录的重算，模型、机器人、权重编辑和 agent 搜索均未重新执行。

protected 方法在八种设置中七种扰动成功数提高；这七种中三种 clean 总数下降，四种至少丢失一个原本成功样本。MetaWorld shadow 的 clean 总数 24→24 包含六个损失和六个新增；translation 还保留扰动 14→8 的负结果。总体数目保持不能推出逐样本能力保持。

本轮核对全部 32 个保存方法行的 `success gain = gained − lost` 和 `kept + lost = original`，与报告 7/3/4 的计数一致；未重新打开上游 CSV 或运行上游脚本。原来源分组不是任意可合并的 IID 样本，既有记录也不是新盲测。保护性编辑需要同一物理状态的 clean/perturbed 激活对；当前 ACT 缓存缺少这种配对，不能将相邻行或标签伪装成所需输入。

**保全范围：** 原正常返回的 exit/stdout/stderr 均已保存。本地 SOURCE 只有 `subprocess.run` 正常返回后才写它们；`TimeoutExpired` 路径没有持久化异常携带的子输出。已发生 exit 0 的记录完整，但“任何 timeout 都已留全子进程原件”未由该源码保证。此点无需重跑旧重算来证明。

来源：[保存比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/wsp4vla_record_replay/RESULTS.zh.md)、[复放源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/wsp4vla_record_replay/SOURCE.py)。

## 6. F32 MCP：原运行恢复证据的独立连接

新增审计没有执行新 native。它读取 Runtime `42f0acd040eaf28a955191a08ad109d1625fe28c` 的旧私有 ZIP 与不可变 SQLite 副本，逐条连接 MCP 请求、响应、owned rows、artifact 与八次 binary_read。结果记录 261 原件、两个 complete calls、三个 released leases、零 active lease、一个 closed owner，五个 artifact 身份一致。

两个 P321 补丁均只改第 64、65 个 F32 字，另外 2,377 字不变；第二次输入是第一次实际 payload。472 字节 header 保持；inverse 完整 9,988 字节 checkpoint 恢复原样。相同内容重试复用 job，不同内容复用同 request identity 被拒绝。

首次只读审计把完整 lease 对象与 lease id 比较而失败。原源码和失败记录保留，后续 diff 改为 id，并新增 artifact、generation、slot 的关联检查。它加强了 schema 连接，没有放宽内容断言。此次独立阅读该精确 diff 和结果，未重复读取底层私有权重/数据库，也未把取证 SQLite 当活跃 lease authority。Runtime 后续源码版本和模型质量仍不由这个旧 pin 的档案审计担保。

来源：[审计源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/f32_mcp_independent_audit/ROOT_F32_READONLY_AUDIT.py)、[结果与首次失败说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6fe5ded0b7c7e4f018f4d1b359e344b790a3783/research/wsp_continuation_20261225_3b67/f32_mcp_independent_audit/ROOT_F32_AUDIT_RESULTS.zh.md)。

## 7. 对原目标的进度判断

| 能力 | 这次增量能支持的结论 | 仍需工作的边界 |
| --- | --- | --- |
| 参数与策略一致发布 | 固定两候选的完整 bundle/CAS/fence/episode 关联有真实资格 | 生产 provider、完整输入编码与外部执行权限未接通 |
| 风险法则鲁棒性 | 两个已曝光整回合法、共同 η 的精确边界 | 新法、非共同 η、可见反馈改变策略、节点拼接不在本证明内 |
| 真实模型接口 | 既有 ACT 激活接原真实 head，F32 字节可重复 | 新 ACT 效果、同合同 direct/BP 与真实总成本比较未完成 |
| 保持与恢复 | 样本身份、完整补丁逆操作和 unknown 保留更可审计 | 对所有能力、所有故障点或后续版本的保证仍不存在 |
| 全模态 NDU 训练 | 本次没有新增该目标的训练或自然多模态实验 | 不能以固定射线的线性 CVaR 结论替代递归/连续 NDU 控制、训练 VJP 和实际多输出收益 |

本轮保持原源码、参数和全部旧结果不动。两个确切的未来失败保全缺口、有限故障窗口覆盖和私有输入缺失均在收据中单列；它们不被包装成已发生实验失败，也不抹去成功运行的原始证据。进一步实现应另立版本和资格，不通过重跑旧成功结果制造新的进展计数。
