# 固定三候选的 actual-quality 接受门：方法边界与接线建议

状态：针对已完成单次 joint update 的后续方法设计；只核既有源码和合同，不读取新候选结果，不执行模型、梯度、抽样或资格。原单次更新及其负结果保持原定义。本稿不增加候选、门槛或新的实验。

## 1. 此次究竟优化什么

固定原 before checkpoint θ₀、同一已保存 recursive gradient g₀、原八个训练输入/目标、actual count16/codec profile及研究价格。完整目标是八个条件终端CE的均值：
\[
C_i(\theta)=-\log\sum_{\ell=1}^{73}w_{i\ell}(\theta)
 e^{-[G_{i\ell}(\theta)-c_{i\ell}(\theta)]},\qquad
J_A(\theta)=\frac18\sum_{i=1}^8 C_i(\theta).
\]
每个 \(w_{i\ell}=n_{i\ell}/1024>0\)，每context总和1；G由该叶完整四模态cache的原codec质量计算。它不是normalized soft proxy，也不是 \(-\log\{\frac18\sum_i e^{-C_i}\}\) 的pooled CE。费用表固定，但候选的路径质量改变，期望费用可以不同。

原方向来自另一目标的梯度。这里仅用它提出三个有限候选，再由actual目标判定；不称作actual目标梯度、Armijo线搜索或收敛算法。此次方法是在已见原训练失败后提出的开发修订，不倒写成原单步实验的事前协议。

## 2. 三候选必须从同一原件出发

实数记号为
\[
a_0=\frac{1/8}{\max(1,\|g_0\|_2)},\quad
\lambda=(1/4,1/16,1/64),\quad
\theta_k=\Pi_{\mathcal B}(\theta_0+\lambda_k a_0g_0).
\]
所以三个步长分子的确是 \(1/32,1/128,1/512\)；若原梯度范数大于1，不能将这三个数直接当作未归一化的乘数。

实现应绑定原 before 22块、recursive gradient 18块、原 norm/step词与布局。不要把 native对照梯度替换进来、重求梯度、重算新方向，或把第一个候选作为第二个的起点。四块unused flow逐字保留；零梯度块也完整留存。

推荐明确复用原保存binary64步长词 \(a_0\)，分别计算 \(\mathrm{fl}_{64}(a_0\lambda_k)\)，保存三个实际步长词。若实现选择从分子重新除以原范数，必须显式记录该逐式合同，不能仅凭实数等式声称所有极端浮点情形逐字等价。

每个active元素保持原算术顺序：提升原参数/梯度到F64 → 单独乘法 → 单独加法 → 原box clamp → cast回原dtype。不得用已经clamp/cast过的原after差值再缩放，不得融合乘加或改变box。实数投影的位移上界与实际F32 word delta分开记录，后者不强制等于理论步长。

before是新Stateful载入head8后那份已核参数与生成律，不是旧MLP/head8生成律。必须绑定其原完整actual输出和输入、目标、价格、源码身份，不能静默换一个较差baseline。

## 3. 精确质量门与有限表保证

定义同一固定均匀训练面板上的
\[
Q_m(\theta)=\tfrac18\sum_{i,\ell}w_{i\ell}q_{i\ell m},\quad
\overline G(\theta)=\tfrac18\sum_{i,\ell}w_{i\ell}G_{i\ell},\quad
V(\theta)=\tfrac18\sum_{i,\ell}w_{i\ell}
 {\bf1}\{\text{该叶四个payload均decode valid}\}.
\]
q、G、w及这些期望用原Fraction规则逐项求和，比较不经浮点容差；G须先逐叶取 \(\sum_mq_m/8+\min_mq_m/2\)，再取期望。四个modal均值不下降不蕴含G不下降，因此独立G门有实际意义。

