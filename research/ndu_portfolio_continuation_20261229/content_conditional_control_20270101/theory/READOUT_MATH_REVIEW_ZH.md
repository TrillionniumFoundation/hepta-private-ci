# 解析语音读出：独立数学与拟合合同审阅

状态：**STATIC_MATH_REVIEW_PASS**。本记录不运行模型、不执行训练、不判断自然语音质量。审阅人负责本轮内容条件控制理论，与候选编写者分开。

## 读取版本

相对根：`research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/`。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `readout_math.py` | 5709 | `b2b6146d90382a54464cedd4c77fa161d554a383ff607e5b87635e2bf2fa8d48` |
| `run_readout.py` | 14137 | `f3c91f698e55db6f03c43f4037814580c1c30d0c1f0031649e8297e658aa9c5c` |
| `PROTOCOL_AND_DERIVATION_ZH.md` | 7792 | `e32dad3c36edcfcebd0c12991e9e114dab8c6adac9d979617fa5f3c42553a675` |

这些是审阅时源快照，不代替最终运行包 freeze。运行入口、资源／文件保留和实际结果由另一条审阅与执行链核对；本记录重点是数学、数据使用和参数编辑资格。

## 1. 已核实的数学关系

**增益。** mask 后逐例等权的 `A,B,C` 给出 `MSE(a p)=A a²−2B a+C`。代码的 `clip(B/A,0,1)` 与 `A=0` 时取零吻合区间最优。它在精确实数下不劣于训练上的原预测和静音；不提供验证／测试保证。`a*tanh(logit)` 不等于一般的最后层权重缩放，协议将 gain 仅列诊断，未把它收入六个 weight-edit 候选。

**有效长度与 surrogate。** 每输出坐标使用 `4096*m_ij/(N*L_i)`，与协议逐式一致。对 train hidden 的均值和标准差只拟合一次；target 裁到闭合于 `(-1,1)` 的指定区间后作 atanh，mask 排除无效位置。同一 mask 的列共享 Gram；64 个前缀 mask 样本最多产生 65 种列模式，四个正 ridge 最多 260 次求解。

**唯一性。** 每个 Gram 为 `X'W_jX+lambda I`，含截距且 `lambda>0`，所以精确实数下正定。代码用 solve，未显式求逆。它唯一最小化的是标准化坐标内的正则化 atanh surrogate，并非真实 PCM MSE，更不是 NDU 或全部 HCSN 权重的全局目标。

**折回。** 令 `b` 为标准化后的系数，则 `weight=(b[:-1]/scale).T`、`bias=b[-1]-mean@weight.T`，严格保持 `x b = hidden@weight.T+bias`。没有新增输入、长度通道或运行时标准化层。tanh 的 1-Lipschitz 界针对 clipped target，不推出相对原层或静音的 PCM 改善，故真实输出门仍不可省略。

**数值资格。** normal-equation scaled residual 是 FP64 诊断；代码和协议没有把它写成向外区间证明。`common_value` 使用当前单层 128 原子 mixture 及原 H 反函数；选择以所报告 FP64 值排序、同值按名字。此排序不能扩大为连续参数类或多时期条件策略的最优性。

## 2. 本次提出且已复核闭合的问题

1. **没有必然合格的静音 fallback。** train／validation 的 `min(original,silence)` 可能由不同基线取得，两端点均可失败。现 `choose` 对空集返回 `None`，入口记录 `COMPLETED_NO_ELIGIBLE_CANDIDATE`，不写权重、不作 test 评分；协议明确仅在两个 split 都确认原层不优于静音时才保证静音可作 fallback。
2. **allclose 不是损失门。** 对有界输出与 target，MSE 差可达逐点误差的约四倍；逐点相对容差也不等于低 MSE ceiling 的容差。现入口在真实完整前向后，再对 train／validation 使用同一个固定数值门。失败时保存候选原件、精确恢复原两个 tensor，记录 `COMPLETED_REJECTED_ACTUAL_GATE`，不改变阈值、不重选。
3. **PCM 门改变可行域。** 原层可能因 PCM 门被排除，因此对合格候选最大化 NDU 不保证原 NDU 保留。现协议明确该区别，结果单独报告 `validation_common_ndu_retained`，没有把它称为原无约束目标的改善定理。
4. **排序口径。** 原“精确并列”现收紧为报告的 FP64 值相同，不暗示实数最优区间。

## 3. 数据、实际权重与费用边界

拟合只使用 train hidden/target。validation 参与门和选择。`SELECTION.json` 先持久写入并绑定身份，之后才进行 test 前向／评分；结尾复核 selection 未变。原 loader 会先读入并验证 test 字节，这一点已在协议公开，不冒充 test 从未载入；未发现 test 影响拟合或选择的控制路径。

实际编辑只允许 `speech.decoder.2.weight`、`.bias`。候选 checkpoint 与最终内存身份分别报告；实际门失败时候选 checkpoint 明确仍是失败原件。图像和主干保持冻结。真实 Torch/NumPy 精度一致性、hook 所取位置、原输入身份与实际执行应由运行审查核实，本数学审阅不以公式替代这些事实。

已复算两项主成本上界：72 个 B8 真实前向为 415,531,008 dense MAC；576 行 64→4096 缓存 head 预测为 150,994,944 dense MAC。ridge 的 Gram/RHS/residual 和折回乘积另记；求解器、SVD、逐元素及 I/O 不在这两项内。没有把这些 MAC 子账称为完整硬件成本。

若后续观察到 train/validation/test MSE 优于静音，它也只覆盖这份已曝光 development 数据、冻结原主干和这一读出候选族。它不证明可懂语音、感知质量、跨模态一致性、全局 NDU 最优或 foundation model 目标已闭合。

本审阅没有修改被审候选，也没有发起科学运行。
