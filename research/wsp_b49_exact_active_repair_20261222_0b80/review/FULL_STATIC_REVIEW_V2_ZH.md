# B49 固定活动面精确修复：完整 v2 静态审阅

## 结论与权限边界

本次完整源码及 v1→v2 最小差分审阅未发现尚待修复的执行前阻断。可先冻结并执行原定唯一合成资格；真实 repair→actual 仍须以该资格的真实成功终态、完整日志、结果与封存身份核验通过为前提，并遵循 ROOT 对真实阶段的批准。此结论不代表任何资格、精确修复或实际模型已经通过。

本审阅没有导入目标模块，没有执行合成资格、LDL、QP、头、BFS、DP、PMF，也没有打开五份实际 compact 载荷。工具仅读取源码及已有 metadata，计算文件摘要、比较差分、解析 Python AST，并写本审阅。`qualification.py` 由本审阅者按既定分工编写，其独立审核者是 ROOT；本稿不将该模块称为本审阅者独立复现的结果。

## 固定身份

最终目录为 `full_source_review_v2/`。完整身份记录见同目录上层的 `FULL_STATIC_REVIEW_V2_IDENTITY.json`。

|对象|字节数|SHA-256|
|---|---:|---|
|FINAL_REVIEW_INDEX.json|4,644|87bc93b3d3941d857ab0a1a4eee5b0649b9d37f53384eeda0345018555660f2d|
|REVIEW_INDEX.json|3,917|940683c7118d47e646dd0492718bce0dc2a12717f4318558f5e04cafffc189db|
|PEER_CLOSURE_V2.diff|10,962|8363504d9429c00fc36269253f7da3981d57399586ad5e2a878a3f74a040ac1c|
|SYNTHETIC_PROTOCOL_DRAFT.json|5,768|868fc691a14fa888c5a32f89a9fd22911c09e45529c388f5346ce749a817af60|
|REAL_PROTOCOL_DRAFT.json|6,956|ffa511e0bf8e7d4b92e4858223072cd78757bc7dbb0af71876f8bd7a9195fc8d|
|qualification.py|12,181|ae9eb60d664a4cf1c042199d12aa8d51bcea9e535ad313111f651d62ebd3a4a1|

28 件索引成员逐字数/SHA 一致；20 件执行源共 112,926 B，与工作目录对应原件全字一致。两协议的完整 source map、resources map 相等。独立重建的 v1→v2 unified diff 与封存 diff 全字相等，仅有列明的三件执行源、准备器及协议/索引 pin 变化。两协议此时均为 DRAFT、`execution_authorized=false`。

## 数学与唯一候选

固定有序 23 个活动行来自原一次 QP 的保存记录，不能重选。精确修复以真实父参数 β₀ 为中心，通过 C Cᵀ 的有界精确 LDL 解固定仿射面；遇非正主元或运算帽即拒绝。代码独立重查线性残差和活动行等式。该过程得到固定仿射面的最小距离点，允许等式乘子为负；它不因此成为原全部不等式 QP 的最优性证明。

原半径平方、原 1,977 行的 b、2⁻⁴⁰ 严格裕量及教师均未改变。生成 guard 固定为 g=2E，其中 E=Σⱼ[2⁻⁵³(|β₀ⱼ|+1)+2⁻¹⁰⁷⁵]。原球半径小于 1，使每坐标绝对值由 |β₀ⱼ|+1 包围；特征分量绝对值不超过 1，故一次正确舍入的行误差由 E 包围。这只约束参数存储舍入，不包括 BLAS、sigmoid 或完整 producer 误差。

必须先通过全部 1,977 条带 g 的生成条件、原球和坐标域，才允许一次 RN。失败不换活动集、不调用新 QP、不径向缩放、不搜 ULP、不调整 margin。带 guard 的失败或精确 LDL 失败不能据此宣称原未强化族不可行。

## 实际字节与动作门

`exact_serialization.py` 对唯一点逐坐标做一次 Fraction→binary64 转换，以相邻 F64 的精确中点和尾数奇偶独立核 RN-even；正负零另按精确值符号核验，精确零要求正零。最大有限字邻接 infinity 时采用拒绝域，不将该保守拒绝解释为一般表示不可能。

