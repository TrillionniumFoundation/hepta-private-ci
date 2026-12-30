# 可微有限 NDU：V3 数值资格与一阶误差传播界

本包保留一次已完成的 CPU float64 资格及独立审计。七个固定有限支持案例和一条三步共享参数链通过预声明门；172 个梯度分量和 8 个值与独立 Decimal 参考比较，最大绝对差分别为 1.221033580744043e-16 和 1.8959283421843569e-16。另附的有限计算图梯度误差证明已完成条件性数学审阅。数值资格没有为整张神经网络提供浮点训练误差保证。

实际科学只执行 V3 一次，未重新运行 V1/V2，也未因负例、数值或耗时结果改样例、阈值或计数。完整原始记录见 [QUALIFICATION.json](actual_rog_v3/results/QUALIFICATION.json)，逐项只读独审见 [REVIEW.json](independent_review/actual_v3/REVIEW.json)。

## 算子和所检查的参数路径

算子在固定有限支持、固定 profile 内先求均值和方差，再求严格单调标量方程的根。前向使用有界数值求根；反向计算该隐式方程关于 continuation 值、softmax logits 和 rate 的一阶偏导。反向不等同于逐条微分有限次二分中的比较分支，profile 参数和离散动作分支也不在本次微分对象内。

当前生产核心是 [implicit_ndu.py](frozen_source/implicit_ndu.py)，6398 B，SHA256 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535。真实使用的六件科学源及其冻结清单位于 `frozen_source/`，由 [SOURCE_FREEZE_V3.json](frozen_source/SOURCE_FREEZE_V3.json) 绑定。核心限制为一阶，预声明的二阶求导拒绝没有被改写成二阶支持。

概率依赖检查记录完整 logits 梯度 [0.30293456773330274, -0.3029345677333026]。切断该路径后的梯度以及没有内容依赖的梯度保持原始 `null`；这些结果说明必须显式存在到参数的路径，不能据此宣称内容学习已完成。完整原件见 [dependence.json](actual_rog_v3/results/dependence.json)。

## 实际资格覆盖

| 案例 | 原子数 | 与独立参考比较的梯度分量 | PyTorch gradcheck |
|---|---:|---:|---|
| 非均匀联合依赖 | 3 | 7 | 通过 |
| 零风险系数 | 4 | 9 | 通过 |
| 小步长与不等支持 | 4 | 9 | 通过 |
| 大步长 | 2 | 5 | 通过 |
| 零方差 | 3 | 7 | 通过 |
| 单原子 | 1 | 3 | 通过 |
| 最大原子数 | 64 | 129 | 未运行，原字段为 null；保留独立参考比较 |
| 三步共享参数链 | — | 3 | 通过 |

上述合计 172 个梯度分量、8 个标量值和 7 个 gradcheck。共享链检查复合目标对同一参数的完整依赖，不把每一步的共享参数当成相互独立的变量。独立 Decimal 参考原件保留 366 条求根记录；最大已记录参考残差为 2.336E-96。该残差是本次参考计算记录，不能直接充当附录误差定理所要求的全部严格算术界。

10 项预声明拒绝均通过，包括精确实数域条件、二阶路径、非有限反向乘积和 trace 容量等检查。V3 核对预期错误发生的实际位置，避免把前向失败或更早的 RuntimeError 误算为目标拒绝。原 trace 共 185 条：131 次 forward/SUCCEEDED、5 次 forward/FAILED、48 次 backward/SUCCEEDED、1 次 backward/FAILED；这些失败包含预声明负例，不是被删除的记录。

资格没有调用神经网络、native ELF 或训练更新。实际进行了上述标量算子的前向、反向、gradcheck 和独立参考求根。独审进行了 2314 项原始数值、trace、身份、阈值和资源一致性检查，没有重新导入候选执行算子，也没有新增参考求根。

## 资源、耗时和执行身份

| 记录层 | 实际秒数或限制 | 范围 |
|---|---:|---|
| 科学入口 elapsed_seconds | 14.366548919002526 s | 资格入口记录 |
| supervisor scientific_seconds | 14.856579661005526 s | 受监督子树及终止清理 |
| driver elapsed_seconds | 14.911888371992973 s | driver 的原始计时边界；不是 H 服务全生命周期墙钟 |
| CPU affinity | [0] | 实际 1 CPU |
| RLIMIT_AS soft / hard | 17179869184 / 17179869184 B | 逐进程虚拟地址空间限制 |
| 科学外部子树硬限 | 240 s | 所有 owned 后代静止并完成回收后读取、哈希和归档 |

实际环境为 Python 3.12.3、PyTorch 2.9.1+cpu，Torch git 5811a8d7da873dd699ff6687092c225caffcf1bb。先行环境观察与实际入口分别保留，未仅凭一个版本字符串推定兼容。H 外层请求与逐进程 AS 分开记录；本阶段不声称已独立验证整棵进程树的内存上限，也不把 AS 当作峰值 RSS。

