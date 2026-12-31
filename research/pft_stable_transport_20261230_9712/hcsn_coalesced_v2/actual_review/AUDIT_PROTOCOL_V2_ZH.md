# HCSN coalesced V2 保存证据的独立只读审计协议

## 1. 唯一任务与执行边界

本轮只核验已完成、已收集并已释放资源的 coalesced V2 实际记录。输入是冻结源码、源归档、资格/准备回执、实际轨迹、缓存记录、观察器记录、成本及正常云调用/传输回执。科学任务不重跑。

仅允许一次新的 stdlib / fractions.Fraction 审计进程。不得导入或执行 HCSN 源码，不得导入 mpmath / NumPy，不得运行基线 618 项审计、旧六组资格、原图、模型、求解器或云任务。源码 AST、token、ZIP/JSON 和既有日志解析均为数据读取，不执行被读源码。

独立审计的通用严格 JSON、Fraction 解析和区间重放方法沿用作者先前独立 baseline 审计的经验；代码具体来源记入 AUDIT_LINEAGE_V2.json。没有调用、导入或再次执行旧审计。当前输入名册和新进程结果必须独立封存。

## 2. 执行前冻结

- AUDIT_INPUTS_V2.json：每项逻辑名称、字节数与完整 SHA-256，不写私有绝对定位路径。
- AUDIT_LOCATORS_V2.private.json：同一名册到绝对文件路径的私有映射，不能公开。
- AUDIT_SOURCE_FREEZE_V2.json：核验脚本、operator、本协议、输入名册、私有定位文件身份、代码来源记录六项。
- 只接受 SOURCE_FREEZE_V2.json 的完整 SHA：4ddc1df6abf4fe689d85c2d97f2f4eee4f13e53ca4b9502f6dda490c1d1eab29。
- 成功云实际外层入口必须是 261298 B、SHA ae1be020b0cac80aa31b03e25e40ff0ab1651a766e657b0edc553693cf7fd02d。
- 每项输入加载前和整个审计结束后分别校验原始字节；发生普通 Python 异常也记录失败组、部分计数和末尾身份核对，不覆盖原件。

只执行已冻结的这套新脚本。任何失败都保留为本轮失败，不补跑、自动放宽门或重用本次输出目录。诊断性源码修订若有必要须成为新版本并另报 root。

## 3. 实际源码与来源核验

核全部 36 项冻结源字节；源 ZIP 为 41 成员，包括原 freeze 和五项 admission。核授权确为同一源、同一 request、一次实际执行，旧六组资格只读取已有成功记录。

独立重建未压缩外层模板，比较原始、删注释空行、缩排压缩三个外层的完整 AST 与全部非布局 token；核嵌入源归档原字节和所有绑定身份。只允许实际外层格式变化，不能改变图、数学内核、资格或资源门。核 baseline core 到 V2 core 仅为共同快照 stamps 及对应 profile 字符串改变，固定图/目标/元数据仍是旧字节。

保留原 builder 262933 B 超过 262144 B 的失败，保留第一版仅删布局到 262840 B 仍超限的结果；缩排压缩到 261298 B 的新包装语义与归档身份必须相同。各阶段成本独立列出，不能算进一次科学实际，也不能抹去准备失败。

## 4. 几何、轨迹与误差重算

固定 clean_d2、七维坐标图、完整 7×7 非零预条件矩阵、原始七条 target 十进制值；全部转精确 Fraction。核原 whole-box q 记录及显式显示值 1e-70 guard，q=3/10、rho=1e-5、epsilon=1e-14、grid_bits=48、root_tol=1e-10、B=7、tau=6、epoch=13。

完整重建 profile/context 和发给七个逻辑 owner 的初始包。对每个事件 k=0,…,25：

1. owner=k mod 7，七个 stamps 全为 7 floor(k/7)；查询值精确来自该共同历史状态，read age≤6。
2. 转换残差逐项保留全部七个带符号系数。将查询输入的 owner 坐标加回残差，得到原始 T 区间；另检查本具体循环下该 owner 在本轮尚未更新，等于最新 owner 值。这一等式不能被推广为任意陈旧读取调度。
3. 重算中点、2^-48 ties-to-even 舍入和对区间两端的最大误差。独立使用 Fraction.__round__，不调用被审核心的 divmod 实现。
4. 核只有 owner 被提交、前后完整状态 digest、query/commit/reply 的完整 canonical UTF-8 字节和长度。
5. 核每七次覆盖全部 owner、26 条执行记录及所有历史状态，区分“提交”与“数值实际变化”，不把零变化提交漏掉。

重算中心 admission、初始包络与盒内余量；在第 13/26 次提交上重算全部七条 transformed residual interval、原始 observation residual interval、q 后验根距离界和先验递推。第一条诊断未达门、第二条首次达到门才可称该固定目标完成。核最终逐物理坐标尺度界和完整 journal 顺序。

2166 项显式算术、7600 次 number check 和 26 次量化按源码操作结构与保存轨迹重建；最大 Fraction 位数从实际相关精确中间值核对。此计数不是 Python 底层大整数指令数。

## 5. 缓存与真实观察覆盖

