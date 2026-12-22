# N6：固定实际 law 下单一 video-head 行更新的严格改善充分条件

本证明只说明一个通过下述实际门的有限候选严格改善当前递归 NDU，不保证提议存在或 LP 成功，不证明共享参数空间全局最优。它不是原生执行结果。

## 实际源码依据

| 对象／相关入口 | 正常 Git blob |
|---|---|
| N6 核心：write_one_row、verify_video_probe、verify_full_tree_records | 3dc0b90e6f0f2d26f53c1e9000a4e56834dd3abc |
| 模型：NeuralMedia.initial/head/advance、from_checkpoint | 281650ab9c84f747bf87d44b771c5837e12ae51b |
| 实际树：build_tree_text_memory、evaluate_tree、text_memory_tree_record | ae8ae423f7811f6b896e9da2039fe07a426b9b0f |
| Codec：quality、joint_quality、fee、q32 | 1e6ede5207f0a41ab642e5d551460e025e1b5f97 |
| 实际 NDU：snapshot、local、inverse、recursive | 496220f29ebef58f818ae9a0331ce38c8f664295 |
| N6 方法及候选范围 | 4087daef9e3fa3efa009dd7d2708c517eed1eaad |

上述对象已正常全文接收并核验身份；本推导审阅了核心、codec、tree、assessment、METHOD 全文及模型实际初始化、输出、状态转移、参数装载路径。其他训练算法不在本证明范围。

## 1. 前提与真实坐标

比较相同八 context、输入 bank、目标、mask、模型／codec／评估源码和冻结执行包装下的原 θF 与一个候选。只允许改变同一 video head 的一个输出行，即 16 weights 和 1 bias；其余 827106 个 F32 word 逐字不变。实际写入后仍独立检查 box4、相对原 θ0 的半径1/8，以及原全部96质量门。这里没有放松原可行域。

实际 assessment.snapshot 先精确计算
\[
r_\ell=\operatorname{joint}(q_\ell)-\operatorname{fee}(\operatorname{depth}_\ell),
\qquad
\phi_\ell=\frac{\operatorname{round}(2^{32}r_\ell)}{2^{32}}.
\]
不完整叶的回报为 -1，并保留失败记录。reward 与 φ 都必须处于原 [0,1] 域；不裁剪、不丢弃负值。原、候选均须 domain_and_complete。以下“叶坐标”就是该扣费后的真实 Q32 坐标，不是未扣费质量或浮点代理值。

## 2. 24 个早期完整输出冻结状态与公共分组

每 context 的 early video payload IDs 恰为 3、58、67：初始输出及第一次 video refine 的两个创新符号。共8×3=24个，必须完整 raw bytes 相同。其余早期模态参数不变，最终完整树还实际核对其输出。

模型 initial 只读固定 adapter 和相同 embedding/mask，所以 h0 及持久文本 memory c 相同。初始各模态的完成状态相同。第一次 refine 的 action、完整 raw bytes、解码反馈相同，且 flow 参数不变，因此 advance 的所有输入和 h1 相同。policy 参数和实参不变；实际 state hex、policy words、legal menu、counts 再逐项核对。

树的 root key 为 (h0 words, mask words)，continuation key 为 root key 加 (action, early raw)。key 不包含 checkpoint SHA、候选名称、创新符号或隐藏 context ID，from_checkpoint 不运行随机 initializer。因此全部公共 key 的相等关系、跨 context／创新的别名分组保持不变。early 之后只有终端输出，不再反馈到下一决策节点。

结论是原连续 floor-mixture law、fine64 law、Hamilton16 law、完整条件概率、公共 partition、叶路径和 fee 均固定。完整 actual policy_nodes、first_branches、decoder states、合法／完成状态和 leaf counts／fees 的相等门仍不可省略。本证明不以“只冻结 policy 参数”替代上述归纳，不外推到不同 host／Torch／包装的可移植性。

## 3. 整数 SSE 改善传入扣费后的 Q32 坐标

