# 六个已冻结根修复动作的固定终止分数必要条件

状态：SOURCE_ONLY；此文和代码均未比较任何保存分数。唯一新科学调用须由根节点完整审阅后派发。原 177 Actor/DP、lazy planner、rootreach 的实际原件与失败结论保持原身份。

## 1. 为什么先做这一步

根节点已从完整双父动作联合图中固定六个可达修复状态。后继设想只改三条 continuation 读出行的 147 个存储参数，保持 E6 的 body、Belief 行及其余结构。原 `joint_deploy.py` 的六分数排列为 `[0, out[0], out[1], out[2], 1-2*p, 2*p-1]`，其中 `p=sigmoid(clip(out[3],-700,700))`。因此在冻结的 H、数值语义和非 Q 参数下，动作 0、4、5 的分数是常量。

若一个指定终止目标连另一个合法固定终止动作都不能胜过，则无论如何编辑 Q147 都无法实现这个指定目标。该检查比建立求解器和矩阵便宜，而且失败时可以准确停止当前六标签 Q-only 方案。它不排除改 Belief/body 的新方案，不排除选择不同价值允许动作，更不排除其他全局 NDU 权衡。

根节点已另行规定：原 46,686 门作为后继候选的独立完整后验，失败不准入；不把它们加入这次新 root 目标的求解硬域。本次六点门既不重算那些门，也不放松它们。

## 2. 预先固定的六个状态

| ordinal | 原 case | state | E6 原动作 | 目标 R3 动作 |
|---:|---|---:|---:|---:|
| 66 | exposed128_iid_17 | 251 | 1 | 4 |
| 75 | exposed128_iid_26 | 117 | 3 | 5 |
| 80 | exposed128_iid_31 | 20 | 2 | 1 |
| 90 | exposed128_iid_41 | 8 | 1 | 2 |
| 104 | exposed128_iid_55 | 116 | 2 | 1 |
| 112 | exposed128_iid_63 | 30 | 2 | 1 |

六点来自 rootreach 原结果的两条 law 的完整 union-restoration 身份，经已完成的 after-only 字节检查保存；两 law 的列表必须逐元组同序等于上表，不能只核数量。它们均属历史已曝光 128 世界，本任务不读取 Fresh6，不新增标签或选择状态。

## 3. 原字、数值顺序与 first-legal

每状态只取原完整 `candidate_FORWARD.f64le` 中 `state*400` 起的 48 字节，即同次完整 Actor 返回的六个 binary64 分数字。原整文件 SHA、400 字节步长、q 的 `[0,6)` 布局、E6 checkpoint SHA 与完整 producer RESULT 同时绑定。读取本任务原 q6 并不重新求 out、sigmoid、clip、tanh、mass 或 bank。

核心只用 Python 整数解读 64 位字，不创建 float 或 Fraction。拒绝 NaN/无穷。有限负数字反码、正数字置最高位得到有序键，正负零显式归为同一数值键；输出仍分别保留原字、little-endian 字节及带符号 significand 和二次幂指数。STOP 必须是原生产者的正零字。

合法动作按原顺序 0 到 5。顺序扫描只在后者分数严格大于当前最好者时替换，从而复核保存 E6 动作。目标 t 战胜合法对手 a 的必要条件为：当 t<a，`score[t]>=score[a]`；当 t>a，必须严格 `score[t]>score[a]`。相等时较早的合法动作获胜，正负零也相等。

对目标 4 和 5，完整比较它们与其余合法 `{0,4,5}` 动作，最多四个常量条件。目标 1/2 的四行仍完整保存原 q6、mask、两父动作和 first-legal 核对，但本门不判断它们的 Q147 可实现性。不把空的常量列表当作已证明变量目标可行。

## 4. 来源闭合

本任务独立准备目录保留全部输入原件，先按固定 SHA 和长度读取，再消费：原 rootreach RESULT、ENTRY、独立 PROCESS；六点 after-only 身份；原完整输入来源审计与 locator；E6 完整 producer RESULT、H/forward 原字恢复 manifest、完整 E6 gzip checkpoint；原 Actor 公式源码；六个原 world gzip、六个完整 forward、六份 R3 actions 和六份 E6 actions。

