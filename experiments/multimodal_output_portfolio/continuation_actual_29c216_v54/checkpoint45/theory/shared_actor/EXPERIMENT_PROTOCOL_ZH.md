# 最小可执行路线：固定 W 的可见 actor，之后才考虑共享 W

本文件是未来有限实验合同，不是已训练或已执行报告。唯一已冻结父源为 DS `bfd3251a…`；本包没有对其新 actual 作准入。所有来源须为根真正保存并完整验收的原 normal/start/status/logs、RESULT/PROCESS/RECEIPT、完整归档与 source-before/after，不能以论文、source-only flags 或作者摘要替代。

## A. 一次保存图准备

先完整通过 DS 独立 physical/codec/retention reader。只从两个既有请求、同一固定 W 的完整图提取节点与全部合法动作，不重跑模型、native 或 codec。最大422节点、452动作、26个合法16原子 flow。现金、rank、entry、history、current physical/raw/output/cache必须来自同一实际 parent。保持原评分与原费用精确 Fraction；原旧结论完全保留。

需新实现的规范化提取器将只输出 gate 的明确字段，并保存每一字段到原 typed record / CAS / ACK 的完整映射。当前本包未实现这一物理来源 decoder；`VERIFY_ACTOR_INTERVALS.py` 不假装完成它。实际前置准入是执行门，不只是任意 SHA 或 passed 字段。

## B. 把“当前状态”变为明确输入合同

新的可见 feature contract 必须单独列出字段与计算源：

| 类别 | 可包含内容 | 需要的检查 |
|---|---|---|
| 请求 | 实际观测到的多模态输入、缺失mask、公开任务要求 | 输入/target分离；固定μ，不能挑删难请求 |
| 当前物理/latent | 完整四State数组或已审确定性压缩；root encoded | 同 W/current parent，不能伪装成原始root |
| 持久生成内容 | 实际当前 raw/output 和允许的可见摘要 | reset carry不丢；无目标相似度/质量分数 |
| 资源 | cash、entry_paid、remaining_flows、remaining_resets、ticks | 完整原预算，不用模型参考clock代替cash |
| 历史 | 已发生的动作/已观测分支、足以判断原稀疏动作mask的信息 | 不含未发生的atom；来源因果顺序 |
| 排除字段 | hard target、reward、teacher Q/action、未来children、target-derived标签 | 源级拒绝并有实际输入审计 |

不得凭一个 feature hash 证明没有 target leakage。部署模型输入的完整原字、其生成实现和允许字段都要保存。若压缩形成相同输入但严格最优动作冲突，保留 alias 下界，不通过添加 target ID 修补。

建议首阶段使用一个确定性 masked share/Stop/reset actor。新模型处理整个合法动作集，固定 tie rule。不能只学 share 后继续让 oracle 决定 Stop/reset。现有 `natural400_adaptive_actor_core.actor` 负责条件 law 的构造，不自动满足这个新 actor 接口。

## C. 基线、teacher、候选必须分清

1. 真正可部署 baseline：全 Stop；或另一个已冻结、只用可见状态的 deterministic actor。全 Stop 始终合法，是可执行退路，但不保证质量足够。
2. 完全可见的固定 U 规则：在声明的合法/cash门允许时 flow U，否则 Stop，不使用离线 hard 值；reset规则需预先固定，最小版可以不用reset。
3. 原 DS `static:*`、`dynamic` 与 `diagnostic`：继续作为原离线 own/optimal 比较/teacher，准确保留其 oracle Stop/reset 边界。
4. 新 learned actor：输入只来自B；对每个当前图节点保存其预测Q与实际选中动作。

训练先以有限 teacher 表作 Q回归/动作监督。明确 loss 是 surrogate，不冒认为原硬策略值的可导训练目标。最多16次更新，每次最多2个预注册候选，所有32个候选（包括拒绝/HOLD）保留。optimizer、初始参数、特征维数、学习率、seed、可见输入 ABI 仍须新实现并冻结后才能执行；本包没有虚填这些字段。

