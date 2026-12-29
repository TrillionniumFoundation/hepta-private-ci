# 已完成 MM4 一步监督训练的独立源码与保存原件审阅

## 1. 结论及本次边界

审阅对象是提交 `244c2da2662999fea7808e928ff2523a9a0a8a51` 中的 `supervised_joint_once_20261227_9325`，不是本代理尚未冻结的同类草稿。该实际训练已覆盖“真实 B2 shared 起点、实际开发监督终端、完整新 11 块递归反向、一次固定更新、重新生成硬输出及评分”这一关键链路。本代理的重复训练草稿已暂停，未执行，不能与外部实际合并次数。

在已读源码和本地原件范围内，未发现使该次成功训练无效的确定数学或接线阻断。两个必须保留的结论是：

1. 实际硬输出有改善，且不只是 critic 改变了路由。保存的精确质量表中，48 个完整 bundle 有 44 个 joint gross 严格提高、4 个相等；三个数值模态各 32 个 payload 改变且质量提高。全部硬文本前后不变。
2. 此实际没有独立训练 Direct。它报告的是更新前后**同一 shared owner 的 16 个静态组合**。更新后动态外部 CE 仍低于同权重最佳静态 CE，差为 `−0.013176494355614299`。不能据此宣称联合递归训练优于独立 Direct，也不能将 best-static 后验诊断当作部署选择器。

本审阅读取源和已保存返回，不调用候选、模型、native、codec、FD、目标源或 Git/H。两个本地小程序只核保存原件：主核验有 1,040 项原件/字段/算术断言；B2 起点对照有 41 项保存值断言。它们不是新科学实验、不是重新求梯度，也不增加原 16 次 terminal FD 的计数。

完整 287,466,778 B 原科学档不在当前 review 小包内。本审阅独立核完 **942,634 B / 38 成员 review ZIP** 的完整 SHA、成员 SHA、解压 EOF/CRC 与本地原字；对完整大档的 24,067 成员、16,924 CAS、7,113 逻辑记录和 263 个 typed 图，继承并审查现有独立 reader 的源码与真实结果，未冒称亲自再次读取整个大档。当前小包没有原 Hepta normal 的 REQUEST/START/STATUS/两流原文；科学目录内的 `STATUS.json` 是程序自记状态。父代理若需完整 normal 控制链，应补既有 job 的只读控制原件，不重跑科学。

## 2. 原始来源和复用关系

| 对象 | 原件身份与含义 |
|---|---|
| 新 14 件源 manifest | 1,827 B，`307410482f8a8c8e68383bef110cfd0fd4884e57f74b0d8a898afb0665180a7a` |
| 实际科学 job | `1a2b8b1034e-49c7-7f0`；程序记录 exit-success，wall `169.4182865638286 s` |
| 独立只读 job | `1a2b8ba7b77-49c7-8bc`，完整原档验收结果随 review 包保存 |
| 完整原科学档 | 287,466,778 B，`694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a`，ROG 原路径由 PUBLICATION_MANIFEST 保存 |
| 本次亲核 review ZIP | 942,634 B，`6155cd5f575a9a755adf666c172f176dae8315f74c8a610b059151fb434e417b`，38 原件 |
| 实际 RESULT | 12,827 B，`2d8049a057567fae41aa18214989318e8bdcc8833c7ad020108a4d9c307b541b` |
| 原 B2 source | manifest `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`，不改原 fee/physics/codec |
| SSE 终端 | `bebda1936a1dca786368a60c256cc8d72ca3a205d96d22edee346e169634c8ff`，与已资格的 SSE v3 完全同字 |
| 完整 live reverse | `9f2d809d290b27c56aeee257cffdec89caa6c277f3fb63988273a65d0826f625`，与先前 MM4 实际资格同字 |
| 原完整 58 数组 checkpoint | 7,039,982 B，`558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7` |

起点选的是原 B2 已训练的 **shared** actuator/critic，分别为 `815be7fe…` 与 `c4f04109…`；不是零初始化，也不是旧 target-free 向量资格的 probe owner。`saved_checkpoint.py` 读取原 58 数组，逐字核旧 23 块、kernel 和三个阶段 owner，最后明确返回 shared。新 11 块 `NEW11_BEFORE.npz` 是这一 shared 起点的完整原字。

独立 B2 对照确认：before 的 global NDU、external CE、16 个静态 CE、两行五个 action-value F64 词、两行局部 NDU/CE、两个 packet、静态 mask15 的精确四模态质量与 joint gross 均对应旧 B2 shared 原结果。新 `target_law_identity` 可能因新 source/描述绑定而变化，不能以 digest 字符串相同替代内容证明；源中对目标 descriptor/payload 的历史长度/SHA、原 corruption/visible 关系的核验及保存硬质量对照支持本次同一已曝光开发目标的复用。

