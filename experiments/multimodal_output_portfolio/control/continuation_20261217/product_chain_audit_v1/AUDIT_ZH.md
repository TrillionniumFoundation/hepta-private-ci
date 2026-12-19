# 生产链余量审计：真实 producer、数值 owner 与多模态输出

固定产品 source：8bb7cbbd3a7f6febd787b23226546614663a245c。
固定 tree：ababcc866f75f6a965f6c2412b4d185b2755acd3。
新工程事件 b16de36239db44f9feddb5aa0fe320b65ec431d8 的 queued 事实由 ROOT 提供；
本文不把该排队事件当任何新测试结果，也不改变其固定 source。

## 1. 本轮完成的实质范围

对可得 21 份旧 coverage 汇编、53 件 producer 账及后续已审 carry/RouteA/Group 增量去重后，
本轮新增完整读 18 件、6,119 行、211,455 B。全部与固定 codex tree 的原 blob 对齐。
其中 11 件在旧账只有 lexical/partial，7 件在该可得账中没有条目；不是据此宣称此前所有人都未读过。
另仅复读当前 Agentd ports 221–572、runner 107–302 与 final-use 依赖类型/执行围栏范围。
所列全文包括测试正文，但未执行这些测试。源码取回、搜索结果、文件计数均不充当语义审阅。

新增全文主要是 canonical/continuation，真实 microbatch/metrics/final-use，
runtime.codex 本地状态/线程生命周期，以及可实际发送 provider 请求的 image-generation 工具。
没有重复完整读旧53件或已独审 RouteA/Group 实码，也没有以新的目录盘点替代源码阅读。
Git 默认分支搜索只用来定位文件；返回 45f4... 的索引不证明当前 research 全仓没有其它调用者。

## 2. 已证实的实际链与断点

| 实际入口 | 当前代码所做 | 目标差距／应保持的限定 |
| --- | --- | --- |
| Agentd owner inputs → canonical | 接受 caller 的 ContributionSet、SparseTick、prompt/intuition/context 请求；Objective→Utility→Neural 顺序实际调用 | inputs 不是从本轮真实四模态 encoder 自动生成；Utility 不消费尚未发生的同轮 Neural 数值 |
| canonical Ready → Agentd admission | typed carry 保留完整 NDU receipt、SparseCheckpoint/receipt；随后 start_run/attach_context | 不能再声称只剩 digest；但保留这些值本身不产生 raw F32 producer，也不等于默认 daemon 已选择 RouteA/Group |
| microbatch snapshot → signed backend | 固定 Q24 snapshot/全 heads/plan；独立 final-use fence；intent sync 后调用一次 backend | freeze 是 caller Q24 验证与绑定，不认证原始 F32 words、真实 encoder 权重或四模态来源 |
| microbatch reference qualification | 真实调用 Reference backend，重复输入 Q24、prediction=0，记录结构/WAL/主机测量 | 文件明说不是 pretrained；其吞吐/成功不能作为 learned encoder/decoder 或 NDU 收益 |
| local user input | Text、Image/LocalImage、Audio/LocalAudio、Skill、Mention；本地 image/audio 转 data URL | 此确切 UserInput 接口没有 Video variant；这不是全仓/外接工具不存在视频能力的结论 |
| image-generation extension | 配置 provider→ImagesClient generate/edit→实际图像返回→turn events/可选保存 | 请求只有 prompt/images/model/quality/size 等 provider 参数；这里没有消费 Cell Q24、NDU receipt 或研究 actor 权重 |
| runtime.codex attempt/thread lifecycle | 记录 effect/started/terminal/cleanup 状态，接真实 provider 边界的配套状态 | 本地计数不是 provider terminal proof、成本结算或四模态 decoder 接线 |

关键原件：
canonical.rs c2c55e42fd4045bba7727f4546349aaf8ddc4238；
canonical_continuation.rs 91a5172d41ccb264aaaadb3875d64cc8a82ede9f；
Agentd ports 5297152542df570a018154ab223a12daa592df19；
runner 000796ac5ea0ee3a1b8bae48406bb11b4e79a0cd；
microbatch ff31386c185bd3d7001d00680dbc79ad796f527b；
qualification 03c889d20fbf55bfae52e9bb5b8679613cab71a3；
image tool 819dbf30004388ccf3231e66cb665d229feca359；
backend beb8b99556bda004ce1db3be337db6ebcd50fe1b；
UserInput c1e4f239e92c4c017224a321978f14cb10b042df。
所有路径与完整 hash 在配套 READ_LEDGER.json，不靠简称恢复身份。

## 3. 具体可修正确性缺口：backend 已返回而诊断丢失

原 execute_admitted 的三处返回路径：
1. execute_batch 返回 Err，经 ? 直接离开，未保留调用耗时。
2. 返回 head 数量、身份、维度或 Q24 域不合，只返回 BackendOutputMismatch，原数组丢失。
3. 合法结果已经形成 completion metric，但 append_group 失败，只返回 Metrics(error)，数组和 proposal 丢失。

原实现仍正确拒绝失败结果；没有把这些错误当数值成功。
真实 signed 路径先 record_dispatch_intent，错误后 poison；重开 contains_recorded_plan 阻止同 plan 重派。
metrics.rs b8a7cb59d4cb0f1e773f55b9e176ceef3f06f847 全文确认 intent/completion 与 partial-tail 恢复。
因此不能把“有 intent”写成“完整费用已结算”，也不能通过保留观察放松恢复。