缓存身份必须由完整 context/profile、固定 graph pins、全部 arithmetic 版本身份、数值库精度和七维精确坐标 canonical 字节重建。索引比较使用完整两段字节；digest 只作证据绑定。不得仅凭坐标 digest 或只凭目标名推定命中。

按 29 条逻辑请求顺序重建首见键集合。每次 miss 必须对应一条 observer 记录及完整不可变七区间 payload；每次 hit 必须指向已经完成的同键 miss，并逐字节等于其完整 payload。核 5 miss、24 hit，全部 29 次 lookup 和完整 payload hash/字节，零失败重试、零驱逐，28 项容量和 4 MiB retained canonical wire 上限。

对 5 条真实观察逐条核精确有限十进制输入、一个 constructor、资产 80/90/100/150 的四个 equity/first_hit 方法对、7 区间 / 14 端点解码、class restore、CDF 观察计数及每层成本。缓存 hit 不增加真实 graph 或方法调用。

第 26 次诊断复用第 21 状态对应 miss，必须证明保存历史第 21 到第 26 状态逐值不变且最后诊断输入完全相同；不能把陈旧点的诊断直接冒充当前点。

保存材料未含数值库原始 _mpi_ tuple 的完整逐值原件，因此本轮独立检验的是已存精确 dyadic Fraction 和转换源码绑定，不声称重新验证 mpmath 的内部数学正确性或重新求图。

## 6. 回执、成本和比较

核第一次 plan 正常终态 busy 的原始回执；核随后保存的新 readiness 依据时间在该失败之后、成功 plan 之前。输入集若只有 readiness 摘要，明确它并非本审计对完整 readiness 原回执的再次验证。两次 plan 不等于两次科学执行。

核成功 plan→execute→collect 的同一 request/digest/source、一次 run submit、一次 runtime/kernel/release、COLLECTED 和 released。将原 stdout 十六进制与文本、分页 offset 和完整性交叉核对。全部 11 个实际文件、540627 B，逐 chunk、完整合并、provider manifest、本地原文件身份一致。

执行器重置已使原 tmpfs 丢失。实际 11 文件现从 root 保存的原 chunk 响应逐字节恢复到 workspace，绝不重跑科学。原 execute 的完整原 stdout 字节未恢复，但原 parsed result 保留；该 job 的终态由 root 正常只读再次观察。collect 原完整 stdout 字符串和首段仍保留，尾段由 root 对原 job 作一次只读读取，必须逐字节等于原完整字符串的后 581 B。恢复后两项新读取与丢失的旧响应明确区分，审计不得把新读取写成旧原件。所有恢复输入独立绑定，原 materialization 增加的 recovery 说明也保留。

核完整 child wait4 CPU/RSS、完整 wall、exit0、normal wait、零 timeout/kill/science retry、实际 CPU affinity/AS/CPU/FSIZE 限制。child prefix、core/cache/observer 各嵌套层不能相加为总耗时；父进程 CPU 可在明确 disjoint 范围下单独加，父/子峰值 RSS 不相加。显式 file-read bytes 不是全部物理 I/O；provider 总 CPU、账单及未记录 plan 成本保留 null。

基线成本只读取已经通过的 baseline 审计结果，绑定完整 SHA，不重新执行它。比较仅是两个已记录单次运行的 combined schedule+cache 变化；不推断缓存单项归因、统计加速、真实网络或多主机性能，旧 29 点基线不称全部已知最强基线。

冻结前已收到并全文阅读独立外部静态审阅 EXTERNAL_HCSN_COMMIT_AUDIT_V1_ZH.md，SHA 2d8b1c2a48a136afe77dc6acdcbbfb355b6495b2dff0011bbcd3e845f3d45747。比较列入其已保存同步两点 / CPU .905547 s 与结构化一点 / CPU 1.1022 s，以及共同 raw-binary q setup。它们是外部本地环境，不能与本线程 Colab 作同硬件 speedup。该报告只作为比较引用输入；本轮不重跑它的数值审计，也不把新的 raw-binary q 补强写成旧 coalesced 实际读取过的证明，root 将另列后验接纳。

## 7. 新审计资源与失败保存

独占新输出目录；一 CPU affinity、512 MiB AS、30/31 s CPU、8 MiB 单输出文件、60 s wall。operator 用新 owned-child 及 wait4，超时只对该 owned process group kill，并最多再等 5 s，保留 unknown/null 资源字段，不无界 wait。本审计成本与所有科学、资格、准备成本分列。

成功条件是全组完成、全部检查通过、输入及源码前后身份不变、新审计正常退出。失败同样封存，不改原成功科学记录，也不将失败隐藏成“未运行”。

## 8. 发布

公共包采用显式白名单：新审计源码/协议/输入身份清单/冻结记录/结果/中文报告/脱敏 provider 摘要，以及明确允许的原公共轨迹和结果。不得纳入私有 locator、原 remote receipts/TRANSFER 的账户、任务定位或请求参数。完整私包保存全部输入原字节和所有失败/成功审计原件。两个包均保存 Library 并核字节和 xattrs；Git tree/ref 只由 root 更新。

