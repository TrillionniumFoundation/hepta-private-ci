# FIT/DEV 输出组合分配器独立审查

审查者：独立子代理 `/root/ndu_theory`。审查时间：2026-12-09。审查对象为下列 SHA256 所标识版本；本审查没有执行新 allocator 的 DEV 选择或 TEST 评分，也没有观察该算法的新 TEST 结果。

## 结论

在协议明确限定的“历史有限模板集、已冻结 FIT 头、DEV 选择价格及候选族、对固定 TEST contexts 做事后整体评分”范围内，没有发现阻止封存并进行首轮云端运行的问题。这个结论是源码、数学顺序和数据角色的审查结果；不是新 TEST 风险 cap 已通过、自然数据泛化已成立、或全局动态神经控制已解决的结论。

运行前提出的两个具体问题已修订：原本只由 context 哈希固定的演示 coin 改为逐 request 消耗 PCG64 流，并说明跨比较策略共用 coin；原本过强的“评价进程在 freeze 前没有打开 TEST labels”表述改为实际成立的 separate learner API 数据角色边界。clipped cross-kernel 向量不一定是概率分布的 RKHS embedding，证明也已补充实际适用的有限向量误差界。

## 1. NDU 顺序与 root law

`data.score_vectors` 保留父实验的运算顺序。对 conditional target law q 和媒体核 K，先计算

\[
z_j=\sum_k q_k\,(1+K_{jk}+5/76)^{-1},\qquad
w_j=\frac{z_j}{1+3z_j/16}.
\]

然后对完整输出 root law p 计算 W=p·w；跨输入以原 input mass 归一化求平均，最后 U=1/E_x[W(x)]。这没有交换“对 target 求 reciprocal 的均值”“三步递归”和“对输入求平均后取倒数”的顺序。预测 w_j 的 clip 范围由 K∈[0,1] 导出，也与这组公式一致。

对 p_lambda=p0+lambda(p1−p0)，固定上下文后的 W 具有仿射形式 W0+lambda·delta_W。该结论适用于当前约定的完整策略 root lottery；不能据此宣称任意中途随机化、带不同时间分辨率的 NDU，或平均媒体像素也有相同公式。

每次物理输出只选一个完整 atom，文字、图像、音频和视频共享该 atom。当前代码没有把各模态独立抽取后拼成一个未定义的新 law。

## 2. 风险系数、候选和比较基线

MMD 风险 R=(p−q)^T K(p−q) 展开后的 L=2d^T K(p0−q)、D=d^T Kd 与源码一致。媒体数据以 int64 解码；当前模板的整数平方和不会发生 int64 溢出。Gram 对角线与最小特征值有检查；最终风险使用完整 64×64 媒体核，FIT proxy 只用 FIT codebook 子矩阵。

nu>0、D>0 时 lambda=clip(−(delta_W+nu L)/(2nu D),0,1) 正确。zero/infinity price 和近零 D 的端点分支也与相应线性或风险最小化问题一致。未知 TEST coefficients 被预测值替代后，这只是部署政策，不能继续叫作 TEST law 下的解析最优解。

常数组合基线使用完整 DEV 风险二次式的可行区间，并以仿射 W 的斜率选取端点；没有故意使用弱的固定 0.5 比较对象。conditional、constant 与 union 都分别保留结果。DEV 无可行候选时，代码记录不可行并选最小 DEV 风险，而不是伪造已满足 cap。

对真实 embedding 误差，文档的 RKHS Cauchy–Schwarz 界成立。对 componentwise clipped cross-kernel proxy，新增的 |L−L_hat|≤2||d||_1||h−h_hat||_∞≤4||h−h_hat||_∞ 避免了不成立的 embedding 假设。两倍 proxy 误差的 Lagrangian regret 推导也成立于其明确写出的误差假设。

## 3. FIT、DEV 与 TEST 角色

