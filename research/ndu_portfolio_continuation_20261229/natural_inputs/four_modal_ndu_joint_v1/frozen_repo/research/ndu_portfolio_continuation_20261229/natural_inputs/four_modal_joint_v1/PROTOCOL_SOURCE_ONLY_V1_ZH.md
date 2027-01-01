# 四个真实请求的共同事务桥：源码候选 V1

## 1. 交付与能力边界

本候选组合已实际通过资格的 Joint-real V2 事务桥和 Video-forward V2 数值 adapter。四种请求各有真实输入、训练权重、真实 HCSN 状态和输出，但来自四份独立数据，不能称同一语义 context 的全模态基础模型。

当前只有源码、依赖身份与资源声明；未导入候选、运行神经网络、调用 native 或训练。作者结构检查只读取 AST 字面量，以独立整数/Fraction 算术计数，不是数值求解资格。后继 progress-tail probe 已由另一支冻结，本包尚未绑定其 parser、数值 gate 或策略表。

原 JointForward/JointOwner 已支持 controller 加四个模型、最多五张 ticket，均不修改。原三模态 NDUController/ndu_contract 写死三个服务，不 monkeypatch。NeuralAdapter、VideoAdapter、旧训练源码、权重与所有既有质量结果保持原身份。

| 合同 | 协调单位 | 模型动作 | 成功 owner 操作 | 解释 |
| --- | ---: | ---: | ---: | --- |
| 新 functional profile | 32 round | 44 | 恰78，上限80 | 固定脚本的实际 Tensor 与共同事务资格 |
| 后继 NDU profile | 36 slot | 每 slot 至多1 | 上界79，上限80 | 声明 holding/完成偏好的组合选择 |

Functional round r 对每个尚未完成的服务执行其第 r 个阶段，顺序 text、image、speech、video。前两个 round 有四模型，共五张 ticket；round 2–7 有 text/video；round 8–31 只有 text。批次内数值计算顺序执行，所有成员共同准入后再开始模型，全部结果同事务提交，不称网络并行。

固定脚本先在一次零四轴资源 setup 中提交，再执行模型。`1 setup + 32 coordinator + 44 model + 1 close = 78`。服务自然结束，无额外 stop。四项完成需44阶段，H=36 单动作 NDU 不能全部完成；functional 批次不改变该动作集或旧三模态预算。

## 2. 模型与输入

Text/image/speech 沿 actual generation `30da62fb1311a4486248bd25f20bbd314efd26690ac1c6172a36a302ed650366`，manifest `b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998`，各自原 validation 选择 step100。Text 自有 CPU RNG seed2991，16输出byte、temperature0.8；image/speech 各一次 learned readout 后 terminal，无虚构 advance。

Video generation 为 `cb70ff78a3638f53704692c3cda0a39de12eff7b0109273557e9321df366f77f`，manifest `622c9c8787fee289f9e1d86228947e474b2379ccd627c62b17da8030b6f96407`。固定 primary seed2993、validation 选择 step400，checkpoint `8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6`。输入为 DAVIS train/bear 四个过去 RGB32 帧，未来 target 不进入 adapter。

Registry 构造只加载原源码、权重及必要元信息，不读 raw。`raw_input(kind)` 逐服务白名单读取，仅供 initialize，并核实际 Tensor digest。Fresh restore 可缺五件 raw：text tokens、image pixels、speech PCM、speech valid length、video context；权重/配置/manifest 仍必需。旧 CAPABILITIES 中 video V1 不可用的记录保持不变，新 registry 显式注册已资格 V2。

## 3. 精确物理报价

| 动作 | dense MAC | root calls | events | 新逻辑 output bytes |
| --- | ---: | ---: | ---: | ---: |
| text initialize | 1048576 | 1 | 64 | 0 |
| text advance | 16384 | 1 | 1 | 0 |
| text readout | 0 | 0 | 0 | 1 |
| image initialize | 254464 | 1 | 28 | 0 |
| image readout | 58368 | 1 | 0 | 3136 |
| speech initialize | 655360 | 1 | 64 | 0 |
| speech readout | 270336 | 1 | 0 | 16384 |
| video initialize | 729088 | 1 | 256 | 0 |
| video advance | 182272 | 1 | 64 | 0 |
| video readout | 229376 | 1 | 0 | 12288 |

Text 1init/15advance/16readout；video 1init/3advance/4readout，末帧不作无用回灌。全四项总量 `4726272/28/619/68688`，是本 functional 每个 owner run 的新 hard limit。旧171events甚至不容 video initialize 的256events，不能借旧 profile 名称声称可用。