## 3. 被优化的目标究竟是什么

本次没有把原硬编辑距离、整数舍入或 hard minimum 变成可微函数。它定义并保持一个新的、明确的平滑监督终端，同时另行用原硬目标评分。

每行使用 before-update static15 的真实连续输出和硬文本作固定参考。原 input-only 缺失位置的前四个 ASCII 字节槽，经过既有有限 Levenshtein DP 产生四个合法标签；两个 DP 的完整返回和监督绑定先保全。之后所有路径、before/after 共用同一组标签，不在更新后重新对齐。数值监督使用原三模态完整缺失几何及对应目标 codes，分母保留完整输出长度 3072、16000、12288。

令四模态平滑质量为 \(q_m\)。文本项是四个冻结标签的 softmax 概率均值；数值项为连续 code map 的归一化 SSE，目标值、尺度、偏移和缺失索引固定。联合终端为

\[
\widetilde G(q)=\frac18\sum_{m=0}^3q_m
-\frac{\tau}{2}\log\!\left(\frac14\sum_{m=0}^3e^{-q_m/\tau}\right),\qquad\tau=1/32.
\]

这是原 mean/2 + min/2 的平滑替代。文本标签概率不是编辑距离梯度，normalized softmin 也不是 hard min 的全局梯度。冻结 terminal definition 包含 actual packet、baseline output、alignment rule、canonical decoded development target 和 source 身份，before/after 的全部终端调用核对同一 definition identity。

固定平滑终端通过实际 MM4 live graph 的 terminal → C0 → action CE → context CE 反向传播。C0 保留原负风险号

\[
(1+\rho)y+\kappa y^3=m-A\tanh^2 Z,
\]

原 eta=4 的负指数收益 CE、同一 raw log words 语义及原费用位置不改。训练梯度是该**连续表达式在保存 F64 点的实现梯度**；不是 IEEE 舍入映射的导数，也不是整个硬 codec 目标的真导数。实际更新后原硬目标另行生成和评分，因而硬收益的观察不依赖把这个 proxy 冒充原硬目标。

新实际对齐后还进行了 16 个 terminal-only 中心差分检查，覆盖两行四模态、两步长，共 34 次终端 evaluate，最大误差 `3.036753113512189e−13`。这不是新 17 点完整物理资格；此次 full native/physical VJP 的来源是同字已资格的 live adapter，不能把 16 个终端 FD 写成原始 11 参数块的逐坐标实测认证。

## 4. 偏好是否改变：需要输入依赖证明

仅固定旧 23 块不足以在任意训练下保证 \(\rho,\kappa,A\) 固定。此次代码的具体依赖结构给出更窄且有效的结论。

`modal_execution.prepare_root` 按

\[
s_0=\operatorname{initial}(\theta_{\rm old},
\operatorname{input}(\theta_{\rm old},\mathrm{embedding},\mathrm{missing}),
\mathrm{embedding},\mathrm{missing})
\]

构造 root；新 actuator/critic 参数不进入这个数值表达式。传入 `initial.forward` 的新 source identity 只参与 tape/identity 封装，源码数值分支未据此播种或改变 state。`common_static` 复用 root state/readout；新 drive 只进入之后各模态 paid branch 的 `encoded + offset` 及 16 tick rollout。

硬目标 `modal_finite_objective.evaluate_row` 与平滑目标 `mm4_live_reverse.forward` 都把 **root.state** 送入 C0，而不是把更新后的 paid terminal state 送入偏好映射。`modal_native_adapter.forward` 从 root 的前 8 个 boundary words 得到 features，再用固定原 `coefficients_from_features` 得到三系数。因此，保持实际输入 embedding/missing、旧 23 块和 kernel 不变、且仅更新新 11 块时，这个 root-only profile 的 \(\psi(s_0)\) 不随该次更新改变。

原公共输入只加载一次，`owned` 输入和 packet 被两个 endpoint 共用；`saved_checkpoint.require_frozen` 在反向后、proposal 后和最终前核原 23 块及 kernel 原字。新 11 块不包含 encoder/input/initial/body/readout/原 preference 权重，也不包含 eta、soft-policy inverse temperature 或 terminal tau。event law 由同一 root features 和固定旧 actor/kernel 产生。保存的 32 个 LINEARIZE wire 按 hard-before、smooth-before、hard-after、smooth-after 分成四组，每组 8 个；本审阅逐字确认四组对应的 **raw weights 与 increments 前四词一致**。

所以此实际不是通过降低 rho/kappa/A 或放松费用获得收益；它仍使用原状态效用函数 \(\psi\)，恰因这次 root 状态固定而保持相同系数。不能把这一结论扩为“固定旧偏好权重就能在训练 encoder/initial 时保持偏好”。若未来更新旧 input/embedding/initial，必须另列固定 \(\psi\) 与固定外生 preference 的两个问题。

