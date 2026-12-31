# 全局 NDU 与模态质量：现有进展的接合及下一方向问题

本稿承接固定源码、已存实际结果和本轮质量门训练设计。读入范围固定到 ed6789cb36aea5bb955e1822433ff4c8e7bfb991 的八份文件，见 PRIOR_READ_BINDINGS.json；另观察到 main 为 e915f6d6b2dba68735120bdb46ef7637a980df3e，不将旧固定审计称为该 main 的全量审计。本稿新增数学接合与精确整数运算，模型、native、求解器调用均为零；不修改正在冻结的双臂菜单。

## 1. 复用已经存在的组件

自然文本小模型已有实际 encoder—HCSN—decoder 训练、前缀图梯度、checkpoint 重新加载和生成记录。其实际主体是输入条件化 Erlang/affine scan，不能当作 Brownian QVI/HX–Call/Risk/theta bank 整网已经训练。自然图像、语音、视频及四模态 baseline 的已有目录也不能因本轮只训练图像/语音而被归零。

同仓已有两项有限 HCSN–NDU 桥接：固定真实 HCSN 输出表上的非 entropic U/Z/Bellman 求解，及两日期 entropic 服务目标的五个 allocation logits BP。前者训练参数为零；后者有固定事件 law 和独立标量最优参照。它们提供接口和验证方法，尚不等于一般自然媒体、可学习转移律和全部参数的联合全局最优。

已有 HIA 盒域组件实际完成9,380次五 u64 ABI 派发/返回，状态1/0/2分别为6,022/3,343/15；32次 host 拒绝未派发 native。这里只读完整 HIA、driver 和原结果审查，不重放原执行。该组件评价一个有界整数不等式，不能替代真实模型值域、概率、浮点参数、Reset、成本或质量的外层绑定。

来源：[文本/HIA增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6789cb36aea5bb955e1822433ff4c8e7bfb991/research/hcsn_rollover_theta_20261229/LATEST_TEXT_HIA_DELTA_ZH.md)、[有限桥接增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6789cb36aea5bb955e1822433ff4c8e7bfb991/research/hcsn_rollover_theta_20261229/LATEST_NDU_BRIDGE_DELTA_ZH.md)、[HIA原结果审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6789cb36aea5bb955e1822433ff4c8e7bfb991/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native/RESULT_REVIEW_ZH.md)。

## 2. 当前训练盒域已经保序

当前固定128原子的概率为1/128，图像与语音终端量分别为
\[
Y_i^I=-\tfrac14-\mathrm{MSE}_i,\qquad
Y_i^S=-\tfrac14-\tfrac12\mathrm{MSE}_{i,\mathrm{valid}}.
\]
实际源把二者限制在 \([-2.25,-.25]\)，公共求解盒域使用 \([-4,0]\)。固定 \(\delta=1\) 时
\[
F(Y)=\mu-\beta(\sqrt{1+\operatorname{Var}_pY}-1),\qquad U=h^{-1}(F).
\]
严格递增的同一 \(h\) 使 F 与 U 的解集合及严格改进方向相同。若参数改变概率、成本或状态 law，须另计它们的导数，本节不抹去这些项。

尖锐盒域条件为
\[
\beta^2(1-p_*)^2M^2\le 1+p_*(1-p_*)M^2.
\]
运行时 binary64 字面值0.1精确等于 \(3602879701896397/36028797018963968\)，严格小于 \(101/1000\)。取保守有理 profile \(n=128,b=101,d=1000,M=4,\delta=1\)，原 HIA 判据的左右整数分别为2,632,510,864和18,416,000,000，余量15,783,489,136；完整计算见 EXACT_ARITHMETIC.json。这是整数数学核对，不是新增 HIA 调用。

所以原全局训练的质量不足不能归因于该 profile 的标量盒域保序条件失效。NDU 对每个 Y 单调，与沿神经参数更新时每个模态均值都改善，是不同命题。已有 sigmoid/tanh 末层凸域理论要求冻结上游隐藏表示与凸域；原全参数训练没有自动满足这些前提。

