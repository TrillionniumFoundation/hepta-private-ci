# 固定 sameμ 训练 caller（源码候选）

## 实际任务与先决材料

仅新增 seed 1103、joint 臂的一次 600×64 训练；P=1078 的主目标仍是 uniform root moment M_eta5，C=512 是原已知训练前缀的真实 ID 集合。η=5、ε=1/512、λ 初始零、step=1/512、非负 L1 cap=1；五条 route 各取一叶。18 个初始参数、1078 训练原件、C512、Adam、学习率、context seed 1201103、leaf seed 1401103 和最终 step600 均预先固定。不读取外部数据或按旧外部/CV表现改变计划。

原 sameμ16 已由 Root 实际运行并完整读回：H 1a2acc713c8-d253-25bb8，digest f2c347459e15a6275ff9ddeff021f4b8324ef83888dfe7a54b47ff2b91cc68f4；RESULT 677180 B / 5b435f47f864aa0befe8073dda48e574ce5abe76e38761bf0eead45ad69ab42c；MANIFEST 113 B / 32ea81901a33007c55a67189b2edabf15fd4141f53883a47a992f6e30195c67a。新入口首末完整读取这两原件，核 16 名称、21 拒绝、60 Work、12 reverse、0 update、完整工作向量、11 源及 14 critical 首末一致。该资格证明冻结小核的有限案例，不冒充新 caller 或新训练已经通过。实际训练身份仍为 null。

## 调用顺序与信息结构

每步先用当前已返回 λ 调用 Contract.begin，再真正调用独立 context RNG 的整数抽样，保存该批 indices，映射到真实训练 ID 并 bind，随后取五路 leaf words，执行原 selected_metrics、form、backward、原 Adam、参数/shape 检查，最后 next_dual。零起点后所有 600 个 λ 更新只供下一批使用。没有按本批 noisy max 替代原 h 的矩阵向量估计。

不在训练前生成 batch 表。使用与旧控制完全相同的 NumPy RNG 和连续 600 次 64 行 draw，最后核完整 600×64 int64 字节 SHA a2e6554ac42e14a717424757aa9cdae593bdb6251eb8a1beca990f10a25dab32；失败只保存实际取得的前缀。固定种子的可复现性不等于声称未来随机样本对所有观察者隐藏，核心需保证的是没有把本批结果用于本批的 λ/proposal。

P1078 的 root 项与 C512 的差分约束分别处理。列顺序固定 M_eta5、−quality、pixel、physical expected MAC/18000；质量与像素不是同一个量，成本没有 tilt。初始 C512 baseline 按真实 ID 从已付费完整表取出，调用者和 Contract 各保留独立 stopped 副本；两份值和 P/C 的 ID 首末全部 SHA 相同。总共 8 次、90976 B baseline 哈希。

## 实际完整评分与保存

复用 frozen full_metrics，初末各在全部 1078 行执行 17 个 batch，即 34 次、2156 个完整树 context。每次同一原树同时产生四列与 root moment、quality、pixel、MAC、utility、route_mass，不为 C512 再评分；C512 后续从真实 ID 切出。两次评分和全部 Work 进入最终结果。

dual_states.f64le 是原 C512 顺序下的 [512,4] little-endian f64 记录：第 0 条全零，其后是每步 next_dual 的真实返回。每条 16384 B，最多 601 条 9846784 B。每条保存 offset/length/SHA 与 flush/fsync 状态；每步完整 selected/Tensor 工作、draw、四列样本、form 标量和 dual 引用写入 same_mu_work.jsonl。terminal NPZ 另存最后 λ、C512 IDs 和已完成 dual 数。

这些都是普通 CPU F64 continuous surrogate 数值。后验可以用保存初末 moment 比值计算普通 CE、按同一 C512 μ 计算全部顶点差分；该计算尚不属于本 caller。新训练没有调用认证 exp/log，没有给原物理 q+、硬门或外域作成功判定。有限 soft-dual cap 既不保证全部硬约束，也不保证训练改进。

## 费用和失败

一次成功训练有 600 selected、600 reverse、600 Adam、600 next_dual、602 shape 检查；selected 1258291200 MAC、192000 exp，加初末 full 1393707392 MAC、689920 exp，共 2651998592 forward MAC、881920 model exp。指标新标量和 Tensor 累计预算见 WORK_PLAN；排序及 inward correction 最坏分支已列入。reverse/Adam 不伪装成 forward MAC。

保留父入口 7200 s 工作、7260 s 收尾、H 7320 s、2 GiB、CPU 200；不重设每步或收尾时钟。命名读取正常 62 次，仍受 64 次/32 MiB 帽；critical14 的完整首末读取单独记账，原 2 GiB Reader 帽不变。common 的四个固定 NPZ 解码及有限数组输出 IO 按父实现另列，不混入命名读取或 forward MAC。

首错、未返回调用、已返回 Adam 与后续 dual/保存失败分别保留。raw dual 与 journal 先预约各自字节帽。最终 baseline、API、source/runtime 检查失败均非零，不能用 numerical_completed 或保存的 step600 代替真实 H 闭合。原 common.npz/dump/manifest 行为不增通用 Owner；没有声称它提供一个新的聚合磁盘配额。某 finalizer 自身写失败时其后续写可能未发生，此事实记为收尾失败而非完整原件。

## 最小接线和部署

仅新 same_mu_support.py、same_mu_train.py、run_same_mu_training.py 三个 Python；三个精确 literal patch 分别以冻结 cv_baseline.py、cv_train.py、run_cv_training.py 为父，可正反逐字重建。13 个既有 payload（含四列/Contract 小核、原模型和 IO/runtime/实际比较元数据）均原字复用，不导入旧 selected_leaf 或 CV baseline 来替代新四列语义。17 个运行 payload 的全 pin 见 SOURCE_FREEZE；原目录的工具控制侧件不在业务目录库存声明之内。

Root 按 MATERIALIZATION_MAP 在新 source_v1 原生建立文件，核查原输入目录与 cohort 的固定 bytes/SHA，在 AUTH 中填实际 source publication、来源清单和既有 runtime preflight，再把最终 AUTH SHA 写进 REQUEST。可复用 Root 已完成的实际 sameμ16 critical14 观察，不因为模板多派一次 preflight。所有 placeholder/null 未补齐前不得执行；作者没有 H、host、ref 或候选 import/AST/模型执行。

预期成功为 19 个 fit 原件（含 inner MANIFEST）与一份外层 SAME_MU_TRAINING_RESULT.json，共 20 件。inner MANIFEST 保存各 fit 原件完整 bytes/SHA；外层记录原件资格、源/运行库、partial 费用和 final errors。真实 H 的整数 0、complete/durable/terminal、双 EOF 及最后库存均由 Root 独立收取。旧训练、失败和全部已曝光数据范围原样保留。
