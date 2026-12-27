# B2 action-CE 与有限时域误差桥：独立完整静审

## 1. 结论及范围

在原稿明确的**固定归一化策略、同一有限可行动作集、共同受控算子与比较域**条件下，未发现本次所读数学命题或 Fraction 传播接口的确定阻断。不要求修改原冻结包。该结论不是实际 B2 的误差认证，也不是新 Fraction 源的实际资格通过。

本审全文读取作者理论、接口、6663 字节 Fraction 源及其交付元数据；另外全文读取实际固定 B2 的 12 个源码文件，包括作者此前仅作调用点读取的 Stage A/B，以及独立补读的 `modal_study.py`、`modal_native_adapter.py`。准确路径、长度、SHA 与读域见本目录 `SOURCE_PINS.json`。两个来源 manifest 均逐字核验；只核其所读成员，不把整个 manifest 中的其他源码计为语义审阅。

唯一执行是本目录的标准库文件身份程序：25 个唯一文件、82 项身份/重复读取/前后原字核对，exit 0。它没有导入被审源码、调用候选函数、计算 CE 或误差界。没有新模型、target、native、Rust、远端或 Git 操作。82 项是文件核对项，不是 82 个实验。

## 2. 实际源码闭包和费用位置

固定源根是 `SOURCE_PINS.json.actual_source_root`，其中 B2 manifest 为 `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`。以下是逐字读到的调用合同，不是根据抽象公式猜测的接线。

| 实际模块 | 已核的行为及其含义 |
|---|---|
| `core/visible_modal_critic.py` | 可见特征进入 115 词 critic，五个预测值限定在 [-0.35,1]；`soft_policy` 对 allowed 动作应用温度 4 的 softmax，保存 policy 与 log-policy，未设置路由 floor。保存策略必须在本次比较中冻结。 |
| `core/modal_finite_table.py`、`research/mm4_stage_a.py` | 生成阶段先保存 critic/policy，随后完整生成、保全静态及有偿物理输出，再进入目标门。每行 24 bundle/96 payload，两行共 192。 |
| `core/modal_finite_objective.py` | 评分读取保存策略；不会用真实动作 Q 重算 softmax。五动作是 Stop 加四个 continuation。Stop 是已执行全四块 prefix 的静态 mask 15，仍在 action CE 后扣 critic 费。 |
| `vendor/natural400_objective_adaptive_actor_native.py` | 实际复用 `_ce`、`_context` 等 helper；`_ce` 直接对保存 log 词作稳定 logsumexp，没有先把原 mass 归一化。posterior 是指数效用后验，不是物理路由 π。 |
| `core/modal_native_adapter.py` | 两点权重为保存的 q=1.0-p 与 p，增量为实际平方根返回词；native weighted mean/Z 与 cubic 均是 fresh 本次值。先从孩子 gross 扣 terminal 费，再进 C0；current 费在求逆后扣。不能将整条 C0 当现金可加映射。 |
| `research/mm4_fees.py`、`core/modal_path_budget.py` | 费用以确切 Fraction/保存 F64 词区分；dynamic root 在 C0 后，critic 在 action CE 后。离线完整枚举与部署选中路径的规范资源账不是同一个成本。 |
| `research/mm4_training.py`、`research/mm4_stage_b.py`、`core/modal_study.py` | 目标一次受控释放后作固定的 development 更新及比较。共享新 endpoint 再生成；Direct 独立更新。已保存硬收益驱动的局部训练不证明全域 critic ε、全生成器真梯度或共享网络全局最优。 |
| `core/modal_error_contract.py` | 共同盒单调性是条件计算；实际评分捕获其 `ValueError` 并将失败诊断保存后继续。正常任务成功不等于此证明前提已成立。 |

这里全五动作 Stop 与免费的静态 bypass 不是同一选项。真实静态 mask 菜单有 16 项，各 prefix/费用不同，不能把本稿 full-simplex 的五动作最优解释成强静态最优或 NN 参数可达最优。原 `_ce` 所在 vendor 文件还保留旧三动作完整树入口；本审确认 B2 使用的是其 CE helper，不把旧三动作接口误记为当前五动作域。

## 3. 固定策略、posterior 和非零策略缺口

令 η=4，固定非空支持 S 包含于可行动作集合 A；π 在 S 上严格正且归一化。定义

\[
C_\pi(q)=-\tfrac14\log\sum_{a\in S}\pi_a e^{-4q_a}.
\]

该函数比较单调、现金平移等变、sup-norm 1-Lipschitz；对 q 的导数为

