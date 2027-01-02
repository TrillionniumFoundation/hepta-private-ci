# Binary64 编辑候选到原生 Q24 CellHead 的有限输出验证

## 源和范围

本阶段固定 `hepta-private-ci` 的 `a83ff5aeca7ebdc27dfd401766277a150c3f9a60`。`SOURCE_SNAPSHOT.json` 逐项记录原源 Git blob 和 SHA256。原生求值来源为 `codex-rs/hepta-neuron/src/cell_head.rs`，共享特征来源为 `shared_encoder.rs`，浮点提案来源为 `weight_edit.rs`。新实现位于 `src/q24_weight_edit.rs`，通过 `lib.rs` 明确导出 V1 API；独立 integration test 直接调用它。原有求值/编辑实现、owner 和 CI 均不改。

最新版研究报告已存在真实 checkpoint 的 EM、Q16 量化、HIA shard merge 和 direct compiler 结果；这些不应被描述成尚未开展。这里的缺口更窄：原有 `compile_affine_weight_edit_v1` 输出 binary64 参数，原有 `CellHeadV1` 消费有界 Q24 参数。`f32_word_to_q24_v1` 是已有输入字转换器；现有 HIA 概率投影及 F32 alpha 编译也不等于把这个 affine 编辑候选接到 `CellHeadV1` 的整数输出规则。此次只验证后者的有限数值边界。

所有新实验使用明确构造的冻结特征夹具和真实原生 API。没有加载、训练或声称改进任何模型 checkpoint。通过检查的候选也没有安装到运行中的 owner。测试的 `ContinuationQ/Affine` 语义是夹具声明，不是对外部 agent 轨迹或任务单位的认证。

## 一、必须保留的原生算术

令 $S=2^{24}$，参数、特征和输出字的绝对上限为 $M=8S$。一行 head 的整数累加器及输出为

$$A=b_qS+\sum_{j=1}^{d}x_{qj}w_{qj},\qquad q=\operatorname{trunc}(A/S).$$

源码以 i128 累加，在整个点积完成后只做一次向零截断。它不是逐乘积截断，也不是向负无穷取整。输出字必须在 $[-M,M]$；不确定性字还须非负。弃权恰为 $q_u>\tau$，等号不弃权。

输入和参数经既有构造器验证、且 $d\le4096$ 时，$|A|\le(64d+8)S^2<2^{67}$，故合法域内 i128 溢出不会发生；不能用越过构造器上限的伪样本宣称发现原生溢出。合法输入仍可令输出超出 $[-M,M]$，原生实现会拒绝这种候选。

`CellHeadV1` 最多有 16 个动作输出，另有 value 和 uncertainty，共最多 18 行；原浮点编辑器的总输出上限是 16，特征宽度上限是 256。新原型只替换一个动作行，原样复制其他动作行、value、uncertainty 和阈值。整数验证器可接受原生 4096 维形状，不代表浮点编辑器的宽度上限随之提高。

## 二、binary64 参数字的确切 Q24 舍入

新转换器读 binary64 的符号、指数和 53 位有效数，直接以整数执行最近偶数舍入。有限实数的绝对值超过 8 时先拒绝，再进行舍入；所以“稍大于 8、但会舍入回 8”的值仍拒绝。NaN 和无穷拒绝，两个有符号零和 subnormal 均转成 0，不做 clipping。

对正规数，有效数为 $m$、指数位为 $e$，其 Q24 尺度下的绝对值为 $m2^{e-1051}$。在已接受的范围内，右移位数至少为 25；余数与半单位比较，相等时只在整数部分为奇数时进位。它量化的是实际输入 binary64 字表示的数，而不是编辑约束所理想化的实数解。

先把 binary64 窄化为 F32 再调用现有输入转换器会发生双重舍入。例如 $1.5/S$ 下方相邻的 binary64 字直接量化为 1；窄化后变成精确的 F32 半单位，现有 F32 转换器正确地返回 2。该原生负控否定的是窄化替代方案，没有否定原 F32 转换器。

令 $h=1/S$。在相同、精确给定的 Q24 特征上，舍入后的权重和偏置分别有误差至多 $h/2$。原生输出与 binary64 字所表示参数的**精确实数仿射式**之间满足