绑定同时核 rootreach 父层完成及完整收集、父层实际保留 RESULT/ENTRY 的哈希、entry 的 RESULT 哈希、原 E6 完成且无错误/denial、原 3,618,248 个非 Q 输出字比较零不一致，以及每个输入的原位置/字节身份。选定 world 的 gzip 做有界完整 JSON 解析，浮点 token 保留为字符串；仅取 public ID、root、states/masks 形状和一个 mask。不会遍历 edges、归一化 law、解读保存 value 或计算可达性。

完整 checkpoint 仅整字哈希，不解析网络。完整原 locator 和 RESULT 中的其余世界只作为身份元数据，不用于数值扫描。方法依赖原生产者和已经完成的原件资格；本次整数比较不重新认证旧 NumPy 图像，也不把保存 terminal 常量等同于任意新后端的全 Actor 资格。

## 5. 固定调用账与范围

| 项目 | 唯一调用上限或完成量 |
|---|---:|
| 原 world gzip/JSON 解析 | 6 |
| 新读取并整数解码的保存分数字 | 36 |
| 有限字检查、原字描述 | 各 36 |
| 保存 q6 的 first-legal 扫描 | 6，分数比较至多 30 |
| 指定终止目标 | 2，固定常量比较至多 4 |
| 未由本门决定的 continuation 目标 | 4 |
| fenv 元数据 | 正常完成时两次 fegetround、两次 fegetenv |
| 新 H/dot/forward/Actor/native/exp/sigmoid/clip | 0 |
| 新 Γ、BFS、概率归一化、value DP、Fraction | 0 |
| LP/QP/梯度/候选/RN32/新 checkpoint | 0 |

word 读取与有限检查在逐字位置记账；每行先落原 q6，再记录比较 intent，再立即写完整结果。中途失败保留实际前缀，不自动重试。所有 I/O 和元数据成本由 worker process CPU 与独立父层 wait4 另报，不把旧 Actor/DP/选择成本记为本次成本。

## 6. 资源、封套和结果解释

使用当前已绑定的普通本地 CPython，复用原关键 23 文件 runtime 元数据和只读 audit。固定 child CPU 3/4 秒、外 wall 10 秒、内部 alarm 8 秒、协作 CPU 2 秒、AS 256 MiB、FSIZE 1 MiB、NOFILE 64、一核/nice 15。父 CPU 4/6 秒，hard 在 Popen 前已能容纳 child hard 4；父 wall 20 秒、AS 256 MiB。输出卷先要求至少 64 MiB；raw work 上限 4 MiB，完整归档上限 12 MiB。所有任务数据每件不超过 1 MiB。

源与输入逐字冻结。父层只创建一次持久 O_EXCL claim，再唯一 Popen；没有删除 claim 或失败重发路径。父层独立 wait4、终态、source ending readback、全实际输出 index、完整 ZIP 成员字节核验共同决定执行成功。ENTRY 是子进程自报，不是独立 watchdog。

复用 Store 的正常写入循环、实际前缀账、fsync/读回和 poison；仅把最大文件数收紧至 64、正常物理前缀 1 MiB/终态累计 2 MiB、事件最多 32。末端事件和流关闭失败均进入 errors，不能保留科学完成为真。父层仍核所有原件和错误组合。

`scientific_completed=true` 表示六点检查完整完成；`constant_gate_passed=false` 是一个完整科学负结果，其进程可以正常 exit 0。后继 Q-only 求解必须另外同时要求本门完整完成且必要条件通过；必要条件通过本身不构成求解准入。输入/运行时/限额/保全异常的状态为 FAILED_OR_PARTIAL，常量结论为 null。所有结果必须保留，不扩大预算、不挑另一组状态、不补跑求解器。

本次只建立这些固定 terminal 分数下的必要条件。即使全部通过，也不保证 Q147 原盒/R4 可行、原 46,686 后验通过、实际 F64 六动作质量、固定 law 根收益或包含建设/推理费用的全局 NDU。

准备阶段仅元数据检查发现原拟 8 MiB 的全闭包加保守输出预留不足；原草稿及工具错误完整另存，未生成请求、未启动科学。现唯一合同归档上限 12 MiB，其他科学次数、CPU、内存和数据不变。