每个视频有12288个 RGB字节，精确 codec 质量为
\[
q=1-\frac{\mathrm{SSE}}{D},\qquad
D=12288\cdot255^2=799027200.
\]
128个终端 video 输出要求其他12287个像素不变、选中像素 SSE 不增。若预选正质量终端旧绝对误差 d≥2，且实际新误差≤d−1，则
\[
\mathrm{SSE}_{old}-\mathrm{SSE}_{new}\ge d^2-(d-1)^2=2d-1\ge3.
\]
其余模态质量不变，且
\[
\operatorname{joint}(q)=\frac{\sum_{m=1}^4q_m}{8}
+\frac{\min_m q_m}{2},
\]
所以该完整叶的 joint 增量至少为3/(8D)。depth／fee 不变，净回报具有相同增量。精确整数关系
\[
3\cdot2^{32}=12884901888
>2\cdot8D=12784435200
\]
说明该实际事件足以跨越 Q32 格点；codec 使用 Fraction／整数与 ties-even round，不是浮点质量近似。

最终仍直接检查全部8×73=584个实际 reward_q32_raw 非减，至少一个原 count>0 的叶严格增加。这个门排除“只在 F64 提议图上改善”、零质量叶改善或不完整叶仍被记作 -1 的情况。SSE 提议本身不替代它。

## 4. 固定 law 的局部严格单调性

对固定非负归一化 p 和 x∈[0,1]^n，令
\[
\mu=\sum_i p_ix_i,\quad
V=\sum_i p_i(x_i-\mu)^2,\quad
R(x)=F^{-1}(\mu-V/4),\quad
F(u)=9u/8+u^3/64.
\]
有0≤V≤μ(1−μ)，因此0≤μ−V/4≤1，且R∈[0,1]。对任意p_i>0，
\[
\frac{\partial(\mu-V/4)}{\partial x_i}
=p_i[1-(x_i-\mu)/2]\ge p_i/2>0.
\]
又
\[
0<F'(u)=9/8+3u^2/64\le75/64,
\]
故
\[
\frac{\partial R}{\partial x_i}\ge(32/75)p_i.
\]
所以所有叶坐标非减、一个正质量坐标严格增时，固定条件 law 的局部 CE 严格增。域在递归中保持，结论可逐层使用。

## 5. 公共别名混组及全局定量下界

actual recursive 对同一 root public key 的 n 个 context 使用 prior n/8。一个 continuation group 的权重为 p(c,leaf)/n，总质量为 M；内部归一化权重为 p(c,leaf)/(nM)，外层该组权重为 M。若叶的原质量为 p(c,leaf)>0，则 M>0；两层导数与正 prior 相乘，得到
\[
\frac{\partial U}{\partial\phi_{c,\ell}}
\ge\frac{n}{8}\,(32/75)M\,(32/75)
\frac{p(c,\ell)}{nM}
=(32/75)^2\frac{p(c,\ell)}8.
\]
所以别名混组不吞掉严格性，公共组大小与质量恰好相消。对 legacy Hamilton16，
p(c,leaf)=count/1024。若count≥1且实际ΔQ32≥1，沿固定 payoff 算子的线段积分给
\[
\Delta U\ge
(32/75)^2\frac1{8\cdot1024}\frac1{2^{32}}
=\boxed{\frac1{45000\cdot2^{32}}}>0.
\]
直接 STOP 只经过一层，仍可使用这个较弱下界。该线段只是固定 law 的 payoff 比较工具，不要求连接两个 checkpoint 的整条参数路径保持 codec cell 或可被共享 θ 实现。对其他 law，严格性要求改善叶在相应 law 下有正质量；原全菜单连续／fine64 law 的各动作质量均至少1/16，故满足这一条件。

## 6. 必须保留的实际验收与范围

实际新 NDU lower > seed upper 仍是独立必需门。上述证明及粗下界不替代80-bit enclosure、原96门、domain／complete、原参数半径、原 fee／state／law 检查或独立 cold。F64 atanh bins／17变量 LP 仅提出候选，actual F32／codec／完整树决定其可行性。无可行事件、LP不可用或实际门失败均应无更新，不由本证明保证存在。

这是监督训练 targets 下的有限局部步骤；不证明全参数凹性、任意 continuation 可拼接、Bellman矩形性、Merton/HJB全局最优、raw encoder 完成或在线未知 targets 的效用预言机。warm 的真实成功及后续 cold 结果必须另行接收，本证明不预造它们。H调用0，产品／科学实验0，ref更新0。