唯一科学 H job 为 1a2c3e50df1-49c7-1a9ca，权威终态 succeeded、exit 0。对应 [ROG_RUN_RECEIPT.json](actual_rog_v3/ROG_RUN_RECEIPT.json)、[RUN_RECEIPT.json](actual_rog_v3/RUN_RECEIPT.json)、[SUPERVISOR_RECEIPT.json](actual_rog_v3/SUPERVISOR_RECEIPT.json) 均保留原字节。只读汇总 `ACTUAL_SUMMARY_V3.json` 当时查找了不存在的 supervisor `elapsed_seconds` 字段，因此其派生字段为 null；真实计时保存在原 supervisor 的 `scientific_seconds`，上表直接使用后者，旧汇总未覆盖。

## 正常云路由与历史修订

本次先进行正式公共 CPU600 计划。tomas 返回 NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY；随后独立 sunfo 请求返回 NO_READY_ACCOUNT / EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING。两个计划均未分配或执行科学，没有接管已有 runtime。Kaggle 一次正常只读评估的三账户均为 HTTP_ERROR。原始计划、调用、退出记录和评估保留在 `routing/`；它们不是安全审批拒绝，也不是模型或资格失败。

读取 Kaggle 评估的第一版辅助脚本误用顶层 `evaluation`，在已有原始回执上触发缺少 candidates 的断言；更正读取 `result` 后继续，未重复评估。该失败的原源、状态、stdout/stderr 和修订说明完整保留。ROG 的环境观察只导入现成 Torch 读取版本和资源，没有提前运行资格。

核心 V1 的源审发现浮点域乘积判断及反向溢出取证缺口；核心 V2 改为对输入浮点值对应的精确 Fraction 域判断，并在上游缩放后的梯度乘积检查非有限值。根方程、梯度公式、前向容差和一阶范围保持原值。资格 V1/V2/V3 的修订分别闭合负例被其他条件门提前拦截、失败在途证据和真实拒绝路径断言。旧资格 V1/V2 均未执行；当前核心 V2 只作为资格 V3 的一部分实际执行。修订源、协议、candidate、freeze、diff 和同行审阅原件保留。

`SOURCE_HISTORY_IDENTITY_MAP_V3.json` 将每个原历史文件映射到本包的精确字节。与当前版本相同的核心、案例和参考文件只保存一份，通过 SHA256 绑定重建旧源集合；发生变化的旧源完整保留。该映射不修改原 freeze 中的路径或任何历史原件。

## 独立数学误差界的结论与条件

完整证明见 [THEORY_SOURCE_ONLY_V1_ZH.md](gradient_error_proof/THEORY_SOURCE_ONLY_V1_ZH.md)，独立数学审阅为 [INDEPENDENT_REVIEW_V1.json](gradient_error_proof/INDEPENDENT_REVIEW_V1.json)。它固定有限支持、profile、参数邻域和离散动作分支；全部 NDU 依赖必须显式列为 continuation 边，直接 logits/rate/叶值函数及其 Jacobian 在比较的两张图中相同。

在 Δ>0、ρ>λ≥0、βM≤1、R≤(ρ−λ)M 等明确条件下，continuation 偏导非负且总和不超过 C=1/[1+Δ(ρ−λ)]<1。若单节点具有可信的真实实数残差上界 τ，则根误差至多 Cτ；只由根位置引入的局部偏导误差带有 ΔλC³τ 因子。证明进一步给出后继值误差、共享参数 Jacobian、直接模型 Jacobian 界和局部算术误差项 η 的完整有限 DAG 递推。

该条件性推导支持共享参数和重复父节点，但需要真实残差上界、直接 Jacobian 界以及额外算术误差界。当前浮点残差与有限差分一致性没有提供这些全部前提，不能直接填入深度公式宣称 HCSN 端到端训练严格有界。hard argmax 并列、支持变化、reset/first-passage 边界、连续时间极限及非凸训练的全局最优性均未由本稿解决。原理论仍保留 SOURCE ONLY 状态，表示其数学推导自身没有新增科学运行。

## 完整公开原件映射

原公共 ZIP 为 101730 B，SHA256 5c1972d607bb77c8467d9c309036d51d7ce8fbd9451d31f0902e809b15f2c3df，共 36 个成员。`PUBLIC_ARTIFACT_MAP_V3.json` 逐成员记录原 ZIP 路径、提取路径、出版路径、bytes、SHA256 和 Git blob，并覆盖两份额外 artifact/ROG sidecar。13 个 source 成员只保存于 `frozen_source/`；其余实际 JSON、日志和回执在 `actual_rog_v3/`，没有删去完整 trace、366 个参考记录或失败字段。

压缩源码、原 ZIP 和 operator 记录仍保留在 ROG，以 `RETAINED_ORIGINALS_V3.json` 绑定，避免与已展开原件重复。这里没有私人输入、checkpoint、SQLite、原生二进制或媒体内容。归档和独审均没有新增算子执行、训练或参考求根。最终出版清单以每个文件的精确字节为准。

归档准备第一轮的字节模式扫描把组装脚本自身的凭据字段测试常量误判为私有内容，未生成正式清单也未发布。原失败状态、脚本和部分快照保留；第二版仅更正为检查 JSON 实际字段及非 JSON 日志的结构化凭据头，并保留精确 diff。科学源和结果完全未改，没有重复科学执行。