证据范围必须同时保留：review 小包的 wire 导出不包含局部 C0 coefficients/full root state；完整 typed 原档保存这些记录，但本审阅未重新读整个大档。当前“偏好固定”是已审执行依赖与 freeze guard 的结论，外加实际 event-law words 的独立核同；不是谎称已从小包独立比对所有 post root/系数词。原独立 reader 也明确 `all_post_old23_words_independently_reconstructed=false`。若要完成纯原字证明，只需从原大档只读导出两个端点的对应 root-state/coeff conditioning 摘要，无须再执行模型或 native。

## 5. 更新链与真实计量

新 11 块依次是 T/I/A/V 各 weight、bias，以及 modal_drive、critic_weight、critic_bias，共 16,255 个词。实际梯度同时包括 terminal value 路与 critic policy 路。原参数的伴随也可在 live reverse 中计算，但不被此次 proposal 更新；`full_state` 已含 preference chain，未再将 diagnostic coefficient bars 重加一次。

每块方向为 \(d_b=g_b/\max|g_b|\)，零梯度块取零；更新为 \(w_b^+=\operatorname{clip}(w_b+d_b/16)\)。modal_drive 的 box 是 ±16，其他十块是 ±4。本次所有 16,255 个参数词改变，0 clip。本审阅从四个保存 NPZ 以标准库读取 NPY/F64 原字，逐词重核 normalization、一步乘加、box 和最终 after 原字，并对保存 \(g_b,d_b\) 计算精确有理内积。它不是新反向传播，也不是“原始梯度固定学习率 1/16”；不同块有效学习率取决于各自梯度最大值。

| 工作 | 原实际计数及边界 |
|---|---|
| 完整 N2 hard endpoint | 2 个，before 和 after；每个 1491 named calls |
| paid physical frames / tick | 每 endpoint 2 行 × 4 模态 × 2 sign =16 frames；两端共32 frames、512 ticks |
| 硬输出 | 两端96 bundles、384 modal payloads；192 before/after 对 |
| 原 native | hard 两端16 LINEARIZE + smooth 两端16 LINEARIZE；一次完整反向8 VJP；HELLO/QUIT各1，共42 wire pairs、32 fresh contexts |
| 平滑终端 | 34 个 actual-binding terminal qualification evaluate + 36 个两端 live evaluate =70 |
| 原 codec decode | output768 + existing public8 + target8 =784；不等于768，也不等于0 input decode |
| 目标读取 | 两 descriptor、八 payload、八 decode；此作业先 baseline192 封存，再一次读取已曝光开发目标，after 使用 cache |
| 优化 | 1 步、1 candidate、0 step search、0自动采用；没有额外物理 FD 图 |
| foundation encoder | 0 新 forward、0 权重更新；不是重新编码七个前瞻视频 |

wall `169.4182865638286 s`、峰值 RSS `500648 KiB` 是该实际记录，不是未来资源保证。离线完整枚举/保存成本与费用函数对一条控制路径的规范成本不同，不能把32 native/384 payload工作缩写成一次线上采样的耗时。

## 6. 硬输出和控制结果

| 指标 | before | after | 差值 |
|---|---:|---:|---:|
| 平滑递归 NDU | 0.3775960186706202 | 0.38320396641208937 | +0.005607947741469166 |
| 原硬终端递归 NDU | 0.7401673022938778 | 0.7469696068324795 | +0.0068023045386016445 |
| 原硬外部联合 CE | 0.8021760374608686 | 0.8044550327155113 | +0.0022789952546427017 |
| 同 owner 最佳静态 CE | 0.8164151459538317 | 0.8176315270711256 | +0.0012163811172939 |
| 动态 external CE − 静态 CE | −0.01423910849296306 | −0.013176494355614299 | 仍为负 |
| 递归 NDU − 静态 CE | −0.07624784365995385 | −0.07066192023864615 | 与上一行不同目标，不能混写 |

对每一个保存 bundle，本审阅用已有 `per_modality_exact` 分数重核 `sum(q)/8 + min(q)/2`，没有重新执行 codec 或目标评分函数。结果如下。

| 模态 | payload 改变 | 质量提高 | 质量不变 | 质量下降 |
|---|---:|---:|---:|---:|
| 文本 | 0 | 0 | 48 | 0 |
| 图像 | 32 | 32 | 16 | 0 |
| 音频 | 32 | 32 | 16 | 0 |
| 视频 | 32 | 32 | 16 | 0 |

48 个 joint 中44个提高、4个不变；所有 eight static0 payload原字相同。因而数值生成器确有实际效果；但不能声称语言质量提高，也不能从一个点的成功推断全局单调训练规律。原硬质量来自现有独立 reader 对完整保留 decoded words 的 384 次精确重算；本审阅使用其已导出的精确质量表并核对相同原件。

