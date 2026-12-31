# 完整可行 κ 族：只读精确求解执行协议 V1

## 状态与新结果含义

本包接入已独立审阅的 `convex_joint.solve`，对冻结 a₀/a₁/v/w/C/D 的全部 κ≥h(u)、0<u≤1 求精确有理全局值界。这是一轮新的数学优化，不是重新生成、编辑、存储或运行模型权重。原实际 domination=false、201 个违反列和旧下界不可原样迁移的记录不变。

本包已完成一次 7 组 tiny binding/operator 资格及一次真实 CLI 非法 schema 拒绝资格。当前真实 NPZ、真实实例求解、新权重、forward 均为 0。root 复核新绑定源并冻结具体请求后，进行唯一一次实际读取/求解。

## 1. 明确的新核心、旧依赖与审阅身份

`solver_source/` 逐字节复制 root 的 7 份资格输入：新核心、旧内核、控制源、资格 operator、理论、资格协议、旧内核 identity；另复制 root 原 qualification freeze/result/operator 三份资格记录。没有重新执行这些控制。核心 SHA c6b4f0ec1d439e7569255a30e8c5eaf7ffb93f93c67378361684274bd8b76657；旧内核 SHA df2fd2127c6f87bbcaeabdda0aef0ea1859cc3db4f04d62ca0b3f58f117f60f9。

`peer_review/` 包含独立审阅 MD、机器身份 JSON 和 aggregate 修正证明。审阅 JSON SHA 05ff9b8f568987feecb464068875e9346582a5e3bc7af1c3b5578ffa2d600140；原核心资格 freeze SHA 53ec410f0f6199503db5c59f838b501fc7d286dd09a67aa0c086a6f636c488c8。

新执行文件为 joint_convex_adapter.py、joint_convex_runtime.py、run_joint_convex_audit.py、run_joint_convex_operator.py。uniform_io/exact/evidence 逐字节复用既有 helper；runtime 固定其完整 SHA，并另固定全部 13 个 solver/proof/review 路径。不能通过重写请求 freeze 的 SHA 替换它们。核心明确导入 `solver_source/convex_joint.py`；没有 monkeypatch 旧 domination，没有伪装旧核心身份，没有调用旧 scalar 的全局 solve。

## 2. 请求与相同 gauge 绑定

请求沿原 kappa 结构，schema 改为 `hepta.joint-convex-readonly.request.v1`：source_roots 恰为 original/global/strict，artifacts 为原 10 个角色，dimensions 为 feature/selected/constraints；各引用仍是绝对 path、bytes、完整 SHA。可复用 refs/roots/dimensions，但必须生成本次独立执行 freeze。

只解码两个 NPZ：analytic 的 C/D/original_selected_head，coefficients 的 a0/a1/v/w，共 7 个成员。完整 archive bytes/SHA、ZIP/NPZ roster、所用数组 dtype/shape/SHA、finite 与前后不变性都核验。input、旧/新 candidate NPZ 不打开；其身份及物理 w 映射继承同一已绑定 global 构造和 strict 审计。

复用完整十字段 parent、other8、原/新 artifact 表、strict public/private 与 90 项 provenance 核验，前后核验原 70 份来源文件及三个 source freeze。新 w 与 analytic 原选中 head 逐位相等且非零，selected_rows 对应固定 manifest。重新用 exact dyadic 整数计算完整 9 项 Gram 和 c=Σw²，与既有 witness 精确比较，不丢 cross，不用 F64 点积。

C/D 按存储 F64 的确切值提升 Fraction，构造 α=6−C、β=−D。几何 helper 的 16384-bit cap 和 solver 的 8192-bit cap 分别执行，互不扩大。实际每列 42 条 floor 经新核心精确追加能量线后为 43 条显式线。

## 3. 唯一核心调用、域与输出

先挂载 caller-owned `joint_solver_trace`，再唯一调用 `convex_joint.solve(gram,w,columns,c=c,trace=...)`，不传 umin，使用完整族 φ(1) 的自动安全截断。完成后强制 full_positive_domain_covered=true、all_feasible_kappa=true、stored_weight_global_optimality=false。

返回 u 是新的数学有理点，upper 是该理想族点的精确能量；没有生成对应 F64/F32 权重。公开 lower/upper/gap、u、平方位置误差界、域、work、cap 和选中段 index/interval；完整 selected_piece 的 ABC/支撑等留在私有 witness。公开结果与 operator 核验私有 witness bytes/SHA。

新 `all_kappa_ideal_lower` 来自本次求解，旧 selector L 只作明确 context。新上界不能替代原 F32 实际能量，原实际候选的身份和后验保持不变。模型/权重训练、新权重、forward、packet decode、旧 scalar reference solve 均为 0；新数学 solve 单列 attempted/completed=1，不再用“optimization=0”含混掩盖这次数学优化。

## 4. 执行门、失败和成本

固定 profile：1 CPU、线程变量1、512 MiB address-space、8 MiB 每输出文件、180 s CPU/wall，Python3.12.16/NumPy2.3.5/SciPy1.17.0。运行时读取实际 affinity、版本、环境和 soft/hard rlimit，错误时在数组解码前拒绝。

执行 freeze schema 为 `hepta.joint-convex-readonly.freeze.v1`，包含全部执行/solver/proof/review files、request bytes/SHA、profile、upstream_source_freezes 和通过的资格。入口：`python -B run_joint_convex_operator.py --request ... --freeze ... --freeze-sha256 ... --out <newdir>`。旧执行 freeze 不能替代新 freeze。

operator 只启动一个 child，无重试或 fallback。Popen 失败保留 attempted=1/started=0；等待中断和超时 kill/reap；无完整子结果时明确部分工作未知。只有 exit0、完整域/全κ标志、一轮求解、两归档7成员完成、源/请求/数组前后及私有 witness 身份都正确，才接受 `bounded_complete_ideal_kappa_family`。

后置身份失败撤销公开下界。几何/算术异常保留 partial trace；硬终止或输出失败可能来不及序列化，operator 不编造完成数。旧资格 operator 的 Q1 收尾限制没有复制到本实际入口。

whole child wall/CPU/RSS 包含 imports、文件来源、两次归档、精确几何、一轮求解、hash 和序列化。内部计时嵌套其中，不相加。未独立测量总逻辑/物理 I/O，均为 null。不同数学问题或含候选构造的历史记录不能直接用作本算法速度比较。

## 5. 本轮资格

唯一绑定资格 7/7 组，6 次 tiny adapter=3成功+3预期失败（其中一次求解完成后发现文件变更），另5次 mock operator。手算成功例含旧 h 已最优、旧 h 非最优而新解从1降到0、v=0；均只调用新 solver 一次，无旧全局 reference。绑定和失败覆盖 Gram/w、后置变更、peer不可替换pin、窄域拒绝、启动失败、中断/超时收尾。没有重跑 root 的29项数学资格。

真实 CLI 拒绝一次：合法源码/请求hash、故意非法schema，经实际 operator/child、imports/profile 后在 file-audit validation 拒绝，NPZ0/file-audit refs0/solver0。成本、源前后SHA和全部 partial trace 在本批记录；它是入口资格，不是实际实例结果。
