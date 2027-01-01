# 固定 C 终点风险控制：首批 Colab 真执行与完整回执

本记录只描述 c00 的 16 个已曝光世界。该批已在 sunfo 的正式新建 CPU runtime 上执行一次，16 个 own-law 固定终点子问题均得到 OPTIMAL，57 个 η 子问题请求、返回和核验数一致。正式进程 succeeded、exit 0、进程组停止、原输入前后不变、输出全字节身份及资源回执均已通过冻结封存器的检查；官方 collect 已释放这一个 owned runtime。

这不是 305 世界总门通过。余下构造已按固定顺序继续；独立 law 仍未释放。全部 305 候选封存之后才执行双律审计。首批 OPTIMAL 只证明给定 own law、原 C 信息路径和固定风险预算的有限子问题最优，不证明均值相对 E6/R3 改善，也不证明 independent 风险、全状态或生产 NDU 资格。

## 一、冻结身份与一次性事件

| 项目 | 身份 |
|---|---|
| 科学协议 | `20d0de340d857ee01605ce7120170cf9cc5e812897520d03121707b506b8ac03` |
| 科学 source manifest | `27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add` |
| 科学 entry | `ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714` |
| 原 local opaque 20 批 index | `aacf0440e6e95f2ac4d2f745961dafa286942dc3f6cbc76f2be4955eb66092a3` |
| 路径重绑定后同一 20 批 index | `8d2906d71ce243151f56ac4e4aef86e713b5d178304bb76ffe44895835e3b15f` |
| c00 request | `wsp0b80-fixedc-305-v2-c00` |
| c00 intent | `0d7c1086c34217fd6b9e0fda50bd17b688f50ed78126c2a11e9ad358df2a27a3` |
| 原 adapter job | `cbe74872-4e97-4ec9-8a2f-435a4607998c` |
| 原提交 request SHA | `c8a5dcc19454de0503836b360ba215aaf4e19c11e6f6a14c4a857ff58f5be671` |
| 首批结果 ZIP | 57,514 B，`1b072f3e324c5fe249a95223311c1141e936d4f72f6c0bc7a9332a213eee2858` |
| 完整首批检查记录 | `dd9580bf54a6f56cc049842bd4d466c0d0f4a7135ea636a87d77a3bbd17f4d6b` |

原科学输入、参数、8 类构造角色、候选公式、request ID、45/46 CPU 与 60 wall 合同均未变。路径重绑定前的 v1 和执行前补正的 v2 均保留。正式 private archive 包含 declaration 原字，因此路径变化会同时改变 declaration SHA 和 archive SHA；v2 用官方纯打包合同逐批重算派生身份，未重做科学准备。

旧 Tomas full-DAG support-preflight job `952a45d1-418c-466a-a8ae-fbf79072039e` 仍 UNKNOWN。此记录没有修改、重跑、释放或替代旧事件，也没有挪用其资源预算。

## 二、数学范围

保留原 joint-C 全部信息收集动作、停止时刻、原提交方向，以及零概率形式分支。唯一新增控制是在原提交终点保留提交，或 STOP。控制单元是 `(state_index, exact cumulative fee)`；own 零质量单元固定 STOP，即使之后 independent law 给它正质量。

每个 η 来自固定路径全部合法损失支撑。构造风险预算是 `min(E6_own_CVaR95, R3_own_CVaR95)`，α=19/20，额外控制价格为 0。不可行时保留 INFEASIBLE，不能改预算。结果给出完整 η 的原始/对偶等值、约束、互补式与至多一个分数保留概率；这部分只处理有限固定终点族。

本批没有新 Actor、全 DAG Bellman 最大化、新世界或训练。终点控制表及 C 原有 planner 都属于额外程序容量，不是原 196 个 head 权重的等价改写。当前未给出生产 CPU/抽签调用的货币价格或实际 NDU 风险系数。

## 三、计数与成本

| 记录口径 | c00 实测 |
|---|---:|
| 构造世界数 | 16 |
| OPTIMAL | 16 |
| η 请求 / 返回 / 核验 | 57 / 57 / 57 |
| 固定 C 路径 forward 请求 / 完成 | 16 / 16 |
| Actor / Bellman maxDP / 新世界 | 0 / 0 / 0 |
| 独立历史策略审计 | 0，等待全局 seal |
| scientific JSON 解码 / payload 读取 | 80 / 128 |
| 科学进程 CPU，结果写出前快照 | 0.451209719 s |
| 科学进程 CPU，结果写出后 stdout 快照 | 0.453062174 s |
| 科学内层 wall，结果写出前 / 后快照 | 0.403672024 / 0.409804920 s |
| 正式 wrapper started_at → finished_at | 0.555926323 s |
| router execute 主机命令 wall | 78.597948946 s |
| collect 主机命令 wall | 14.980119968 s |
| 原计划资源发现与计划 wall | 约 13.103 s |
| scientific max RSS | 110,796 Linux KiB |

