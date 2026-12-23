# 固定生成器上的可见状态 continuation：V1/V2 结果与 HIA 实际接入

日期：2026-12-23，America/New_York。

**本轮的有限正结果已得到同一 benchmark 未用官方分区的确认：全部 3823 个新图像、三份冻结生成器、原质量函数、原 MAC 价格和免控制器费用的静态 T 下，V2 的有限律期望净效用差为 +0.007130631，图像行配对 bootstrap 95% 区间为 [+0.006478274, +0.007825993]。** 没有按新结果重训、选择 head、路线、fallback 或子集；独立算术和明确同源的生成回放核验已通过其记录的数值 profile。开发 cohort 的 V2 差值为 +0.007171170；原 joint、V1 及原实际抽样的 **−0.0005070371** 负差均保留。[确认独立核验](evidence/confirmation/independent_audit/summary.json)。

HIA 已真实控制 1080 条旧 V2 路径的逐步生成，全部离散结果与原路径一致。原确认实现的动态墙钟总时间反而高于静态，不能把 MAC 减少称为速度提高；新的匹配性能实验与确认效果分别报告。以上均不等于四模态大模型、一般递归 NDU 联合训练或端到端加速已经完成。本文报告结果、诊断和证据边界；完整数学框架见 [FRAMEWORK_ZH.md](FRAMEWORK_ZH.md)，主线与历史研究审计见 [AUDIT_ZH.md](AUDIT_ZH.md)。

## 1. 实验问题、状态与固定目标

本轮研究对象是现有 joint-digits 模型：输入为带噪声、缺失像素及 mask 的 128 维观察；encoder 为 128→32→16，输出一个数字 token 与一张 8×8 灰度图。根节点先采样 draft token，控制器再根据公开的隐藏状态、当前 token、当前图像及可选的当前文本概率，决定停止或执行文本/图像精修。每种 refiner 最多一次，五条路线是 STOP、T、TI、I、IT。

这是图像观察到数字 token/图像的双输出任务。token 不是自然语言段落，图像也不是自然场景生成；当前结果没有检验语音或视频。原归档有 1078 个训练图像、359 个 validation 图像和 360 个 test 图像，三个固定 generator seed 为 1103、2207、3301。V1/V2 使用同一批冻结 joint checkpoint；本轮只拟合 continuation heads，没有更新 encoder、生成 head 或 refiner。[模型与数值核验](evidence/audit/numpy_replay_identity.json)、[V2 独立分析](evidence/v2/analysis_summary.json)。

设 clean target 为 $y$，生成图像为 $\hat y$，真实数字为 $\ell$，生成 token 为 $t$。原质量和费用保持为：

$$
w_j=1+3y_j,\qquad
\operatorname{MSE}_w(\hat y,y)
=\frac{\sum_{j=1}^{64}w_j(\hat y_j-y_j)^2}{\sum_{j=1}^{64}w_j},
$$

$$
G=\mathbf 1[t=\ell]\bigl(1-\operatorname{MSE}_w(\hat y,y)\bigr),
\qquad
J=\mathbb E[G]-\lambda\mathbb E[C],\qquad
\lambda=5\times10^{-6}\ \text{每 MAC}.
$$

数字 token 错误时，图像改善不产生这个 $G$ 的收益。因此 $G$ 是明确的联合任务标量，却没有为每个模态分别设硬质量下限。本文同时报告 accuracy、pixel error、联合质量、MAC 和净效用，避免只报一个标量。

硬预算为 18000 MAC。这里的 MAC 是已登记 dense Linear 运算量；非线性、采样、索引、访存、合法性检查、FFI、I/O 和硬件执行成本没有被证明为零。固定价格 $\lambda$ 不是 GPU 墙钟价格或完整经济成本，也不是任意偏好形成模型。这个实验属于有限、固定目标的受控生成子问题，并未执行一般递归 NDU 或全参数联合训练。[协议](PROTOCOL.json)、[方法](METHOD.md)。

| 成本项 | 登记 MAC |
| --- | ---: |
| encoder 与初始两个输出 | 5792 |
| 一次 T 精修 | 3200 |
| 一次 I 精修 | 4928 |
| width100 根控制头 | 200 |
| width100 子控制头，包括选择 STOP | 100 |
| 静态 T，总成本，无控制头 | 8992 |
| 动态 STOP，总成本 | 5992 |
| 动态 T / I，总成本 | 9292 / 11020 |
| 动态 TI / IT，总成本 | 14220 |

root 若继续，预算检查还预留未来 child 头的 100 MAC。静态路线由旧 validation 选择，不支付控制器费用；三个 seed 均选择 T。推理只执行被选中的 refiners，完整 320 叶枚举只用于离线训练目标、期望评价和诊断。[源码审阅](evidence/audit/SOURCE_REVIEW_V2.md)。

## 2. 三个阶段的结果不能合并成一条成功叙事

| 阶段 | 控制器与生成器状态 | 平均期望净效用 | 相对同 checkpoint 静态 T |
| --- | --- | ---: | ---: |
| 原 joint | 原学习出的 actor；本次读取已保存结果 | 0.565405194 | **−0.018267317** |
| V1 | 冻结 generator，additive 线性 continuation | 0.582152853 | **−0.001519666** |
| V2 | 同冻结 generator，当前 token 选择线性 bank | 0.590843688 | **+0.007171170** |