\[
w_a(q)=\frac{\pi_a e^{-4q_a}}{\sum_b\pi_b e^{-4q_b}},
\]

而不是 π。非空支持足够，禁用动作的 -∞ log 词对应零 mass，不应拿有限 log 代替。

中心为 \(\hat q\)、各坐标半径 \(e_a\ge0\) 时，原稿的

\[
M_\pi(e;\hat q)=\tfrac14\log\sum_a w_a(\hat q)e^{4e_a}
\]

给出完整误差盒界。下侧等式是
\(C_\pi(\hat q)-C_\pi(\hat q-e)=M_\pi\)。上侧为
\(-\tfrac14\log\sum_a w_a e^{-4e_a}\le M_\pi\)，由两指数均值乘积至少为 1 得出。因此该界没有把单点 posterior 错当整盒导数上界，且 \(M_\pi\le\max_S e\)。非均匀 e 时一般不能改成 \(\sum w_a e_a\)。

若 Stop 误差为零、其他支持动作误差都为 d，则
\(M=\frac14\log(1-w_C+w_Ce^{4d})\)。即使 Stop 有正概率，也不能仅以其概率宣布一个全域严格收缩系数；需要固定有限 d 上界或额外 posterior 包络。

策略缺口
\(\gamma=\max_{a\in A}\hat q_a-C_\pi(\hat q)\ge0\)
必须保留。ε=0 仍可有 γ>0。自由归一 simplex 的 CE 最大值为 max Q；若只允许严格正概率且 Q 不全相等，应使用 supremum，不声称有限 logit 能达到顶点。

理想实数 \(\pi=\operatorname{softmax}(4\hat q)\) 下 posterior 恰为支持上的均匀分布，且 γ≤log|S|/4。此处求的是固定 π 后对 q 的导数；若同时重新推断 π(q)，链式导数是另一函数。实际 F64 softmax/log 返回词不能自动套用“posterior 逐字均匀”。

## 4. 保存 raw log-mass 的分层限定

对保存 log 词 ℓ，把它们作为实数常量解释：

\[
m_a=e^{\ell_a},\quad W=\sum_a m_a,\quad \bar\pi_a=m_a/W,
\quad b=\tfrac14\log W.
\]

则精确关系是 \(C^{raw}_\ell(q)=C_{\bar\pi}(q)-b\)。raw 算子仍比较单调、平移等变、1-Lipschitz，却不保持常值，也不直接是归一 simplex 的概率问题。当 W<1 时 raw 值可能高于 max q，因此不可从 raw CE 直接构造一个必非负的 γ。

原稿已经分别列出 raw 与归一语义；以下是应用时应同行保存的补充限定：**mass 偏移只能在确实相同的局部位置消去，不能穿过一般 C0 作整体现金平移。**

以实际两 context 的一层 action CE 为例，设归一 row 值为
\(V_i=C_{\bar\pi_i}(Q_i)-c_i\)，row 偏移为 b_i，保存 context 词规范化得到 μ、偏移 b_ctx。则

\[
J_{raw}=C_\mu(V-b)-b_{ctx},\qquad
J_{norm}=C_\mu(V),
\]

\[
J_{raw}-J_{norm}
=-\tfrac14\log\sum_i w_i(V)e^{4b_i}-b_{ctx}.
\]

所以在这层语义上绝对偏移至多 \(\max_i|b_i|+|b_{ctx}|\)，尚未加入机器运算误差。两比较臂若使用完全相同的根 log 常数，b_ctx 在根差值中消去；row-specific b_i 一般不会。更深的控制树必须把内部偏移作为节点误差经后续算子的灵敏度传播，不能统一挪到根。

`validate_policy` 保留身份/支持等条件，不通过重新计算证明保存 policy 数组等于规范化 exp(保存 log)。本证明可选后者作为参考概率；选择后必须固定整条解释。当前 Fraction 源不计算上述 W、b 或 posterior，也不包围 F64 exp/log 图。

## 5. 有限时域递推和 Stop

令共同控制算子 \(T_{t,a}\) 在一个同时容纳 U、\(V^*\)、\(V^\pi\) 的域上单调，并满足正齐次的误差传播界 D。固定真实共同后置费 c。对同一张 \(\hat Q\) 表，局部误差为 ε；共同费近似误差为 ζ；残差
\(r=|U-(\max_A\hat Q-\hat c)|\)。

分别定义
\(e_a^*=\epsilon_a+D_aE^*_{next}\)、
\(e_a^\pi=\epsilon_a+D_aE^\pi_{next}\)。原稿的逐点递推成立：

