# 最新 parameter-field 可观测读出逆问题审阅

审阅日期：2026-12-29。固定提交：[1301606207b80cc445290ab14850603a9cb3af2a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1301606207b80cc445290ab14850603a9cb3af2a)，标题 `feat(parameter-field): add qualified observable readout inverse`。

本文是该固定 API 的独立数学／接口审阅。之后本轮已完成[实际 HX→renewal 特征接入](../../tools/hcsn/hx_readout_20261229/)；原生 FP32 观察、合并式 QR 读出和 HIA 的后续记录见 [LATEST_PFT_HIA_ADDENDUM_ZH.md](LATEST_PFT_HIA_ADDENDUM_ZH.md)。下述“当时四文件未携带完整观测”的判断不用于否定后来新增证据。

**本次新增的是一个可直接复用的无梯度输出头构造 API：在已知、固定隐藏特征和完整输出概率的条件下，构造距给定 prior 最近的可观测线性读出。** 它把直接求解所需的先验、数值秩、残差政策、不可辨识维数及失败行为写成了明确接口；可以与本轮 HX → renewal 的冻结特征衔接。它所解决的对象是输出头逆问题，判断其价值应以这一精确对象为准。

## 1. 只读范围与已复核证据

先用 GitHub `fetch_commit` 取得真实变更路径，再按该 commit 固定引用读取以下四个文件。内容复制到独立审阅快照，四个原文件和已冻结的 HX bridge 均未修改。

| 文件 | 原 Git blob |
|---|---|
| `tools/parameter_field/README.md` | `b91adba367b8c096b77f58edf31249d4497fc96a` |
| `tools/parameter_field/__init__.py` | `85134895af1b44940bb73a4d0bc25730a120db10` |
| `tools/parameter_field/observable_readout.py` | `da657b41854b7a69cb48e432234a4a27bd949eca` |
| `tools/parameter_field/test_observable_readout.py` | `b0fbfc47d10f832a2a99f9e15d6f3b24a7ba2c2f` |