原 joint 的静态 T 均值约为 0.583672512；NumPy V1/V2 枚举得到 0.583672519。约 $7\times10^{-9}$ 的差异来自浮点实现，不是更换模型或对照。原 joint 的全部 12 个 seed×arm 冻结动态策略都输各自静态对照，免除 actor 费用后，这 12 个策略的 S−M 仍为负。[原结果分解](evidence/audit/joint_digits_failure_decomposition.json)、[V1 分析](evidence/v1/analysis_summary.json)、[V2 分析](evidence/v2/analysis_summary.json)。

V1 显著降低控制头 MAC，却仍主要执行 T；小幅额外图像精修产生的质量变化覆盖不了新增费用。其三个 validation 均选择静态 fallback。V2 使用新的 token-conditioned 表示后，三个 validation 均选择动态；这是一项后续开发结果。V2 的结构选择发生在已经查看 V1 结果之后，不能将同一组 360 图像重新称为未使用确认集。

发布和执行身份如下，详细树身份见 [PUBLICATION.json](PUBLICATION.json)：

| 对象 | 固定公开提交 / 身份 |
| --- | --- |
| 审计基准 main | `17568f4011b1947a3731dbc764689244b6ef0ac5` |
| V1 执行源码 | [9b0495cb42b13068b5ff451d719f952c32cf27d3](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9b0495cb42b13068b5ff451d719f952c32cf27d3/research/ndu_continuation_20261223) |
| V2 执行源码 | [d215b4eb4595fc53379b8e3577704c262d8c8871](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d215b4eb4595fc53379b8e3577704c262d8c8871/research/ndu_continuation_20261223) |
| 框架与确认协议发布 | [302e0cf0817206812b23a7299534d186f47fdd41](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/302e0cf0817206812b23a7299534d186f47fdd41/research/ndu_continuation_20261223) |
| V2 policy SHA-256 | `a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b` |
| V2 结果归档 SHA-256 | `3db4507fb59dd7a48503292bdcaac281e757a93df0773073defab259a190acef` |

V1、V2 均已真实在 Colab 完成、收取产物并释放；执行回执分别在 [V1](evidence/v1/public_execution_receipt.json) 与 [V2](evidence/v2/public_execution_receipt.json)。原结果没有因后续方法改进而删除或改名为成功。

后续证据也已有固定公开提交，便于在报告继续追加时复核原始版本。下列研究提交不改变本次审计的 main 基准；main 仍为 `17568f4…`。

| 已发布证据 | 不变提交 |
| --- | --- |
| V1 完整结果 | [b68a3589d038345267fd13d46f812742029fdf99](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b68a3589d038345267fd13d46f812742029fdf99/research/ndu_continuation_20261223/evidence/v1) |
| V2 完整结果 | [0eecc565edfaec2532f54b2418de8d63f732dd13](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0eecc565edfaec2532f54b2418de8d63f732dd13/research/ndu_continuation_20261223/evidence/v2) |
| 条件抽样噪声诊断 | [27b69d942e14c10cabda2c919ddf2fb3009b2371](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/27b69d942e14c10cabda2c919ddf2fb3009b2371/research/ndu_continuation_20261223) |
| HIA 控制核与机器验证 | [e728f6baa073b1369de9ecbd7280d3cee1410b80](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e728f6baa073b1369de9ecbd7280d3cee1410b80/research/ndu_continuation_20261223/hia_gate) |
| HIA 真正驱动生成 | [3e6fc3caa935bb6fb42e735860ca7cc4908ae93d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3e6fc3caa935bb6fb42e735860ca7cc4908ae93d/research/ndu_continuation_20261223/hia_gate) |
| 官方分区确认源码与 payload | [3de1a0a869b6bd33c0764e4bb5235728eaee7a37](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3de1a0a869b6bd33c0764e4bb5235728eaee7a37/research/ndu_continuation_20261223/confirmation) |
| 官方分区确认完整原始产物 | [e7a0edcd6ad6e490d33ee7dd6bb002fe669b4f94](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e7a0edcd6ad6e490d33ee7dd6bb002fe669b4f94/research/ndu_continuation_20261223/evidence/confirmation) |
| 确认独立科学核验 | [3b157ea27a6d409ad4e927c58fa6ba2b6f12dfe5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3b157ea27a6d409ad4e927c58fa6ba2b6f12dfe5/research/ndu_continuation_20261223/evidence/confirmation/independent_audit) |
| 仓库审计及确认边界 | [4210dd90aec0855dc01769f9f34d30d926bea8b6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4210dd90aec0855dc01769f9f34d30d926bea8b6/research/ndu_continuation_20261223/AUDIT_ZH.md) |

## 3. V2 改动了什么：表示、拟合与实际成本

V1 的根头读取内容特征与当前 token onehot，单个动作优势具有加性形式：

$$
\widehat A_a(x,t)=u_a(x)+v_a(t)+b_a.
$$

**交叉和反例限制的是同一个动作 $a$ 的这个优势函数。** 对两个输入与两个 token，加性模型满足对角和等于交叉和；因此不能让同一动作在两种错配上都严格超过同一阈值，同时在两种匹配上均不超过阈值。这个事实不能推广成整个双头 root 策略无法表达任何匹配模式。

例如 $x,t\in\{0,1\}$，令 $A_T=x-t-\tfrac12$、$A_I=t-x-\tfrac12$，阈值为零：匹配时两个动作都不合格；两个错配分别可以由 T、I 覆盖。该例说明双头最大值的策略类比单个加性优势函数更丰富，却不保证 T/I 在真实生成器中对这两种错配都具有所需收益。I 之后图像本身已经非线性依赖 token，也不能把根部加性前提直接推广到所有后续节点。

