# 固定 heat-cell 族的 fit-risk 凸约束编辑

本目录把8个完整目标 logits 等式释放为全词表 margin 不等式，在同一个 P32 / E8 / 活跃输出列16 / 原宽度的函数族内优化。输入来自独立冻结的只读父模型缓存；本目录不会加载原 head、backbone 或旧诊断128行。

## 数学对象

令 S=K_EE−K_EP K_PP⁻¹K_PE=L Lᵀ。以 U∈R^(8×16) 为变量，D=L U 是编辑点增量。条件核特征 B(X)=[K_XE−K_XP K_PP⁻¹K_PE]L⁻ᵀ，残差 δ(X)=B(X)U。系数 C_E=L⁻ᵀU、C_P=−K_PP⁻¹K_PE C_E。精确算术下 δ(P)=0、δ(E)=D，RKHS范数平方为 ||U||²。

固定全部编辑 logits 时 D 已固定，没有优化自由度。本任务只固定各目标对所有竞争 token 的 margin。目标活跃时，逐一约束其他活跃列，并约束目标对最大非活跃 rival；目标不活跃时，它不变，仍对各活跃 rival 约束，并检查完全不变的非活跃 rival 条件。非活跃最大值必须排除目标。

父概率非活跃总质量为 β_i，活跃质量为 p_iS。完整归一化比值是 β_i+Σ_s p_is exp(δ_is)，损失变化是其 log 减目标增量；目标不活跃则减项为零。缓存提供原活跃 logits 和直接非活跃 logsumexp，避免用1−Σp产生小尾部。梯度为 B_i 外积(q_iS−1_y)，q_iS 通常不和为1。

每篇文章是两行损失变化平均。128篇中最差32篇平均等于 min_τ[τ+Σ_a max(d_a−τ,0)/32]。引入非负 z，约束 z_a≥d_a−τ 即得凸 epigraph。U 上0.5||U||²强凸；若数学问题可行，则 U 最小者唯一，τ、z不必唯一。SLSQP返回本身不证明精确最优或不可行。

## 冻结数值选择

- margin≥1.000001，训练文章四分之一 CVaR≤−0.000001。
- 初始 D 为原 RHS 最后8行，不重做 projection。
- 单次 SLSQP、全部解析 Jacobian、最多300迭代、ftol=1e−10。
- 同一请求最多5000次联合风险计算，包含初始化和独立终验，预留最后1次；同 U 缓存命中不重新计算风险，不重置账本。
- 协作式软时限180秒；原生 BLAS / SLSQP 调用不会被 Python 检查硬中断，外层另管硬截止。
- 单线程，不安装或自动替换依赖；prepare 绑定实际 Python/NumPy/SciPy及SLSQP Python/扩展身份，execute要求一致。
- 压缩与完整父归一化一致性容差5e−10。

最终数值状态要求 solver.success，独立 F64 全词表 margin≥1 且文章 CVaR≤0。独立终验用系数与原保存式 Gaussian算术、实际活跃 logits 的 F64 加法及标量 math.fsum 全质量 LSE，不调用生产风险/margin类。保护点浮点残差报告保留；该状态不替代保存、读取、完整 head、F32及P32门。

优化缓冲1e−6与终验阈值1/0不同，均为普通浮点条件。失败、非收敛和预算耗尽保留最后点、状态及账本，不自动重启或调参。完全不变的 rival 冲突仅证明预注册缓冲问题的一项线性不相容条件。

## 数据、身份与输入预算

CACHE_SCHEMA.json 的 source_article_index 是128项；256行的来源通过 source_article_index[article_index] 映射。fit现在明确属于训练与选择数据。已经看过的旧诊断128行不得进入缓存、优化、停止或超参数选择，也不是新的留出。

PINNED_IDENTITY.json 绑定首次父 head、协议、候选manifest、RHS、Gram、fit/anchor文件及完整父端点stream。读取核对NPZ、逐数组shape/dtype/raw bytes、列与文章身份、F32 hidden精确F64提升及有限值。身份检查不证明恶意生产者数值正确；另一冻结缓存提取任务的源码、原完整stream比对和执行记录提供来源证据。

每文件≤4MiB、每个完整独立任务≤8MiB，含源码、协议、metadata与输入。缓存提取和候选优化为两个任务，分别及合计报告成本。没有物理去中心化训练加速结论。

## 唯一请求入口

在已经有SciPy的环境中：

```bash
python runner.py prepare --cache-dir /absolute/cache --request-dir /absolute/new_request
python /absolute/new_request/source/runner.py execute --request-dir /absolute/new_request
```

prepare仅复制并绑定输入，不优化。execute必须运行请求内冻结副本，O_CREAT|O_EXCL建立开始标记；重复/残留请求拒绝，非成功结果退出非零。结果、U、D和系数写入该请求。不同checkout可以准备新请求；已准备请求的内部绑定使用相对路径。

## 独立合成验收

TINY_PROTOCOL.json预先固定14组：100位Decimal完整词表、标量Gaussian与完整Gram、独立风险有限差分、28个文章子集穷举、全部rival、活跃/非活跃目标、累计预算、非法输入和字节门。两个预声明的合成优化调用分别是解析可解例与固定两次计算预算耗尽例，不是真实候选重试。

运行 `python test_tiny.py` 只创建一次 tiny_run_0001。源码/协议先有FROZEN_MANIFEST和Git冻结提交，实际结果另存提交，失败保留。验证仅适用于记录的源码、样例和环境，不外推真实质量或不同SciPy轨迹。

理论见论文仓库 FIT_RISK_CONSTRAINED_HEAT_EDIT_ZH.md。标准出处：[SciPy SLSQP官方接口](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html)、[Rockafellar–Uryasev CVaR原文](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)。
