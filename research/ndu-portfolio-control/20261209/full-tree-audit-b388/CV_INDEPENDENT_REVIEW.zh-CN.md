# raw Gaussian 控制变量的独立首阶审查

独立审查者 `/root/ndu_theory`，2026-12-09。审查未读取任何新的 Hepta 梯度、方差、训练或 TEST 结果；没有改动已经封存的候选代码。

## v2 接口纠正补记

初次审查没有发现 v1 passive forward hooks 与父 execution contract 禁止 hooks 的冲突，因此下文初版“没有接口问题”的表述不能作为 v1 合格结论。候选作者在云端派发前发现并修复此问题；v1 没有执行神经或采样资格。

现已核读 v2 `PATH_FORK.diff`：仅将 relative plan import 改为父 package 的 absolute import、重命名函数，以及扩展 return 暴露原已计算的 decoder means 与 detached raw latents。路径内部 operations、采样、评分与物理交付语句没有变化。`run.py` 已移除 hooks，加入每个输入一条原函数同 seed 的 path parity（共 3 条，另行计入资源），并逐 case 验证 model execution contract。

v2 执行 seal 为 `68745605d8567b6faa7258263210a0e8b8d51abd2d10389d7b8e8fdc9816d9f8`；`cv.py`、`components.py` 与数学证明的 SHA256 不变。这里只审查修订源码；parity 和 component 仍须实际运行，不预先宣称通过。下文 Gaussian/score 理论结论仍适用。

## 审查结论与范围

在固定 emission sigma、相互独立的完整粒子、外部条件目标律不依赖生成器参数、允许微分与积分交换，以及父 conditional-transport 实现对应的理想光滑区域内，`cv.build` 增加的首阶梯度 correction 期望为零。没有发现阻止先执行 components gate、随后按冻结协议执行神经资格实验的数学或接口问题。

本结论不等于所有 rounded-program、有限 PRNG 或 near-boundary approximation 的严格无偏证书，也不等于方差必然下降。神经资格只能报告固定参数的实际有限重复结果；尚不能据此认定训练端点得到改善。

## 1. Gaussian correction 的条件恒等式

父 `registered_emission_particle` 产生 detached Z=mu+sigma epsilon，`media_gaussian_log_probability` 对 live mu 求导。当前 sigma 是模型外固定常数，不是待训练参数。候选重新使用同一个 Z，以 `Z+(mu−stop_gradient(mu))` 构造 transport，前向值逐位相同，首阶均值导数为一。没有增加随机数或重新调用 decoder。

对所有核心结果及其 transport Jacobian 条件化，mu 的首阶导数是固定系数，emission Gaussian 仍是独立的条件创新。对平滑 proxy 的每个 Gaussian 坐标积分分部，可得

\[
E[D_{transport}\widetilde R-D_{fixed}\widetilde R]
=E\sum_i\widetilde c_i S_{Zi}.
\]

这里 S_Z 是 raw Gaussian log density 的梯度，不能改成 codec cell score 后仍沿用此式。包含粒子 i 的所有 pair 项都进入 c_i；不含 i 的项乘其 score 后条件均值为零。两个学生端点都共享 theta，因此对两个端点分别求导再加总，不能省略其中一个。

fixed 与 transport 都使用相同的 live text head probabilities。它们关于文字头的显式导数在 correction 中相消；实际 smooth media 的均值导数则只存在于 transport 分支。父源码的 text head 和媒体 head 通过共同 core 影响参数，但 emission heads 本身是不同计算输出；候选检查 direct terminal-text gradient 仍与父 form 一致。

若以后将 sigma 也变为可训练变量，当前 transport 只复制均值导数，会遗漏 epsilon·D sigma；需要另立证明与实现版本，不能直接沿用本审查。

## 2. 条件输运下完整核心 score 为什么仍然零均值

必须区分代码中的标量 `kernel_score`（实际存储 log mass）和数学 score（该量的首阶导数）。log mass 本身的期望通常不为零。

把时间、层和可并行神经元按合法采样顺序编号 k。令 F_(k−1) 包含该粒子的既往离散事件、连续条件创新、当前状态 s_k 及其 transport Jacobian J_k。对所有已固定的历史离散分支，记

\[
p_k(h)=p_\theta(h\mid s_k),\qquad
D^{tr}p_k(h)=\partial_\theta p_k(h)+\partial_s p_k(h)J_k.
\]

J_k 是可由过去决定的随机量，不依赖尚未采样的当前事件。于是在正确条件事件律下

\[
E[D^{tr}\log p_k(H_k)\mid F_{k-1}]
=\sum_h p_k(h)\frac{D^{tr}p_k(h)}{p_k(h)}
=D^{tr}\sum_h p_k(h)=0.
\]