V2 按实际当前 token 选择一份系数：

$$
\widehat A_a(x,t)=w_{a,t}^{\mathsf T}z(x,t)+b_{a,t}.
$$

root 使用 draft token，T 后使用重新采样的 token，I 后保留原 token。该索引不读取真实 label。child/root 训练图像仍分开，根目标仍对已固定的 child 实际策略求期望，未用隐藏目标在后继节点直接取最优动作。每个 token 组按真实状态概率做组内归一后拟合；组内正则化、标准化折回部署权重、validation 选择与 seal 均记录。[方法](METHOD.md)、[六项行为测试](test_continuation.py)、[V2 独立审阅](evidence/audit/SOURCE_REVIEW_V2.md)。

| width100 控制器 | V1 | V2 |
| --- | ---: | ---: |
| 参数及偏置总数 | 404 | 4040 |
| float64 系数存储 | 3232 字节 | 32320 字节 |
| 根权重形状 | `[100,2]` | `[10,100,2]` |
| 子权重形状，每个节点 | `[100,1]` | `[10,100,1]` |
| 实际根 / child dense MAC | 200 / 100 | 200 / 100 |
| 每步执行的 bank 数 | 1 | 1，按当前 token 选择 |

所以 V2 并非同参数量对照。相同登记 MAC 也不等于相同存储、缓存、访存、拟合或完整执行成本。实测支持这一具体表示与拟合方案有效，没有通过同容量交互模型、参数数量或正则化消融，把收益唯一归因于某个单一因素。

V1 的历史机制测试为四项；V2 增至六项，并有独立 300 条强制 token 路径核对。审计已明确两版形状和测试数量，避免将 V1 描述当作当前接口。

## 4. 完整有限律的五项期望指标

下表是三个冻结 seed、同一 360 图像的均值。所谓“精确期望”指对有限终端概率律枚举求和，而不是用一次抽样估计期望；实现仍有 float32/float64 数值误差。解析 costs 末位略低于整数，是原 float32 终端总质量的微小误差，实际静态 T 每条路径确为 8992 MAC。[V1 分析](evidence/v1/analysis_summary.json)、[V2 分析](evidence/v2/analysis_summary.json)。

| 方法 | 净效用 $J$ ↑ | 联合质量 $G$ ↑ | token 正确率 ↑ | 加权像素误差 ↓ | MAC ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 免控制器费用的静态 T | 0.583672519 | 0.628632517 | 0.662560462 | 0.055197308 | 8992.000 |
| V1 width100 | 0.582152853 | 0.628932481 | 0.662560462 | 0.054756860 | 9355.926 |
| V2 width100，主结果 | **0.590843688** | **0.635472776** | **0.668611201** | **0.053826586** | **8925.818** |
| V2 width90，预定消融 | 0.588393019 | 0.634042103 | 0.666958984 | 0.053756213 | 9129.817 |

V2 width100 相对静态的净效用改善由约 +0.006840259 的联合质量改善与约 66.182 MAC 的平均节约共同组成。三个 seed 的数字 token 正确率和像素误差均朝有利方向变化；成本并非每个 seed 都降低，seed2207 的期望 MAC 为 9253.65，高于静态。

| seed | V1 相对静态差 | V2 相对静态差 | V2 期望 MAC |
| --- | ---: | ---: | ---: |
| 1103 | −0.001500732 | +0.009695354 | 8800.963 |
| 2207 | −0.001492072 | +0.004936477 | 9253.652 |
| 3301 | −0.001566194 | +0.006881679 | 8722.838 |

按图像 ID 配对重采样，每次携带三个固定 seed 的结果，V1 95% bootstrap 区间为 `[−0.0015917110, −0.0014593998]`；V2 为 `[+0.0048749138, +0.0094976293]`。统计单位是 360 个图像，不是 1080 个独立图像，也不是三次全新模型训练。这些区间描述已使用 cohort 的行重采样，未校正 V1→V2 开发过程的选择，也不代表新数据总体或 writer-cluster 泛化区间。

## 5. 实际单次抽样的负差仍然保留

V2 原运行对每个输入、每个 seed 分别实际执行一次 dynamic 和一次 static，共 2160 条路径。两种方法使用不同的已声明 SeedSequence stream，不是共同随机数配对。实际抽到的输出得到：

| 原实际抽样 | 净效用 $J$ | 联合质量 $G$ | token 正确率 | 像素误差 | MAC |
| --- | ---: | ---: | ---: | ---: | ---: |
| dynamic | 0.578621088 | 0.623969793 | 0.656481481 | 0.053651384 | 9069.741 |
| static | 0.579128125 | 0.624088128 | 0.657407407 | 0.055197306 | 8992.000 |
| dynamic − static | **−0.0005070371** | −0.000118335 | −0.000925926 | −0.001545922 | +77.741 |

这次 realized 净效用确实较低；不能用有限律期望为正将它改成正数。三个 seed 的实际差分别约 +0.005852702、+0.015035898、−0.022409711。HIA 重生成保留了同一随机流和离散路径，也保留这组输出的结果，没有重抽直到得到正差。[V2 实际结果](evidence/v2/analysis_summary.json)、[HIA live receipt](hia_gate/live_v2/receipt.json)。

