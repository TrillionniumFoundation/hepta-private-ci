# Policy90 近零四态下降引理：独立审查

## 1. 结论和审查对象

结论：根代理提出的同一个 90 维方向、四态统一的一阶负余量、二阶界和固定有限步改善界成立。它们证明一个事后构造的局部解析下降方向，不是实际 backward/SGD、完整轨迹收益或全参数全局最优结果。

已全文审查 control_theory 的原稿 120 行/5601 B，SHA256 d1d3b8552ebfcfee565acacbababbaac9acc0f0ea1f5a8f95051eed424a7b7b3。最终实体稿 POLICY90_NEAR_ZERO_LOCAL_DESCENT_ZH.md 为 120 行/5602 B，SHA256 9ba8d6229a000270f1f5559897bd55934bbf336fb049fda92fc15f7fa8eb4655；独立读取最终文件并比较，变化仅为“利用既有 Q 区间的事后命题”和“固定 epsilon”两句，全部数学公式未改。

本代理在平台清理缓存之前，以获准的离线 git --no-lazy-fetch 读取以下固定原对象；没有 fetch/push、候选 import、模型调用、RNG、自动微分、CDF 或 LP。另以标准库精确有理数只比较原区间与粗外包的包含关系，16 项全部成立；这不是重新计算 Q。

| 来源 | 固定 Git blob | 所核内容 |
|---|---|---|
| 原 actor | 39a098712a83959c9484a92588299a60b7d1aa37 | feature 次序、mask、政策费、latest count 覆盖与终止 |
| policy90 | d68ea88b6caf37488719c7a23b58ca2c3dc946ad | 80+5+5 布局、无条件交互项、1.5 tanh 与合法 softmax |
| 原 teacher 计划 | d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c | identity encoder、零 bias、冻结 62 坐标、费用和 gamma=1 |
| 既有 lambda500 spec | e0c7e6ba4d206f49d80087a2fd2826401fa26883 | 同一 frozen62 与原预算的绑定；未执行其候选 |
| prompt00 原件 | 36f59b1433e9c462f3ea08e67dd55347b7bdc960 | gap bin 0、count 0/1、四个原动作区间 |
| prompt10 原件 | 529571742758431bc8d394fcdae33e18096655d1 | gap bin 0、count 0/2、四个原动作区间 |

平台清理不会将上述实际只读核对变成新的执行结果。本稿据保留的原对象身份、原文和工具返回恢复数学审查；不假称当前已重新获取整套缓存。

## 2. 四个合法动作和固定 q

原 TT 状态在第三次 policy 调用前 free_remaining=4、decoder_reserve=2、step=2。支付一次 policy 成本 1 后，free budget=3，合法 refine 成本为 T=2、A=3、I=3，V=4 不可行；STOP 始终合法。因此 legal mask=23，对应 T、A、I、STOP，零策略概率为 1/4，不能误用五动作的 1/5。

第三次选择 T 后仅余 1，选择 A/I 后余 0，均不够下一次 policy+refine 的最小 3；原 actor 因预算直接终止。STOP 则立即完成。故在冻结其他 62 参数、精确状态、外部 teacher/scorer、费用和完成 law 后，这四态的动作 q 不依赖本次 policy 坐标，导数中没有后续策略 q 项。

这一事实只对该固定合同成立。若改变 encoder、generator、decoder、费用或更早轨迹分布，必须重新纳入对应 q、初始 law 和占用的变化。

## 3. 同一 90 维方向的真实映射

policy90 的旧 16×5 权重在坐标 0..79，新增交互行在 80..84，bias 在 85..89。原 code 计算旧矩阵+bias 后，无条件加 chi 乘新增行；零权重不会删除新增坐标的数学导数。

令 e=encoded[0]、t=tanh(n)、chi=e t，取
\[
d_0=-1,\quad d_4=1,\quad d_{80}=2,\quad d_{84}=-2,
\]
其余 86 坐标为 0。从 \(\phi=0\) 沿 \(\phi(\varepsilon)=\varepsilon d\) 移动，定义 \(h=e(2t-1)\)。五个 raw 是 \((\varepsilon h,0,0,0,-\varepsilon h)\)，mask 后四个 logits 为
\[
z=(\ell,0,0,-\ell),\qquad
\ell=\tfrac32\tanh(\varepsilon h).
\tag{1}
\]

固定真实 q 的条件 partition
\[
U(\varepsilon)
=\frac{e^\ell q_T+q_A+q_I+e^{-\ell}q_S}
       {e^\ell+2+e^{-\ell}}
\tag{2}
\]
越小越好。它是随机选择一个动作的混合，不是同时执行多个输出后的物理组合。

