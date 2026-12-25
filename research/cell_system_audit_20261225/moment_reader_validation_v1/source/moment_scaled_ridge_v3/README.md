# T1 Schur moment-scaled ridge：最小独立实施切片

状态：实施修订 V3 的冻结源候选；本包没有运行，没有生成新 head。只有根可以在独立的实际输入和 narrow GO 中启用。GO_TEMPLATE.json 的状态故意是 TEMPLATE_NOT_GO；不能直接执行它。

## V3 最小修订

冻结的 moment_scaled_ridge_v1 与 moment_scaled_ridge_v2 均保持原字节。这次只补齐原始返回的持久化顺序并纠正外层日志预算声明；方法标识、METHOD_CONTRACT.json、moment_numeric.py、实际求解参数、阈值和数值公式均不变。V3 完整 source manifest 必须独立绑定实际 inputs/GO。

实际数组完成后，ACTUAL_SOLVER_INPUTS.json 先经文件和父目录 fsync 返回 receipt，才允许唯一一次求解。求解返回经过有界 JSON 转换，ORIGINAL_SOLVER_RETURN.json 经同样两次 fsync 返回 receipt，才进入有限性、状态、primal、exact_bounds 或 actual_augmented_diagnostics 检查。后两项诊断被 CPU/wall/内存门终止时，已返回的 raw receipt 和真实求解输入保留。若输入 sink 失败，不调用求解器；raw sink 失败既不继续数值门，也不生成候选或再次调用。V3 在唯一 write_artifact 中将所有写入、flush/fsync、目录 fsync 或 pin 记账异常提升为 ArtifactWriteFailure(BaseException)，越过 fit 的常规数值失败捕获，立即停止后续 artifact 写入。即使文件已写出但 pin 尚未进入 artifacts 账本，也不会继续按漏计余额写新文件；失败原件与实际 outer terminal 保留，不补写成功报告。这个规则同时覆盖所有入口输出，非仅两个 sink。

这不声称消除了求解器返回与最早持久化完成之间所有进程中断窗口。该窗口的异常由实际 outer terminal/logs 保留；缺少原件时不补造原始结果。

## 已有事实和这次方法身份

原固定表示/固定 λ 的候选已在真实 V1 gate 被 NUMERIC_REJECT，亲本保留，没有 next-use。原方法、原输出、原历史失败和缺失原件链均保持原状。

根实际执行了 T1-only affine 诊断：job 1a2ac3a43be-d253-2480d。3668894-byte result SHA256 d4d854a69dd0f4234116055f8c5a35f4c02b26e8905a22b80b250150d96d1804。它比对了全部 256×136=34816 个 T1 原 native 权重与实际冻结 Rust 公式，没有新 Reader/native/solver/V1/E 调用。

其中 tr(A)≈9.940683100222695e-5，tr(S)≈1.6666958480609954e-5，更紧的原收缩上界约 0.01678057204032811。固定规则给 η≈6.94456603358748e-7、λ_w≈6.781802767175273e-10。上列近似值只用于说明；实现重新从原 Fraction φ 求精确值，并比对实际诊断的 numerator_hex/denominator_hex。

T1 的逐项匹配不冒充 V1 或 V2 的实证核验。新的方法标识为 T1_schur_moment_ridge_v1，schema 和输出文件独立；不是原正式 A4 box_lsq 方法，不进入原 StudyChain，不把再次 T1 拟合算作原正式第二代完成。新方法是在看到旧 V1 后提出的，旧 V1 不能再次被称为新的独立泛化证据。

## 准确目标

令 z=φ[:24]，λ_b=1/1024：

- A=mean(zzᵀ)，μ=mean(z)；
- S=A−μμᵀ/(1+λ_b)，η=tr(S)/24；
- 前 24 维 D_j=η/1024，bias 维 D_24=1/1024。

目标：

J(θ)=mean((φᵢ·θ−yᵢ)²)/2 + Σ_j D_j(θ_j−parent_j)²/2。

parent 是被保留的原亲本 fad92aaf…，不是被拒绝的旧候选。Q/K、encoder、normalizer、preprocessing、causal geometry 和原 value/local/bias box 不变。η 函数没有 target、V1 或 V2 参数；没有 floor、候选倍率、交叉验证或自动重试。η=0 时按明示规则返回原亲本 no-op，solver 调用为 0；不把它说成 bias 已最优。

