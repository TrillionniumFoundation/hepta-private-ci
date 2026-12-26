# PFT-13：独立 Newton-PCG 训练侧补充协议 v1

## 动机与实验边界

原协议 83c79896d3411dfa47125d8ae3e2651ee86d9c48、原 v5 七份源码和当前自然文本试验保持冻结。已实际观察到 B(rho=0.1,beta=256) 和 B(rho=0.1,beta=1) 正常返回但未达到 1e-7 的外部梯度门；原始记录分别为 99ee674d1baee67bdd4126aaf753e3a13ea3aa9e、f68e21ce48f2ae5c242af03c62285bcf4614592e。这不证明哪一条 LBFGS 内部停止条件触发，原 worker 没有保存内部 trace。原失败、总成本与校准结果均保留，后续补充不会把它们改成收敛。

本补充只研究同一强凸 CE 目标的求解器。只有原 18 项完成封存且独立 selection auditor 通过后才执行。它读取原 TRAINING_OBSERVATIONS.npz，验证原封存 SHA、源/包环境 freeze、输入 manifest 和观察缓存 SHA；不读取校准缓存或最终测试，不加载语言模型，不做新 forward，也不选择候选。它属于在已观察训练侧失败后设计的补充实验，不能冒充最初预声明的 LBFGS 搜索。

## 相同的信息与目标

保持原来的 2,048 条 adaptation train、256 条 protection train、128 维真实隐藏状态、846 个由训练标签确定的可写词表行，保持原完整词表 CE、不可写行 log-sum-exp 和所有 parent/logit/feature 数据。所有最终观察指标仍由原 v5 语义决定。

每项从零 Delta 独立开始。保留 rho={1e-6,1e-3,0.1}、beta={1,16,256} 共九组；lambda=rho*trace(G_H)/128。顺序由 NumPy default_rng(20261217) 对按 rho/beta 升序列出的九组固定洗牌。没有 warm start、增加 grid、用校准/测试调整参数或删掉失败项。

目标仍为：

JB(Delta) = full_vocabulary_CE(z + H Delta)
          + beta*tr(Delta^T G_P Delta)/2
          + lambda*||Delta||_F^2/2.

令 Q=beta*sym(G_P)+lambda*I=LL^T。在原 Delta 坐标运行 Newton-PCG，用两次 Cholesky 因子求解施加 Q^{-1}。这等价于 U=L^T Delta 的变量白化，但每个状态、线搜索和最终验收保留原坐标目标与梯度。

对当前完整词表下的可写概率 p_C，W=HV，有：

Hessian(V) = H^T[p_C*(W-row_sum(p_C*W))]/N + QV.

补集有真实概率质量，其 logit 方向为零。不能重新归一化 p_C；不能把 K 个类当成不耦合的 K 份回归。PCG 对整个 d*K 参数向量使用一个 Frobenius 内积。

完整 categorical covariance 的该主子块满足 0 <= C <= I/2。因此白化后的 Hessian 最小特征值至少 1，最大特征值至多 1+lambda_max(L^{-1}G_H L^{-T})/2。这是同目标预条件的数学解释，不保证本次有限迭代预算内收敛。浮点条件数和残差不是区间证书。

## 固定求解与接受规则

- 全部 FP64 CPU，OMP/MKL/OPENBLAS 和 Torch 线程均为 4，Torch interop=1；沿用原实际已冻结依赖版本。
- 最多 2,000 次 Newton 外层、每次最多 4,096 次 PCG。
- PCG forcing = min(0.25,max(1e-10,sqrt(preconditioned_gradient_norm/max(1,initial_preconditioned_gradient_norm))))。
- PCG 必须保持正曲率；递推残差达到门后，重新调用真实 HVP 计算线性方程残差，再检查预条件残差门。未过则重启 PCG；达到上限即失败。
- Newton 方向必须是原梯度下的下降方向。
- Armijo c1=1e-4，alpha=1,1/2,...，最多 60 次。用当前完整词表概率计算局部 CE 差 log1p(sum p_C*expm1(alpha*HV))-alpha*(HV)_y，再加准确同一二次目标的解析差。只有全部 |alpha*HV|<40 且 relative_change>-0.5 时用稳定分支；其余行回退到原完整 log-sum-exp 差。此处没有修改或截断真实更新。
- 只有候选的目标和梯度均实际成功算完，才提交为新的 accepted state。预算或数值异常保留上一个已接受参数，标记失败；失败不计入收敛。
- 最终核心重新计算原 Delta 坐标的完整目标和梯度。训练 runner 另用冻结 v5 Torch CrossEntropy.evaluate 重算；原相对 Frobenius 梯度门仍是 1e-7，分母固定 max(1,||g(0)||_F)。不得用白化梯度门代替。
- runner 还核核心与冻结旧目标的值/梯度一致，并保留 lambda、梯度平方/(2lambda) 的强凸误差上界诊断、相同 lambda/beta 下与原 D/B 的训练目标差。它们是浮点诊断。

## 共同预算与成本

