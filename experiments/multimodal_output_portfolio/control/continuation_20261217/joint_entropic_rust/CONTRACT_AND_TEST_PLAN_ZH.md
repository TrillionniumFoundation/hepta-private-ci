# Rust 经验 joint predictor → 固定 η entropic backup

状态：待独立静审与 ROOT 的实际 crate 测试；本阶段未编译、未运行 Rust 或模型。
基准 commit 为 `14ef7d2238cf9cd394f8ab4e489a47ceb7e0bcd9`；`lib.rs` 基准 blob 为 `2113de1ac60d38b3457833028fa2052dfc31d820`。
本阶段增加两个 Rust 文件，并向该 lib 叠加六行。既有 joint fitter/predictor、旧经验表和 Python 432 行参考器原件均不改。

## 1. 固定经验目标与输入边界

`evaluate_joint_entropic(model, state, action, target)` 只接受不可变 `JointWorldModelV1`。
函数内部调用真实 `predict_joint_transition`，不接受 caller 公开构造或修改的 prediction。
模型的私有字段、无 mutation API 及既有拟合准入是本函数的来源边界；模型 receipt/digest 不等于样本 owner 认证。
`FrozenJointEntropicTargetV1` 的字段均私有；构造时冻结目标 ID、非零合同 digest、有限 η>0 和有界 continuation 表。
表有 1…16,384 个 `(StableId, finite F64)` 项，重复 state 拒绝；输入顺序不影响按 state 排序后的摘要。
摘要包含 η 和每个 continuation 的原始 F64 bit word，保留包括正负零在内的表示身份。
目标对象没有修改方法；跨模型比较是否同一被评目标仍须调用者核对全部身份和语义。

设 predictor 返回 K 个原子，原子 i 有整数计数 c_i、净 reward r_i 和 next state s_i。
既有拟合上限为 K≤1,024、1≤N≤16,384，c_i>0 且 Σc_i=N。函数再次核对这些整数约束。
声明的实数经验目标为

\[
 X_i=r_i+C(s_i),\quad p_i=c_i/N,\quad
 V=-\eta^{-1}\log\left[N^{-1}\sum_i c_i e^{-\eta X_i}\right]. \tag{1}
\]

净 reward 必须已含本节点实际费用，且不再重复扣费。`r_i` 是原 FixedQ32 的精确实数值。
原模型约束 `|r_i.raw()|≤2^32`，因此 raw→F64→除以 2^32 的 reward 转换精确。
C 与 η 的数学输入是已冻结 F64 word 所代表的实数；后续加法、exp/log、求和都是浮点近似。
所有 next state 都必须显式有 continuation；不将任意 state 默认为 terminal 或默认 C=0。
真正 terminal/completion、decoder reserve 和已支付费用的语义由合同 digest 所指的外部合同给出，本函数不验证该 owner 声明。
不补 W、clock、reset 字段，不执行 STOP，不提供一般 g_y/g_z driver 或一般递归控制器。

## 2. 稳定求值与敏感权重

取 m=min_i X_i，e_i=−η(X_i−m)≤0，D=Σc_i exp(e_i)。实数下 1≤D≤N。
不先形成 Q32 概率，也不先把 c_i/N 四舍五入后做带权和；整数 c_i 和 N≤16,384 可精确转 F64。
数值流程为：

1. 查原子、读 C、形成 X，并取得共同最小值 m。
2. 形成 `c_i * exp(e_i)` 和 `c_i * expm1(e_i)`；分别用 Neumaier 补偿求和。
3. 令 d=Σc_i expm1(e_i)/N；当 d>−1/2 时用 `log1p(d)`，否则用 `log(D/N)`。
4. 返回 `m−log_partition/η`，以及按原子顺序的 `w_i=c_i exp(e_i)/D`。

在固定经验 law、η 及精确实数算术下，w_i=∂V/∂X_i，w_i>0、Σw_i=1。
输出 `tilted_weights_f64` 是该敏感权重的近似，`weight_sum_f64` 保存补偿求和观察值；不强制最后一项吸收误差。
这不是对 generator 改变原子/计数/law 的完整梯度，也不将平台 libm 的实现函数导数冒充精确公式。
正指数质量下溢为零、归一化后正权变零、非零指数或 partition 扰动变零，均明确拒绝；不裁剪、不重采样、不默默删除原子。
加法/中心化/η 乘法/最终值非有限也拒绝。有限输入不保证整个运算域都可求值。
拒绝并不证明其余输入具有统一浮点误差界；本模块只返回点估计。

## 3. 输出身份与权限