四个本地快照的 Git blob 均与 GitHub 返回值一致。对这份精确快照执行

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python -m unittest tools.parameter_field.test_observable_readout -v
```

实际结果：**10/10 测试通过，unittest 记录 0.092 秒**。覆盖完整秩识别、秩一 prior 与零空间保持、零设计矩阵、一致性拒绝、奇异值截断、最近先验的勾股恒等式、最小二乘驻点、幂等与输入不变、非法输入和无法表示的数值诊断。这是对其数学子问题及失败接口的独立复跑，并非与 BP 的速度比较。

提交说明和 README 还报告了“256 行已保存隐藏特征、完整原生分数观察”的兼容运行。**这四个新增文件未携带该运行的观测矩阵、完整运行回执或原生 FP32 残差数值，因此本审阅把它记录为提交中已有的实验声明，没有冒充重新复现。** 两处文字均说明不读取生成权重、不执行完整模型，也保留 R17 的 held-out 质量失败状态；不能据此将原质量门槛改为通过。

## 2. 已实现的确切逆问题

给定 \(H\in\mathbb R^{n\times d}\)、完整正概率矩阵 \(P\in(0,1)^{n\times V}\) 和 prior \(W_0\in\mathbb R^{V\times d}\)。目标模型为

\[
P=\operatorname{softmax}(HW^\top).
\]

令 \(C_V=I-\mathbf1\mathbf1^\top/V\)、\(D=\log(P)C_V\)，并对 \(H\) 做 SVD。保留的奇异方向记为 \(U_r,\Sigma_r,Q_r\)。实际代码执行

\[
R=D-H(C_VW_0)^\top,\quad
\Delta W=R^\top U_r\Sigma_r^{-1}Q_r^\top,\quad
W=W_0+\Delta W.
\]

实现另去掉更新的数值行均值漂移。更新保持

\[
\mathbf1^\top\Delta W=0,\qquad
\Delta W(I-Q_rQ_r^\top)=0.
\]

因此 prior 的公共输出行分量和未保留特征分量保持不变。对固定保留子空间，这是唯一最小范数的最小二乘更新；若所有非零方向均保留且方程一致，则是距 prior 最近的精确读出。

可观测维数为 \((V-1)r\)，剩余参数维数为

\[
Vd-(V-1)r.
\]

即使 \(r=d\)，仍有 \(d\) 维公共行平移自由度。该方法构造符合观察的权重，不要求也不保证找回原始生成数组。

### 接口的必要条件

| 条件 | 实际代码和应用含义 |
|---|---|
| 特征已知且冻结 | 输入必须是实际隐藏坐标 \(H\)；改变 backbone、特征归一化或共享输入 embedding 后，要重新计算并复演。 |
| 完整概率可用 | 要求每行完整词表/输出域的有限 normalized log probabilities。仅文本 token、greedy 结果、top-k 或无穷 one-hot 不满足输入契约。 |
| 输出坐标一致 | 词表次序、特征次序与输出头形状必须对应。偏置需显式加入常数特征；代码默认 softmax 温度为 1。 |
| 可达性受检验 | 默认逐元素检查 centered-log-probability 残差是否小于 `atol + rtol * abs(target)`，不一致时抛出 `ObservationMismatchError`。 |
| 截断政策显式 | `rcond` 规定保留奇异方向；`require_consistent=False` 才允许带残差的投影最小二乘拟合。 |
| 数值条件可见 | 返回最小保留奇异值、条件数、逆噪声增益和实际残差；固定 \(H\) 时观测噪声放大至多 \(1/\sigma_r\)。 |
| 原生精度另验 | 求解器返回 F64。概率归一化容差与拟合残差容差是两类检查，原生 FP32 观测误差须分别保留。 |

## 3. 对“直接编辑权重替代 BP”的新增结论

**可以直接替代的部分：** 对固定 HX/renewal/其他 backbone 特征上的完整概率读出拟合，SVD 一次求解提供了不需要梯度下降的构造方法。显式 prior 使构造围绕已有读出进行，截断和残差反馈让失败原因可诊断。这比只有一个零先验伪逆公式更适合直接编辑流程。

**知识进入权重的方式：** 系统仍需把期望行为表达成与隐藏特征对应的目标概率矩阵。语言知识可以帮助提出目标、样本或约束，但它不自动给出目标模型的隐藏坐标和完整概率。该提交没有提供从任意文本知识到这两类观测的通用映射。

**保留范围：** 零空间和公共行分量保持，不等于所有未见输入的行为保持。未见隐藏向量若具有保留子空间分量，更新可以改变其输出。需要保护的具体旧输入可作为额外观察行加入，目标取原读出概率；这些联合方程仍需通过一致性检查。有限保持集的通过也不能代替 held-out 或实际动态复演。

**全网参数场：** 若同时更新 HCSN 动力学、encoder、隐藏投影或与输入端绑定的读出权重，\(H\) 会随更新变化；这已经超出该固定设计矩阵逆问题。该提交没有把耦合非线性参数场/FBSDE 或全模态 backbone 学习转化为已解的线性系统。

**成本：** 对 \(n\ge d\)，薄 SVD 的主要规模是 \(O(n\,d^2)\)，输出乘法是 \(O(nVd)\)，还要持有 \(nV\) 个完整概率观察和 \(Vd\) 个读出参数。特征生成、完整分布获取、数值重算和实际复演都应计入与 BP 比较的成本。

## 4. 对本轮交付的采用建议

将该提交保留在最新主干，作为本轮已新增并通过数学测试的固定特征 readout 求解能力。可把 HX → renewal 的冻结状态/事件特征汇成 \(H\)，使用已知输出域的完整目标概率和现有 readout prior 求候选，再检查预测残差、旧输入保持和真实序列复演。

本轮可以报告“已具备条件明确的无梯度读出构造 API，10 个数学/接口测试在本次精确源码快照复跑通过”；全词表 256 行兼容实验按原提交的证据层级报告。是否取代更大范围 BP、是否改善 held-out 任务、是否形成具有训练优势的全模态模型，仍应由对应的完整模型实验给出。