每项使用 10,000 次混合 oracle 调用的硬上限：初/终目标梯度、每次 HVP、方向投影、线搜索目标差全进入同一计数。预留两次旧目标外部验收：本训练阶段消费一次 ideal Delta 验收，未来物理安装阶段还保留一次 installed Delta 验收。这种混合调用不是等成本“目标评估次数”，不据此宣称与 LBFGS 相等运算成本。

分别保存全部 oracle 类别、每次 PCG 迭代/真实残差、线搜索 alpha/回退数、完整接受轨迹、失败原因。Q 构造与 Cholesky、每次重复因子求解、HVP、所有失败项、旧目标外部复算均进入候选 wall time。核心单列的 preconditioner_seconds 只是 Cholesky；candidate wall 包含构造其余工作，fit wall 包含反复三角求解。

候选时间还包括 NPZ 写入；每份 JSON 报告写入/哈希和共享缓存重建归入整个训练补充 worker 的时间。独立执行回执另保留启动/导入/最终封存的端到端进程时间。原 feature forward 的 14.7357 秒、原 LBFGS 九项的全部失败成本、环境/传输、未来物理读出和最终推理成本不可删除。仅训练侧耗时不叫独立完整训练成本或同质量速度优势。

## 冻结输出与下一阶段门

每项写新的 N_rho..._beta... 工件、报告和 SHA，不覆盖原 B/D。最终以 create-only 写 NEWTON_TRAINING_FROZEN.json，包含九项原始结果、原失败标记/成本、绑定全部原始输入与新源清单。

原 selection JSON 自带旧校准元数据，本阶段会为来源和旧结果保留读取它；未读取校准 tensor/cache，也不据旧校准值调整新求解器参数。本阶段不生成新的 calibration eligibility 或 chosen 字段，不安装权重、不做新的模型 forward；因此本阶段最多说明同一训练目标的数值求解质量。后续物理 FP32 安装、原规则校准选择及最终泛化评测必须以这份已封存九项工件为输入，另冻结执行入口与成本；不能重新拟合或挑参。

## 源与已发生的资格

- 最初核心 V1：e0ae80d4e04b329fd256f5d7c8934f01153f0466，SHA256 728900f97c0b57fbacd9c3d0f4d135cd00a86a3c6c122ba813412809dfe5592b。
- 最初合成测试 V1：fc24264814f2a8494d8dcd61a13dee1061cf07a5，SHA256 5ffc01b09031953ebb63878c5423ea03b012e46700a96f27c25bc3c17b566f60。
- 本地真实 12/12 合成测试回执：e9b444e676f3f695c1790b8ac44af2964af8b901。Python 3.12.16 / NumPy 2.3.5，来源前后相同；没有读取自然数据、没有模型 forward。
- 核心通过完整词表独立目标/梯度、有限差分 HVP、显式 dense Hessian、covariance 补集、九组旧 toy fixture、病态尺度、真残差、Armijo、预算和 trial 异常回归。此资格不能替代目标 ROG 环境与旧 Torch CE 接口的资格，也不是自然数据九项成功回执。
- 新 runner 和实际目标环境资格将绑定单独源清单。原 v5 runnable freeze SHA256 始终为 ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91。

该补充没有恢复未知历史权重，没有训练 backbone，没有证明非线性 LLM 通用端点逆解，没有产生去中心化或 native 训练吞吐结论。

## 初始异常记账的 V2 修复

独立诊断实际发现 V1 两条初始失败路径：第一次 state 在 ledger.take 之后失败，以及第一次 preconditioner solve 失败，均消费一次 objective_gradient 但直接抛出而未返回结构化计数。原件保存在 /tmp/pft_newton_independent_review_20261217/INITIAL_FAILURE_ACCOUNTING_OBSERVATION.v1.json；旧源码和实际12项通过记录均保留。

V2 把初始目标/梯度范数和首次预条件计算纳入结构化失败路径，保留阶段、已消费计数、未做终态重算的事实和未变的零参数。构造期失败由 runner 明确记零 oracle，异常逃出 fit 而无法取计数时显式记 unavailable，绝不伪装为零。正常算法/目标/门/预算未变。

V2 核心本地对象 efd476b6682661d3b544e2cb2b1d92c4a3fb9934，SHA256 963d02e398b44c7e8eb1a615950fbbd3b6997b26ed122044c6cc739141eb8265；新测试本地对象79cb6cf090afc55469434a176ba1a22af7eafdd9，SHA2562464f2bcb7ff45df63016bec5192ca25d8663bcc6cb88fb6ccafa74884167362。新增两个真实失败路径回归后，本地实际14/14通过，回执 SYNTHETIC_V2_RECEIPT.json；源前后字节相同。目标 ROG 的14+2旧Torch接口资格仍须实际执行，不能由本地14项代替。

由于 GitHub API 限额，以上 V2 新对象目前仅为本地内容寻址哈希，尚未宣称上传；最终执行绑定新的 NEWTON_SOURCE_FREEZE.json。