一种最小可验证 critic loss 是完整有限节点/action 集上的 `max_s,a max(|hatQ−L|,|hatQ−U|)^2`，或记录同一 sup 误差的中心回归；不能仅报告平均MSE。actor监督只把经严格区间分离的动作作为确定teacher；重叠动作保留候选集合，不制造伪真argmax标签。更新仍是 surrogate 更新，真正接受由D/E的原NDU own-policy门决定。最多32候选对应最多5184个新的平方风险点 witness；这是未来新数值工作的上界，不是本包已运行计数。

## D. 有界值表准备与独立 gate

每个候选构造 baseline-own、candidate-own、all-options optimal 三张表。所有 recurrence 使用自己的 children。

原 DS 的 selected own-risk 不足以自动提供新 candidate 以及 baseline 所有替代动作的 risk witness；需新有限有理包围生成器，其工作上界：78个flow enclosure+3个initial enclosure，最多162点。每点只能使用已有law/孩子值，不新增 forward 或 target release。新生成器与本包独立无isqrt verifier使用不同实现，不能由同一报告字段互相认可。

本包 gate 全文入口：`source/VERIFY_ACTOR_INTERVALS.py`。每次消费一候选与同一baseline，验证三表和全部动作、各平方包围、原费用位置、固定μ、相同feature/mask预测一致性，以及逐节点E/finite-class regret。它只输出 conditional arithmetic relations；真实来源、actor实际输入/前向、可见性和完整模型参数需要外层独立准入。

最小命令（必须先填写真实绝对路径；模板不可执行）：

```bash
python3 /workspace/library-files/hepta_private_ci_29c21622_work/repo_audit/ndu_shared_actor_improvement_v1/source/VERIFY_ACTOR_INTERVALS.py \
  --input /ABSOLUTE/NEW_ACTOR_GATE_INPUT.json \
  --evidence-root /ABSOLUTE/ADMITTED_ORIGINALS \
  --output /ABSOLUTE/FRESH_GATE_OUTPUT
```

output父目录必须已存在，output本身必须不存在；不覆盖、不重试旧输出。source仅标准库，不导入项目。120秒work+30秒绝对close，CPU90/120秒，AS512MiB，输入32MiB，单个输出16MiB，FD32；八份前置原件各≤16MiB，≤128MiB。close使用绝对150秒硬退出；若连新output创建或fsync都失败，不承诺有最终receipt。无需另建复杂宿主或把此命令伪作已提交H normal。

## E. 接受与报告

强接受分两层：

* 条件逐节点安全：每个候选可达节点的baseline own-Q下界≥baseline own-value上界；相同baseline动作可用精确恒等，Stop-only单独trivial。未分离为unknown，不写Infinity。
* 实际初始严格改善：candidate-own初始下界>可部署baseline-own初始上界，且完整来源/actor信息资格已过。若只获得下降至多E或相对oracle regret≤R，则报告该界，不改写为严格改进。

需同时报告固定μ下完整own值、每请求/每模态原hard值、费用/调用数、alias与critic residual、相对离线oracle的upper-gap。不能由更高J推断每模态都提升，也不能用parent_nu的重权变化填充固定μ结果。

训练/validation/test请求的确定规则要预先冻结。同一两个固定请求上的拟合只能称有限保存图资格；它既没有独立新请求泛化证据，也没有解决可见信息相同而目标不同的不可辨识问题。

## F. 必测负例与实施限制

至少保留：完整自己的children对照；故意把candidate children换成baseline/optimal；漏一个合法action；改一次cash/entry/reset carry；把reference clock代cash；合法p而critic越K；负gap；相同feature/mask却不同输出；目标字段混入输入；停止值误差未计入13/5常数。预期失败不能在全档验证前当作正常成功记录。

下一阶段若训练W/encoder/decoder，必须为每个候选重做真实forward、目标release、law/codec/current-parent和原acceptance；不能复用本阶段固定W图。连续份额控制、随机action law、全818图、硬codec/IEEE或primitive-VJP资格均为独立扩展，不能塞入首包的actual声明。