MAC 包含实际仍执行的未使用线性投影；events 是 HCSN batch×sequence，包括 speech padded suffix 和 video patch batch。非线性、scan、layout、采样、验证、序列化、数据库、载入和 I/O 不计入 dense MAC；真实 wall/memory 另报。管理 ticket 虽四轴为零仍计 quota。净 serialized state/outbox 另受64MiB上限，单 opaque state 沿 codec 的4MiB。Replay 不生产新 Tensor、不重复扣物理轴；外部 delivery ack/exactly-once 未证明。

## 4. 绑定、事务与恢复

四 adapter 与 controller 绑定同一 objective、组合 generation 和资源身份，support 保留各自原 input provenance。构造时检查完整 controller/member binding、adapter identity 与实际 model 对象一致，避免两套绑定并存。

每 round 原 adapter quote 必须等于新声明，再调用原 JointForward.execute：共同 admit → 数值核 → 序列化 → 单次 complete_batch。CommittedBatch 返回真实 emission，outbox 独立持久保存。各模型不读取其他模态输出或未来 target。Text pending byte/RNG 与 video pending 自有预测帧/cache/history 均沿原 payload。

Controller 保存 profile、已提交 round、四进度、各真实 state digest、完整固定计划及 round 记录。计时 Python float 仅进明确命名的有限 JSON 字符串，不直接进入 clone_tree；原 codec 不改。Fresh worker 一次 restore_portfolio 处理全部五成员并共同 fencing，包含已 stopped 的 image/speech，只恢复 DB 中最新状态与已提交计划，不重新采样、重求策略或倒退余额。

Pending/failed 批次拒绝自动恢复与免费重跑。准入后但执行前崩溃的余额是保守预留，不能称确认的 physical consumption。普通中途异常沿原 bridge poison；提交不明时本地停止，不自动再次执行模型。

## 5. 新 NDU 偏好与有限进度合同

本段是后继 macro-controller 的独立声明，不给 functional 脚本附加最优解释。S=10^10ticks/CU；四轴价格(100,10^6,10^5,100)，dispatch/unfinished cleanup/close 各10^6ticks。未完成损失 text0.6、image0.3、speech0.4、video **0.5CU**。视频5×10^9ticks是明确新偏好，不是 MSE/NLL/感知或用户语义偏好测量。

Binary64 参数 delta=1、rho=.02、lambda=.005、beta=.1、M=4、R=.02。阶段资源价格c_a，`d_a=ceil(exact_binary64(rho)*c_a)+256`，`h(p)=sum_remaining d_a`；slot收dispatch+h(p)，服务另收c_a。TAIL只压缩搜索，实际WAIT仍逐slot准入与收费。Exact binary64不能换十进制：text readout c=100时d=259ticks，而不是258。

初始holding分服务3074928/728450/2052674/5543176ticks，总11399228；最大slot费124656828ticks=.0124656828CU<R，最大terminal损失18005000000ticks=1.8005CU<M。数字由独立 AST 字面量检查得到，不是 native 或神经运行结果。

进度p充分性以固定输入/权重/自有RNG、阶段成功、价格与可用性不依赖墙钟、WAIT无新信息为条件。该generation law为单后继，conditional variance=0；保留每种服务相对次序即保留其数值路径，但ledger时间戳/operation ID无须逐字同。进入尾段必须持久化tail mode和剩余slot，不把初始表用于任意已有WAIT的恢复状态。

H36结构是2478states/37layers/max81、7844service edges、2415TAIL，共10259edges；逐状态独算尾段有37968scalar steps，不是实际native work。Parser/容量/数值gate/最终W仍由后继绑定并实测。Setup基价10^7ticks加实际W每单位1tick，在部署规划后冻结；完整setup-root另行审计，不将自己的最终work费用自引用反馈到求解器。

## 6. 后继实际资格草案，尚未执行

待独立资格源与transport审核，拟比较三个完整物理过程：原数值adapter直接reference、normal joint run、另一个post-commit crash加fresh-PID resume。每份完整过程预算及实际成本各记，整体预期三倍全向量，不能只报一份。模型参数/global RNG/raw调用/实际hooks/每核入口全批pending/真实Tensor/owner余额/outbox前后身份均需独立核验。

拟在完成round indices0..3的共同提交后真实退出：p=(4,2,2,4)，controller提交5次，owner操作17。已确认正常分支物理量应为3673600/10/477/44098，其余为1052672/18/142/24590。此时四项全初始化；fresh worker必须实际缺五件raw，全部五epoch=1，续跑无native、raw访问或重做已提交模型动作。

这仍需资格源码、运行冻结、partial失败保存与transport审核，不得写passed。公开源码/manifest/聚合计数/状态摘要/错误日志；raw、weights、逐样本输出、Tensor、SQLite/outbox私有保留。既有speech静音基线负结果、video MLP更低误差且更快等质量边界继续保留。