快照不是最终进程 CPU 精确计费值；45/46 CPU、60 wall 是限额，不是实际成本。云分配、上传、下载、正式回收和本地验证成本单列，不拿约 0.45 秒求解 CPU 代表完整云任务成本。工具恢复和静态审阅另有时间，不混入科学计算加速结论。

实际 Colab Python 为 3.13.18，GCC 13.3.0；资源回执绑定 scientific PID、固定 code SHA、CPU [45,46]、AS 1 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、affinity [0]、nice 15。候选求解是纯 stdlib Fraction，不以新数值环境冒称旧 Actor 的新推理结果。

## 四、原回执与 payload 恢复边界

封存器要求 router_record、dispatch_payload、remote_status、artifact_manifest、input_attestation、resources、result、stdout、stderr 九类材料。

指定 adapter 的持久工件合同没有单独保存 Engine.run 内存 dispatch 字典；当前也没有可导出的该原件。因此 `dispatch_payload.json` 明确标注 reconstructed：只从这个唯一 succeeded、submit_attempts=1 的原 job 只读 SQLite 事务恢复原字段，按已固定实际 Engine.run 构造。它不冒充找到的原 payload 文件，也不声称所有历史存储都不存在副本。

原 `payload_sha256` 是 submission_request 的摘要，并非 dispatch 字典摘要。恢复器独立重建包含原 profile_hash、code、artifacts、wall、runner、adapter_schema、private_inputs、phase_capture 的提交请求，要求它等于原 c8a5…；dispatch 字典还包含 job/runtime 身份，故其自身 SHA 为 4e11bb9d…，两者不混同。

status 与 manifest 导出的是原 ledger 保存的 canonical 字符串。manifest 原字必须等于 status 中声明的 SHA/size；status 原字必须匹配原 phase journal 的 status SHA。这些附加门实际通过，才可在本事件认定它们与远端固定原字一致。最后仍由未修改的原 `verify_job` 核全部身份、停止、资源、输入和工件门。

实际 adapter/runner 源分别为 6bad4f2e… / 4a235a8f…。相对早期参考源仅新增 public resource 分支和其源身份；本事件 profile 没有 public resource_contract，私有 45/60 合同仍为 c0b0e80…。完整源、diff、恢复 provenance、原 phase journal 和独立只读审阅都保留。

## 五、精确 LP 与终点风险阈值的关系

对 own 正质量单元 i，令到达质量为 μᵢ，累计费用为 fᵢ，原提交正确概率为 qᵢ，mᵢ=2qᵢ−1。固定 η 后定义：

\[
h_+=(f_i-1-\eta)_+,\quad h_-=(f_i+1-\eta)_+,\quad h_0=(f_i-\eta)_+.
\]

保留提交 xᵢ 相对 STOP 的均值增量为 aᵢ=μᵢmᵢ，hinge 增量为 dᵢ=μᵢ[qᵢh₊+(1−qᵢ)h₋−h₀]。对该 η 的最优非负对偶乘子 λ，约化收益为：

\[
a_i-\lambda d_i
=\mu_i\{A_i(2q_i-1)-\rho_i\},
\quad A_i=1+\tfrac\lambda2(h_--h_+),
\quad\rho_i=\lambda\{(h_++h_-)/2-h_0\}.
\]

hinge 的单调性和凸性给出 Aᵢ≥1、0≤ρᵢ≤Aᵢ−1。因此 μᵢ>0 时，严格正约化收益应保留提交，严格负应 STOP；精确相等是最优面上的 tie。原固定排序规则在 tie 上决定完整/零保留，至多一个单元以分数概率补齐活跃预算。λ=0、a=d=0 等退化情形仍须按原 solver 的 tie 规则，不能擅改原候选。

该式提示终点控制可用 η、λ、原方向 q、累计费、固定 tie 顺序及至多一个分数控制来表达。它只是当前解析结构的证明，不增加任何模型执行或实际候选修改。q 与 f 必须使用同一 own-law canonical 语义；旧 belief 标量和 Owner 浮点累计不自动满足该条件。分数概率若改为 F64 或有限随机格，可能改变风险约束和均值门，必须另立冻结数值核验，不能直接称原生等价。

## 六、后续验收边界

余下 19 批只按固定 sunfo 原请求顺序执行，每个 request 一次 execute。任何未知、非零或回执不完整都停后续，恢复原请求。所有 305 候选原字完成全局 seal 后，20 批独立历史枚举才打开两 law 评价输入；最后用已通过 498 项合成资格的有界聚合器核原研究门。

正式计划、首条不适用 provision-key 的 help 拒绝、运输 UNKNOWN 后同原 job 恢复、路径 v1/v2 及全部成功/失败痕迹均保留。没有删除失败以换成一次看似顺滑的执行记录。