### 5.1 条件抽样噪声诊断

为判断有限律期望与已保存样本之间的差有多大，后续只用原 frozen law 重新枚举一阶、二阶矩，**没有重新训练、选策略或进行新的随机抽样**。[诊断源码](diagnose_sampling_noise.py)、[完整原件](evidence/v2/sampling_noise_diagnostic.json)。

令 $i$ 索引 1080 个固定输入/checkpoint 组合，条件在这些观察、targets、模型与策略上。把不同动态/静态输出流建模为独立，条件均值差的方差为：

$$
\operatorname{Var}_{\rm MC}(\overline U_D-\overline U_S)
=\frac{\sum_i\{\operatorname{Var}(U_{D,i})+
                  \operatorname{Var}(U_{S,i})\}}{1080^2}.
$$

得到条件 MC 标准误 **0.0105933021**。与实际 rollout 相同的节点 float64 归一化和 sampled scoring 下，条件期望差为 +0.0071711727，观测偏差为 −0.0076782098，标准化差为：

$$
z=\frac{-0.0005070371-0.0071711727}{0.0105933021}
=-0.7248174.
$$

这只量化原样本与固定 law 期望之间的偏离；不是泛化 CI、不是独立确认，也没有假定这个有限分布精确服从正态。保留 seeds 固定后，原实际样本本身是确定的；“抽样噪声”是对该输出抽样机制的条件分布描述。这里没有用诊断抹去实际负差。

### 5.2 概率归一化与数值差异单独对账

原 rollout 将 float32 softmax 向量转换为 float64，再按各节点自身的 float64 总和归一化。诊断严格保留这个顺序和 scalar refiner operation shapes。它与已保存 batch 期望的净差只有 **$2.89648\times10^{-9}$**：

| 数值来源 | 对总体期望差的影响 |
| --- | ---: |
| 节点概率归一化 | $1.52532\times10^{-9}$ |
| sampled scoring 与 float64 scoring | $1.24965\times10^{-10}$ |
| 剩余 scalar/batch 浮点差 | $1.24619\times10^{-9}$ |

scalar 与 batch 的 root、after-T、after-I 动作分歧均为零。未归一终端总质量的最大误差约 $3.17\times10^{-7}$。这些数值量级不足以解释约 −0.00768 的抽样偏差；二者在报告中分别处理，也未修改已冻结 V2 核心来追改主结果。

## 6. 选择收益、静态混合损失和控制费用

对五条固定路线 $r$，令 $Q_r$ 为全输入上的静态期望质量，$C_r$ 为该路线生成成本；$\bar\rho_r$ 是动态策略全输入的路线频率。定义：

$$
S=Q_\pi-\sum_r\bar\rho_rQ_r,\qquad
M=J_{\rm static}
 -\sum_r\bar\rho_r(Q_r-\lambda C_r),
$$

$$
\mathrm{fee}
=\lambda\left(\mathbb E[C_\pi]-\sum_r\bar\rho_rC_r\right).
$$

则按同一账本有：

$$
J_\pi-J_{\rm static}=S-M-\mathrm{fee}.
$$

$S$ 捕捉当前输入和生成历史下的条件选择，相对无条件静态路线混合带来的质量差；它不是可部署 target oracle。$M$ 相对旧 validation 选择的静态基线定义，代数上不保证在任意新分布都非负。这个恒等式是效果诊断，不是把效果唯一归因于某个架构部件的因果识别。

| 阶段 | $S$ | $M$ | 控制 fee | $S-M-\mathrm{fee}$ |
| --- | ---: | ---: | ---: | ---: |
| 原 joint | 0.000028769 | 0.003011958 | 0.015284099 | 约 −0.018267317 |
| V1 | 0.000207426 | 0.000227092 | 0.001499999 | −0.001519666 |
| V2 | **0.0547265032** | **0.0462285967** | **0.0013267367** | **+0.0071711698** |

原 joint 即使免 actor 费用仍有负的 $S-M$；V1 也没有覆盖费用。V2 的 $S-M$ 约 +0.0084979065，超过控制费用后得到正净差；V2 恒等式平均残差约 $-4.13\times10^{-17}$。因此本轮进展同时涉及条件选择和决策成本，不能只解释为移除费用。[原诊断](evidence/audit/joint_digits_failure_decomposition.json)、[V1 分解](evidence/v1/analysis_summary.json)、[V2 分解](evidence/v2/analysis_summary.json)。

## 7. HIA：从已证明控制核到真实生成循环

HIA 已承担整数预算、阈值与三动作选择。流程为 assembly→Core→direct object→GNU ld 链接→ELF，随后取得 Core admission、encoding check 与独立 supplied-image refinement。对应 scoped checks、可信前提和未证明范围原样保存在 [verification.json](hia_gate/verification.json) 与 [machine_validation.json](hia_gate/machine_validation.json)。

该证明以独立 Python Core/x86/ELF 模型、Z3、合规调用者和 loader/libc 为前提；没有证明完整硬件 ISA、整个 HIA 语言、checker 自身、并发/故障或时间性质。原生 ELF 身份为：

`acc7232f5521078f51ff2bd03f7c01c8b3bfc0f4fee79008f38a0ad5d4ce7679`

先前 V1/V2 分数回放分别核对 2160/1798 个实际决策，另各执行同一套 252 边界。随后 [native_rollout.py](hia_gate/native_rollout.py) 真正接入 V2 生成循环：当前浮点 head 计算 score 后立即调用 HIA，由其返回值决定实际运行 T、I 或 STOP。没有先执行整个浮点策略再贴上原生结果。