序列化后直接比较全部 49 个实际 mutable word，包括有符号零；再从实际 1,568 B 参数体解回精确值，核原 1,977 行、原父中心球和 147 个受保护字。理论 guard 不代替这些实际字节门，也不代替最后 producer 检查。

actual 阶段重新核来源及原球/保护字，先用原 AST 在 1,236 个保存支持状态上复现父模型完整 Q6 和动作。父阶段完整成功并封存后，才运行唯一候选的 1,236 次头。必须保持 Q0–Q3 原字并匹配全部教师支持动作；first-legal/first-index 规则由原程序保持。最多 2,472 次头，0 encoder、0 新 BFS/DP/PMF。

全部支持动作匹配后，既有教师 PMF 的继承仍限同一固定 own law、费用、状态轴和初始分布。它不构成独立 law、未曝光世界或真实经济 NDU 的新结果。原失败候选的 10 条精确行违规及 1 个实际教师不符始终保留。

## 来源与阶段隔离

`saved_inputs.bind` 先核原请求/start/durable 终态、完整 stdout/stderr、三个 phase seal/result 与总 RESULT、原 source/profile、失败标志及有序活动行。五个 compact 角色的路径/长度/SHA 必须来自原 prepare 封存，之后才开放其读取。`load_compact` 绑定 177 世界/1,236 支持轴、各 H/Q 原块摘要、mask/teacher、父体和原系统；没有重新计算教师或读取独立 law。

v2 已闭合此前指出的资格任务连接：`verify_qualification` 从已经完整验证的原 H 日志解出 stdout，要求 synthetic、complete=true，并将 stdout 的 result、seal 全字典引用与合同相等；stderr 必须为空。随后继续核协议、RESULT、seal、前后 profile 和相同完整 source map。该修订不增加 I/O 或资格重跑。

合成阶段不开放实际 index/payload。真实控制器必须先通过该一次资格，才建立两个等待 stdin 的独立子进程；repair 先释放，actual 仅在 repair 和存储门通过后释放，否则明确取消。新实际事件不重新执行原 QP，也不把旧 event 的失败改名为成功。

## 成本、失败证据与 v2 收口

`phase_tasks` 先取得父 β，再记精确修复调用开始；目标函数返回标记紧跟实际返回。v2 将逐坐标 RN 的 intended、returned、word-check completed 计数写入共享 ledger；中途异常仍保留真实前缀，不能误报零次或完整 49 次。完整成功报告再保存同一计数。全部坏行继续保存 row/feature 轴及全局最小 slack，删除的只是每行重复的长分数字符串。

合成为 CPU 15/16 s、活跃 wall 20 s；repair 为 30/31 s、45 s；actual 为 15/16 s、25 s。父控制器 5/6 s、80 s；真实组合 soft CPU 验收 50 s、降低父限额后的 hard 之和 53 s，外层 90 s/H 105 s。源码保留 fork 前父 hard 31 s、soft 5 s 且 SIGXCPU 默认致命，建立子进程后降低父 hard；不能把事后 CPU 快照称为整个 H 生命周期。

各进程 AS 768 MiB、单核/nice15；真实 H 请求 960 MiB，合成 H 请求 832 MiB。资源请求的实际执行仍须以未来原 H 记录核验。本稿不预先声称 cgroup 或 native 沙箱已通过。

科研读取、runtime 哈希 I/O 和库导入 I/O 明确分开。runtime 哈希按既定 256 MiB 预算记录；ExactBudget 仅统计经其方法的运算，不冒称所有 Fraction 比较或底层 CPU 指令。每件 8 MiB、真实总输出 24 MiB、每子日志合计 64 KiB、子终末预留 512 KiB 保持。目录总额有终末验收，不能说成全进程共享的硬磁盘预留。

最终仍要求完整 phase/result/seal、前后原 numeric profile、后 flush 资源门及原 H durable 终态。任何断言、超时、未知或观察器失败都保留，不能自动重跑、放帽或选择另一个点。

## 冻结建议

同意 ROOT 所述先冻结唯一 synthetic 的顺序。资格必须使用本索引的完整 20 源及原 127 断言，成功后再将实际 protocol/result/seal/profile/原 H 引用机械填入真实协议。原 source、数据、guard、活动行及资源不变时，无需追加本审阅之外的可选资格。真实修复是否获准及是否通过，仍分别由 ROOT 批准和随后真实保存结果决定。