\[
E^*=r+\max_A e^*+\zeta,\qquad
E^\pi=r+\gamma+M_\pi(e^\pi;\hat Q)+\zeta.
\]

直接比较策略的真实损失可收紧为

\[
V^*-V^\pi\le\gamma+\max_Ae^*+M_\pi(e^\pi;\hat Q).
\]

当前 r 和当前共同后置费近似 ζ 在这个差值中消去；未来 r、ζ 留在孩子包络内。若相比较的策略实际支付不同共同费，则应另加真实费差，不可使用此消去。

Stop 的 D 恰为零，故 **policy 仅支持 Stop** 时只能删 policy 一侧的孩子误差。最优比较侧若仍允许四个 continuation，其 max 和未来误差必须保留。只有竞争动作菜单也仅剩同一个 Stop，真实 regret 才恒等于零。N=0 的两个真实问题共有相同 terminal，direct=0；symmetric=2e 是有效但松的值误差界。

`uniform_envelope` 正确保留 γ 序列，根直接界为
\(\gamma_0+2\epsilon_0+L_0(E^*_1+E^\pi_1)\)，没有重新引入当前 r0 或当前共同费 ζ0。它另外返回加 2ζ0 的保守版本，名称也明确该项不必要。

## 6. Fraction 源能检查什么

`action_errors` 检查 exact Fraction、五动作形状、非负误差、0≤L≤1、Stop 无孩子且 L=0、允许的 continuation 有显式孩子。它返回 ε+L max(child)，且文档明确 inside-C0 灵敏度已经计入 local error，不可再乘一次 inverse。

`node_envelope` 使用 max-support 作为 M 的保守上界，没有实现 posterior 指数包络。其参数 `policy_gap_upper` 是调用者提供的非负认证上界，不是本函数测得的 γ。仅 Stop 菜单要求传 0，合同比允许任意松 γ 上界更窄，但不造成不安全的结论。

所有返回均明确 `analytical_premises_verified_here=False`；没有实际 π、Q、模型 owner、捕获身份或统计覆盖输入，因此不能自行成为真实 B2 consumer。本次接受的是这个诚实的算术接口范围。

## 7. 用于 B2 实证之前仍须补齐的条件

1. **law 和数值层**：绑定保存 log 词与实际 π 参考；提供 W/偏移/CE/posterior 的严格区间或注明只是实数语义；另处理 F64 返回与该语义的误差。
2. **真正的动作表误差**：ε 必须覆盖 critic 预测与共同目标算子的差，包含必要的硬 terminal、积分/求根及费用误差。先验 sigmoid 取值范围不是小 ε 证明；训练损失下降也不是 uniform ε。
3. **所有竞争分支**：覆盖允许动作和完整 successor 域，不只选中策略或已观测路径；C0 共同盒也须覆盖 U 与两种真实价值的比较路径。实际 whole-box diagnostics 需作为单独条件核验，不能由 successful normal 代替。
4. **信息和状态**：有限状态须保留受控转移、终端效用、费用、偏好与滤过；可用完整历史或已证充分状态。critic 的 22 个可见特征本身不证明 Markov/充分性。若比较器可用更多隐藏信息，应明记为放宽上界，不称同信息可部署最优。
5. **目标及费用一致**：固定表外部 CE 与受控 C0 不是同一 credit；不同物理 owner/law/ψ 或重新生成硬输出后不能沿用旧 ε。后置费用系数是 1，只有实际位于 inverse 内的误差乘相应灵敏度。
6. **实际矩阵范围**：旧九案只认证原 deterministic/max 传播器，不能追认本新 action-CE 接口。新增严格区间层或实际 consumer 须另审其源和原件。

以上是应用条件和尚未实现的连接，不是要求改动原冻结数学源。当前结论不声称 B2 的真实策略已有某个严格 regret 数值、不声称硬 decoder 可微、不声称共享 NN 全局最优，也不把 16 静态菜单归并为五动作问题。

## 8. 原件和后续资格

本目录的 `QUALIFICATION_DESIGN_ZH.md` 给出少量接口桥接案例建议，全部未运行；待根独立严格 CE 区间层固定后可共用其原返回，避免再实现一套 exp/log 或重复原九案。`IDENTITY_COMMAND.original.json` 保存本次唯一身份命令及原始退出/输出；`IDENTITY_CHECKS.json` 与 `SOURCE_PINS.json` 给出全部实际读回身份。
