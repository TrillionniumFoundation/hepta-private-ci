# 固定两 token 与 16 行保护边界：独立最终静态审阅

## 结论与范围

在本次冻结候选的注册执行路径中，未发现阻断首次执行的数学、状态恢复或部署闭环问题。此结论仅对应源码静态审阅、本地字节核验及既有验证日志阅读；审阅者没有读取真实新 H/P 求解，没有执行模型、资源申请、远端命令或重复作者测试。实际 Gram 是否通过数值门、实际 F32 输出能否同时满足目标与保护，均须由首次执行独立判定。

冻结标识：SOURCE_FREEZE SHA256 `9cab7d8be6994e7e42ba4175156661d513283d948beef529fbe920173159281d`。部署 ZIP 为 58,657 字节，SHA256 `9c8f12bb87b4e94dd4733366fbac22a8d120e6ac3b3ae01d28e38fab01dbf9be`。已逐字核对 17 个运行源条目、ZIP 的全部 18 个成员、原 v1 全部 15 个运行源仍不变。逐项证据见同目录 `INDEPENDENT_TWO_TOKEN_PROTECTED_STATIC_CHECKS.json`。

## 数学与验收映射

`protected_math.construct` 从新观察的 F32 目标隐藏向量 H、同 16 行保护隐藏向量 P、原父模型完整 F32 head 构造 F64 表示。目标仍为 [285, 0]，物理列顺序明确为 [0, 285]，C 的 token 到列映射正确。A 纵向拼接 H 与 P；B 纵向拼接 C 与 16×2 零块。唯一求解为 18×18 Gram 的两个右端，随后 U=AᵀΛ；没有独立 2×2 比较解、伪逆、ridge、删行、修正迭代或失败回退。

Gram 正定且条件数不超过 10⁸ 是本次预注册的充分数值准入门，不是所有可行保护问题的必要条件。重复或相关保护行可能导致该门拒绝一个数学上仍可行的系统；源码和专门回归均保留这一区别，拒绝不宣称不可达。解后总 Frobenius 等式残差门为 10⁻⁸ max(1,‖B‖F)，并分别记录目标与保护残差。该数值计算不是有向舍入或严格浮点误差证明。

保护验收比较实际完整 16×50,304 个 F32 logits；其三项布尔值分别要求最大绝对漂移≤10⁻⁵、全部 16 行 top1 保持、F64 计算的最大绝对 NLL 变化≤2×10⁻⁵。三者全部满足才称 protected_boundary_solved；再与真实两步目标验收共同组成 joint_boundary_solved。NLL 的精确实数 2ε 界与实际 F64 一致性检查分开，目标成功或理想 PU=0 均不能替代实际保护通过。

## 实际 greedy、计数和恢复路径

`protected_core` 先执行父 prefix 1、父 prefix 2、父保护面板，再构造一次候选。这是对 v1 的明确改变：保护隐藏向量在求解前观察，且来自与目标相同、已校验身份的父模型。父 prefix 2 是构造条件所需的已知目标前缀；候选第二步则仅在实际第一步 argmax 为 285 时运行，并追加该实际 argmax。首 token 失败不会 teacher-force 第二步，仍保留实际保护评估。

| 注册路径 | 普通 forward | prompts | token visits | 候选安装 |
|---|---:|---:|---:|---:|
| 构造数值门拒绝 | 3 | 18 | 2,305 | 0 |
| 构造通过、实际首 token 失败 | 5 | 35 | 4,481 | 1 |
| 实际两步路径完成 | 6 | 36 | 4,610 | 1 |

原 loader 的两次内部 probe 单独记录。`validate_counts` 同时核对阶段顺序、准备开始/完成计数及真实 model invocation/return 数；没有把准备输入等同模型已经执行。目标验收仍要求完整词表 argmax 为 [285, 0] 且两处实际 margin≥0.5。

仅两个 head 行按 RN64(parent_F32+proposal_F64) 后 RN32 安装；实际 effective delta 与预期字节精确比较，全部候选状态经复用的 CandidateGuard 校验。HEAD_INSTALLATION 留下有效更新、安装差与完整 18×2 有效残差。行安装 context manager 与最外层 full identity finally 共同恢复；异常路径保留部分证据并再次尝试父状态恢复。原全部参数、buffer、梯度状态及 training flags 的身份/恢复逻辑按原冻结 helper 复用，没有因新方法削弱。complete 只表示注册流程完成且父状态恢复，不等同目标、保护或联合成功。构造拒绝时未测保护布尔值为 null。

## 源、输入与部署闭环

`launch_protected.verify_bundle` 在 ML 子进程启动前核固定 17 源、两个安装版 Transformers 源、无 pycache/pyc，并额外把复用的 boundary_math/io/observer 三源与单独固定的 v1 manifest 再比一次。子进程再次进行同一 admission，各模块从刚核过 SHA 的原字节 compile。实际导入的 Transformers 路径、大小和 SHA 与 admission 绑定。父 checkpoint、config、原两份已曝光 calibration、原 full-parameter 完成结果和 v1 完成结果均有明确固定身份；不读旧 final，不依赖旧 Jacobian 或旧 H/P 数组。

本地已独立核对 PROTOCOL 保持 PROPOSED_PROTOCOL 除 schema/status 外所有原科学字段，THEORY 的固定字节也匹配。新增方案没有修改 v1 结果、源码或门限。唯一新输出目录采用 create-only；旧目录或部分启动证据不能作为自动重试入口。

外层复用原 owned-group supervisor，原字节 SHA `cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27`。新外层绑定原结果与新 predecessor、完整 source freeze 后，运行唯一 launcher；launcher 仅启动唯一隔离 ML 子进程。原同进程组清理、保留 leader 身份、资源与 deadline 控制未改变。4 CPU、900 秒含 preflight、单文件 4 MiB、总新输出 64 MiB 的范围明确；8 GiB RSS 是采样门，未宣称硬聚合内存上限。

LAUNCH_ARGV_TEMPLATE SHA `dc1bd0c597a11c1fd839143ab96a44be49b3e97ed6258c0487adb1894bc521e3`。独立核对其解包和 bootstrap 文本哈希、AST、manifest 参数及外层 SHA 绑定；没有执行这些启动指令。解包先核完整 ZIP、18 个精确成员及各字节，再在新目录以 xb 写入；重复目录拒绝。bootstrap 在 compile 外层前核该外层 SHA，外层再核 manifest。源固定、部署固定和 actual execution 三者没有混写为同一状态。

## 已有资格与限制

作者日志有 11 项新增 NumPy/mock/stdlib 检查，内部 1.009 秒，子进程 1.5966411759945913 秒，exit 0。审阅者核对完整日志 SHA、源码 before/after/current 三方一致，并阅读全部新回归；未重跑。回归涵盖 SVD/保护投影独立 oracle、冗余行可行但门拒绝、条件门、非可写词漂移、top1 独立门、RN32 导致保护失败、3/5/6 forward 分支、异常恢复，以及新 manifest 不能重新标记旧 helper 的二次身份门。作者本地解包记录证明 18 成员读回与重复解包拒绝；这不是远端部署或模型成功证据。

本审阅没有新增科学门、没有改变输入或协议，也没有要求重复旧测试。后续真实结果应分别报告构造、目标、保护、联合目标与恢复；即使联合成功，解释仍限于固定两个 token、固定 16 行和该模型 head 子空间，不能外推为未知全模型权重恢复、全局参数场可识别、分布外泛化或去中心化加速。