已定候选门为
\[
\widehat J_A(\theta_k)-\widehat J_A(\theta_0)\ge10^{-6},\quad
\overline G(\theta_k)\ge\overline G(\theta_0),\quad
Q_m(\theta_k)\ge Q_m(\theta_0)\ (\forall m),\quad V(\theta_k)=1.
\]
三个候选都完整生成和留存后，按λ由大到小选首个通过者；若全部完成但无一通过，返回原before。不是选CE最大的候选，不追加更小步，不沿失败候选续走。任一候选缺失、异常或保全不完整应标为执行不完整，不能与“完整三候选均未通过”合并。

**有限表结论。** 若接受某k，固定表上四个Q和G的不下降由门本身直接成立；若无接受，参数回到θ₀，同一确定评价合同下各量相等。由于所有context权重及73叶质量严格正，V=1等价于所有这些终端cache都valid。证明只是正权重平均与确定选择，无需代理到实际的误差传递定理。

这个结论只针对八输入的加权均值，不保证每个context、每条叶或每个单独payload质量不降。valid沿用原decoder标志；原源码将 text_valid_nonempty 另列，空但有效的UTF8不能自动称作完成。正确配对优势也不在已定接受门中，应完整报告原字段，但不能临时把它加入门或宣称正CE排除了输入无关输出。

## 4. CE的1e−6是工程决策余量，不是统计保证

门中的 \(\widehat J_A\) 是已固定稳定F64评价程序的结果；保存所有八个C、mean、pooled及差分，不用舍入后的展示值选点。未给数学舍入上界时，只能严谨称“所保存计算值增加至少1e−6”。

若另有已证明误差 \(|\widehat J_A(\theta)-J_A(\theta)|\le e_\theta\)，则
\[
J_A(\theta_k)-J_A(\theta_0)
\ge10^{-6}-e_{\theta_k}-e_{\theta_0}.
\]
只有误差和严格小于该门槛，才由此推出真实表示概率/奖励所定义CE严格上升。reader的工程一致性容差、两实现差值或重复计算稳定都不自动构成这个上界。本方法不要求另建区间算法，也不把现有容差升级成证明。

完整73叶枚举没有路径Monte Carlo抽样误差，但训练输入的选择、指标失配和总体泛化风险仍在。584叶不是584个独立训练样本；三次候选评价也不是三个独立复制。该余量不是置信区间、显著性水平或新输入保证。

## 5. 不连续性决定“缩小步长”没有必然成功保证

固定所有实际payload、codec反馈、公开状态上的count向量和路径费用时，actual评价在对应参数区域内可以完全不变。跨过text argmax/EOS、像素/PCM舍入或largest-remainder排序边界后，输出、反馈、后继state和终端质量会离散改变。F32概率还包含原词舍入边界。

尤其uniform五动作的确定破平手给counts(4,3,3,3,3)；足够小但跨过实际词/排序边界的logit变化可把一个count移到另一动作，TV为1/16。因此更小λ可能更好、更差、相同，或三者全落在同一平台；不能用光滑目标的descent lemma保证有限候选中存在通过者。

若before落在实际目标的固定平台内，所有足够小候选都因严格CE增益门失败，这是正确的“不更新”结果，不应再降低门槛。该门还可能拒绝CE上升但某模态均值下降的有用权衡；这是事先指定的保守取舍，不是优化器错误。

## 6. 实现审阅的几个必要点

1. 每个候选从原参数词独立构造并保留完整22块、18块原梯度引用、步长词、clamp计数和实际word delta。相同after词也要保留三个预定标签，不据此改候选集合。
2. 对每个候选重新生成完整actual反馈树；不能只在原payload表上重加权来代替新参数的输出。共享public-key注册表按候选模型身份建立，不能把旧checkpoint的state/key/后验缓存跨模型复用。
3. 生成接口继续不接targets/quality；完成该候选的全部八树后才评分。每context9个决策state、76个payload、73个终端和81条边保持原合同，所有失败前缀保留。
4. 接受门只读原codec评分与相同研究价格。四模态q、G、fee、STOP/depth、valid/nonempty和已定义配对诊断分列；降低费用不冒称内容改善。新生成、序列化和三次搜索的实际wall/work另报，固定价格不是其真实资源费。
5. 只在三个完整结果及原件门均完成后写最终选择。未通过候选与原大步失败结果均保留；不要将无通过者写成科学计算失败，也不要将运行异常写成已证无可行候选。
6. 该方法使用训练targets作离线选择，actor仍只读原公开状态；部署不携带目标或私有context索引。训练侧离线选择合法，但并不消除对这八输入的自适应选择偏差。

