# 非收缩状态迁移与异步分段 Cell 误差界

日期：2026-12-31。对象是明确声明的双轨误差比较系统，结论是充分条件。本文不给实际 Agentd、任务收益或一般 RSI 授予资格。

## 1. 查重、继承与增量

固定 main `8e58696` 已有 [ASYNC_THEORY.md](../cell_system_review_20261229/continuation_7ecbb/ASYNC_THEORY.md) 的固定维数异步历史窗证明，以及 [THEORY_V2_ZH.md](../cell_system_review_20261229/graph_composition_v2/THEORY_V2_ZH.md) 的同步矩形迁移、物理尺度与 exact MEM 例外。[gain_bounds.py](../../tools/hcsn/cell_graph_20261229/gain_bounds.py) 的固定 blob 是 `b17f52334451db7aef60be5869477a8d891fe6c5`。

本次不是首次提出矩形迁移。本次允许单次迁移 **a≥1**，把它和异步段的完整延迟历史收缩组合，给出驻留步数、残差与版本切换的分段递推，并实现包含待处理消息的有限记录检查。

## 2. 阶段与历史

阶段 k 的维数 n_k、权重 w_k>0、延迟 D_k≥0、公平窗 B_k≥1、共同增益 q_k∈[0,1) 固定。双轨状态差的误差上界 e 逐项非负。事件 t 将状态 t 更新到 t+1，更新坐标满足

\[
e_{k,i}(t+1)\le\sum_jG_{k,ij}(t)e_{k,j}(t-d_{ij}(t))+r_{k,i}(t),
\quad G_k(t)\ge0,\quad G_k(t)w_k\le q_kw_k.
\]

未更新坐标保持；0≤d_ij≤D_k；每个完整滑动 B_k 事件窗更新全部坐标。两轨的分支、输入和事件差必须被共同合法比较域及扰动覆盖；不能把同输入局部界自动应用于动作已分岔的闭环轨迹。设 r_i/w_i≤R_k，S_k=R_k/(1−q_k)，L_k=B_k+D_k。阶段初始历史包含 −D_k,…,0，定义

\[
M_k=\max_{-D_k\le s\le0,i}(e_{k,i}(s)/w_{k,i}-S_k)_+.
\]

已有异步证明给出整个历史窗而不仅是当前状态的界：

\[
H_k(t):=\max_{t-D_k\le s\le t,i}e_{k,i}(s)/w_{k,i}
\le S_k+q_k^{\lfloor t/L_k\rfloor}M_k.\tag{1}
\]

阶段持续 N_k 个事件，记 c_k=q_k^floor(N_k/L_k)，约定 0^0=1。短于 L_k 的阶段不能据此获得历史窗收缩；不能把被迁移打断的阶段合算为一个未中断的公平窗。

## 3. 矩形迁移和残差

T_k∈R^(n_(k+1)×n_k) 可以带符号。对迁移后的每个初始历史槽 s，假设双轨差分满足

\[
\Delta x_{k+1}(s)=T_k\Delta x_k(\sigma(s))+\zeta_k(s),
\quad |\zeta_{k,i}(s)|\le\delta_{k,i},\quad\delta_k\ge0.\tag{2}
\]

所有 σ(s) 必须在 (1) 覆盖的旧历史窗内。残差包括参考/目标语义不一致、reset、量化、舍入和未被 T 表达的项；执行成功不推出 δ=0。若仅有误差上界，可直接要求 e_new≤|T|e_old+δ。

\[
\boxed{a_k=\max_i\frac{\sum_j|T_{k,ij}|w_{k,j}}{w_{k+1,i}},
\qquad b_k=\max_i\frac{\delta_{k,i}}{w_{k+1,i}}.}\tag{3}
\]

逐行三角不等式给出 ||T_kv||_(w_new)≤a_k||v||_(w_old)，其中 ||v||_w=max_i |v_i|/w_i。a 是精确算子范数：选最大行 i*，取 v_j=w_old,j sign(T_i*j)，该行达到 a，零元符号任取。因此不能用有符号行和替代绝对行和。

对所有新历史槽取最大值得

\[
H_{k+1}(0)\le a_kH_k(N_k)+b_k\le a_k(S_k+c_kM_k)+b_k.\tag{4}
\]

## 4. 分段递推与驻留条件

对下一阶段基线 S_(k+1) 中心化，由 (4) 得

\[
\boxed{M_{k+1}\le[a_kc_kM_k+a_kS_k+b_k-S_{k+1}]_+.}\tag{5}
\]

令 p_k=a_kc_k、d_k=[a_kS_k+b_k−S_(k+1)]_+。由 x≥0 时 [x+y]_+≤x+[y]_+，