来源：[尖锐盒域推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6789cb36aea5bb955e1822433ff4c8e7bfb991/research/wsp_checkpoint_bridge_20261229_c072/NDU_SHARP_BOX_MONOTONICITY_ZH.md)、[真实解码器凸域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ed6789cb36aea5bb955e1822433ff4c8e7bfb991/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md)。

## 3. 保序 NDU 仍可牺牲模态均值：128原子的精确局部例子

这是数学构造，不是任何 checkpoint 的实测输出或训练失败轨迹。保持64个图像、64个语音和均匀概率。令图像32个继续值为 \(-1/2+(51/50)\theta\)，另32个为 \(-1-\theta\)，全部语音继续值恒为 \(-3/4\)。在零点附近这些值均处于原终端支持内。图像 MSE 两组为 \(1/4-(51/50)\theta\) 和 \(3/4+\theta\)；语音 MSE 恒为1。这里只构造可微损失族，不声称同一实际 HCSN 参数能够产生它。

在 \(\theta=0,\beta=1/10\) 时
\[
\mu=-3/4,\quad q=1/32,\quad
\mu'=1/200,\quad q'=101/400,
\]
因此
\[
g:=F'(0)=\frac1{200}-\frac{101}{8000\sqrt{33/32}}<0.
\]
符号等价于 \(101>40\sqrt{33/32}\)；两侧正且 \(10201>1650\)，故严格成立。取全局梯度上升方向 \(d=g\)，有 \(D_dF=g^2>0\)，而图像平均 MSE 的方向导数是 \(-g/100>0\)。连续可微性给出足够小的正步长，使全局 F/U 提升同时图像均值质量变差。

这个构造说明必须把模态质量作为约束或独立验收指标，不能从 NDU 保序性推出它。将均值与风险改成另一个标量，也不能凭定义省去该检查。

## 4. 下一方向子问题：保留质量门，改进候选方向

令固定训练分布上的全局目标为 \(G(\theta)=F(Y(\theta))\)，模态损失为 \(L_I,L_S\)。现有质量门要求
\[
G(\theta^+)>G(\theta),\qquad
L_m(\theta^+)\le L_m(\theta),\qquad L_m(\theta^+)\le B_m.
\]
B 是预先固定的 baseline。保留原可行点只维持这些不等式，不是一次严格更新；原点不可行时的初始化也不能记成优化改进。

在一个已绑定的当前点，取 \(g=\nabla G\)、\(a_m=\nabla L_m\)，考虑闭凸锥
\[
K=\{d:a_I^\top d\le0,\ a_S^\top d\le0\},\qquad
d^*=\arg\min_{d\in K}\tfrac12\|d-g\|^2.
\]
投影唯一，且由投影变分不等式分别代入0和 \(2d^*\)，得到
\[
(g-d^*)^\top d^*=0,\qquad g^\top d^*=\|d^*\|^2.
\]
故非零方向在一阶上严格提升全局目标，并不增加两种模态损失。

当前两个原始 predictor 不共享参数，两个均值约束分别作用于自己的块。在这个特定结构下，每块有显式投影
\[
d_m=g_m-\frac{\max(a_m^\top g_m,0)}{\|a_m\|^2}a_m
\]
（\(a_m=0\) 时取 \(d_m=g_m\)）。共享 encoder/context 后不能继续用独立块公式，须解同一个耦合投影问题。采用预条件度量也须固定正定矩阵、导数及对应的上升量，不能混用原来的归一化 slope。

### 一阶约束不等于有限步质量