对 `sampled_hepta_torch_logmass_v4` 的 Bernoulli hit/survive 分解，该恒等式即 F·(DF/F)+(1−F)·(−DF/(1−F))=0。custom backward 将当前条件 transport 与事件 mass score 分开传播，累加所有时间与层后的 total derivative 仍可按上述条件塔求均值零。条件中应保留 transport Jacobian；仅“条件于最终电压”不足以解释完整链式导数。

令 b_(-i) 只由其余三条完整路径及固定 Q 计算，在给定 x、theta 后它与第 i 条所有创新独立。故 E[b_(-i) S_Hi]=0。共享 theta 不破坏条件于固定参数的粒子独立性。候选在乘 log-mass surrogate 前 detach baseline，因此没有把 baseline 对 theta 的导数偷偷加进目标。

这一步使用理想条件分布归一化、适用的导数与所需可积性。浮点 rare-hit complement、数值 conditional transport 及有限 RNG 不会因这个代数推导自动获得全域精确证明。

## 3. 源码与系数核查

`smooth_terms` 使用 U-statistic 系数 2/[n(n−1)] 与 −2/n；particle influence 包含所有与 i 相连的 unordered pairs。leave-one-out baseline 使用其余 n−1 粒子的 pair mean 和 target mean，不包含 i 的媒体、文字概率或核心事件。

proxy 省略固定 target-target 项，因为其 theta 导数为零，也不应进入任何粒子的 influence。完整 target law 的 exact rational weights 在原 boundary 转成 float；没有用随学生结果变化的目标分布替代它。

`pair_kernel` 明确保留两个文字头的实际总质量及两端点的所有偏导。不能在某一分支把 returned binary64 head 总质量强制替换成一。candidate 的 literal enumeration gate 专门覆盖非单位总质量与四个 head 向量的导数。

最终 objective 用 `form.objective+(correction−correction.detach())` 保留原报告 risk；score 系数和 baseline 都 detach。该技巧只约定首阶梯度，不是高阶自动微分的通用正确构造。

## 4. 组件门与实际执行状态

源码包含四类独立组件门：完整文字质量有限枚举、40 个 proxy 坐标中心差分、Gauss–Hermite 条件 score/transport 恒等式、四粒子 leave-one-out 的 16 个世界有理数枚举。Gauss–Hermite 检查仍然是有限数值积分，不能称为完整 Hepta law 的经验无偏证明。

本审查尝试用本地默认 `python -B components.py` 执行组件，进程在 import torch 时立即返回 `ModuleNotFoundError: No module named 'torch'`，退出码 1；没有产生组件输出、随机数或神经调用，也没有安装依赖或改 seed。故本报告不写“组件已通过”。冻结的云端 run 先调用 components，只有通过后才进入 model 路径；这正是下一项应实际完成的 gate。

神经资格协议固定 1 个祖先、3 个输入、每输入 16 次重复、每重复 4 条完整路径。raw/CV 使用同一组路径；没有优化、梯度裁剪、种子筛选或模型选择。按输入计算 sample covariance trace 是可解释的描述量；16 次重复无法证明所有参数方向的方差下降，也不提供自然数据泛化结论。

## 5. 另行核读的父源码

- `proper_joint_rb_v1/path.py`：三次完整 core log mass 累加、原 emission factor 分解、原物理交付。
- `proper_joint_rb_v1/loss.py`：canonical target/text RB 风险、两端点 coefficient 与 direct text gradient。
- `experiments/multimodal_output_portfolio/joint_hepta_20261029/kernel_control_variate_v4.py`：raw Gaussian augmentation、固定 sigma 与媒体 score。
- `experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_hepta_torch_logmass_v4.py`：hit/survive score、survivor conditional transport 与 once-differentiable backward。
- `experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_hepta_core_v3.py`：层内事件分解、adaptation/content 状态与完整 trace。

该父源码目录为 `/workspace/scratch/b388dab2e1a1/audit-formal-producer-parent/source`。本报告存于候选 seal 外部，保持已交 runtime 的执行身份不变。

## 已审查版本 SHA256

| 文件 | SHA256 |
| --- | --- |
| SOURCE_MANIFEST.json | e6abfcd773a9c392957900a1972469a04cdbb5f43edf04a579e20df0c8a8dcc2 |
| cv.py | 22b6df12e2072e99f850d1d0ea0f6985b8de4131290b04dda94197eb938dd2cc |
| components.py | 24b2e61566d5b6dccc37008382133dab703a30228591f609686afb142c6c4608 |
| PROOF.zh-CN.md | ffa741362a00c2a6dbf6a5a5dfba2241402e3efa863efccfc252a6be228851ee |
| run.py | 42cfe7b60101e6d84222f64b59e17f43090cffd6e9a8832bf11564ad22553340 |
| PROTOCOL.json | 3bfa8c5bd4d1c8f0e8946bac4e0b0f8ad7887c659911e25447bbea4383d45022 |