scheme 固定为 `empirical-count-law.fixed-eta-entropic.f64-point.v1`。
输出携带本次实际 predictor 的完整 detached `source`，包含原子顺序、计数、原 sample/evidence 配对和估计/model/dataset digest。
`output_digest` 绑定 scheme、model/state/action/target ID、dataset/model/estimate/target/contract digest、N、η/value/weight-sum bit words 和全部权重 bit words。
`target_digest` 递归绑定完整 continuation 表及合同声明。
`numerical_error_bound=None`、`population_error_bound=None`；`authority=DENY_ALL`，source.synthetic 保持原 true。
输出是检查用值，不是新 policy、不是 accepted/activation/release，也不因有 hash 获得 owner 认证。
不能从这种经验求值推出总体 law、真实 rollout 或自然任务改善；无置信区间、采样独立性或模型泛化主张。

## 4. work 与资源合同

普通入口有固定输入/内存上界；controlled 入口复用原 `WorkControlV1` 的取消标记和绝对 host deadline。
在预测前检查 0；三个原子遍历分别累计到 K、2K、3K，最后 hash/构造前再检查 3K。
这是每次调用的结构计数，最多 3,072 单位，不是逐 CPU 指令计数或多次调用自动累计的全局账本。
预测的最多 16,384 个来源记录复制、目标表构造/排序/hash、最终摘要工作都有限，但不能把它们称为已收费的 3K 个原子操作。
调用者应另计完整构造/来源复制/序列化成本；跨调用累计操作和整体 CPU/RSS 限制仍由外层负责。
共享 host deadline 在检查点生效，不保证硬实时抢占。没有在本阶段添加进程、网络、模型或线程。

## 5. 必要解析测试（预先声明，尚未执行）

| 测试 | 固定判据与目的 |
|---|---|
| 同边缘不同配对 | 两原子 `(a,+1/2),(b,−1/2)` 与反配对，C(a)=1/2、C(b)=−1/2，η=1；实数值分别 −log(cosh 1) 和 0；修改 detached prediction 不改变同 model 的完整输出。 |
| 常量、平移、小 η、身份 | 单原子 1/4+2→2.25；C 同加 2，值同加 2；两点 X=1,3 在 η=10^-8 对照 2−η/2；同数值不同合同改变摘要；重排表不改变对象。 |
| N=3 计数 law | 原子 count=(1,2)、X=(0,1/2)，数学 η=2log2 时 partition=2/3、倾斜权重=(1/2,1/2)；Q32 投影 partition 小 1/(6·2^32)，因此可辨别没有偷偷改用 Q32。 |
| 目标/支持拒绝 | 空表、超 16,384、重复、非有限 C、非正/非有限 η、空合同、缺 C、未知 state/action，匹配具体错误。 |
| 浮点域拒绝 | 预定极端输入分别触发 positive-weight underflow、centered-outcome overflow、exponent overflow、exponent underflow、partition perturbation underflow。 |
| controlled 接线 | 两原子 6 单位返回与普通入口完整相同的对象；5 单位失败；取消在初始检查失败。 |

一般解析数值对照阈值为 `2e-13 * max(1,abs(expected))`，仅为工程回归阈值，不作严格总误差界。
N=3 的 Rust η 是 `2*LN_2` 的 F64 值；上述闭式是解析参照，不把该 word 视为数学 2log2 的精确表示。
预定六个 tests 合计 11 次成功 backup、9 次 backup 拒绝、11 次 target 构造拒绝；不是实际通过计数。
没有另跑旧 Python/cohort，没有新 RNG、训练或模型。ROOT 执行原 crate 的 `just test -p codex-hepta-bellman-operator`，再运行 `just fmt`，并保存完整真实结果。
当前 crate 原 dev-dependencies 不含 pretty_assertions，沿该 crate 既有标准 `assert_eq!` 用法，不为测试新增依赖。

## 6. 与 Q32 投影的误差分离

若另一个消费者选择最大余数 Q32 law \(\bar p_i\)，应单列表示误差；不能把它和 count/N law 等同。
设 S=2^32，K 为原子数，则

\[
 \delta=\tfrac12\sum_i|c_i/N-\bar p_i|<K/(2S),\qquad
 |CE_p(X)-CE_{\bar p}(X)|\le
 \eta^{-1}\log[1+\delta(e^{\eta D_X}-1)]. \tag{2}
\]

每个最大余数概率的误差严格小于 1/S；第二式由 exp(−ηX) 的共同有限区间与 TV 控制，平移令其下端为 1 后直接得到。
D_X 是该固定经验对象真实 X 范围，不是由样本极值推导的总体支持界。
本函数直接用整数计数，避免式(2) 的 Q32 表示误差；libm、求和、reward+C 和估计总体 law 的误差仍各自存在且未知。