$$|y_{Q24}-y_{\mathrm{exact\ affine}}|<\frac h2(\|x\|_1+1)+h.$$

若比较对象是原编辑器左到右 binary64 点积的实际计算结果，还必须加上该浮点点积相对上述精确式的舍入误差。本阶段不会把这个误差项省去，也不会把误差界当作逐输出相等的证明。下述整数区间直接检查原生输出字，因此不依赖这个近似界决定保护是否成立。

## 三、输出字对应的精确整数区间

向零截断使每个输出字 $q$ 对应如下闭整数区间：

$$I(q)=\begin{cases}
[qS,(q+1)S-1],&q>0,\\
[1-S,S-1],&q=0,\\
[(q-1)S+1,qS],&q<0.
\end{cases}$$

特别是输出 0 的区间跨越正负两侧。很小的负不确定性累加器可以截断为 0，并被原生实现合法接受；把所有 $A_u<0$ 都拒绝会改变现有行为。

要求输出字在 $[l,u]$，等价于累加器位于 $[\min I(l),\max I(u)]$。因此原生不弃权且不确定性合法等价于

$$1-S\le A_u\le(\tau+1)S-1,$$

而弃权且不确定性合法等价于 $(\tau+1)S\le A_u\le(M+1)S-1$。这些等价关系限定在已有阈值 $0\le\tau\le M$ 内。

对于动作输出，原生 head 只产生 logits，没有定义 tie-breaking。验证器要求选定动作相对其他动作的整数间隔至少为正整数 $m$，且不弃权；它不把平局解释成某个动作已被选中，也不声称发现了校准后的置信度。

## 四、固定舍入权重时的偏置修复

固定舍入后的权重字 $\hat w_q$，只允许改偏置字 $b_q$。第 $i$ 个冻结特征的乘积和是 $C_i=\sum_jx_{qij}\hat w_{qj}$。若所需输出范围为 $[l_i,u_i]$，则偏置允许范围恰为

$$\left\lceil\frac{\min I(l_i)-C_i}{S}\right\rceil\le b_q\le\left\lfloor\frac{\max I(u_i)-C_i}{S}\right\rfloor.$$

把全部有限行的区间与参数范围 $[-M,M]$ 求交，就是固定权重下满足输出要求的完整偏置集合。实现用整数 Euclidean quotient/remainder 计算有符号上下取整，避免负数除法口径混淆。该集合还必须与下述源参数预算区间求交，之后才投影提案偏置；它不采用先选偏置、最后才检查预算的流程。接口接受 1 至 512 个冻结行、1 至 4096 维特征，不求解可共同改变全部整数权重的更一般问题。

精确参数字预算另行约束

$$\sum_j(\hat w_{qj}-w_{qj}^{old})^2+(b_q-b_q^{old})^2\le B.$$

先扣除固定权重开销，再用整数平方根得到偏置距源偏置的半径，并与上述区间求交。$B$ 的单位是 Q24 参数字平方；实际参数的平方 L2 距离为该值除以 $S^2$。这个预算不能由原编辑器的浮点 L2 返回值替代。所有数值均有上限，计算处于 i128 安全范围。

### 预算内可行性的完备性与投影目标

记固定权重的完整字平方开销为 $C=\sum_j(\hat w_{qj}-w_{qj}^{old})^2$，输出约束的偏置整数区间为 $J$，源偏置为 $b_0$，提案偏置为 $b_p$。若 $B<C$，没有可行偏置。否则设置

$$r=\min\{2M,\lfloor\sqrt{B-C}\rfloor\},\qquad F=J\cap[-M,M]\cap[b_0-r,b_0+r]\cap\mathbb Z.$$

对于所有合法偏置，$|b-b_0|\le2M$，因此半径截在 $2M$ 不会删去任何合法解。对整数 $b$，$C+(b-b_0)^2\le B$ 恰与 $|b-b_0|\le\lfloor\sqrt{B-C}\rfloor$ 等价。每个输出字范围都给出一个精确闭整数区间，交集仍是区间，所以 $F$ 就是**全部预算内可行偏置**。

