# 同 μ 固定 600×64 caller：限定独立源码审阅

## 结论与范围

本次限定范围未发现确定的源码阻断。审阅对象是一个新的 seed 1103 / joint / n1 训练 arm；不是实际训练成功、硬约束通过或物理 q+ 验收。旧 full-root、mean、raw-selected、CV 两臂及其全部失败和结果保持原身份。

完整取得并首末逐字核同 32 件、361030 B：候选 28 件、完整交付索引，以及三份精确父源。语义重点为三个新 Python、资格准入、源和 runtime 首末、输入/输出范围、状态顺序、费用与失败；已审 Tensor/模型核按原 SHA 复用，未重新运行其 16 个案例。读取明细在 READ_IDENTITIES.json。全过程为 Git blob 读取、文本差分和纯 JS 整数记账；0 H、host 写入、import、AST、训练、模型、AD、LP、ref。

## 精确差分与装配

三个父源分别为 cv_baseline.py、cv_train.py、run_cv_training.py。SUPPORT 为 1 hunk +134/−45，FIT 为 5 hunks +230/−235，ENTRY 为 7 hunks +52/−40；合计 13 hunks +416/−320，均正反逐字重构相等。其余业务核没有借本包改写。

SOURCE_FREEZE 为 17 个运行 payload；连同自身共 18 个物化文件、197491 B。MAP 每个目标名称、绝对路径、blob、bytes、SHA 与冻结表和实际取得全文相接。profile 的 19 个固定输入角色共 552188 B。四列核、Contract、模型及原 runtime 共八个资格复用角色与 sameμ16 的 source_files 逐项同 pin。

AUTH 和 REQUEST 仍是未派发模板，实际 publication、路径、preflight 等应由 Root 根据已持有证据填入并完整哈希；不能直接把 preflight=false 的模板当可执行请求。入口按 sys.executable 的原虚拟环境路径和 resolve 后真实解释器分别验证。模板内待填的实际 runtime 字段必须与此区分。请求保留原物理 venv、-I/-S/-B、7200/7260/7320 秒、2 GiB、CPU200，不引入新运行库。

## 资格与来源门

入口完整读取 sameμ16 的 RESULT 677180 B / 5b435f47… 与 MANIFEST 113 B / 32ea8190…，核两者直接关联、16 个精确名称、21 拒绝、60 Work、12 reverse、零 update、完整工作向量、11 个源码身份和 14 critical 的首末相等。实际 H 的八字段来自 Root 对原终态的固定投影；本审未另调 H 或重新获取实际资格大原件。

新训练先核所有命名输入、源码和 profile，再加载冻结目录中的模块；原14 critical 与三 primary 文件在本次运行前后再次验证。API 前后另核 model/selected_metrics/Contract。旧 16 项只覆盖原核的有限行为，不被用来宣称新 caller 已经实际通过。最终 H 闭合与全原件仍由 Root 验收。

## P1078、C512 与抽样顺序

主目标始终是 P1078 的 uniform root M_eta5；C512 是原固定训练前缀的真实 ID 集合。入口同时核原 cohort 的 x、target、label、id 与保存训练前缀逐值相等；FrozenBaseline 再按真实 ID 建映射，不能把 ID 当行号。

初始完整评分已经包含全部 1078 行的四列，C512 从该表取出，不额外执行 baseline forward。调用者和 Contract 分别保存 stopped 副本。两份数值与 P/C IDs 首末共 8 次、90976 B 完整哈希，并检查真实 ID 顺序、形状、有限范围、相同字节。

每一步严格为：begin 固定旧 λ → 实际 context draw → ID bind → 独立 leaf draw → selected_metrics → form → backward → 原 Adam 与形状/有限性检查 → next_dual。当前批形成的 dual 只作用于下一批，没有用当前 noisy argmax 替代全局 support。context 表不提前生成；成功后才核完整 600×64 字节 SHA 与历史控制相同，失败仅保存实际取得前缀。固定 PRNG 是可复现实验，不应扩大成对所有观察者隐藏未来随机量的声明。

概率项、reward 项和物理成本通过概率的梯度继续来自原四列 selected 核。固定 proposal 不参与反向。signed Lagrangian 直接反向，没有抽样 log、非负截断或事后候选选择。

## 初末表与验收含义

两次 full_metrics 各用 17 个 batch，共 34 次、2156 context；同一次原树生成 M、−quality、pixel、MAC/18000 与原 macs、IDs 等数组。初末均保存完整 1078 行。baseline 保存 512 个实际 ID 与对应四列；这些原件足够支持后续独立保存值验收，无需再跑模型。

本 caller 明确 hard_gate_evaluation=not_evaluated，没有计算或宣称最终 C512 全部顶点通过。正确后验应对每列 d_i=f_i(new)−f_i(base)，计算每一个 v_i=(511/512)mean_C(d)+d_i/512；其最大值才是固定 Wε 的支持值。质量列为 −Q，因此非正是质量不下降；pixel/MAC 列同样要求非正。P1078 的主目标改善不替代这些 C512 条件。

moment 的同 μ CE 差必须来自同一个 μ 的 M_new/M_base。不能把两个独立最坏 CE 相减，也不能用最大 ΔM 的索引代替最大比值索引。正 moment 下，全部顶点 ΔM<0 等价于整个 Wε 上严格改善，但数值定量界仍须在最大比值处计算。

保存 MAC/18000 是一次普通 F64 除法结果，不宜在恰零边界把其精确保存差与 raw macs 差除以18000强制认同。后验可分别报告二者的全顶点支持和归一化差。保存 positive M 导出的 CE-of-saved-moments 也不是 Torch.exp 正确舍入证明，更不是原整数 q+ 评价或外域保证。

## 费用、有限边界与失败

独立算术核对：selected 为 600×64×32768=1258291200 MAC；初末评分为 2×1078×646432=1393707392 MAC；总 2651998592 forward MAC。显式 moment exp 为 192000+689920=881920。reverse/Adam 各600、shape602、next_dual600；不把 reverse 或额外标量隐藏为免费 forward。

Tensor 的逐步最坏分支加 constructor，得到 scalar21931800、validated2653238、index39990、cloned58998784 B、sort1228800，与 WORK_PLAN 精确一致。每个失败 step 的 Work 仍折入累计；末次预算检查不能覆盖已有首错。它们是注册运算计数，不是每条 Python 或验证 CPU 指令的计数。

完整 dual 原始流最多601条×16384 B=9846784 B；每条在写前预约，保留 offset/SHA/实际返回字节/flush 状态。journal 每行32768 B、最多600行。命名源读取正常62次，上界18083289返回 B /18083351预约 B，仍低于64次/32 MiB；原 critical Reader 首末独立计费。原四个 NPZ 解码与有限数组写回另外明确列出，不冒称被命名读取账覆盖。

先保留首错，再执行 baseline/API/源/runtime 收尾；已返回 Adam、已返回 dual、完全保存 step 分开。保存或收尾失败不会因 numerical_completed=True 转为成功。原输出机制未新增聚合磁盘配额，文档也未作此声明。外层 RESULT 的 passed 只在源码门、fit、收尾全闭合后成立；Root 还须取得整数0、完整持久终态和双 EOF。

## 审阅边界

这里没有认证未来采样轨迹、原生计算时间、训练优劣、dual cap 不饱和、硬可行性或全局最优。有限 λcap 仅定义本次软对偶算法，必须保留最终完整表的负面结果。未使用已暴露的 USPS 数据选参、选 seed 或选 checkpoint。保存值全512顶点消费者是单独后处理候选，不改变本次冻结训练和历史选择门。