若局部梯度 Lipschitz 常数分别为 \(H_G,H_m\)，且所有要求不增的模态满足严格下降 \(a_m^\top d<0\)，则
\[
G(\theta+\eta d)\ge G(\theta)+\eta g^\top d-\tfrac12H_G\eta^2\|d\|^2,
\]
\[
L_m(\theta+\eta d)\le L_m(\theta)+\eta a_m^\top d+\tfrac12H_m\eta^2\|d\|^2.
\]
取足够小的 \(\eta>0\)，可同时获得使用真实方向导数、参数 \(c\in(0,1)\) 的数学 Armijo 上升和模态不增，并从可行原点保留绝对 baseline 约束。结论需要线段留在声明的光滑邻域及真实梯度/误差界。

若 \(a_m^\top d=0\)，上述存在性不再自动成立。例如 \(L(\theta)=\theta^2\le0\) 在零点的约束线性化方向集为全空间，而真实可行集的切锥只有 \(\{0\}\)；任何非零有限步都不可行。因而投影后仍须执行真实前向与原精确质量门。六个固定步长全失败也不等于不存在更小步长，更不等于全局最优；它只给该冻结菜单的 KEEP。

原实现还有固定正误差余量，其接受阈值不随步长趋零。因此数学上“足够小”的存在性也不保证能跨过机器验收的固定余量。须保持浮点叶值、根误差包络和真实接受条件，不能把实数投影恒等式充作逐位机器证明。

## 5. 与本轮实际执行的分界

本轮双臂仍使用已冻结的原方向和全部六个 dyadic 步长，不能在看结果后替换为上面的投影。两臂同一可行初始化，质量臂额外检查两个模态均值及 baseline；任一臂 KEEP 后按配对规则停止。

投影方法若成为下一协议，必须先冻结新增梯度求值、代际/数据身份、浮点点积与零范数处理、公共候选预算及完整实际成本。额外 backward 不能记为免费。训练、验证、测试中已用于选择的数据继续按暴露状态标记。有限经验质量约束不等于未见数据语义质量保证。

同样，rollout token余额、本地tool wall duration、attempted-call遥测都不能直接代替训练物理成本或多输出联合 law。条件控制仍需完整 forward 状态、action/policy generation、关联的随机成本、decoder/reward及停止/Reset协议。HIA 可承载已界定的数值内核；其全模型收益须由相同质量和真实成本下的实测接线决定。

## 6. 正数接受余量对应一个有限步长区间

本节是给定真实梯度和局部光滑常数的数学推论，不改变已冻结的实验菜单。设 \(S=g^\top d>0\)、\(D=\|d\|^2>0\)、Armijo 系数 \(0<c<1\)，目标梯度的局部 Lipschitz 常数为 \(H_G>0\)。若接受条件另外要求固定正余量 \(\varepsilon\)，由前述二次下界，一个充分条件为

\[
(1-c)S\eta-\tfrac12H_GD\eta^2\ge\varepsilon.
\]

令 \(\sigma=(1-c)S\)、\(\Delta=\sigma^2-2H_GD\varepsilon\)。当 \(\Delta<0\) 时，这个二次充分条件对任何步长都不能成立；这并非真实目标无可行步的必要条件。当 \(\Delta\ge0\) 时，其精确解区间为

\[
\frac{2\varepsilon}{\sigma+\sqrt\Delta}\le\eta\le
\frac{\sigma+\sqrt\Delta}{H_GD}.
\]

还须与光滑邻域及各严格质量方向给出的上界 \(\eta\le-2a_m^\top d/(H_mD)\) 相交；\(H_m=0\) 时省去该项。若 \(H_G=0\)，全局充分条件改为 \(\eta\ge\varepsilon/\sigma\)。欧氏锥投影满足 \(S=D\)，因而 \(D\ge2H_G\varepsilon/(1-c)^2\) 是上述二次区间非空的条件。它说明固定正接受余量会形成梯度规模门槛，连续缩小步长并不能消除这个门槛。

真正机器执行还要为梯度误差、实际写入参数的舍入和目标区间宽度保留额外误差项；不能直接把这些数学根填入本轮六个候选，也不能将充分条件失败记作全局最优。该推论没有新模型、求根器或 native 执行。
