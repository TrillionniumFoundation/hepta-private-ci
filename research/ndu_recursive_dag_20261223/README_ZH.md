# 有限 DAG 的递归 NDU 数值后端与 pullback

状态：**源码提交 `6afe18a573d9441f52302c67b4af50aa99ddd4d6` 的首次六项功能检查已全部通过。** 实际记录见 [RESULTS_ZH.md](RESULTS_ZH.md)。新增Torch桥的首次两项连接检查也已完成，175个梯度坐标与保存参考的最大差为0，见 [TORCH_RESULTS_ZH.md](TORCH_RESULTS_ZH.md)。这里的文档更新不改写原冻结提交或原测试时点的来源身份。

本模块落实[既有 DESIGN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da6be95fbbc1c9fa34d8ddb6625ab358c20ade9b/research/ndu_recursive_profile_20261223/DESIGN_ZH.md)式(5)、(11)，只实现固定有限条件图上的值与一阶导数。旧 recursive_profile.py 是 Fraction 参数/预算/风险时钟的准入与分类器；这里没有修改它，也没有把其 PASS 借作新数值后端的资格。

来源身份：DESIGN 的 SHA256 为 6634aca7085bf04ad01663291ebcdb0aa2bced3b3f39f898e9e2d9a6b6bde084，Git blob 43f8411b23fa967c8f93881e7d22840b5e7140dd；旧 recursive_profile.py 为 0c303af8e214d1f71133cb8b18c20bb1187251f4edf04a6c5c06f4fbd726c874 / fbed01af469a5bdef6dd1779b969741a924e6f6f。同一固定提交 da6be95fbbc1c9fa34d8ddb6625ab358c20ade9b 下两份源均已完整读取。

## 1. 接口与固定图的含义

~~~python
Edge(child, r, beta=0, logit=0)
Action(key, logit, edges: tuple[Edge, ...])
Node(key, c, gamma, kappa, actions: tuple[Action, ...])

tape = forward(nodes: tuple[Node, ...], root: str)
root_value = tape.value
values_by_node = tape.values()             # 新建字典，不改变 tape
gradients = pullback(tape, seed=1).by_key()
~~~

每个节点先在动作间 softmax，得到 π(a|s)；每个动作的 edge logits 独立 softmax，得到 K(e|s,a)。物理联合质量是 p_e=π_a K_e，风险倾斜权重 w_e 另存，二者不能混作访问概率。单动作/单边的 logit 导数为零。条件核固定时忽略其返回梯度即可；返回 kernel-logit 梯度不代表已经训练了物理生成器。

令 child=None 的边终止，beta 必须为零，r 已是该终端的完整固定回报，不能再支付一次 terminal reward。非终端边满足

\[
X_e=r_e+\beta_eV_{child(e)},\qquad
V_s=c_s+\gamma_s C_{\kappa_s,p_s}(X),\quad
C_{0,p}(X)=E_pX.
\]

输入可按任意顺序排列；后端检查已知后继、无环和从根完整可达覆盖。共享 child 只求值一次。这个函数不做 Bellman 最大化、不搜索 policy、不调用 LP，也不更新任何参数。根 cohort 聚合须显式建成虚拟根，例如单动作、固定 cohort 条件质量、c=0、gamma=1 和声明的根风险；不能默默换成平均各 context CE。

Node/Action/Edge/Tape 及梯度记录为 frozen dataclass，内部支持和缓存是 tuple。这防止普通赋值与可变 list 混入，不声称抵御 object.__setattr__ 等蓄意破坏 Python 对象的行为。pullback 的合同是使用本 forward 返回且未被篡改的 tape。

NodeGradient 返回 c、gamma、kappa 的标量 cotangent，policy_logits 按动作顺序；r、beta、kernel_logits 按动作→边的嵌套 tuple 顺序。value_adjoint 是该节点值收到的总 cotangent。终端 beta 的返回为结构性零，不能用非法的非零 terminal beta 做有限差分。

## 2. 明确的 float64 数值域

不是所有有限浮点数都属于这个后端的计算域。所有数值拒绝 bool、NaN、inf；没有 clip、隐藏 fallback、零概率重插入或改变支持。