这个尺度是带原 bias ridge 的 Schur RMS 尺度。等价表达需同时把 w 和 parent_w 乘 sqrt(η)，并保持原坐标 box。这里改变了正则目标；并非仅改变坐标而保持原解不变。

## 实现与调用次数

- moment_admission.py：绑定实际诊断 result、actual request/exit/witness、cold V2、原 T1 fit inputs、原 parent/profile 和依赖闭包。拒绝假 GO、错误 method、旧 source、lease 不覆盖预算和输出目录重叠。
- moment_fit.py：OneShotMomentFit.fit 只允许该对象调用一次，源码只有一处 lsq_linear 调用。η>0 时最多一次 BVLS；η=0 时不调用；任何失败都不换尺度或重试。
- moment_numeric.py：从 Fraction 输入重算新 D、精确目标的 KKT/强凸/投影界，以及实际 binary64 增广矩阵的独立残差诊断。
- moment_entry.py：显式新 GO、前置预算 reservation、实际依赖激活、真实求解输入先落盘、一次调用、原始 solver 返回在所有数值门前落盘、依赖不变性复核、新 candidate 写入与独立结果。
- moment_io.py：只写新的输出根；拒绝 subprocess、网络和 V1/V2/E payload open。允许已核验 NumPy/SciPy 的 compiled numerical imports，包括其所需 ctypes；不是 OS 沙箱。
- references/dependency_guard.py：原完整 8060-byte guard，SHA c9ec97b0…，逐字保留。仍要求原 Python、NumPy 2.3.5、SciPy 1.16.3、完整依赖 manifest 和一线程环境。

这次 fit 预算：solver≤1，Reader=0，HIA f0=0，V1 labels=0，E=0。没有 owner selection，也没有 selected_next_use。

## 必须区分两个数值目标

实际传入 SciPy 的 top block 是一次 binary64 φ 转换后除以 16，bottom block 是实际舍入后的 s_j=sqrt(float(D_j))。bottom response 是又一次实际乘法得到的 t_j=s_j*parent_j。

因此实际 bottom loss 为 (s_j θ_j−t_j)²/2，gradient 为 s_j²θ_j−s_j t_j；不能假设它严格等于原 Fraction D_j(θ_j−parent_j)²/2。

代码从真正交给 SciPy 的 design/response 数组读取并保存：

- actual_binary64_top_design_hex / top_response_hex；
- actual_binary64_ridge_scale_hex / ridge_response_hex；
- intended_diagonal_float64_hex；
- 完整原始 solver result，包括 x、fun、cost、status、nit、message、active_mask、unbounded_sol 等。

精确 Fraction 目标独立进行最终数值 gate，实际 binary64 residual 另列，不用原各向同性 λ 的 KKT 或 gap 代替。

## 新对角 ridge 的最优性与舍入界

令 H=mean(φφᵀ)+D，m=min_j D_j>0。将原 raw binary64 x 解释成精确有理数，clip 到原 box 得 z，取最小 normal-cone residual r：

gap(z)≤||r||²/(2m)，distance²≤||r||²/m²。

q 是唯一一次最近偶数 Q24 投影，e=q−z。box 边界与网格对齐，因此边界上 e_j=0。真实有符号目标变化是：

ΔJ=∇J(z)·e + mean((φᵢ·e)²)/2 + Σ_j D_j e_j²/2。

注意是先逐行平方再 mean。q 的 gap 上界用 gap(z)_upper+ΔJ，不拿绝对值替代。另用

L=max_j D_j+mean||φᵢ||²

构成粗界 gap(z)_upper+||r||₁/(2Q)+25L/(8Q²)。L 是 λmax(H) 的上界；真实 tr(H)=mean||φ||²+ΣD_j，已用不同字段保存。

最终 gate 固定为：

- 原始 solver 成功、有限且 bounded status/iterations；
- 原 raw primal violation≤1e-12；
- 新精确目标下 q 的连续最优 gap 上界≤2^-30。

较小 m 会让界变松；实际值必须保留，超出 gate 就拒绝，不抬高阈值。不声称精确 integer grid 最优；源程序闭域前提下的 T1 integer-ridge gap≤δ+7/(2Q) 独立输出，也不推导 V2 收益。