| V2 实际重新生成 | 结果 |
| --- | ---: |
| 真实路径数 / HIA 决策调用数 | 1080 / 1798 |
| 实际 T / I refiner 调用数 | 639 / 245 |
| token、route、action、MAC、forced-stop 差异 | 0 |
| 最大图像 / score 绝对差 | $5.96\times10^{-8}$ / $2.88\times10^{-7}$ |
| 量化坐标变化 | 13 个，最多 5 个 Q24 单位 |
| 最大逐图净效用差，同一 float64 评分 | $5.94\times10^{-10}$ |
| 最大实际 MAC | 14220，未超预算 |

量化使用共同 Q24 比例和无符号偏置，非有限或超范围值拒绝；实际最大舍入误差 $2.97897\times10^{-8}$ 小于 $2^{-25}$。本地 NumPy 2.3.5 与原 Colab 2.4.6 的微小分数/像素差保留；全部动作相同，不声称字节完全相同。全部生成完成并写 seal 后才读取旧 reference traces 和 clean targets，完整路径、逐项比较与实际回执在 [live_v2](hia_gate/live_v2/artifact_manifest.json)。

1798 次量化/参数准备合计约 0.010963 秒，ctypes 原生调用合计约 0.007627 秒，三个完整生成循环合计约 1.21104 秒。它们包含 Python/FFI/计时器开销，没有匹配性能对照，不能称加速。浮点 head、token bank、encoder、refiner、概率归一化和训练仍在 NumPy。这个闭环证明当前控制核能实际驱动该冻结生成器，不证明整个神经模型 HIA 原生。[完整 HIA 说明](hia_gate/README.md)、[live receipt](hia_gate/live_v2/receipt.json)。

## 8. 官方未用分区确认：已执行、收取与独立核验

**固定 V2 在全部 3823 个新图像上保持正的期望净效用差，三个冻结 seed 均为正。** Colab 提交与释放各一次，状态为 COLLECTED；完整 ZIP 为 9,221,712 字节，SHA-256 为 `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`。独立核验回执为 `passed`，并明确记录首次更紧 score 容忍失败及后续数值 profile 的范围；不能称首次无条件通过。[完整归档](evidence/confirmation/confirmation_results.zip)、[执行与释放](evidence/confirmation/public_execution_receipt.json)、[独立核验](evidence/confirmation/independent_audit/summary.json)。

### 8.1 冻结协议、来源和统计单位

确认协议 SHA-256：

`d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611`

[协议](confirmation/PROTOCOL.json)规定采用官方 `optdigits.tra` 的全部 3823 行，保持同三份 V2 policy、checkpoint、旧 validation 静态路线、质量函数、费用和预算，不训练、不重新选择 head、路线或 fallback。每行固定一次 corruption，在 seed 和策略间共享。预定并实际完成 **3823×3×2 = 22,938 条真实路径**；每行每 seed 的 dynamic/static 各生成一次。

读取新 tra 之前的来源 gate 已通过：官方 tes 全部 1797 行按旧归档原始 ID，与旧 clean targets/labels 精确对齐。独立 checker 又核对全部 tra 像素/标签，并逐位重建固定 corruption。tra 内重复像素组为 0，与旧 tes 同像素的 tra 行为 0；全部 3823 行保留，没有重排来修复身份、丢样本或修改设计。[实现与来源说明](confirmation/README_ZH.md)、[执行前审阅](confirmation/PREEXECUTION_RECEIPT.json)、[来源核验](evidence/confirmation/independent_audit/summary.json)。

协议决定与本地 hash 在 V2 outcome 被查看及新 tra 数据被下载前固定；公开协议提交在 V2 初始结果通知之后、确认数据执行之前。本文保留这一区别，不能倒写为“公开预注册早于 V2 outcome”。准确 chronology 在 [PUBLICATION.json](PUBLICATION.json)。

全部 5000 个 bootstrap 重采样均值在独立 checker 中逐值相同；每次对三个固定模型使用同一组图像行索引。官方元数据声明两分区 writer 集合分离，但数据没有逐行 writer ID，因此区间仍是**图像行配对区间**，没有 writer 聚类校正，也不包含模型重新训练的不确定性。它是同一 Optdigits benchmark 上的未用分区确认，不能改名为新 benchmark、其他模态或产品分布上的验证。

### 8.2 五项期望指标和原实际抽样均保留

| 全部新图像、三固定 seed 的均值 | 冻结动态 V2 | 原 validation 所选静态 T | 动态减静态 |
| --- | ---: | ---: | ---: |
| token accuracy | 0.674016890 | 0.668487971 | +0.005528919 |
| 联合质量 G | 0.640379148 | 0.634103238 | +0.006275910 |
| foreground-weighted pixel MSE | 0.054903510 | 0.056099321 | −0.001195811 |
| 登记 dense MAC | 8821.055589 | 8991.999807 | −170.944218 |
| 净效用 J | 0.596273870 | 0.589143239 | **+0.007130631** |

这些是有限终端律的期望。原 float32 总概率质量最大误差为 $4.76837\times10^{-7}$；静态 expected MAC 末位略偏离 8992，实际账本仍逐条为整数。独立积分另行实现 bank 决策、终值和概率/费用加权，最大净效用误差约 $8.23\times10^{-7}$、expected MAC 误差约 0.0039063；这些数值误差保留，没有重新归一后悄悄替换主指标。[逐指标 CSV](evidence/confirmation/independent_audit/metrics.csv)、[核验报告](evidence/confirmation/independent_audit/REPORT_ZH.md)。