代码先以预算区间初始化 `low/high`，再交全部输出区间。仅当交集为空才返回 `InfeasibleBias`。当 $F=[L,U]\cap\mathbb Z$ 非空时，选择 $b^*=\operatorname{clamp}(b_p,L,U)$；由于 $b_p,L,U$ 都是整数，$b^*\in F$。因此该 API 在其有界、合法输入域内具有“预算内存在可行偏置即接受”的完备性，同时返回离提案偏置最近的预算内可行整数。

若目标是最小化相对源 head 的完整字平方开销，应选择 $\operatorname{clamp}(b_0,L,U)$；这是另一个优化目标，不是上述存在性结论的必要条件。本实现选择靠近提案的可行解，不声称全体整数权重编辑的最小范数解。它也没有采用“先投影到不含预算的 $J$，随后才因预算拒绝”的不完备流程。例如 $J=[-3,3]$、$b_0=0$、$B-C=4$、$b_p=3$ 时，先交预算得 $F=[-2,2]$，再选 2，正确接受；先选 3 再验预算才会漏掉可行解。此例是说明算法顺序的推导，不另记一次运行实验。

`q24_action_candidate_v1` 还会按实际源 `CellHeadV1` 的对应行重新计算完整字平方开销，不能凭外部修复结果跳过预算。`evaluate_q24_action_margin_v1` 接受实际 head/batch，内部调用 `CellHeadV1::evaluate` 后才检查间隔，返回该次原生输出；它不接受外部构造的公有输出对象作为已经求值的凭据。

## 五、冻结对照和已知边界

正例以零源动作行为起点，要求 $x=3$ 保持输出 0，$x=1/4$ 输出 $2/S$。原浮点编辑器给出对应字尺度下约 $w=-8/11,b=24/11$ 的候选。最近偶数舍入给 $w_q=-1,b_q=2$：原生保护输出变为 -1，目标输出只有 1。固定权重的区间修复唯一得到 $b_q=3$：保护输出为 0，目标为 2，精确字平方开销为 10。预算 10 可行，9 不可行。

反例要求 $x=2$ 保持 0，$x=0$ 输出 $1/S$。浮点解存在，但 Q24 字目标强制 $b_q=1$，保护条件强制 $2w_q+1=0$，整数权重无解。该反例的不可行性来自直接整除条件；一般固定权重修复失败并不证明全部整数权重都无解。

消融包含：直接舍入而不做原生检查；省去保护行只保留目标；把字预算从 10 收紧到 9；动作平局/不足间隔；阈值等号与上方一字；合法参数导致输出越界。另以固定小整数面板穷举偏置，核对区间修复的可行性、端点和最邻近解。舍入测试覆盖半单位精确相等及相邻 binary64 字，原生测试覆盖正、负、零及输出上限的区间端点。

这些是确定性的数值/行为验证，不是随机泛化样本、统计质量结论或 speedup benchmark。通过有限保护行不代表保护所有未来输入；通过动作间隔不代表任务收益提高。候选 head 的 identity/digest 会变化，保护对照必须比较 logits、value、uncertainty、abstain 数值，不能要求包含新 head identity 的整个输出对象完全相同。

实际 owner 接纳仍须在当时的源 head、encoder、generation、语义目标和权限上重新验证，并执行原有的原子采用/撤销过程。本模块保留源 generation 仅用于在同一不可变 batch 上比较候选，不提供安装权限，也不注册新的 HIA 数字 profile。

## 六、原生执行证据

运行入口使用仓库要求的 `just test`，限定 `codex-hepta-neuron` 的 `q24_edit_bridge_v1` integration test；不直接调用 `cargo test`。测试执行前后均记录实际源文件及候选字节哈希、固定 HEAD、命令、退出码和日志。以下三轮实际回执各自保留：

| 运行 | 实际结果 | 范围 |
|---|---|---|
| native-001 | exit 101，5.838807 秒 | 系统 `/tmp` 配额使依赖 C 编译失败；未执行测试 |
| native-002 | 9 passed，0 skipped；51.775458 秒 | 参考实现仍在 integration support；构建 49.40 秒，测试 0.005 秒 |
| native-003 | 11 passed，0 skipped；65.583492 秒 | 实际生产 API；构建 35.88 秒，测试 0.021 秒；包含两项新增边界控制 |

