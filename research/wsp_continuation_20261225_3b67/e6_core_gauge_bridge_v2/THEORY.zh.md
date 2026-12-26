# E6 renewal core 的尺度冗余与可辨识参数

## 结论和研究范围

在原 E6 renewal 模型的归一化坐标、固定外部时间、固定离散网格、固定 observation decoder 和固定 MLP 下，八个物理 raw 参数至少包含一个局部不可观测的尺度方向。沿该方向改变参数不会改变精确实数模型的生成元、条件状态分布、预测 bank 或六个动作得分。因此，参数变化幅度不能直接解释成能力变化；对 core 做定位和编辑时，应先区分可辨识的动力学变化与尺度重表示。

本文是对已固定源码的数学分析。有限精度字节等价、真实 Torch/NumPy 兼容性和模型质量另行验证；这里不报告新的训练或收益结果。

原始来源：

- [joint_kernel.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b69a046d886cf4c2a73c50e58197360ea15d8f5/tools/hcsn/digital_joint_20261102/joint_kernel.py)，10539 B，SHA256 0439cf12f4519c29b1b079adb2ebc66eb86a252c59a2754770acc58ed5cff0e9。
- [joint_model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_model.py)，10575 B，SHA256 250ec083ce30e11ea55c0347ed2fbc549be02a514e97c6da472699820afd3284。
- [原始冻结记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b69a046d886cf4c2a73c50e58197360ea15d8f5/tools/hcsn/digital_joint_20261102/FORMAL_SOURCE_FREEZE_ATTEMPT2.json)。本次恢复的 kernel/model/train/deploy/task/public feature 六份源码均与该记录逐字 SHA256 一致。

## 1. 生成元真正依赖哪些参数

记边界尺度为 \(b>0\)，扩散为 \(s>0\)，drive gain 为 \(g\)，drift bias 为 \(d\)，恢复速率为 \(\gamma>0\)。令 \(n=31\) 为内部网格数，归一化位置 \(u_i\) 固定，物理网格间距为
\[
\Delta x=\frac{2b}{n+1}.
\]
对外部符号 \(z\in\{-1,0,1\}\) 及可靠性 \(r\)，漂移为
\[
\mu=d+gz(2r-1).
\]
原有限体积生成元的相邻跳跃率为
\[
q_+=\frac{s^2}{2\Delta x^2}+\frac{\mu}{2\Delta x}
=\frac{(n+1)^2}{8}\left(\frac{s}{b}\right)^2
+\frac{n+1}{4}\left(\frac d b+\frac g b z(2r-1)\right),
\]
\[
q_-=\frac{(n+1)^2}{8}\left(\frac{s}{b}\right)^2
-\frac{n+1}{4}\left(\frac d b+\frac g b z(2r-1)\right).
\]
这两个式子直接代入原代码，不引入新的连续布朗近似。

下、上 refractory 状态以速率 \(\gamma\) 重新注入内部网格。重置分布使用截断高斯在归一化 Voronoi 区间的质量，因此仅依赖
\[
\rho_-=\frac{\operatorname{reset}_-}{b},\quad
\rho_+=\frac{\operatorname{reset}_+}{b},\quad
\tau=\frac{\operatorname{reset}_{sd}}b.
\]
对固定 \(n\)，生成元可写成
\[
Q=\mathcal Q(\alpha,\beta,\delta,\rho_-,\rho_+,\gamma,\tau;z,r),
\quad
\alpha=s/b,\ \beta=g/b,\ \delta=d/b.
\]
这里给出七个充分坐标；没有据此宣称这七个坐标在所有退化参数点都独立可辨识。

## 2. 精确尺度变换定理

取 \(c>0\)，使变换后的参数仍在原允许域内。定义
\[
(b,s,g,d,\operatorname{reset}_-,\operatorname{reset}_+,\gamma,
\operatorname{reset}_{sd})
\mapsto
(cb,cs,cg,cd,c\operatorname{reset}_-,c\operatorname{reset}_+,\gamma,
c\operatorname{reset}_{sd}).
\]
则七个充分坐标不变，因而任意允许 \(z,r\) 的生成元逐项相等。所有外部区间时长保持原值，于是
\[
Q'=Q,\qquad \exp(tQ')=\exp(tQ)\quad(t\ge0).
\]
这不是把时间也一起缩放的近似关系，而是同一时间坐标中的同一生成元。

原模型的初始质量由 normalized prior_distance 决定；observation emission 由归一化坐标的符号、可靠性和固定 confusion 矩阵决定，均不含绝对 \(b\)。在一个相同 public/state history 上，可对传播和 Bayes 更新逐步归纳：初始质量相同，每次相同 transition 相乘后质量相同，再乘相同 emission 并用相同正分母归一化，条件质量仍相同。

scheduled future bank 使用同样的未来 drives/durations，以及归一化阈值 \(-0.5,0,0.5\)。因此九个 bank 值相同。public43 特征不取物理 \(b\)。将这些量送入固定的 85→48→4 MLP，全部输出和
\[
q=(0,o_0,o_1,o_2,1-2\sigma(o_3),2\sigma(o_3)-1)
\]
相同。固定合法动作 mask 和最低索引平局规则下，决策也相同。

