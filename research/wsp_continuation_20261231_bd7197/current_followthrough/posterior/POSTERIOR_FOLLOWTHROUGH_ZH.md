# Posterior R4 后续核验：已有真实终态，开放项转为动态质量约束

## 结论与本次工作的边界

**当前主线的 `posterior_validation_20261230_r4` 已完成一次真实新观察数据验证，不能再列为 source-only，也不应再派发同一面板。两份固定候选的执行和数值检查成功，但有限任务质量门均拒绝，未采用生产字段。** 本次核验读取主线固定提交 `ec32807cbe5e5410f1e1dade0e5117c2612612c4`，结束前再次读取 main，仍为这一提交。[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/RESULTS_ZH.md)

这是对其他研究工作已产生结果的独立后续核验，不是本轮新增科学实验。我们另外执行了标准库脚本，对获取的字段字节、原执行身份、固定协议摘要和保存汇总的精确有理数门槛做一致性检查；没有执行模型、生成器、posterior 过滤、原参考 checker、LP、BP、校准或新候选选择。新增材料全部在独立 `posterior_followthrough/` 目录；不修改先前已发布的 43 文件，也不覆盖其固定 `014bd327fe8df5fcff06cce6970ba37529949e21` 时点结论。

这里的对象是合成序列任务中的 HCSN / EWMA 状态读出：旧 24 个特征加 12-HMM 的 24 个联合 posterior 坐标，组成 48 维输入、两行 F32 字段。它不是本轮另一个 `CURRENT.original_ndu.pt` 多模态重建模型的 speech decoder，也不是 Pocket4 上 Laya/E6 的生产交易权重。此次成功执行不等价于完整 NDU、交易收益、生产 owner 采纳或全原生 HIA 推理闭环已经验证。

## 1. 原始身份链已经闭合到执行终态

| 层次 | 固定身份 / 已观察结果 |
|---|---|
| 48 维字段冻结 | `0a388cfbdf00ccbcd9adc0450d42b63611de8180` |
| 验证科学源码冻结 | `93a45fc0561cd4c958dfc37cf56e2a69123aa64d` |
| 原结果包提交 | `c5623ed32d7597f9e06e07064596ab5c579cc114` |
| 本次读取的当前主线 | `ec32807cbe5e5410f1e1dade0e5117c2612612c4` |
| 原 provider request | `hcsn-posterior-validation-93a45fc0-20261231-rog-v1` |
| 原 HeptaRuntime durable job | `1a2cb8022c7-13a23-3233` |
| 包装器 execution ID | `9eb83f32-786c-4adf-be1f-1c0b713b4655` |
| 主科学 execution ID | `d6dba7cb-66e1-4306-81a6-1ceac0d58249` |
| 独立 checker execution ID | `ed1a90b1-e9f7-40e8-ae85-7f1946b60e55` |

本次通过 HeptaRuntime `h_process_status` 独立读取原 job，返回 `succeeded`、exit 0、`output_complete=true`、`output_durable=true`、`terminal_publication_confirmed=true`，未超时、无自动重试。stdout 共 4256 字节、stderr 0 字节；另读取其完整 stdout，归档 SHA 与发布摘要相符。这是执行终态的确认，不是把进程 exit 0 当作质量成功。[原执行身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/results/EXECUTION_IDENTITY.json)；本次直接读回见 [RUNTIME_STATUS.json](evidence/RUNTIME_STATUS.json)、[RUNTIME_STDOUT.json](evidence/RUNTIME_STDOUT.json)。

原执行先完成云端可用性检查，实际科学运行采用获准的 HeptaRuntime ROG CPU fallback。原记录为 Python 3.14.4、NumPy 2.3.5；一次科学提交、零科学重派；主运行、冷消费和 checker 都 exit 0。应用预算为 1 CPU、1 GiB，包装器 64 MiB 与唯一活动 worker 960 MiB 分配；主程序及冷消费共享 240 秒，checker 120 秒，科学总计 360 秒，外部监督 420 秒。实际科学总计 84.5249247259926 秒，包含准备的原包装记录为 84.92024380000657 秒；应用 RSS 上界记录为 98,795,520 字节。不能把这些混合面板耗时写成 HCSN 对 EWMA 的独立速度优势。[原协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md)、[原执行身份](evidence/EXECUTION_IDENTITY.json)