| seed | 期望净效用差 | 实际一次抽样净效用差 | 期望 ΔG | 期望 ΔMAC |
| --- | ---: | ---: | ---: | ---: |
| 1103 | +0.009682284 | +0.000433309 | +0.008658418 | −204.773261 |
| 2207 | +0.005885271 | +0.000463095 | +0.006137499 | **+50.445738** |
| 3301 | +0.005824340 | +0.009638504 | +0.004031814 | −358.505131 |
| 三固定模型均值 | **+0.007130631** | **+0.003511636** | +0.006275910 | −170.944218 |

主期望差的原 95% 配对 bootstrap 区间为 **[+0.006478274156, +0.007825992985]**。图中只为这个 pooled 期望显示区间，没有补造逐 seed 或实际采样的 CI。确认集这一次实际抽样的平均净效用差为正，但 seed 1103/2207 的实际 token accuracy 差为负，1103 的实际 G 差也为负；不能把期望改善写成每次生成或每个模态样本都改善。旧 360 图像上已经保存的实际负差仍为 −0.0005070371，没有被新确认抽样替换。

![未用分区的期望与实际效果，以及质量和登记 MAC 的变化](evidence/confirmation/confirmation_effects.png)

### 8.3 完整核验及首次数值失败

独立检查覆盖原 ZIP、manifest、35 个 payload 文件、冻结源码和 policy seal；对全部 22,938 条实际路径，另行检查 stored score 的 margin/tie 决策、token 保持规则、整数费用、预算和保存图像评分。实际最大成本为 14220 MAC。全部路径再用相同随机流及 hash 固定的原 NumPy core 重放，route、token、action、整数账本均一致。

首次 checker 的 score 容忍是 $2\times10^{-7}$，该次确实失败。18,660 次 score 调用中 10 次超过该阈值，最大差为 $8.124998585\times10^{-7}$；最大图像差为 $1.192092896\times10^{-7}$。生成端 NumPy 2.4.6 与核验端 2.3.5 不同。完整诊断发现所有 score 误差都小于对应记录状态的决策余量；最终明确沿用此前 HIA native rollout 已有的 $2\times10^{-6}$ 跨版本 profile，全部动作保持一致。没有修改冻结实验、政策、样本或主结果。[首次失败记录](confirmation/CHECKER_FIRST_FAILURE.json)、[完整差异诊断](evidence/confirmation/score_replay_diagnostics.json)、[profile 修订](confirmation/CHECKER_NUMERIC_PROFILE_REVISION.json)。

首次临时失败文件在环境重连时丢失，现有记录根据已见工具执行日志恢复，并明确标识这个来源；不能把恢复文件说成原临时文件原字节。后续 GO 是有数值范围和核验边界的判断，不是位级一致声明，也没有证明所有未来状态的统一误差界。神经状态转移仍复用冻结 NumPy core；独立的是 bank 决策、评分、有限积分、路径算术与 bootstrap，不能称重新独立实现了整个神经生成器。

### 8.4 事后五固定路线强对照

原主比较使用旧 validation 选定的 T。完成确认后，另用冻结生成器对全部新图像枚举 STOP/T/TI/I/IT，检查是否另有更好的固定路线；这项诊断没有重新拟合、选择或部署策略，没有修改原 ZIP、primary 或 CI。它按整批样本评价固定路线，没有用真实目标逐输入选择一个可部署 oracle。

| 路线，三固定 seed 均值 | 净效用 J | 联合质量 G | 登记 MAC |
| --- | ---: | ---: | ---: |
| STOP | 0.487015776 | 0.515975775 | 5791.999938 |
| T | **0.589143238** | 0.634103237 | 8991.999805 |
| TI | 0.569808384 | 0.639408383 | 13919.999847 |
| I | 0.466712021 | 0.520312021 | 10719.999876 |
| IT | 0.566031755 | 0.635631754 | 13919.999853 |
| 冻结动态 V2 | **0.596273869** | 0.640379147 | 8821.055593 |

每个 seed 及 pooled 均值中，T 都仍是五条固定路线里净效用最大的路线。事后重算的 dynamic−T 为 +0.007130631439，与原主差相差约 $1.81\times10^{-11}$，完整 accuracy/MSE/MAC/G/J 与逐项重放误差均在 [诊断 JSON](evidence/confirmation/posthoc_static_routes.json)。

对这两个**固定**策略及这个固定评价总体，pooled 的 ΔG 为正、ΔMAC 为负，所以在保持两策略不变时，$\Delta J(\lambda)=\Delta G-\lambda\Delta C$ 的线性账本对任意非负 MAC 单价仍为正。这仅是已测量固定对照的代数性质；它不是完整经济成本、重新选择或重新训练策略后的全价格最优性，也不适用于 seed 2207 的“更少 MAC”说法。该 seed 的 ΔMAC 为正，必须保留。

![事后五固定路线比较和联合质量与登记 MAC 的关系](evidence/confirmation/posthoc_static_comparison.png)

### 8.5 墙钟与登记成本不能混为一谈