| 对象 | 接受范围 |
|---|---|
| 图 | 节点最多128，边最多4096，所有支持非空且为 tuple |
| c、r、每次实际 X 和 V | 绝对值≤1,000,000 |
| gamma、beta | [0,8]；terminal beta=0 |
| policy 和 kernel logits | 每个绝对值≤16 |
| kappa | 0，或 [2^-20,64] |
| 每节点实际风险跨度 | kappa(max X−min X)≤128 |
| root cotangent seed | 绝对值≤1,000,000 |

gamma=0 和非终端 beta=0 是此有限 DAG 数学接口允许的边界；物理后继仍完整求值。它们不自动满足旧 Fraction profile 中更严格的正 scale/正 continuation 条件。

每次 softmax 以最大 logit 平移。为去掉 πK 乘积的浮点总质量漂移，联合向量再归一化一次，原 product_mass 存在 tape 中且须距1不超过4e-15。这只声明浮点近似的实数 πK，不声明位级精确有理/count16质量。全部 p 和 w 都必须仍为正。上述 logits、跨度及图规模限制指数运算；所有值和反向中间量另检查 finite，超域即抛错。

本版本是 Python math 上的 binary64 数值实现，不是已证明包络误差的区间核。pullback 是声明的实数 CE 在固定支持下的导数的浮点近似，**不是舍入后浮点程序或离散准入分支的字面导数**。kappa=0 返回实数函数右导数；(0,2^-20) 暂不接受。这一限制也适用于有限差分调用者。

## 3. 稳定值与局部导数

以 m=min X、d_i=X_i−m 平移。定义 exprel(u)=expm1(u)/u，零处取1：

\[
A=\sum_i p_i d_i\,\mathrm{exprel}(-\kappa d_i),\qquad
\delta=-\kappa A.
\]

δ>−1/2 时使用

\[
C=m+A\,\frac{\log(1+\delta)}{\delta},
\]

比值零极限为1。否则对 log p_i−kappa d_i 使用平移 logsumexp。两条分支在实数中是同一 CE，不是更换效用函数。kappa=0 直接计算期望。

令 t_i=C−X_i，v_i=kappa t_i。用共同 m 消去后的 t，避免大公共平移的再次相减：

\[
w_i=\frac{p_ie^{-\kappa X_i}}{\sum_jp_je^{-\kappa X_j}},
\quad
g_i=\frac{p_i-w_i}{\kappa}
=-p_it_i\,\mathrm{exprel}(v_i).
\]

g 是联合归一化 edge logits 的 CE 梯度。固定两层 logits 参数化的链式法则为

\[
g^{policy}_a=\sum_{e\in a}g_e-\pi_a\sum_e g_e,\qquad
g^{kernel}_e=g_e-K_e\sum_{j\in a}g_j .
\]

实数下 Σg=0；保留第一式的归一化投影也避免把小的浮点总和漂移传给 policy。kappa=0 时 g_i=p_i(X_i−E_pX)。

κ 导数不直接把两个近等量相减，也不先形成 KL 再除以 κ²。定义

\[
\psi(v)=e^v v-(e^v-1),\quad H(v)=\psi(v)/v^2,\quad H(0)=1/2.
\]

由 Σp=Σw=1、w_i=p_i e^{v_i}，

\[
\mathrm{KL}(w\Vert p)=\sum_i p_i\psi(v_i),\qquad
\partial_\kappa C=-\sum_i p_i t_i^2 H(v_i).
\]

|v|≤1/8 时，H 用 n=2..14 的短 Horner 级数 Σ(n−1)v^(n−2)/n!；此范围的**解析截断余项**小于3e-23，浮点舍入误差另计。这不是整个 DAG/梯度的3e-23误差承诺。其余已限域 v 使用 exp/expm1 公式。kappa=0 恰给出 −Var_p(X)/2。

## 4. DAG 反传与共享子节点

令 b_s 为节点值的总 cotangent，则