主程序与冷消费合计真实核心调用 252,034 次，浮点 bank 更新 122,944 次、hypothesis 更新 1,475,328 次；checker 的精确参考另计 122,880 个事件和 1,474,560 个 hypothesis 更新。checker 对同一 1536 条数据的确定性重构不增加独立样本量。这些是既有执行账，不是本次后续核验新增计算。[原独立检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)

完整科学 ZIP 为 1,566,730 字节，SHA256：

`72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c`

本次没有重新下载并重验完整 ZIP、1536 条原始轨迹或重跑原独立 checker。我们保存了主线已发布的结果摘要、独立资格文件和事后逐例分解 JSON，并独立检查它们与原 job stdout 的身份一致性。范围限制写入 [SOURCE_INDEX.json](SOURCE_INDEX.json) 与 [READ_ONLY_AUDIT.json](READ_ONLY_AUDIT.json)，不把元数据一致性冒称全部原始科学结果的第二次复现。

## 2. 固定字段与门槛：成功训练可达性不等于新数据质量

四个 parent / candidate 数组全是有限 `(2,48)`、little-endian F32，payload 各 384 字节，整 NPZ 2606 字节。本次从固定字段提交取回 NPZ，并以标准库解析 NPY 头和 96 个 F32 元素，验证有限性、两输出行中心化、parent 新增 q 权重为零、candidate 的 q 对系数反对称及已发布系数的一致性。[冻结字段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a388cfbdf00ccbcd9adc0450d42b63611de8180/tools/hcsn/task_margin_edit_20261230_r3/results/POSTERIOR_FIELDS_V1.npz)

| 对象 | SHA256 |
|---|---|
| 完整 NPZ | `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade` |
| HCSN candidate 384 字节数组 payload | `d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd` |
| EWMA candidate 384 字节数组 payload | `0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7` |

原协议固定两个静态族各至少 +5 pp，四个动态族各至少 −2 pp；必须逐族全过，平均收益不能补偿动态回退。每族 128 个独立 seed 对、256 条镜像 episode，总计 768 对、1536 条。六个任务族已知，只有观察数据是新数据；不能称为未知任务泛化。[冻结协议](evidence/PROTOCOL_ZH.md)

下表为既有验证结果，本次以 repair / regression 整数重新计算每个精确分数和准入门：

| 家族 | HCSN parent → candidate，准确率 % | HCSN Δ pp；修复/回退 | EWMA parent → candidate，准确率 % | EWMA Δ pp；修复/回退 | 门槛 |
|---|---:|---:|---:|---:|---|
| static_iid | 79.68750 → 88.28125 | +8.59375；22/0 | 79.68750 → 88.28125 | +8.59375；22/0 | 两者通过 +5 pp |
| markov_iid | 82.81250 → 82.03125 | −0.78125；4/6 | 82.81250 → 82.03125 | −0.78125；4/6 | 两者通过 −2 pp |
| forced_iid | 92.18750 → 91.40625 | −0.78125；0/2 | 92.96875 → 92.96875 | 0；2/2 | 两者通过 −2 pp |
| static_long_shift | 67.96875 → 90.62500 | +22.65625；64/6 | 72.65625 → 89.84375 | +17.18750；50/6 | 两者通过 +5 pp |
| markov_high_hazard | 76.56250 → 71.87500 | **−4.68750；4/16** | 76.56250 → 73.43750 | **−3.12500；4/12** | **两者失败** |
| double_switch | 92.18750 → 92.18750 | 0；0/0 | 92.18750 → 92.18750 | 0；0/0 | 两者通过 −2 pp |

六族等权均值分别提高 4.16667 pp、3.64583 pp，仍不能采纳。unknown_bayes 在 high-hazard 相对 parent 也有 12 次修复、20 次回退，净 −3.125 pp；直接替换成它仍不满足原门。两候选在六族中都没有超过对应 unknown_bayes 准确率，EWMA 在 high-hazard 仅相等。[SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)、[事后记录](evidence/POSTHOC_RECORDS_ZH.md)

## 3. 已关闭的是“未运行”和“是否数值失真”，未关闭的是任务保持