最佳静态 mask 从9变11。这是开发集 posthoc诊断：新 shared 权重的图像改进使相应组合更有利；不是对未知输入免费观察全部 target payoff 后路由。

两行 before 和 after 的保存 action Q 都以 Stop 为严格最大。Stop policy 概率由约 `(0.25625, 0.25581)` 增至 `(0.32154, 0.32055)`，仍有大量质量分配给较差 continuation。这提示当前控制菜单/soft routing 仍有结构和策略缺口；它不是采用 oracle Stop 的授权。此次同时更新 generator、drive、critic，不能把总体 gain 拆成某一块的因果贡献。固定 policy 的单调/收缩定理也不能直接覆盖 policy 随共享参数更新的全映射。

## 7. Direct 缺口和最小下一步

本实际调用 `saved_checkpoint.load(...shared...)` 一次，完整 joint backward 一次，propose 一次。源码没有独立 Direct 目标/反向/更新，也没有 Direct-after NPZ。旧 B2 曾有自己的 Direct 参数与旧 surrogate，但其起点、终端、训练目标不同；不能拿它追认此次 Direct。`HARD_AFTER.constant_static_values` 全部使用已更新 shared generator，最多是“若立即输出这些同权重组合”的强静态诊断。

因此下一实际不应重复 shared 一步或17点资格。最小尚缺的公平比较是一个独立 Direct 臂：

1. 从现成 `NEW11_BEFORE.npz` 与同一原58数组/base/kernel/input恢复。不能从 after 权重、零初始化或旧 B2 Direct owner起步；保持旧实际 shared 更新和所有结果不变。
2. 复用已冻结的 actual terminal definition、两个目标绑定和 before 输入；不得重新 DP、重新选标签或窥探七视频 target。使用已保全 decoded target原件时须完整绑定其来源，明确属于开发监督。
3. 预先定义 Direct 优化目标，例如同一根部 all-four mask15 的 smooth terminal，经同 eta 的 N2 context CE 再扣原静态 fee。所有四个生成模块同时生效，八个 generator 参数块有真实路径；modal_drive和critic不被Direct计算消费，应冻结并明确零梯度，不能为了声称“11块都活动”加入无关工作。相同可用容量和实际活跃容量要分别报告。
4. 独立求它自己的完整 generator梯度；使用同一逐块最大绝对值归一化、step1/16、box、一次 candidate、无搜索。不得共享 shared 的梯度、方向或 after 权重。已有 before 静态原件可在严格同一来源下复用，不必重新跑 shared native。
5. 用 Direct-after 权重重新 forward并序列化其16个同价静态组合，保存完整32 bundles/128 payloads及原硬评分；单独记录真实调用/CPU/内存/输出量。相同训练预算是上限与监督机会匹配，不要求补做无用native来人为凑数；Direct为0 continuation/native的优势须保留。
6. 报告 Direct自己的fixed objective、hard CE、静态表和参数原字，并与已完成shared比较。开发集最优mask可继续标posthoc；任何前瞻部署mask/visible policy必须在目标释放前另行冻结。任何负增益、全零梯度或候选拒绝都应保留，不能再选step追正。

这仍不能证明独立Direct全局最优，更不能证明共享NN训练的全局最优。此处只定位能够补上实际方法比较的最小一臂；没有执行或授权该新臂。

## 8. 尚需保留的证据范围

* 原 normal 完整控制原件当前未在38成员选取包中。现有程序状态、wire终态、源封存和独立读回支持计算结果；端到端host admission仍应由父代理按原job补核，而非新启动。
* post旧23数组和root preference系数的全字独立投影不在小包。源freeze guard与确定依赖证明已经充分解释为何本次不会通过改变偏好获利；若正式声明逐词验证，应从原大档只读提取，不从公开小数重造。
* 16个新terminal FD是局部终端资格；完整reverse沿用已有同字向量资格和链式证明。此次没有把actual全参数图再做17点FD，也没有必要为重复计数重跑。
* 所有阶段限于已曝光P18_08/P31_06开发数据；baseline不是对历史开发监督盲测。没有接触新七视频的目标，不能输出未见泛化结论。
* 固定 fee/price并非硬件time校准；raw action/context log mass仍是原机器词语义。保存F64增益不自动构成整个图的严格实数或IEEE区间证书。

原件、读列表、精确SHA以及本次实际保存值核算分别见同目录 `READ_LIST.json`、`SAVED_EVIDENCE_READBACK.json`、`PRIOR_SAVED_VALUE_COMPARISON.json` 和 `HANDOFF.json`。旧实际、旧草稿、旧资格均未改动。