已写实际最小候选 REVIEW_PACKAGE e73cba7de0a2ec851c7c2839369f131ca8904763：
两旧源 + 95 行新私有模块，+391/−18，含62行合同共471改动行。
直接在三个真实出口移入原 Result、原 plan、真实同步 call 时间、原 Option host sample、
原 worker error 及（只有 append 失败时）未确认 metric proposal。
旧 Copy error、Backend trait、run_* API、成功 Vec 返回、WAL、授权与 preflight 原字保留。
只读 Getter 按同 plan digest 取最近一份 Arc；坏 Ok 不成为可用 numeric fact，authority 恒 DENY_ALL。
未测的 CPU/RSS/锁等待仍 None；没有把累计 CPU 或本地同步调用时间伪装成完整动作成本。
重开不恢复内存观察，历史 intent 继续未知并拒重派；panic/不返回/进程终止不在新观察覆盖内。

新三个回归使用真实 signed authority + metrics 文件：
原 backend Err、无效 Q24 返回、真实 metrics length-drift 错误；
读取不写 WAL、错 plan 不能取观察、poison 与重开不重派均有断言。
length-drift fixture 仅 Unix；旧九叶正文未改。候选未编译、未执行，control 独审另交。

## 4. 真正 producer 接入需要的最小契约

不能用一组 caller 摘要或 Reference backend 成功冒充已存在的 encoder 原始输出。
已有 F32-word→Q24/projector→Cell/RouteA 路径可复用，但新 producer 至少需要交付下列实际事实：
- 同一输入的完整 source bytes 身份、四槽顺序与缺失标记；不能把缺模态当全零有模态。
- 真实 driver 返回的原 F32 words、raw/unit 区别、维度、encoder/processor/pooling 角色及版本。
- 冻结 projector/profile/参数身份；必须由真实入参给定，不造默认权重或把旧16/20维 head 自动接入新布局。
- 与当前 owner request 同一 candidate mask、clock/deadline/remaining-budget、decoder/context/prefix 与 checkpoint。
- producer 成功与错误的真实返回渠道；已发生调用的观察、部分工作、未知成本各自保留，不填成功回执。
这些字段不是当前已有同名 API 的声明；当前微批接口只有 Q24 与摘要，所以新增 adapter 前要先有真实 driver 能提供原件。

最小可实施顺序：
A. 在已有真实 model/encoder owner 的返回边界增加版本化原始输出事实，绑定其实际请求，
   然后使用已落地的量化/projector/RouteA 输入核；不修改 final-use issuer 或替代原授予。
B. 仅从真实已 admitted/committed attempt 或原 request readback 构建 Group 的候选；
   已合入的 conservative Group consumer 需要同一比较时刻的价值区间与完整／unknown 成本事实。
   旧 observed-time scalar 和 now<deadline 不能单独认证当前价值覆盖。
C. 若选择沿实际 Images/Responses provider 输出，必须把 provider/generator、提示/上下文、
   输出规格、合法动作、实际 deadline/预算和返回 artifact 身份绑定到同一候选；
   这是一种新的部署生成器，不能宣称等同研究四解码器的固定 η。
D. 若要部署研究训练出的四解码器，需真实模型加载/推理 backend、共同表示 profile、
   参数导出/舍入误差和任务资源准入；当前独立 Python 训练成功不满足这些产品接口。
A–D 是可拆分接入条件与调用点，尚未实现，实际权重/producer/区间界来源未知的字段不得预填。

## 5. 时钟、费用与返回语义的具体限制

canonical continuation 使用原 absolute overall/neural window，恢复不会重跑 Objective/NDU。
实际 Agentd runner 当前仍走 prepare_intelligence_run 并在外层 total timeout 内等待；
各真实 port 在调用后检查 elapsed。超时不能被描述成异步 native kernel 已可靠停下。
prepare 所用数值阶段本身没有改写持久 owner 的副作用；未来接真实 producer 时必须保留这个阶段边界，
不能把可能持续运行的物理调用塞进原纯 prepare 再借 abort 假称取消成功。

microbatch Backend trait 只收到 snapshot/heads，deadline 由 worker 在 dispatch 前核；
该 trait 没有自动强制运行时长的原语。真实 native backend 的取消/终态/成本应由其 owner 明确提供。
NeuronHostResourceSampleV1 是外部采样，None 代表不可得；原 metric 有 measurements_mask，
不是所有数字字段都可直接当本次增量费用。
本次小修不改这些约束，也不把非授权诊断纳入 utility 的默认数值。

图像工具生成成功后，即使可选保存失败仍保留 result base64 并记录 warning；
其 completed 指请求已产生图像，不是 NDU 质量/收益通过。
该现存真实输出渠道可以作为后续 artifact 回执接点，但需要独立决策身份与费用接口。

## 6. HIA 与研究证据边界

本轮18件完整源没有 HIA lowering、VM 或 native numerical workload 的直接调用。
该限定只覆盖列出的18件，不是依据路径名或负搜索作全仓不存在证明。
既有 HIA 独立整数核/候选材料与 production model API 是不同执行对象；kernel 接收或某算术检查成功，
不能代替原权重/encoder/decoder 的实现、调用、模型语义或同一目标函数证明。
本文没有重新查询 HIA 运行状态，不更新其最新 compile/eval 结论。
真实四模态实验的 P/E/训练原件也不转写成这里的 daemon/用户接口端到端能力。

## 7. 验收与剩余范围

本轮没有新测模型、生成媒体、启动任务或更改任何 ref。
小修需 ROOT 实际应用后的正常 whole worker-host 工程门；旧8bb7事件不覆盖新候选。
最小诊断修复也不能被写成 producer/Group/decoder 端到端已闭合。
尚未全文读取的其它 core/provider/外部工具路径仍保留未审状态；实际训练部署 profile 与未知质量/费用来源
沿已有共同 profile、质量承诺与 Group 合同单独维护，不用一个新摘要抹掉这些阻塞。