\[
M_{k+1}\le p_kM_k+d_k,\quad
M_K\le\Big(\prod_{j=0}^{K-1}p_j\Big)M_0+
\sum_{i=0}^{K-1}\Big(\prod_{j=i+1}^{K-1}p_j\Big)d_i.\tag{6}
\]

若存在统一 ρ<1 使 p_k≤ρ，且 d_k≤d*，则

\[
M_K\le\rho^KM_0+\frac{1-\rho^K}{1-\rho}d^*.\tag{7}
\]

在上述统一 p_k≤ρ<1 条件下，若 d_k=0，则阶段起点的超额误差衰减；若还存在 sup S_k<∞，则阶段内归一化历史误差统一有界。将结论转换成固定物理单位的跨版本误差还需要统一 0<m≤w_(k,i)≤M<∞，且坐标语义可比较。只给每版本一个任意归一化，可能掩盖实际发散。

可用精确有理数检查的充分驻留条件为

\[
a_kq_k^{\lfloor N_k/(B_k+D_k)\rfloor}\le\rho<1.\tag{8}
\]

这是充分而非必要条件；检查失败不证明真实系统必然不稳定。q=0 时至少完成完整历史刷新周期才令 c=0。S、a、b 或范数改变时必须重新计算，不能只沿用旧 q。

## 5. 完整历史、消息、epoch 与 fence

定理应用于迁移的线性化边界，需满足以下接口前提：

1. 旧段停止接纳将改变本次快照的写入，绑定源版本、epoch、fence、参数与逻辑时钟；得到一致的当前状态、完整延迟历史和全部在途消息切面。
2. 每个新历史槽都按 (2) 迁移或初始化，并计入残差。不能只迁移当前状态，把历史隐式保留成旧坐标；reset 也不能在比较系统外发生。
3. 每个旧消息要么在旧段边界前处理完并反映到轨迹，要么明确丢弃，要么迁移后重新绑定新版本、epoch 和 fence。重新绑定保留来源年龄与身份，必须指向已核验的新历史槽。
4. 新 owner 只接纳新 epoch/fence 合同下的消息。旧 owner 或迟到网络消息不能再次提交。检查器中的整数递增是有限记录约束，不等于真实并发原子性实现。
5. 新阶段重新开始自己的滑动公平窗和延迟约束；迁移期间不得插入未入账的更新。

实现选择一个明确的充分子类：D_new≤D_old，按同年龄迁移旧历史的末 D_new+1 槽。所有待处理消息的误差向量必须绑定旧历史槽；每条消息恰有 discard 或 rebind。更老消息只能在边界前处理或丢弃，不能改小年龄使它看起来新鲜。增加延迟窗需要更长的真实保留历史及对应误差界，目前检查器直接拒绝。一般插值、历史重建和跨年龄映射需额外残差证明。

队列清单的完整性、消息来源真实性、fence 在真实网络中的执行均是外部证据义务；提供者可以遗漏消息，因此纯 Python 的有限记录通过不能认证真实队列。零 pending 只表示提交清单为空。原有 typed split/genesis/fence 是实现基础，本验证器不替换运行平台的采用权限。

## 6. exact MEM 的 gain=1 例外

精确保留记忆 m(t+1)=m(t) 的两条轨迹如果初始值不同，则误差恒定。包含该恒等坐标的 G 不可能对正权重满足 G w≤q w、q<1。检查器明确拒绝，并非把记忆改成遗忘机制来满足公式。

可将记忆作为外部有界子系统：另证 E_m(t)≤M_mem，且活动误差满足 E_x(t+1)≤ηE_x(t)+βE_m(t)+ε，η<1，β,ε≥0。活动部分使用扰动预算 βM_mem+ε，再进入段内证明。记忆初始相同不保证后续写入/地址/拒绝/reset 分支相同；这些变化需要不变量或显式跳变预算。若新的写入或迁移破坏该记忆界，组合证明停止适用。

## 7. 独立反例与有限验证

| 检查 | 精确构造 | 结论 |
|---|---|---|
| 符号抵消 | T=(1,−1)，旧权重(1,1)，差分(1,−1) | 输出差为2；用有符号行和0会错，a=2 |
| 只看当前状态 | D=1，历史(100,1)，下一步从旧槽读取一半 | 合法新误差50；当前误差1不是完整历史预算 |
| 漏计 reset | T=1，当前误差1迁移到9，δ=0 | 拒绝；δ=8才覆盖该跳变 |
| 迁移过频 | q=1/2、B=1、D=0、R=b=0，每1步用T=3 | p=3/2，阶段起点误差按(3/2)^k增长 |
| 延长驻留 | 相同系统每2步用T=3 | p=3/4，阶段起点按(3/4)^k下降 |
| 精确记忆 | m(t+1)=m(t)，初始误差1 | 误差不消失，q<1合同拒绝 |
| 范数膨胀 | 一维实际误差乘2，权重乘4 | 加权误差减半但物理误差增长，不能宣称物理稳定 |
| 迟到消息 | 源epoch/fence不匹配、漏处置或将age=1改为0 | 拒绝，不能借重绑定掩盖旧读 |

