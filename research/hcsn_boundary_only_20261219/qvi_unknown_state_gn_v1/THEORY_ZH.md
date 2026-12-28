# 带界 TRF 的共享权重与潜在初态联合拟合

本增量只提供拟合器、合成单元测试及本文。复用 [latent_fit.py](../qvi_unknown_state_v1/latent_fit.py) 的观察接口、参数图和初态编码，以及 [block_jacobian.py](../qvi_unknown_state_v1/block_jacobian.py) 的批量前向切向。底层仍是既有 causal dynamic QVI 有限模型；没有迁移到另一套同一步隐式网络，没有修改冻结的科学模型、协议或 runner。

这是导数驱动的局部非线性最小二乘优化，不是 gradient-free，也不是直接解析求出全局训练解。精确有限模型 Jacobian 不意味着优化器能找回真实权重、消除局部 gauge、改善预测或节省总成本。

## 1. 兼容接口与允许的信息

导出 `FIT_FIELDS`、`fit(training, template, data, mode, protocol, fixed_parameters=None)`、`predict(training, template, vector, data, mode, counts, fixed_parameters=None)` 和 `counters(training)`。前三类学习模式沿用旧接口：

| 模式 | 初态 | 自由坐标数 |
| --- | --- | ---: |
| `nominal` | 每 cell 均匀概率，边界 0.6 | 5 |
| `oracle` | 行内显式提供 `x0/b0` | 5 |
| `latent` | 每行独立潜在初态 | \(5+20N\) |
| `latent` 且 `fixed_parameters` 非空 | 权重冻结，每行独立初态 | \(20N\) |

三个训练行共有 65 个自由坐标；一次单行冻结权重校准为 20 个。接口可接受多行冻结校准，但**独立逐行校准及逐行选择仍由 runner 负责**，拟合器不替 runner 自动决定实验阶段。

`nominal/latent` 的数据行严格只有 `u/target`；`oracle` 严格增加 `x0/b0`。额外 teacher、future 或其他字段会在数值前向调用前拒绝。预测接口沿用旧接口，省去 `target`；未来评分和前缀切分由 runner 控制。顶层拟合设置必须恰好等于 `FIT_FIELDS`，不是整份实验协议；状态起点字典也只接受 `logit/boundary`。

优化器字段严格为 `method="trf"`、`ftol`、`xtol`、`gtol`、`max_nfev`。三个终止容限必须有限且大于机器 epsilon，预算必须为正整数。实现固定 `loss="linear"`、`x_scale=1`、`tr_solver="exact"`，不依赖这些选项的版本默认值。SciPy 的 callable Jacobian、TRF 和 dense trust-region solver 接口见 [SciPy 1.17.0 官方文档](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.optimize.least_squares.html)。

## 2. 参数图、softmax gauge 与冻结权重

共享五坐标按顺序是 \(W_{1,0},W_{2,1},H_{0,0},w_{2,\mathrm{Call}},w_{2,\mathrm{risk}}\)，下标从零起。标准三个 cell 的状态块分别有 6、7、8 个分量。每块末尾 logit 固定为零：

\[
p_j=\frac{\exp(\eta_j)}{1+\sum_{k<s}\exp(\eta_k)}\quad(j<s),\qquad
p_s=\frac1{1+\sum_{k<s}\exp(\eta_k)}.
\]

数值编码先减去最大 logit；每块保留 \(s-1\) 个坐标，总计 18 个 logits，再加自由的 `b0[0]`、`b0[1]`。`b0[2]` 无列并沿用值 0.6；几何准入要求 \(W_{:,2}=0\)，因此它对所观察事件恰好不可见。每块 softmax 的导数为

\[
\frac{\partial p_j}{\partial\eta_k}=p_j(\mathbf1_{j=k}-p_k),\qquad k<s.
\]

不再额外消去两个初始边界，不根据局部 nuisance gauge 收窄其全局 bounds，也不以 Jacobian 满秩作为准入条件。合法秩亏及欠定问题允许进入 TRF；本模块不重复证明 nuisance gauge，更不把局部不可辨识性当作全局固定某个状态的理由。

所有参数和状态 bounds 显式、有限、有序；两个指定起点须严格在界内，QA 探针也须留在界内。拟合器不裁剪起点或优化结果。冻结权重校准时，五权重根本不进入优化向量，只从所给 binary64 副本传入模型；不允许在 `nominal/oracle` 模式中使用冻结校准入口。单元测试逐次核对传入模型的五权重与输入副本的字节一致，并检查调用者数组没有变化。