原确认实现三 seed 的实际 dynamic 循环总时间为 **13.702644 秒**，静态为 **2.164813 秒**，比值约 **6.33**；该原实现的动态执行更慢。确认并非专门的等环境性能 benchmark，这些计时不能精确归因于某个算子，但足以阻止“登记 MAC 更少所以端到端更快”的结论。[原执行计时](evidence/confirmation/independent_audit/summary.json)。

后续五组同进程性能实验已经完成，包含全部 3823×3 输入、三轮共 172,035 条计时路径及 480 条预热，保留量化/ctypes 的实际费用并单列准备成本。原 JSON、预备数组+旧检查、预备 NumPy、预备 HIA、静态 T 的平均完整生成时间分别为 **1.974521、0.322684、0.266878、0.289448、0.249592 ms/路径**。预备 NumPy 相对 raw 快 **7.398593** 倍，仍比静态 T 慢 **6.9257%**；HIA 又比预备 NumPy 慢 **8.4572%**。全部预备动态轨迹逐字节相同，完整原包、45 格 seed/round/arm 均值和独立复核均已保留。[性能协议](inference_benchmark/PROTOCOL.json)、[完整性能报告](inference_benchmark/RESULTS_ZH.md)。该同进程对照不改变 d215 或原确认，也不把旧运行与新运行的绝对 ms 拼成受控比较。

### 8.6 后续初态—细胞—双输出的真实联合训练

独立阶段已完成三份原模型初始化、MLP/固定 phase/可训练 phase 三臂、每组四个 epoch 的真实 Colab 训练，保留全部45份 checkpoint和九份完整测试预测。正式源与分析规则都在运行前公开。可训练 phase 的 G 均值为0.561040633，固定 phase为0.559345059，直接MLP为0.562329516；主比较三个seed均为正，次比较保留两负一正及负平均值。[完整训练结果](../ndu_hcsn_bridge_20261223/TRAINING_RESULTS_ZH.md)。

此次目标为固定K=4、无时间折扣和资源收费的终端 G，使用原1078/359/360开发划分。它把 encoder、真实细胞状态和两个 heads 联合更新，但没有动态 continuation/refiner，也不能与上述原完整生成器的净效用混作同一对照。当前逐样本 phase 的每臂训练平均约31.7秒，而向量化MLP约0.153秒；后续批量化会另行验证完整轨迹等价与真实费用。九组原件和负结果均不修改。

## 9. 当前完成的子项与真实剩余距离

| 子项 | 当前状态 | 尚需证据 |
| --- | --- | --- |
| 同冻结模型下可学习、覆盖控制 MAC 费用的策略 | 开发 cohort 为正；3823 未用官方行确认及独立核验完成 | 其他任务、预算变化、生成器联合更新及部署策略全成本 |
| 原失败机制 | 原 joint/V1 负结果、S/M/fee 与原 sampled 负差均保存 | 更强同容量/正则/交互消融，解释效应来源 |
| 条件抽样噪声 | 原 law 的精确矩诊断完成，无新抽样 | 不能替代数据泛化或真实产品分布评价 |
| 实际 selected-path 执行 | 两版真实路径和冻结回放均核对 | 长时、变化任务、失败与恢复场景 |
| HIA 控制接入 | 编译、scoped machine refinement、真实生成中逐步调用闭合 | tensor/浮点 head、自动微分、训练/GPU 后端及总成本 |
| 模态质量约束 | V2 开发与确认的期望指标改善，部分实际样本指标仍为负 | 预定各模态硬约束或 Pareto 目标，跨任务验证 |
| 一般递归 NDU 与联合学习 | 框架、有限实现及历史研究已审计 | 真实状态/偏好/递归算子、生成器联合参数更新及稳定性 |
| 全模态模型与产品入口 | 当前实验为小型数字双输出 | 自然文本、音频、视频任务及真实 owner/结算/恢复接线 |
| Encoder 初态与合法细胞动力学的联合学习 | 16维桥接与梯度资格、离散界及九组真实训练已核；可训练phase优于固定phase，平均仍低于直接MLP | 表示/训练与成本改进，非固定步数控制、反馈/context梯度和真实四模态目标 |
| 泛化与经济性能 | 同 benchmark 未用分区确认完成；五组匹配性能已核，预处理有收益但动态/HIA仍有额外时间 | writer 聚类/重新训练与跨任务统计、完整内存/能耗/经济费用和其他硬件收益 |

这些是不同证据层级：理论表示能力、代码正确、实际运行、固定任务获益、独立确认、主线整合和产品能力不能互相替代。本文没有因一个正结果而把全部 blocker 标记完成。

## 10. 复核与复跑

原模型/数据 bundle 必须与旧归档身份一致：

`fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b`

以下命令使用已持有并验证的 `hepta-ndu-joint-20261220` bundle；源码本身不包含自动取得所有旧输入数据的承诺。复核输出使用新目录，保留原证据。需要 NumPy；HIA live replay 还要求 Linux x86-64。

### 10.1 对公开 V2 归档独立分析

从当前仓库根目录运行；分析器读取固定 Git object，而非假定当前工作树就是执行版本：

```bash
python3 research/ndu_continuation_20261223/analyze_results.py \
  --input-bundle /path/to/hepta-ndu-joint-20261220 \
  --archive research/ndu_continuation_20261223/evidence/v2/continuation_results.zip \
  --receipt research/ndu_continuation_20261223/evidence/v2/public_execution_receipt.json \
  --source-ref d215b4eb4595fc53379b8e3577704c262d8c8871 \
  --output-dir /tmp/ndu_v2_analysis_recheck
```