另对120个小型矩形带符号有理数矩阵枚举加权盒顶点，以独立的矩阵向量乘计算真实算子范数，与 (3) 对照。五阶段 1→2→1→3→1 的有限比较轨迹包含60次异步更新、四次迁移、四条保龄重绑定消息、扰动1/16及迁移残差1/32。

本地原始面板通过15项测试，报告 [MORPHOLOGY_LOCAL_QUALIFICATION.json](MORPHOLOGY_LOCAL_QUALIFICATION.json) 保留环境和精确分数。随后冻结的 V2 runner 已通过 HeptaRuntime 在 Colab CPU 实际执行：15 tests、0 failures、0 errors、exit 0；结果完整收齐，计算资源已释放。见 [原始结果](cloud_morphology/RESULT.json) 和 [公开执行回执](cloud_morphology/PUBLIC_RECEIPT.json)。V1 因适配器重复传入脚本路径，在数学测试开始前被 argparse 拒绝；失败身份和 stderr 摘要保留，V2 只修复该 CLI 兼容问题。检验有限记录不自动证明条件覆盖整个真实状态域，也不证明无限未来调度满足条件。

## 8. 代码、单文件 qualification 与边界

代码为 [morphology_bounds.py](../../tools/hcsn/cell_morphology_20261231/morphology_bounds.py)，独立测试为 [test_morphology_bounds.py](../../tools/hcsn/cell_morphology_20261231/test_morphology_bounds.py)。它复用原 fixed-dimension GainBound，不改变旧模块，不接入 Agentd。

运行：

    python3 tools/hcsn/cell_morphology_20261231/qualify_colab_v2.py --out morphology_qualification.json

[build_qualification.py](../../tools/hcsn/cell_morphology_20261231/build_qualification.py) 检查固定旧模块的Git blob身份，将旧模块、当前新模块及测试一起嵌入单文件 [qualify_colab.py](../../tools/hcsn/cell_morphology_20261231/qualify_colab.py)。只依赖Python标准库，子进程超时540秒，满足600秒预算。报告明确输出 agentd_qualified=false，并记录嵌入源SHA256、测试数、原始平台和墙钟时间。

为了让拒绝可解释，检查器选择较小的可验证输入域：最多64维、64阶段、旧/新延迟≤256，单阶段≤10000事件；new delay不能超过已保留old delay；每个迁移边界最多4096条完整源状态误差消息。外部输入只接受精确整数、有理数字符串或Fraction；浮点、bool、非正范数权重和负残差被拒绝。这些是验证器资源边界，不是数学定理的固有限制。

## 9. 与 HIA 原生标量层的连接

迁移公式给出 a·x+b。若 x 是某固定归一化单位中的非负整数误差上界，b_int 是该单位残差的向上整数界，并取 A=ceil(65536a)，则

\[
a x+b\le \left\lceil\frac{Ax}{65536}\right\rceil+b_{\rm int}.
\]

这允许独立检验 HIA 的向上仿射原语。需要先检查所有输入范围及除法见证，避免中间溢出；此处不以“原生原语完成”代替矩阵a、残差b、范数、历史、消息切面和真实owner的证明。若把向上输出作为实际动态状态而不只是上界，还须将舍入残差计入后续扰动R。

工程上需分别保留四类主张：数学条件及推导、精确有限比较系统测试、HIA原生算术正确性、真实Agentd接线与任务表现。前几项通过不能自动关闭后一项；已有Q61修复、typed split/genesis/fence也应保留各自原始证据范围。

## 10. 可复核反例图

![迁移驻留与范数缩放的精确反例](MORPHOLOGY_COUNTEREXAMPLES.png)

曲线由有理数公式逐点生成，数据见 [MORPHOLOGY_EXACT_COUNTEREXAMPLES.csv](MORPHOLOGY_EXACT_COUNTEREXAMPLES.csv)，绘图程序见 [plot_bounds.py](../../tools/hcsn/cell_morphology_20261231/plot_bounds.py)。左图按迁移次数比较；每次迁移前等待一步或两步会使用不同更新步数。右图显示归一化误差下降可与物理误差上升同时发生。这是解析反例，不是模型训练结果。