## 3. 残差归一化与批量块 Jacobian

第 \(i\) 行有 \(T_i\) 个时间步，观察 cell 1、2 的事件，设 \(M=\sum_i2T_i\)，loss scale 为 \(s>0\)。以时间优先、两个事件通道次之的 C-order 展平：

\[
r_i(z)=\frac{\operatorname{vec}(E_i(\theta,\eta_i)-Y_i)}{s\sqrt M},\qquad
\mathcal L(z)=\frac12\|r(z)\|^2
=\frac{\sum_i\|E_i-Y_i\|_F^2}{2s^2M}.
\]

这与原 adjoint objective 的归一化相同，按全部观察条目加权，不对不同长度的行再做等权平均。

每行只做一次完整前向，然后对这份 trace 调用 `event_jacobian`。联合拟合时它给出五共享列 \(A_i\) 及二十状态列 \(B_i\)，组装

\[
J=\frac1{s\sqrt M}
\begin{bmatrix}
A_1&B_1&0&\cdots\\
A_2&0&B_2&\cdots\\
\vdots&\vdots&\vdots&\ddots
\end{bmatrix}.
\]

每行状态只进入自身的二十列；共享五列沿行堆叠。`nominal/oracle` 请求五共享列，固定权重校准只请求二十状态列。没有调用 scalar JVP 逐列重放，也没有调用 reverse/BP 构建优化器 Jacobian。

链式法则给出 \(\nabla\mathcal L=J^Tr\)。真实 Hessian 为

\[
\nabla^2\mathcal L=J^TJ+\sum_jr_j\nabla^2r_j.
\]

Gauss–Newton 使用第一项近似，TRF 在界约束与信赖域机制中求局部子问题。代码不显式求 \((J^TJ)^{-1}\)，不人为要求其可逆，也不为了记录 history 另做 SVD。dense trust-region 求解本身仍有矩阵分解和内存成本；精确 Jacobian 并未将非线性最小二乘变成全局闭式问题。

## 4. QA、两个起点和候选选择

运行时 QA 在第一个起点检查完整归一化残差的方向导数。使用确定性的归一化 cosine 方向，并比较

\[
J(z)v\quad\text{与}\quad\frac{r(z+hv)-r(z-hv)}{2h}.
\]

字段名仍为 `gradient_difference_step/gradient_absolute_tolerance/gradient_qa_directions`，但此门的误差单位是**残差方向导数**，不是旧 BP 标量目标方向导数。方向数限制为 1 到 16。数值差分只作 QA；SciPy 始终收到 callable 的解析批量 Jacobian，绝不把差分结果当优化器导数。独立 adjoint 只在单元测试中使用。

每个新点的配对 evaluator 都计算残差及 Jacobian，因此 QA 的正负探针也支付批量 Jacobian 成本；这些工作全部进入 QA counters。QA 不过时保留两份 `not_run` 起点记录，不启动备用优化方法。

QA 通过后运行两个指定起点，分别保留成功、预算停止或异常。有限且在界内的优化器返回点可以成为 `candidate`，即使 `optimizer_success=False`；这一状态不被改写成收敛。只比较两个合法 endpoint 的观察前缀损失，取最小者。QA 探针和历史试探点不参与候选选择；未来误差与真值参数距离也不进入选择。

## 5. 有界缓存、轻量 history 和实际工作计数

只缓存最后一个精确 binary64 向量对应的残差/Jacobian。相邻 SciPy `fun/jac` 请求同一点时复用该结果；回到更早的非末尾点则重新计算并计数。返回给调用者的数组是副本，避免库内修改损坏缓存。缓存命中仍有数组复制和接口成本，不等于零成本。

history 每次请求保存向量、loss、\(J^Tr\)、Jacobian 形状及 SHA-256、阶段/错误、每行状态及 counters 差值。**不保存完整 Jacobian，也不在 history 中保存完整 residual**。缓存命中记录本身可独立序列化，不依赖将缓存矩阵持久化。当前 dense Jacobian 内存是 \(O(MP)\)，history 主要是 \(O(KP)\) 加每行诊断；QA 另保留有限个残差方向检查。矩阵仍可能很大，本设计不保证任何数据规模的固定文件大小。

关键 counters 的含义如下：