独立读取父归档中的 `source/d410_fit_v2.py`、`source/d410_head.py` 和 `fit/FOLDS.json`。fit() 实际只收到当前 fold 的 FIT labels；center、scale、ridge weights 与 intercept 都由该 FIT 输入计算。四个 fold 的 FIT/DEV/TEST index 集合两两不交，其 config 集合也两两不交：

| fold | FIT / DEV / TEST contexts | FIT / DEV / TEST configs |
| --- | --- | --- |
| 0 | 224 / 102 / 102 | 32 / 16 / 16 |
| 1 | 220 / 105 / 102 | 32 / 16 / 16 |
| 2 | 222 / 101 / 105 | 32 / 16 / 16 |
| 3 | 219 / 102 / 101 | 32 / 16 / 16 |

新的 `prepare` 接口给独立 learner 提供 FIT model、FIT Gram、DEV contexts、TEST contexts 和 DEV coefficients；没有把 TEST target law 或 TEST coefficients 放进 learner manifest。`learn` 的候选价格选择、constant baseline 和 union 选择只使用 DEV coefficients。TEST contexts 只参与已经选定公式的 inference 与 table freeze。

完整历史 POSTERIOR 确实由准备进程在 freeze 前解析。learner 进程也不是操作系统 sandbox。因此这里只能主张审阅源码支持的数据角色隔离。历史 TEST aggregate 已经被研究者看过，冻结 encoder 也来自此前研究；协议已正确将其称为 retrospective study，不能把它升级为全新、此前未接触的数据实验。

## 4. 随机抽样、法则评估与封存

封存的整数 counts 总和为 2^48。对理想 uniform48，累计计数选择 atom 精确实现这些有理概率；单次输出不需要联合配对抽样。部署要有新的 request randomness。此次媒体展示使用固定公开 seed 的 PCG64 序列，并在比较政策之间共用同一次 request coin，因此是可复现的配对展示，不能被当成理想独立随机性的证明。

R 的计算直接枚举完整 frozen law，包括 p^T Kp 中所有配对项；它不依赖那些单次展示输出，也没有把相关的两个展示输出当成独立 pair risk estimator。W 同样由完整 law 计算。

learner 在评分前写 `DEV_SELECTION.json`、`FROZEN_TABLES.json` 及其 hash seal；评价函数先验证这些文件。端点 policies 另要求精确复现父表 counts，并将最终端点标量与父独立区间证据进行 1,640 次对照。这些运行时检查尚需由首轮实际执行完成；本审查没有预先宣布它们通过。

## 5. 保留的实际边界

- 48-bit 最大余数法会将连续 lambda 对应的浮点组合投影为实际整数概率表。DEV proxy 选择按连续组合计算，TEST 按真实 counts 评分；二者存在极小量化差异。协议没有将此数值结果宣称为严格向外区间证书。
- cap 比较使用 float64 和 1e−12 容差。靠近 cap 的结果必须照实报告原数值与该容差，不能凭这一实现声称精确有理不等式已证。
- DEV 可行不推出 TEST 可行；finite candidate grid 的最优也不推出所有 target-free policies 的最优。所有负结果应按已经封存的 failure policy 保留。
- 这次新增代码的 encoder/core/optimizer 调用均为零。140 credits 是沿用父实验的逻辑服务成本，不能解释为此次 Python 复制媒体所消耗的物理计算，也不能记成新神经训练收益。

## 已审查文件 SHA256

| 文件 | SHA256 |
| --- | --- |
| allocator.py | 99ff7d71a5cf0f1f28777bc14f254f9a41e31209e01f364f09935ce4810ee5a3 |
| data.py | 14ec03abbe7c7a112537f5ea030d0f43c0162c6baafc6216151e462f1b7256c4 |
| run.py | 08f809be649337212b08fa88f5ad8c897bffee6e3485dd54a2fb5fc5901059be |
| PROTOCOL.json | 8f9962253610229f7d2b2817657f1cd25c8d12eb8b21dbced88c3ee5360bf079 |
| PROOF.md | 45e12cf9f0852fbd7ffe9604ab4dd8ac45a6966a16569621f47018b9c5bd4dcc |