原独立 checker 的 mechanical checks 通过，q 最大误差上界为 `1.9027058504279563e-15`，小于冻结容忍 `1e-12`；读出最大误差上界为 `7.931367091695023e-15`。精确 bank 与浮点 b 的决策差异为 0；把 q 换成理想 q 后、保留原存储旧特征的两份主候选决策均可逐条认证稳定，ambiguous 为 0。因此当前失败不能归因于该检查覆盖范围内的 q 舍入或线性读出误差。[INDEPENDENT_CHECK.json](evidence/INDEPENDENT_CHECK.json)

这个认证仍以旧状态生成出的 F64 行为条件；它没有包围全部神经状态的生成误差，也没有验证未见轨迹、递归 NDU、Reset 之后不同轨迹或生产决策。准确的资格是：

| 层次 | HCSN | EWMA |
|---|---|---|
| 原运行完成与数值 mechanical checks | 通过 | 通过 |
| 理想 q 替换的存储行决策稳定 | 通过 | 通过 |
| 逐族有限任务预算 | 失败 | 失败 |
| combined finite-panel-and-numeric | 失败 | 失败 |
| 生产字段采纳 | 否 | 否 |

统计结论也不能扩大：原协议以 seed 对为独立单位，单比较 Hoeffding 95% 半宽约 24.0081 pp，12 项同时区间半宽约 31.0589 pp。该设计足以给出有限面板的确定拒绝，不足以证明总体 −2 pp 非劣性，也不足以仅凭点估计断言总体显著退化。原 paired bootstrap 为描述性区间。本次只核对已冻结公式和算术，不新增显著性筛选。

## 4. 最新逐例归因明确了应修改什么，仍没有证明修改必然有效

当前 main 还包含已经执行的零模型事后分析，源 `posthoc_records.py` SHA256 为 `eb3e8fb845400137fbd5f8bf5b614d9e0decdac56b5eeb66d0e3ca0b23ce08fe`，execution ID `6d6d7127-9c6a-40ac-8cdf-72bec8acb83a`，job `1a2cb92202e-13a23-343e`。原分析只读固定的验证、旧 TRAIN 和字段拟合 ZIP，做保存记录算术；本次直接阅读其结果，未重复执行这个分析。[固定主线事后报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec32807cbe5e5410f1e1dade0e5117c2612612c4/tools/hcsn/posterior_validation_20261230_r4/POSTHOC_RECORDS_ZH.md)

**高 hazard 新回退有两个权重级机制。** HCSN 的 16 条回退中，14 条改后旧特征部分仍为正确正边际，加 q 后翻错；另外 2 条旧特征读出自身已经翻错，q 的小幅正贡献不足以挽回。EWMA 的 12 条原回退全部是旧特征部分仍正确，加 q 后翻错。EWMA 的 12 条回退是 HCSN 16 条的子集，均为新验证 seed；它们不是旧 TRAIN 中 b-alone 的 16 条失败。

实际字段的 q 部分可写为：

- HCSN：`0.2367231101 d0 − 0.5342134237 d2 − 0.2492810190 d7`；
- EWMA：`0.2563112676 d0 − 0.6755999327 d2 − 0.1898431629 d7`。

其中 `d_j=q_{j,+}−q_{j,−}`，d0 对应 (p=.6,h=0)，d2 对应 (.6,.1)，d7 对应 (.75,.3)。这些负系数不是自行构成“错误权重”的定理，但保存行上的 Fraction 分解展示了实际符号跨越。HCSN 同时改动了旧状态系数，包括 `−67.1275177002 u0³` 项；有些错误不能通过单纯删 q 修复。本次 NPZ 解析另外确认 q 系数与事后记录相符，不把它扩大为新的因果重放。[实际系数及逐例分解](evidence/POSTHOC_RECORDS.json)

**直接清空 belief 不是已经合格的修复。** 高 hazard 上，reset_belief 救回 HCSN 14/16 条和 EWMA 12/12 条原回退，但各新增 2 条其他 parent 回退，并丢掉原候选的 4 条修复；所以相对完整 candidate 的修复/回退是 14/6、12/6，不能只报救回数量。它还大幅削弱静态改善，不能在看完结果后把消融替换成“事前冻结模型”。同样，erase_both 的 q-only 学习读出很差，不意味着 q 无信息：同一 q 的 unknown_bayes 读出有不同表现。问题落在当前学到的组合及其适用分布上。