\[
\bar c_s=b_s,\quad \bar\gamma_s=b_sC_s,\quad
\bar r_e=b_s\gamma_sw_e,\quad
\bar\beta_e=b_s\gamma_sw_eV_{child},
\]
\[
\bar V_{child}\mathrel{+}=b_s\gamma_sw_e\beta_e,\qquad
\bar\kappa_s=b_s\gamma_s\,\partial_{\kappa_s}C_s .
\]

代码按反拓扑顺序处理，每个 child 的所有父贡献先收进列表，处理该节点时用 fsum 相加；不会把共享 child 展开成多份参数或丢掉第二条父路径。后端返回的cotangent由独立Torch桥接入持续生成状态的实际VJP。两步连接已经完成首次检查，见 [TORCH_RESULTS_ZH.md](TORCH_RESULTS_ZH.md)；后端自身仍不负责自然模型生成或优化器更新。

## 5. 训练分工：κ 不应由同一最大化目标自由选择

对 κ>0，

\[
\log(w_i/p_i)=\kappa(C-X_i),\qquad
\partial_\kappa C
=\frac{E_wX-C}{\kappa}
=-\frac{\mathrm{KL}(w\Vert p)}{\kappa^2}\le0.
\]

由 log E exp(−κX)=−κE X+κ²Var(X)/2+O(κ³)，零处右导数为 −Var(X)/2。

若 root seed=1，gamma、beta 非负，则所有节点 value adjoint 非负。因此每个可达且有非零影响的 κ 的 root 梯度非正；当相应 X 非退化、b_s gamma_s>0 时严格为负。直接把风险厌恶 κ 与 theta、policy 一起放入同一个效用最大化目标，会偏向允许的 κ 下界，或在无影响/常回报方向上无差别。它不会自动学习出用户的风险偏好。有限计算域也不能把“达到数值下界”解释为偏好发现。

偏好参数应固定、由外部偏好数据校准，或用独立目标/约束确定。theta 和 policy 在已承诺的 NDU 下优化。这里返回 κ 导数用于敏感性、外部校准和正确链式法则，不包含自动更新；cash/discount 等目标定义参数同样不能通过改变计分规则冒充生成器改进。

## 6. 与终端 CE、物理概率、目标信息的边界

一般递归值依赖条件信息结构与各节点参数。仅在上级 DESIGN 的兼容风险时钟等条件下，才可能折合为特定 terminal CE。已有 occupation LP 不由这个新 API 自动继承等价性、可行性或最优性。风险倾斜 w 不能冒充 physical failure/mode 概率。

图的符号键没有观测真实性证书；本模块不读媒体、标签、checkpoint、eval outcome，不从终端奖励倒推 hidden context，不给 actor 添加 target 参数。调用者仍须独立证明：公开状态、核及 fixed-support 参数来自合法模型/观察；目标只在离线评分/训练侧使用。实际 byte量化、argmax、离散分支改变时，不能把本光滑固定图导数冒充实际序列化目标的处处梯度。

## 7. 首次验证计划：仅六个有意义的 unittest

test_recursive_ndu.py 在首次执行前固定以下六项；现已由唯一一次原脚本运行全部通过：

1. 一致 κ、gamma=beta=1 的 terminal tower，手算矩7/8。
2. root κ=2、child κ=1，递归矩25/32与同 terminal law 的13/16不同。
3. 两父共享 child，cotangent手算6.5；同时核非零 kernel-logit、reward 和 beta 梯度。
4. κ=0 的期望/方差/策略导数、右侧差分、最小正κ与最大风险跨度端点。
5. 混合分支 DAG 的全参数固定方向导数，两个预定步长，绝对误差门2e-7，并检查各 logit gauge。
6. 环/未知后继/可变支持/bool/NaN/超数值域等拒绝与普通 frozen 不可变语义。

手算标量门通常2e-14，共享 child 有限差分门2e-9；κ0右差分与最小正κ导数门1e-5。它们是这些小案例的功能检查，不是全域误差证明或实际大模型能力验证。

首次运行在完整源码审查和冻结发布后，直接执行：

~~~text
python -I -B test_recursive_ndu.py
~~~

测试脚本只把自身目录加入 import path，并运行标准库 unittest。没有另建资格框架、provider 请求、训练任务或多层 wrapper。原 stdout/stderr/退出记录由已有工具保留即可。
