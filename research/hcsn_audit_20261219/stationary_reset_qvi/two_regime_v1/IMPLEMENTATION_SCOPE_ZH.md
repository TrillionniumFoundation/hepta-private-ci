# 两分支接口与固定资格范围

## 依赖和数学依据

新 `two_regime.py` 增加立即循环分支。旧 `stationary_reset_qvi.py` 原字节保留：Git blob `4c9b3aaddfe08cba5c6462be33bace2efe06397c`，SHA256 `34e394e63b1c1d91d8aa43d244ffa23d115abdc337e96dd99cc408f12798fead`。新模块只复用其 surplus kernel，不使用旧 intercept 求值；只对一个新的正 gap 点调用旧接口比较，不重跑旧面板。

数学依据为 seam 正文 blob `b8c8c07e1fc16cc9e17db704487dabd818451763` 和成本恒等式 blob `11825563fc4c84d06c708b4a7069479c211396b4`。八参数顺序固定为 drift、diffusion、discount、refractory、reset_level、reward_center、reward_slope、event_cost，即 μ、σ、ρ、r、H、c、a、K。

## 接口契约

- `boundary`：δ≤0 用 Y=δ/ε；δ>0 用 εY+qF(Y)=δ 的稳定括区求值，初始区间为 [δ,min(δ/ε,δ+q)]，至多 96 次二分。返回实际分支、根括区/残差、b 和八参数 Jacobian。`initial_endpoint_residuals` 对应初始括区。
- `evaluate`：所有状态的原始 U、Call surplus C、smooth risk P，以及固定观测状态的八参数和状态一阶导数。
- `event_forward`：全状态 R=exp[-λ(x-b)+]、N=R/D，D=ε+q[1-exp(-Y+)]，包括立即干预区和两类交界。
- `event_jacobian`：联合事件 Jacobian 先拒绝制度不确定带，再拒绝状态阈值带；远离两面时允许 inactive 状态。制度带内 `denominator_jacobian=None`，smooth Jacobian 仍可用。
- `diagnostics`：实际计算 QVI、obstacle 和 value matching 残差，不直接填零。

边界价值采用 A=[qkF(Y+)-K]/ε，k=a/(ρλ)，全链式包含 reset H 随参数移动的贡献。线性 intercept 只作诊断。A 接近零时只声明绝对/混合误差，不保证相对误差。

联合 event J 在制度面被拒绝，是因为 N/D 不具唯一全 Jacobian；严格 active 的 R 单独可能更光滑，本包不另扩单独 R 梯度接口。

σ、ρ、r、a、K 必须正，q 在浮点中严格位于 (0,1)，D≥1e-8，派生量必须有限。64 machine-epsilon 的制度/状态带、括区宽度及 residual/ε 是工程检查，不是全浮点域误差定理。q、ε 分别由 exp/expm1 计算；舍入后的 q+ε−1 为零不证明操作数精确互补。

## 四主点、MP 与差分

协议固定两个循环内部点、一个新正 gap 点、一个 computed seam，以及两侧固定 c 扰动和声明的拒绝控制。每个主点由基点 b 加五个 offset 生成一次 binary64 状态，再附加原 H；此后 MP 和参数 FD 都保持这些状态不变。

computed seam 的 r=1.3862943611198906。MP 用 `mp.mpf(float(saved_value))` 提升同一 binary64 参数/状态，不把 r 换成符号 2ln2，也不把 MP δ 强制置零。native δ 与 MP δ/sign/branch 分别保存，只在 native 不确定带外要求同支。

`mp_reference.py` 不导入 production core。正侧采用 principal Lambert W，循环侧直接微分 b 的闭式，A 使用独立的高精度线性 intercept。driver 的 `mp.workdps(100)` 包住参考求值和字符串序列化；保存 100 工作位字符串，不承诺每个输出最后一位都准确。

八参数 FD 用两个冻结步长，分母是实际保存的 plus-minus 参数差。状态阈值和制度交界仅为 C1，使用单独的 O(h) 兼容门，不要求 O(h²) 收敛。更紧的 MP 解析 Jacobian 为主要参考。

两侧 N 差商区分 x>H、x=H、x<H。这是固定 λ、q、H 的 computed δ=0 坐标极限检查，不声称原 binary64 物理基点有唯一 event J。两拒绝面、交点、半状态带与非零近制度带均独立保存，away inactive 必须实际接受。

另核对 b_K=-ρ/(aD)、A_K=-1/D、U_K=-N、C_K=(1-R)/D 及循环 H 点的 N_K=0。smooth 成本恒等式不要求 seam 处 event J 存在。

## 执行与证据

冻结前只有 AST/compile、结构和身份检查，科学调用为 0；发布 manifest 并经 root 授权后才运行。每次调用先保存输入，再保存输出或异常，不重试、不按结果修改参数或门。

显式调用约定：boundary 135、evaluate 134、event_forward 138、event_jacobian 14、diagnostics 6、MP reference 6、FD pair 64、主点 4、邻点 2、旧模块新正点比较 1。diagnostics 内部另调用两次 evaluate，event_jacobian 内部调用一次 event_forward；这些开销已在各调用时间内，不再次相加。成功 MP Lambert 次数单列，失败参考仍计调用和时间。

所有 NPZ 分片不可覆盖、禁止 object 数组；JSON 保存标量、参数和数组索引。源前后身份、拒绝原因、失败、精度语义与成本快照保留。旧 boundary 成功后立即保存，再调用旧 evaluate，避免第二步失败丢失第一步结果。

四个 moderate 基点不能资格全部极端数值范围、普通非法参数门或继承旧负控结论。x≤b 时 C=0、P=1，logC/logitP 非有限，本包不扩原 active-only log/inverse 接口。

本轮不增加 ν API，不把 U/C/P 的 C1 外推至全部事件统计、长期率或二阶导数，也不涉及动态网络、Torch/GPU、训练或 BP 替代优势。