**旧 TRAIN 的 16 条 b-alone 失败是另一类约束冲突。** 全部为相对所要求符号的反向，没有“符号正确但 margin 太小”的行；14 条 b 对真实标签也错，2 条 b 对真实标签正确，却被保留错误 parent 符号的约束阻止。因此既不能把失败全部解释为旧知识保护不合理，也不能用放大同一 b 或降低数值误差来解决全部问题。无偏置标量 `κb` 对同一 354 个正 margin 约束不可能全满足：κ>0 留下 16 个反向符号，κ<0 反转其余 338 个正边际，κ=0 无正边际。该小结论不推广到一般非线性读出或任意额外状态。

## 5. 对继续执行与停止规则的影响

本阶段应停止重复原面板，并保持两份 candidate 拒绝状态。重新申请 Colab/Kaggle、重跑同一 1536 条、增加精确 posterior 计算精度或延长无条件训练，都不能产生当前缺失的独立泛化证据。主线已有一次完整运行和数值认证，已有失败保留；本次没有资源不足导致的未完成科学步骤。

真正可推进的下一单位，是先把“原状态权重受损”与“posterior 读出方向倒转”从优化自由度里拆开。当前主线已提出一个尚未执行的新合同：冻结 parent 的旧 24 权重，只增加 12 个非负 posterior residual 系数，分别对 HCSN/EWMA 求一次受限 LP；继续使用原 354 条、μ、1.1 缓冲、原 q RMS 和预算 4，首次诊断保留已知错误旧符号约束，不在失败后临时删行。它只需检验这个较窄可达性问题，避免继续搜索整套状态或反复 BP。[尚未执行的后继设计](evidence/POSTHOC_RECORDS_ZH.md)

这项新设计还需要自己的源码冻结、资格边界与结果留存。当前“零 LP 的独立验证”任务并不包含生成新字段；本次没有运行上述 LP、没有伪造成功或 infeasible 证书。具体继续/停止判据应为：

1. 若受限子空间没有可认证解，保留求解状态与证据；浮点 infeasible 不自动升级为数学不可行，受限失败也不否定原 48 维 TRAIN 成功。是否另换状态表示须由可达性证据决定。
2. 若有解，必须对实际写回 F32 的两列 q 运算、原 margin、预算和舍入做独立精确检查；不要先把 q 两列相减再舍入，偷换原执行式。
3. TRAIN 通过只授权进入一个新的、事前冻结的新数据验证，不授权生产采纳。当前面板已经公开，不能再次称为独立留出；下一协议必须预先纳入 high-hazard 覆盖、unknown_bayes/known_process_bayes 和同资源 EWMA，并确定统计目标及预算。
4. 若目标改为真实正确率而非逐项保留旧输出，必须事先明确错误 parent 的处理规则和各族保持要求，不能在看到结果后删掉冲突行。
5. 即使新候选以后通过有限面板，也需要任务对应的完整价值验证及 owner 采纳/回滚链。这个合成任务结果不能代替 HeptaTrader 的全 NDU 风险收益或将 Python 组织层称为全 HIA。

这把剩余开放项从“找计算资源运行一个未执行面板”改为“确定不会损害已正确状态的编辑合同，并在新数据中证明其任务收益”。它是避免反复训练的可检验停止规则，不是以平均准确率或单项消融改善宣布完成。

## 6. 本次新增可审查交付

- [SOURCE_INDEX.json](SOURCE_INDEX.json)：固定 Git SHA、来源路径、Git blob ID、原 job 身份以及本次覆盖范围。
- [READ_ONLY_AUDIT.json](READ_ONLY_AUDIT.json)：独立字节/摘要/计数/精确门槛一致性核验，`read_only_audit_pass=true`；两原候选 `combined=false` 原样保持。
- [review_saved_evidence.py](review_saved_evidence.py)：可重复的标准库核验入口，只消费保存证据，不 import 原项目科学模块。
- [evidence/](evidence/)：原协议、contract、实际结果、执行身份、独立 checker、事后记录、取回字段与本次直接读回的 durable receipt。原大 ZIP 仍引用其发布身份，没有宣称第二次完整下载或轨迹重放。

本次核验命令：

```sh
python3 -B review_saved_evidence.py
```

结果的含义严格是“保存证据与原始身份、字段和有限门槛算术一致”，不是“被拒绝的模型已被修复”。原科学结论由其固定协议与已归档运行决定，本次新增工作只把已执行事实与下一项质量阻塞准确连接起来。