同一生成元还给出相同的离散状态路径分布、first-hit 时刻、refractory 占用和 reset 次数分布。物理幅值 \(X=bu\) 本身会缩放；若任务增加绝对幅值观测、固定物理阈值或依赖绝对 \(b\) 的奖励，上述输出等价的前提就不再成立。

## 3. 原 raw 参数中的局部零方向

原映射为
\[
b=.8+.4\sigma(a_0),\quad s=.35+.45\sigma(a_1),\quad
g=.9\tanh(a_2),\quad d=.2\tanh(a_3),
\]
\[
\operatorname{reset}_{+}=.6b\tanh(a_4),\quad
\operatorname{reset}_{-}=.6b\tanh(a_5),\quad
\gamma=.25+1.75\sigma(a_6),\quad
\operatorname{reset}_{sd}=b(.06+.06\sigma(a_7)).
\]
对有限 raw 值，上述前四个标量映射的导数均为正。令
\(b_0'=\partial b/\partial a_0\)，
\(s_1'=\partial s/\partial a_1\)，
\(g_2'=\partial g/\partial a_2\)，
\(d_3'=\partial d/\partial a_3\)。取
\[
v=
\left(
1,\frac{s b_0'}{b s_1'},\frac{g b_0'}{b g_2'},
\frac{d b_0'}{b d_3'},0,0,0,0
\right).
\]
则 \(D_v(s/b)=D_v(g/b)=D_v(d/b)=0\)，其余四个充分坐标也不变，所以 \(D_vQ=0\)。这是一条完整尺度轨道在当前点的切向量；离开当前点后，应沿曲线更新，而不是把固定 \(v\) 无限延长。

在精确实数和可微区域内，对任意只依赖上述模型输出的损失 \(L\)，有
\[
\nabla_a L^\top v=0.
\]
对应输出 Jacobian 的秩至多七，pullback Gauss–Newton/Fisher 矩阵含这个零方向。对真 Hessian，只能在损失驻点等满足相应条件的位置推出同样的零方向：一般位置的恒等式是
\[
\nabla^2L\,v+(Dv)^\top\nabla L=0.
\]
不能省去第二项而宣称任意位置的真 Hessian 都奇异。

原训练器的 AdamW 对 raw 参数施加 weight decay；该项不具有尺度轨道不变性，会对同一输出函数的不同参数代表施加不同偏好。这不证明原训练错误，也不意味着大部分训练时间消耗在该一维方向上；它说明原 raw 欧氏距离和正则项含有任务输出无法识别的表示选择。

## 4. 有限变换的允许域

对严格内部、有限 raw 参数，合法的 \(c\) 至少应满足
\[
.8<cb<1.2,\quad .35<cs<.8,\quad
|cg|<.9,\quad |cd|<.2.
\]
当 \(g=0\) 或 \(d=0\) 时，相应不等式不给额外上界。由于原 reset 相对均值、相对标准差和 \(\gamma\) 不变，其允许条件自动保持。仍应调用原 validate_physical 核对完整声明域和正跳跃率。

不能无条件把所有模型的 \(b\) 固定成 1：尺度轨道与原参数盒的交集可能不包含这个代表。可使用七维商坐标，并把“存在合法 \(b\)”作为可行域条件；若导出原八 raw 形式，则选取交集内的一个明确代表并保存转换关系。

## 5. 对 Weight-Space Programming 的具体意义

第一，GPT/Agent 对 raw 权重的解释应展示七个动力学坐标及其来源。单独称“增大 boundary 修复 first-passage”是不充分的，因为配套改变扩散与漂移可能保持整个过程不变。

第二，比较直接编辑与 BP 时，同时记录原 raw 范数、商坐标变化、实际生成元/transition 变化和任务输出变化。不能用 raw 范数大小给功能改变量排序。

第三，core 编辑需要同时维护 raw、physical、generators、tables 的一致性。仅修改 JSON 的 raw 数组而保留旧 tables，会让 Torch 再生成与 NumPy 部署执行不同的模型；这种不一致必须在进入质量比较前被拒绝。

第四，商参数化只能去除冗余，不能提供缺失的观测信息、修复状态别名或保证全局 NDU 改善。当前物理算子是 33 状态有限空间 CTMC，其原实现并非精确连续布朗 free-boundary 解。

## 6. 下一项可核验验证

预备验证固定父 checkpoint da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d，恢复原 4324 MLP 参数与 8 raw 参数，使用同一已保存 TRAIN 世界。先核 Torch 重建的 generator/table、mass、bank、score 与原 NumPy 部署的差异及实际动作，再对原 core 的八个参数进行有限差分/自动微分一致性检查，并检查尺度切向量的方向导数。

每次 forward、矩阵指数、backward 和参数临时扰动应分开计数；探针参数在内存中恢复原字，父文件不写回。该验证若通过，仅支持恢复和微分实现的正确性。新的拟合、候选选择、全局 NDU 评价及新 TEST 仍属于后续独立实验。
