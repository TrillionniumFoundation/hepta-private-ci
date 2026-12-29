# 全94输出律怎样接入当前真实GC递推

本稿以已固定 `gc_objective.py`、`gc_reverse.py`、`gc_cells.py`、`text_law_bridge.py` 和实际raw-flow为依据；准确原文件身份另列SOURCE_READ_PINS。没有执行任何函数。下面是实数表达式的链式法则，不是对F64舍入、64次二分或hard codec求导。

## 1. 终端层

对row i的9个实际node k，完整生成/封存/评分后有固定94个joint hard值`u_ikc`。新终端定义

\[
G_{ik}=C_\eta(\ell_{ik},u_{ik}),\quad
C_\eta=-\eta^{-1}\log\frac{\sum_c e^{\ell_c-\eta u_c}}{\sum_c e^{\ell_c}},\quad\eta=4.
\]

五列各有自己的真实hard表，I/A/V三表在同node的94字符上为常数。令prior为π，风险posterior为q。固定表时

\[
dG_{ik}=\sum_c\frac{\pi_{ikc}-q_{ikc}}{\eta}\,d\ell_{ikc}.
\tag{1}
\]

一般式还含`Σq_c du_c`。本稿将其置零的依据是 `STRUCTURAL_INVARIANCE_ZH.md` 中逐函数的数据依赖证明：在唯一可变的 `T_bias[0,:]` 族内，physical state、其余 logits/numeric 输出和费用不依赖该向量；每个指定字符的生成器覆盖整个可变94窗，随后按相同固定长度序列完成 codec。因此每个强制输出及其固定目标 payoff 在整个被准入族内恒定，故其邻域导数为零。两个端点的 invariance 核验仅检查实际执行是否遵守这个结构，不能单独证明中间或邻域恒定。扩展W、其它槽、numeric生成器、mask或输出到物理状态的反馈后，必须重作依赖证明；不得沿用本结论。

`text_block.forward` 的首槽局部真实表达式为 `head+β(Wf+b)`。common输出和同owner的text候选都含同一βb；实际active raw表达式为 `parent+α(candidate−parent)`，故在固定α和state时该共同偏置系数仍为β。其余模态carry文本。因此这张固定图上的实数bias Jacobian是βI；beta是实际owner的固定值，不能无依据代成1。实际F64反向仍使用完整原GC链，不据该简式重写已运行返回或假装IEEE导数。

## 2. 原C0与费用位置

一模态两child先减同一原terminal费t：`v_−=G_−−t,v_+=G_+−t`。原两个正质量词归一为w_−,w_+，固定increment span `d=x_+−x_−>0`。两点回归斜率

\[
z=(v_+-v_-)/d,
\qquad (1+\rho)y+\kappa y^3=w_-v_-+w_+v_+-A\tanh^2z.
\]

记`D=1+ρ+3κy²>0`、`r=2A tanh(z) sech²(z)`，在law、span、ψ固定处

\[
\gamma_-:=\partial y/\partial G_-=(w_-+r/d)/D,\qquad
\gamma_+:=\partial y/\partial G_+=(w_+-r/d)/D.\tag{2}
\]

共同terminal费的导数为`−1/D`，原current费在C0逆外扣，随后dynamic_root也在action value处扣；Stop用`G_stop−static_total[15]`，row的critic费在action CE之后扣。文本selector没有重新收这几项费。全94枚举额外离线工作需要新完整资源账，但不能未经声明改成按概率缩水的规范路径价。

child单调当且仅当`−w_-≤r/d≤w_+`，两敏感度和为`1/D`。不能从“概率正”推断任意饱和C0都有正child bars。当前合法共同盒/原参数门必须由实际固定源保持；若另改风险偏好或域，应重新准入。

## 3. root的风险倾斜权重

令a_i为原5行动value，raw-log action CE为`R_i`，扣critic后为row value。令`p_i^ctx`为原context CE的value posterior，`p_ia^act`为原action CE的value posterior。它们在raw与normalized CE的value偏导相同，但两标量本身相差总质量项。

固定这张图的策略/event/ψ/费用对bias不变时，joint的leaf权重为

\[
\lambda_{i,stop}=p_i^{ctx}p_{i,0}^{act},\qquad
\lambda_{i,m,\pm}=p_i^{ctx}p_{i,m+1}^{act}\gamma_{i,m,\pm}.\tag{3}
\]

从而

\[
\frac{\partial J}{\partial b_c}
=\beta\sum_{i,k}\lambda_{ik}\frac{\pi_{ikc}-q_{ikc}}\eta.\tag{4}
\]

这不是以原路径概率乘普通reward的REINFORCE；context/action都经过风险倾斜，C0还含非线性风险与隐式逆的γ。若γ有负项，上游λ也可能为负，不能沿用正权重共同字符充分条件。

实际 `gc_reverse._row_scalar` 正好先context payoff bar、action payoff bar，再J列native child bars；终端输出bar随后由同一active/common/root VJP传回共享参数。`native.full_state`已包含ψ链，诊断coefficient bars不得再加一次。本94-bias不改变physical state、kernel、actor inputs或ψ的断言由上述结构性证明给出，两端点另核实际实现；一般共享W更新会改变这些量，式(4)不能代替其完整反向。

旧runtime的J action/context使用raw-log CE。对于保存log质量ℓ，`C_raw=C_norm−log(Σexpℓ)/η`，其log质量bar为`−q/η`而不是`(π−q)/η`。当前仅bias族经invariance保持这些outer log词，因此质量项是同一常数；仍保留原raw J名称和原F64算术，不把它伪称数字消费者normalized J。terminal全94律本身使用normalized CE，不能误用raw bar。

## 4. 四质量与同温度的可折叠范围

四gross H依源码按terminal、两事件、五行动、两context都作同η归一CE；在实数定义、给定正law下可把指数和逐层展开为9×94的条件路径和。它们没有原J的C0逆、耗散和现金费。J因此不能直接按同一展开拍平成线性期望。

固定bias族且所有数字回报/事件/行动law不变时，H_I/H_A/H_V在该族恒定；H_T可变。所有层仍完整保存真实返回和两路CE定义。若实现F64词比较有不同，必须按完整实际结果报告，不能用实数恒等式覆盖。给定原目标只要求J时，四H是取舍诊断；增设floor属于另一个明确规范目标。

## 5. 两点接受和部署的边界

一次正代理内积不保证实际J上升；box投影、F64落点、硬输出的族外改变以及值域失败都可阻断。合法候选必须完整重生成、重新seal/读回、用同target/同定义重评whole J和四H，才作预声明的有限端点比较。全局共享bias梯度恰为零也不构成所有非局部更新、其它输入或状态下不可能改善的证明。

输出律的新CE定义可由输入可见logits驱动实际categorical输出，但本包尚无可部署全轨迹采样器。原GC仍离线枚举2×4 paid分支，16ticks/事件law/退出时间/规范费用和完整生成轨迹需要一一匹配。仅实现终端94分类抽样不能给原C0强加一个不存在的部署律。