在零点，\(dU/d\ell=(q_T-q_S)/4\)、\(\ell'(0)=3h/2\)，故
\[
U'(0)=\tfrac38h(q_T-q_S).
\tag{3}
\]

## 4. 原 Q 外包与一阶共同余量

原两对象的 exact_q_domain 是 [1/3,1]，eta=7/10，第一 gap bin 为 [1/1000000,39/80]。以下所有端点都是已存十进制有理区间的向外放宽；比较新旧策略时保持同一合法精确 gap 点和原外包适用范围。

| 状态 | e、n | T 的外包 | A/I 的外包 | STOP 的外包 |
|---|---|---|---|---|
| A0 | tanh(-7/8), 0 | [502,542]/1000 | [601,602]/1000 | [561,562]/1000 |
| A1 | tanh(-7/8), 1 | [502,542]/1000 | [531,532]/1000 | [495,496]/1000 |
| B0 | tanh(3/8), 0 | [592,628]/1000 | [602,603]/1000 | [561,562]/1000 |
| B2 | tanh(3/8), 2 | [592,628]/1000 | [684,685]/1000 | [638,639]/1000 |

四行各四个动作的原精确上下端点均落在表中外包内。对 x≥0，tanh(x)≤x，从 \(\tanh'(x)=1-\tanh^2(x)\ge1-x^2\) 积分得 \(\tanh x\ge x-x^3/3\)。于是
\[
\tanh(7/8)\ge1001/1536>1/2,\quad
\tanh(3/8)\ge183/512>1/3,\quad
\tanh(1)\ge2/3,\quad \tanh(2)\ge\tanh(1).
\]

代入式 (3)：

| 状态 | h 的符号、绝对值下界 | qT-qS 的符号、绝对值下界 | -U′(0) 下界 |
|---|---|---|---|
| A0 | 正，1/2 | 负，19/1000 | 57/16000 |
| A1 | 负，1/6 | 正，6/1000 | 3/8000 |
| B0 | 负，1/3 | 正，30/1000 | 3/800 |
| B2 | 正，1/9 | 负，10/1000 | 1/2400 |

故同一方向对四态整盒 q 都满足 \(U'(0)\le-3/8000\)。没有调用浮点 tanh/exp/log 来选择符号或余量。

## 5. 二阶界与固定有限步

这些状态均有 |h|≤1。因此 \(|\ell'|\le3/2\)、\(|\ell''|\le3\)。对随 softmax 改变的期望，固定 q 时精确恒等式为
\[
U''=\operatorname{Cov}(q,z'')
 +\mathbb E[(q-U)(z'-\mathbb E z')^2].
\tag{4}
\]

由 q∈[1/3,1]，有 \(|q-U|\le2/3\)；又 \(|z''|\le3\)、\(|z'-\mathbb Ez'|\le3\)。两项绝对值分别至多 2 和 6，故 \(|U''|\le8\)。这是对该方向全部实数 epsilon 的保守界，不是 Hessian 全参数谱范数声明。

取已声明的固定 \(\varepsilon=1/32000\)。Taylor 上界给
\[
U(0)-U(\varepsilon)
\ge\frac3{8000\cdot32000}
  -\frac4{32000^2}
=\frac1{128000000}
\ge\frac3{512000000}>0.
\tag{5}
\]

这核对了根命题所用的较保守下界；没有搜索或改动 epsilon。该向量是显式下降 proposal，不能自动称作真实 SGD 选出的负梯度方向或训练后的 checkpoint。

同样，任意事先固定的四态非负权重且权和为 1，保留一阶共同余量和二阶上界，因此其局部 partition 平均也满足该改善。这并未证明更早 policy 改变后，实际四态访问权重仍固定。

## 6. CE 下界的单位与正尺度

固定四态 q 的共同正 budget-potential 尺度在同状态新旧 partition 的比值中消去。由 \(U(\varepsilon)\ge1/3>0\)、\(U(0)\le1\) 和 \(\eta=7/10\)，令 \(\delta=U(0)-U(\varepsilon)>0\)，则
\[
\mathrm{CE}(\varepsilon)-\mathrm{CE}(0)
=-\eta^{-1}\log\left(1-\frac{\delta}{U(0)}\right)
\ge\frac{\delta}{\eta U(0)}
\ge\frac{\delta}{\eta}
\ge\frac3{358400000}.
\tag{6}
\]

最后一步使用根命题式 (5) 中的较保守 \(\delta\ge3/512000000\)。该下界针对同一局部条件 partition 的 CE；没有把它换成任意输入分布、平均 conditional CE 或完整初始 root 的改善。

## 7. 已核通过和仍需保留的边界

- 参数布局、四合法动作、masked softmax、q 不依赖本次 policy 的终端条件、四态原 Q 支持及解析不等式均已独立核过。
- 最终作者稿只更正“事后构造/固定 epsilon”的范围措辞；没有把已知 Q 上设计的方向改称 fresh heldout 发现，也没有新 backward 或模型结果。
- 本引理不证明旧 85 参数策略在零点不能沿其他方向下降，也不证明这一个方向是唯一、最速或整体 NDU 最优方向。
- 其他 1148 个代表态、未覆盖状态、早期决策占用、共享策略的全局优化和真实自然任务收益均未由此关闭。
- 本文是理想实数命题。F64 softmax、实际采样器、q 数值实现及新 feature 的真实费用尚需相应误差界；这里的微小正余量不能抵消未知实现误差。
- 固定 q 的费用合同不可悄悄改变。若比较旧 85 与新 90 的实际程序，总成本差和可行域变化必须重算；本引理自身只比较同一 90 参数结构内的零点与固定小步。

独审结论是“该条件化局部引理成立”，不把任何实际 accepted 字段、旧阴性结果或未确定的完整 root 改善改成通过。