此设计能闭合一个窄问题：“原方向的三个预定缩小提议中，是否存在满足所定实际训练表门的checkpoint？”它不能单独证明生成器学到条件内容、一般recursive NDU改善、共享NN全局最优或新数据泛化。持续改超参再使用同八输入会继续扩大自适应开发历史，须如实标明，不能把保持eval未触碰改写为已有泛化证据。

## 固定来源

- [原joint_recording.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/185d1384ab4e639d5d942301bb061aecc5fab003/research/ndu_stateful_joint_update_20261223/joint_recording.py)，SHA256 de1d0d187bf1c99d0c833bb2dc8b70ddcf77bbd5371dc6ac2a21711a303a20ca：原18块梯度、F64逐式投影和22块完整保留。
- [原joint_update.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/185d1384ab4e639d5d942301bb061aecc5fab003/research/ndu_stateful_joint_update_20261223/joint_update.py)，SHA256 b7815ff6bf7fe29a27c3d83cb3b8da6c52fc80165816f90504e2f95fc2203a11：八训练输入和mean conditional目标。
- [实际生成器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd166db8a1c78668a035a2f52241d38a07f0a806/research/ndu_stateful_actual_20261223/stateful_actual.py)，SHA256 deebac6a0d652a843f4f5daa3e365fe67d32a0a264d9603b248d3393278f0632：完整count16/decoded-feedback树。
- [原实际评分](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd166db8a1c78668a035a2f52241d38a07f0a806/research/ndu_stateful_actual_20261223/stateful_actual_records.py)，SHA256 855c9435980a3bdbbf78f2e508d6697f19a82eba480f37e6e4b0da8e229fbd3a：Fraction质量/费用、valid与nonempty分列。
- [已有soft→actual误差说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c58b463e15e2c41248dde459b94deeb02bd32cb/research/ndu_soft_actual_transfer_20261223/SOFT_ACTUAL_TRANSFER_ZH.md)：三类失配与CE工程界限。此处改用直接actual门，不声称那些误差已经消失。

## 最终协议附注：valid 与文本非空双门（执行前补明）

本附注是版本2相对版本1的唯一增加。版本1全文及其原件（10048 B，SHA256 89e632917b9fca52b711295e1baa7c6a0c1cd670e8d7aa8313a09e2669042dc2）保留。本附注覆盖§3早期接受式只列 \(V=1\) 的不完整写法；此前对两字段含义的区分仍然有效。

最终接受协议同时要求：
\[
V(\theta_k)=1,\qquad
T(\theta_k):=\tfrac18\sum_{i,\ell}w_{i\ell}
 {\bf1}\{\text{该叶text decode valid且内容非空}\}=1.
\]
对应原实际评分字段精确为
**all_payloads_valid_probability == 1**
并且
**text_valid_nonempty_probability == 1**。
两者使用原Fraction概率精确比较，不用浮点容差，不相互替代。

因此，通过者除原CE/四模态q/G门外，还必须使整个固定正质量支持内每个终端cache的文本有效且非空；这仍不是逐字target正确、条件语义成功或新输入保证。无通过者仍按原规则保留before，不为“使门可过”改变门槛或输出。

三个候选、原saved梯度与步长词、完整留存、最大步长first-pass、全部生成后评分以及异常保全规则均不变。该补明在新候选科学执行前固定；本文件只记录方法合同，未执行候选或增加任何资格/测试。
