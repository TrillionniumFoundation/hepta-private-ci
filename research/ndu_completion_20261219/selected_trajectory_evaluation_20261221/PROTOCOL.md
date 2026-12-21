# 固定单轨迹训练的开发集评估候选

本协议只准备评估已闭合的 9 个最终参数，不授权执行。全部源静态审阅、冻结和 Git 预发布之后，另行授权唯一 export；只有外部真实 export 退出 0 和完整产物清单匹配后，才授权唯一 score。不得依据结果改变训练臂、检查点、费用、模式或容差。

## 固定对象

三个 seed 为 1103、2207、3301；每个 seed 的 path_zero、path_loo、event_bound_loo 都取第 600 次更新。训练 publication 是 `48d0160fee7c567fb0593591873050caa9832ff7`，科学 freeze 为 `02a1b7ced37f204aef2627ef05e61d2c143fd94c25aed92ec019c81b64f5d766`。训练 collector、stage、science 原清单及真实 H terminal 全部闭合，才允许读取最终参数。

训练库存固定为 9 fits、5400 更新、691200 条 π 路径、12 次全训练集诊断。每 fit 的 600 行更新、1800 行事件、18 个 Adam 时钟、状态链、同 seed 初值及 normalizer 均核验。新 state_identity 是 shape/dtype/SHA 对象，不能沿用旧训练器仅字符串 SHA 的假设。允许未访问 refiner 的最终字节保持初值，不能把 Adam 时钟推进说成所有张量必定改变。

开发输入仍是已使用过的 359 行，输入 SHA `700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0`，目标 SHA `dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942`。这不是新 holdout；不访问 test 或外部数据。

## 生成与实际路径

复用旧评估已审 `laws.py`、`paths.py` 完整字节和固定 NumPy reference。每 policy 六个至多 64 行的 compact law 批，批内同时保存 320 叶 stochastic/greedy mass、公共条件概率及紧凑图像，共 54 批。TI 图像依第二 token j，IT 图像依初始 token i，广播轴不得互换。

每 policy 另执行 359 条 selected-only greedy actor、随机生成 token 的实际路径，共 3231 条。PCG64 配方、完整概率/抽样/输出/RNG 记录沿用旧路径合同。相同 seed/input 使用相同 seed 配方，但不同路线可改变随机数消费；不宣称所有后续动作逐位耦合。树只在实际路径完成后作核对。

硬预算 18000，每次 actor 288 Linear MAC；STOP/T/TI/I/IT 分别计 6080/9568/14496/11296/14496，包含实际 STOP actor，两个 refiner 后的 forced STOP 不新增 actor。生成器与 actor 的实际 Linear 调用分开保留。

部署使用旧 raw F64 softmax 语义；标准坐标折回 raw 的概率误差及 greedy 差异全部记录。训练 exp(log_softmax) 与部署 softmax 的数值边界保留，不声称逐位相同。概率、图像、特征及 mass 容差沿用旧评估，不根据结果放宽，不加概率 floor。

新运行时预声明独立 CPython 3.14.4、NumPy 2.3.5，不导入 Torch、不更新模型。旧保存评估是 CPython 3.12.16，跨环境配对不是受控延迟比较。首次模型调用前及退出前核对所有冻结源、reference、训练产物和输入。

## 隔离评分与旧结果复用

export 不打开目标或含目标的旧 per_input 评分数组。score 只消费全部 9 policy、54 law 批与 3231 实际路径闭合后的输出，不导入生成器、actor 或 Torch。

旧 baseline 固定为 publication `897d7ff62f206a54ffb616fa532b34701c9eb75c` 的 initial_dynamic、actor_only、generator_only、joint、static_T、initial_static_T。仅复用旧 score 清单 `f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69` 的 48 组已封存 per_input 数组与真实 score 退出回执，不重跑旧模型。该旧评分已有保存结果独立核验；不将复用称为新增生成实验。

目标仍是逐叶正确 token 指示乘以 (1−foreground-weighted image MSE)，减 `5e-6×MAC`。新三臂各保留 stochastic、greedy、actual，共 27 组新逐输入评分。与六种旧 baseline 按同 seed/input 配对：期望模式对 static fixed，actual 对 static actual，其他 baseline 保持同模式。先按同 input 对三个 seed 求均值，再作 pooled 配对；保留严格 F64 正/负/零、全部类别及负结果，不选择“最佳模式”。

训练初末诊断、训练—开发差距单列。训练诊断的 same_generator_static 是当前 generator 的固定 T 反事实，不是旧 trained static_T。完整训练 forward、诊断 forward、逐路径部署账本、backward/optimizer/持久化墙钟分别列出。backward MAC 未测量，不得用 forward MAC 替代；相同更新次数不代表相同计算量，也不能仅凭 MAC 宣称速度提升。

## 封存与失败

所有新输出目录独占创建。首次错误保留 traceback、部分路径/计数、前后源身份并整体退出非零，不跳过 policy、不补选检查点、不自动重试科学执行。原件完整保留于 ROG；小型公开材料明确为派生投影，metadata 子集不冒充完整原始训练档案。