## 尚未执行的控制材料

EXECUTION_INPUTS_TEMPLATE.json 已给出实际诊断及三项 outer pins；其中 source_manifest 和 output_directory 是 null，必须由根在新的 preparation 目录写成完整实物输入。不要改模板或旧冻结包。

GO_TEMPLATE.json 的 source/input digest 是 null，status=TEMPLATE_NOT_GO。根完成审阅、完整 staging 与独立预算后，才可创建新的实际 GO 文件；不能修改或借用旧 GO。

命令形式：

    /usr/bin/python3.14 -I -B <新源目录>/moment_entry.py
      --inputs <新准备目录>/EXECUTION_INPUTS.json
      --inputs-sha256 <实际输入SHA>
      --go <新准备目录>/ROOT_GO.json
      --go-sha256 <实际GO_SHA>
      --manifest <新源目录>/SOURCE_MANIFEST.json
      --manifest-sha256 <新源manifest SHA>

六项环境变量必须全部显式设为 1：

OMP_NUM_THREADS、OPENBLAS_NUM_THREADS、MKL_NUM_THREADS、BLIS_NUM_THREADS、VECLIB_MAXIMUM_THREADS、NUMEXPR_NUM_THREADS。

不得提供额外 NPY_/SCIPY_/AUTOGRAD_ 或未声明线程覆盖、LD_PRELOAD、LD_LIBRARY_PATH。实际 dependency_guard 还会完整核验 installed package/metadata/wheel/映射库。

硬预算：外层实际 wall=180s、CPU120s、AS2GiB、每件输出≤8MiB。artifact 总量在每次写入前限制≤31MiB，含新增实际输入与 raw 返回文件。当前 H runner 没有 outer log hard cap；因此 BUDGET、inputs/GO 模板和结果均明示 outer_log_hard_cap_enforced=false，outer_log_cost_mode=ACTUAL_TERMINAL_OBSERVATION，不再声明 32MiB 全输出硬上限。根必须应用实际 wall 和内存限制，无自动重试。内部 deadline 在实际 fit 前后检查，但不代替可终止进程的外层 wall。旧 profile lease 至少覆盖新的 180s，不延长、不改名。

所有内部 wall/CPU 都标记其窗口；wrapper 内部数值含 admission、依赖激活、精确核验与部分写入，但不含 Python startup、最终 result serialization/fsync 和 outer exit。它们必须与新的实际 h request/exit/witness、完整 stderr/stdout、实际日志字节数和外层资源信息一起保存，不能单独称作全成本已闭合。外层日志成本缺失或截断时保持成本缺口，不能将其计为零，也不能用 31MiB artifact 限额代替实际总成本。

## 输出与后续边界

输出顺序为 MOMENT_RUN_START、依赖记录、SOLVER_RESERVATION、ACTUAL_SOLVER_INPUTS、唯一求解、ORIGINAL_SOLVER_RETURN、后续数值诊断汇总 ORIGINAL_MOMENT_FIT_RESULT。actual input receipt 绑定原 T1/parent/source/config/GO/依赖与 reservation，raw receipt 绑定该实际输入及 source/config/GO/reservation。只有所有新数值门通过才写 NEW_METHOD_CANDIDATE.head.json。正常返回的成功、数值拒绝或 no-op 对应的 MOMENT_RUN_RESULT.json 都明确新方法身份、实际调用数、original pins 和外层待核验状态。异常、timeout 或被杀进程由根保留原 h terminal/logs；不得从部分输出拼造成功结果。

产生 artifact 不授予采纳权。本包没有 V2 评价入口。原 paired V1 gate 硬绑定旧候选与旧 scope，不能通过替换 pin 将它冒充成新方法/V2 scope。下一步若根采用一次独立 V2 评价，必须另冻结新 role/scope、完整配对预测后才读取标签，保留原 gain>1/512 和 BA 下降≤1/50，并单列新预算与数据使用记录。它将消耗这次新方法的合法 V2 holdout，不能再把同一 V2 作为未经方法选择使用的新证据。

这份源的验证仅是 AST、完整 source hashes 和接口静态审阅，没有 toy/mock“成功”、没有科学运行、没有 E 读取、没有 Git ref 写入。

