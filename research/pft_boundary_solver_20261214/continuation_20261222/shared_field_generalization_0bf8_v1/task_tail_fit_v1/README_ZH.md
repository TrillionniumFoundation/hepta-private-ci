# 阶段 A：缓存任务尾部拟合与偏置消融

这是一次事前登记的训练阶段，源码/协议冻结且根协调器给出 GO 后才运行。只读取原 70d5… 作业的 FIT_INPUTS.npz 与 COEFFICIENTS.npz，完整 SHA 固定。该阶段不加载模型、tokenizer、数据集或任何新验证/测试文章。

## 同一目标，两个固定参数族

32 个任务取最差 8 个，μ=0.1、γ=1、η=0.01。每个 d_i 是该任务候选 CE 相对父模型 CE 的差。目标为

\[
F_\eta(B)=\frac{\mu}{2}\|B\|_F^2+\gamma KL+
\max_{\sum q=1,\,0\le q_i\le1/8}
\left[q^\top d(B)-\frac{\eta}{2}\|q-q_0\|^2\right],\qquad q_0=\mathbf1/32.
\]

内层是 capped-simplex 投影；包络梯度用 q_i 除以该任务 token 数加权，没有再乘 1/32。保护目标来自完整父词表，保留 KL 的目标熵常数。算术沿用理想 F64 优化目标：缓存 F32 logits 转 F64 后加 φBᵀ；不混入部署 F32-store 评估。

固定顺序为 full（50304×9、全部 φ）然后 bias（50304×1、仅 φ 第0列）。两者独立从零开始，各一次 L-BFGS-B，同 maxiter250/maxfun350/maxcor10/ftol1e-14/gtol1e-8/maxls20，无 warm start 或搜索。训练 label 只覆盖词表一小部分时，单纯 bias 也可能使全部训练任务改善；因此 full 的训练尾部下降本身不构成可迁移特征的证据。

## 资格与选择

分别记录原非平滑目标 F、保护 KL、完整梯度 L2 范数 r，以及
\[
\zeta=\operatorname{top8mean}(d)-q^\top d,\qquad
G_{\rm formal}=\zeta+r^2/(2\mu).
\]
同时记录内层 E_q=top8mean(s)−qᵀs，s=d−η(q−q0)，以及盒约束、质量和 KKT 残差。所有这些数值均为 F64 诊断，不是区间保证。η 的精确算术平滑偏差上界为 0.00046875。

solver 资格要求实现检查有效、确有已评估候选、F≤0、保护 KL≤0.02、形式原 gap≤0.001、r≤1e−6。实际选择还要求 F<0；F=0 平局保留父模型。回退矩阵为对应形状的全零，primary_success=false，原始候选始终保存。优化器的原生 success/status 单独报告，不能替代这些门槛。原 parent fallback 也不能当作已近似求解原问题的证明。

阶段 B 仅在两个族都满足 solver 资格时解释 full 与 bias 的特征效果；无论资格或选择结果如何，都保留 raw 与 selected 的评估，不能用回退掩盖失败。

## 独立核对与全部调用成本

每族在原候选及零矩阵两个固定点，各做两条预定方向的中心有限差分。方向为固定 PCG64 Rademacher 单位向量，种子、步长和容差见 PROTOCOL.json。独立标量实现使用整批 scipy logsumexp、任务掩码和 2n 个 breakpoint 的有限扫描投影；核心使用 16 行块的 NumPy softmax 与阈值二分。另直接调用旧研究原样保留的 objective.py，核对同一 B 的均值目标并保存旧目标完整梯度范数。这是局部方向核对，不能称为独立重建所有梯度坐标。

每族额外 14 次完整 96 行调用：2 次核心 candidate/zero 梯度，2 次独立中心标量、8 次有限差分侧点、2 次旧目标。两族额外共 2688 行。核心、独立标量和旧目标各自的父参考准备在两族间共享，共 224 行。因此全部调用完成时：
total_rows = 96 ×（full 完成 fit calls + bias 完成 fit calls）+ 2912。
最大为 70112 行。CALLS.jsonl 逐次记录实际完成行数；黑盒旧目标异常时会明确标记未知部分行，不能补估。

实际 SciPy 1.16.3 在迭代结束后才检查 maxfun。包装器额外拒绝每族第351次目标求值，分别报告回调尝试、预算拒绝、开始与完成次数。该拒绝不算新增科学评估。失败保留有限的 optimizer x，或最后完整评估点（它可能是未接受的线搜索点）；不挑最佳点、不重启。初值、接受迭代、最后评估点和检查前 raw 快照均落盘，检查异常也写失败 COMPLETION。

所有共享准备、各族完整 fit、优化器操作、checkpoint、额外核对、原始候选快照和产物写入均计时。外层 launcher 测子解释器启动至回收；外部 H 调度和外层最终收据/清单成本另有原始工具记录。

## 资源和阶段边界

使用现成 ROG /usr/bin/python3，NumPy 2.3.5、SciPy 1.16.3；不改根协调器的 Torch 环境。整个托管进程组 CPU 预算2、内存2GiB、外部timeout600秒；每族软期限220秒，外层子进程期限560秒。实际 OpenBLAS getter 与 cgroup CPU 上限必须通过；共享主机负载记录，不声称独占。

输出接口固定为 COEFFICIENTS.npz 的 raw_candidate、selected、bias_raw、bias_selected 四项，以及 FIT_RESULT.json、SELECTION.json、SOURCE_MANIFEST.json、COMPLETION.json。完整梯度、q/d、方向、任务身份在 DIAGNOSTICS.npz。源码身份与全部原件绑定；失败与回退不删除 raw candidate。

根协调器必须先提交阶段 A 实际结果，再冻结独立阶段 B，校验 A 产物 SHA 后才读取新验证文章。未来队列已预定16篇 validation 文章、seed2026122213，排除旧dev16篇seed2026122202；内容或64-token前缀重复则失败、不重抽。这里仅登记边界，未读该数据。

## 源码来源与审阅

legacy_objective.py 与旧研究 objective.py 字节相同，Git blob 4ffb7f88b374d1ecd04c7f5db9597501aa08b0b8，来源提交 ae7387d5e6c811cf54493c712963b6f3dcb35213。数学核心、独立核对、runner 资格链与计数已由 theory agent 逐行交叉审阅；最终源码仅做 AST/compile，不导入执行目标。

本阶段只修复已观察到的任务平均值与尾部目标错配，并用 bias 消融控制训练标签分布捷径；它不等价于识别全部非线性模型权重，也不能替代新数据上的阶段 B 结果。