| 字段 | 含义 |
| --- | --- |
| `evaluation_requests/cache_hits/paired_evaluations` | 全部请求、末尾点复用、实际新点配对计算尝试 |
| `forward_calls/forward_trajectories` | 包含失败的前向调用数 / 成功完成的轨迹数 |
| `block_jacobian_calls/block_jacobian_trajectories` | 包含失败的批量导数调用数 / 成功完成数 |
| `scalar_qvi_solves/scalar_root_iterations/finite_cell_steps` | 从成功完整 trace 得到的实际已报告工作 |
| `batched_cell_steps/local_tangent_steps` | 实际批量 cell 更新数 / 等价 scalar-direction 工作数 |
| `optimizer_calls` | 包括后来失败的优化器启动数 |
| `incomplete_work_calls` | 内部细项未完整返回的前向/批量导数失败数 |

总 counters 是 QA 加两个起点的逐键求和；缓存、endpoint 复核、未成功的起点均不删除。若前向在某行失败，此前完成行的全部计数保留，失败调用本身也计数，已有 `partial_trace` 和失败阶段保留。底层失败接口不总能给出所有已执行 scalar root iterations；此时 `primitive_work_complete=False`，完整 trace 细项只能视为已知部分，不能把未知内部工作称为零。总 `wall_seconds` 仍包含失败过程及 QA；这里只记录成本，不据此宣称优化收益。

`predict` 保留旧返回字段 `prediction/mass/x0/b0`，并使用同一前向调用计数包装。它不做校准、未来评分或方法选择。调用者须使用本模块的 `counters(training)`，从而在旧计数键之外保留新增工作字段。

## 6. 合成验证及失败记录

只用确定性的合成 unit fixture，未读取声明的实验样本，未执行开发/资格实验。真实 SciPy API 检查把 `max_nfev` 限为 4，覆盖 65D 联合、5D nominal、5D oracle 和 20D 单行冻结校准。合成三行时域为 2、3、4，联合 Jacobian 是 18×65，合法欠定问题直接进入 TRF；没有凭 rank 调整参数图。

完整验证包含：95 个坐标各用两种中心差分步长，共 190 次列比较；与独立既有 adjoint objective 比较 loss 和 \(J^Tr\)；非等长行归一化和块零模式；同点缓存及非末尾重算；无完整 Jacobian 的 history；两个起点、预算停止候选、计数总和；固定权重逐调用字节保持；失败行及非法 endpoint 保留；QA 失败；teacher/future/非法设置在前向前拒绝。

**保留的草稿失败：** 工作者首次启动及主代理的并发草稿检查均遇到同一个测试文件语法错误：tuple 内 starred conditional 少了括号。该失败发生在解析阶段，零科学测试执行。已在拥有的测试文件中补齐括号；没有把这次失败删改为成功。修正后的工作者完整执行为 **7/7 通过**。

| 实测检查 | 最大绝对误差 |
| --- | ---: |
| 残差与独立预测拼装 | 0 |
| loss 与原 adjoint objective | 3.3881317890172014e-21 |
| \(J^Tr\) 与原 adjoint 梯度 | 2.168404344971009e-19 |
| 全列 Jacobian 与独立中心差分 | 6.56760756889696e-12 |

复核命令：

```bash
python3 -B -m unittest discover -s research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1 -p test_fit_gn.py -v
```

本次环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。核心 252 行、测试 238 行；AST、无单字母字母变量、无 comment token、无 `__future__` 检查通过。没有添加协议、runner 或额外模型端点，没有提交或推送，也不作 HIA/native 实现主张。

## 7. 源码身份

以下是通过上述测试的核心及测试文件，以及本次读取的直接科学依赖身份。冻结 `latent_fit.py` 和 `qvi_dynamic.py` 的当前字节还与 `8ed2a476e0` 比较一致。共享分支可以由主代理继续推进；字节身份用于绑定本次工作，不以未记录的测试启动 HEAD 代替它。

| 文件 | SHA-256 |
| --- | --- |
| `fit_gn.py` | `c14d8b106c353bdf2f34c1403953a88f9dc52a12b22e560cfa3f06b78638c688` |
| `test_fit_gn.py` | `0956f40fef0af07941a2b5b2841307fa7119f1507da0a4f92d775f51edf2ec61` |
| `../qvi_unknown_state_v1/latent_fit.py` | `a3c061b5fe03918074d339fb48755acc70be706e0d67247343fb35800333df61` |
| `../qvi_unknown_state_v1/block_jacobian.py` | `9f339d0168dff96f9aef79d2e62a1ec4912aef40eca91434d9d37b9082a19f6c` |
| `../qvi_dynamic_v1/qvi_dynamic.py` | `3c1a1508e3208f8674158e578ee50d86975548ea8abeea117daf9a1ab84cd463` |