V1 将 artifact/receipt 换成 `evidence/v1`，source ref 改为 `9b0495cb42b13068b5ff451d719f952c32cf27d3`。若要重新拟合 V2，应在 d215… 固定 checkout 中运行 `runner.py --bundle ... --output ...`；不要把以后修改的工作树作为原 V2 源码。

### 10.2 条件噪声诊断，无拟合或重新抽样

```bash
python3 research/ndu_continuation_20261223/diagnose_sampling_noise.py \
  --input-bundle /path/to/hepta-ndu-joint-20261220 \
  --source-ref d215b4eb4595fc53379b8e3577704c262d8c8871 \
  --output /tmp/ndu_v2_sampling_noise_recheck.json
```

默认 artifact/receipt 是本目录 V2 公开文件。输出保留逐输入矩与数值归一化对账。

### 10.3 HIA 真正驱动生成

把 V2 归档的 `study_outputs` 解到已核验目录；若当前核心源码已变，`--source` 指向 d215… 的固定源码副本：

```bash
python3 research/ndu_continuation_20261223/hia_gate/native_rollout.py \
  --bundle /path/to/hepta-ndu-joint-20261220 \
  --results /path/to/v2/study_outputs \
  --source /path/to/fixed-v2/research/ndu_continuation_20261223 \
  --output /tmp/ndu_hia_live_recheck
```

脚本验证四份冻结源码、policy seal、checkpoint、输入、proof subject 和 ELF；量化、ctypes 调用、实际生成、封存、参考比较和评分分别记录。任一身份或动作检查失败即报错，不用浮点结果替代原生结果。

### 10.4 独立核验官方确认及重算五固定路线

确认 ZIP 包含所需冻结源码、模型、旧数据和 V2 seal，以下分析无需新下载或训练。两个输出目录必须尚不存在：

```bash
python3 research/ndu_continuation_20261223/confirmation/analyze_confirmation.py \
  --archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --receipt research/ndu_continuation_20261223/evidence/confirmation/public_execution_receipt.json \
  --receipt-sha256-path archive_sha256 \
  --v2-archive research/ndu_continuation_20261223/evidence/v2/continuation_results.zip \
  --extract-dir /tmp/ndu_confirmation_payload_recheck \
  --output-dir /tmp/ndu_confirmation_analysis_recheck

python3 research/ndu_continuation_20261223/posthoc_static_confirmation.py \
  --archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --payload /tmp/ndu_confirmation_payload_recheck \
  --output /tmp/ndu_confirmation_posthoc_recheck.json
```

事后诊断读取 d215… 固定 Git object，不重拟合或选择策略。画图直接读原 ZIP，不依赖某次临时解包目录；新图目录也必须尚不存在：

```bash
python3 research/ndu_continuation_20261223/plot_results.py \
  --archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --posthoc research/ndu_continuation_20261223/evidence/confirmation/posthoc_static_routes.json \
  --output-dir /tmp/ndu_confirmation_figures_recheck
```

图包含原主区间与事后固定路线均值，未另建 CI；PNG/SVG 及输入/输出哈希在 [plots.json](evidence/confirmation/plots.json)。

### 10.5 证据入口

| 证据 | 内容 |
| --- | --- |
| [原 joint 分解](evidence/audit/joint_digits_failure_decomposition.json) | 原负结果、选择/混合/费用及 inadmissible oracle 范围 |
| [V1 分析](evidence/v1/analysis_summary.json) / [V1 完整产物](evidence/v1/continuation_results.zip) | 负结果、封存策略、逐输入指标和实际路径 |
| [V2 分析](evidence/v2/analysis_summary.json) / [V2 完整产物](evidence/v2/continuation_results.zip) | 正的有限期望、原负 sampled 差、模型与数据身份 |
| [条件噪声诊断](evidence/v2/sampling_noise_diagnostic.json) | 固定 law 的矩、MCSE、z 与数值对账 |
| [V1 审阅](evidence/audit/SOURCE_REVIEW_V1.md) / [V2 审阅](evidence/audit/SOURCE_REVIEW_V2.md) | 接口、泄露边界、代价与机制核验 |
| [HIA live 回执](hia_gate/live_v2/receipt.json) / [完整生成证据](hia_gate/live_v2/artifact_manifest.json) | 原生动作实际驱动生成、浮点微差、账本与计时 |
| [确认协议](confirmation/PROTOCOL.json) / [原始产物](evidence/confirmation/confirmation_results.zip) / [执行回执](evidence/confirmation/public_execution_receipt.json) | 3823 行、22,938 实际路径；完整收取、释放和原始固定结果 |
| [确认独立核验](evidence/confirmation/independent_audit/summary.json) / [核验报告](evidence/confirmation/independent_audit/REPORT_ZH.md) | 来源、逐路径算术、有限积分、原 5000 bootstrap 及明确同源的重放 |
| [首次 score 失败](confirmation/CHECKER_FIRST_FAILURE.json) / [数值诊断](evidence/confirmation/score_replay_diagnostics.json) | 更紧阈值未通过、跨版本数值范围与全部离散结果一致 |
| [五路线事后诊断](evidence/confirmation/posthoc_static_routes.json) / [图 manifest](evidence/confirmation/plots.json) | 全部固定路线原值；不变的主比较与单独的后续诊断 |
| [发布记录](PUBLICATION.json) | 执行提交、源码树与协议 chronology |