三轮均记录源文件前后相同。第三轮测试源码共检查 6,150 个半单位及相邻 binary64 字，另有 13 个数值边界；42 个原生输出 bin 边界实例；105 组固定权重偏置穷举；以及上述保护、预算、整数不可行、弃权和最大形状控制。这些确定性用例不是独立随机训练样本，也不支持运行时间优势。

`tooling-004` 的首次 `just fix` 实际 exit 101、29.621655 秒，原因是稀疏检出遗漏既有 HIA `original_functions.rs`，没有修改五份候选源，`fmt` 未执行。其失败日志原样保留。`fixture-restore-005` 的原始夹具清单准备作业被运行时报告超时，最后一次成功观察为 exit 124；后续状态读取另有 SSH deadline 错误，保留观察与原返回的区别，不把它计为构建或测试通过。

后继只取回固定 a83 上 19 个直接需要的 HIA 原件，共 54,445 字节，逐个核对 Git blob、SHA256 和索引 identity。`tooling-006` 的 `just fix` 实际 exit 0、60.385028 秒；Clippy 仅将一个测试中的 `Ok(output.clone())` 改成 `Ok(output)`，生产逻辑未变。同轮 `just fmt` 实际 exit 2、38.410324 秒：partial clone 的工作树有原始夹具，但对象库没有相应原 blob，`git diff` 补取时遇 HTTP2 错误。没有删除或改写这一失败。

`tooling-007` 将这 19 份已核原件写入同 SHA 的本地 Git 对象后，仅重做 `just fmt`，实际 exit 0、1.277031 秒；没有再运行 fix 或测试。最终生产模块 292 行，主测试 347 行、两个支持模块分别 149 和 68 行；`lib.rs` 仅新增一行模块声明和九个明确导出。除上述多余 clone 外，测试后差异只有格式、模块和导入排序。`POST_TEST_TOOLING.patch`、两版源码及独立复核记录保留这种对应关系。遵照本仓库 AGENTS，fix/fmt 后不重新运行测试；native-003 的 11 项通过绑定的是其原始字节，不能称为对格式化后字节的新一次执行。

发布前另只读核对 main `431cbc500503849e9381e8a0124ac50b011de7fa`：四个新增路径尚不存在，`lib.rs` 的上游 Gaussian 新增块与本补丁导出位置不重叠。这不是对最新 main 的构建资格；本分支继续保留已测试 a83 基线，实际合并与跨平台 CI 仍须另行验证。

## 七、可调用 API 与来源

`lib.rs` 仅新增一个私有模块和九个明确导出，生产实现为 `q24_weight_edit.rs`：

| API | 合同 |
|---|---|
| `f64_word_to_q24_v1` | 直接 binary64 字最近偶数舍入；非有限/超范围拒绝 |
| `q24_output_bin_v1` | 原生向零截断的精确闭整数区间 |
| `repair_fixed_q24_bias_v1` | 固定舍入权重、有限输出范围与精确预算下的完整偏置可行集合及最近提案解 |
| `q24_action_candidate_v1` | 改一个动作行，按实际源重新验预算，复制其余行和阈值；不执行采用 |
| `protect_q24_head_outputs_v1` | 在同一不可变 batch 上比较原生数值输出 |
| `evaluate_q24_action_margin_v1` | 实际原生求值后检查正间隔和不弃权 |
| `Q24OutputIntervalV1`、`Q24BiasRepairV1`、`Q24WeightEditErrorV1` | 明确区间、结果和拒绝类型 |

原始一手源固定为 [CellHead 求值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a83ff5aeca7ebdc27dfd401766277a150c3f9a60/codex-rs/hepta-neuron/src/cell_head.rs)、[共享特征](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a83ff5aeca7ebdc27dfd401766277a150c3f9a60/codex-rs/hepta-neuron/src/shared_encoder.rs)、[浮点编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a83ff5aeca7ebdc27dfd401766277a150c3f9a60/codex-rs/hepta-neuron/src/weight_edit.rs) 和 [已有 F32 输入转换器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a83ff5aeca7ebdc27dfd401766277a150c3f9a60/codex-rs/hepta-neuron/src/f32_q24_input.rs)。原 V18 的真实 checkpoint/EM/HIA 成绩没有并入本轮的新训练计数。
