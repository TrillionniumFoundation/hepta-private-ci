# 固定源码、唯一纯代数实验与发布门

当前阶段是 SOURCE_FREEZE_ONLY。本目录先交 root 审阅和 Git 发布；没有运行求解器、夹具构造器、区间模块或新的科学实验。
只允许源码保存、hash/字节核验、AST/compile 静态检查。原生 V3 finalized sources 保持原字节，也不重跑其 Rust tests。
所有数值实验必须在 root 发布此源码后，经一次明确授权才开始；不存在自动续研、换参数、换精度或重复运行。

## 固定运行资源

host=rog，仅有界 CPU 纯代数；CPUQuota=100%、MemoryMax=268435456、外部 timeout=180 秒。
代数墙钟预算 120 秒、全程最多 16384 次预留 backup 原子访问、2000000 次 interval tick；这些计数单调，失败不回退。
每图输入 canonical 字节至多 1048576；全轮 artifact 写入至多 8388608 字节。
图规模：至多 128 Ready、2048 joint atoms、16384 source counts；每动作至多 1024 原子。
关闭 Python bytecode 写入；不创建 __pycache__，不修改源码、plan 或原始 Native 文件。
日志和字节最终化可在 120 秒代数截止后继续至 180 秒外部时限；此阶段不得继续调用求解器。CPU/RSS/墙钟和最终化开销独立记录。
interval COUNTS 包含固定级数操作，另有 backup atom reservation；进程 peak RSS 是累计高水位，不伪称单节点独占内存。
真实 Native 3N 结构预算通过图单独核验；它不是离线 interval 成本、注册 MAC 或云 GPU 时间。

## 授权记录及启动

root 在发布后创建 AUTHORIZATION.json，字段必须恰好为：
schema="hepta.finite-reference.authorization.v1"；
source_manifest_sha256=实际 SOURCE_MANIFEST.json 原字节 SHA256；
published_source_commits=[本轮实际发布 commit 的 40 位小写十六进制身份]；
parent_authorized_unique_run=true；run_id="finite-bellman-v1"。
这只是本工作流的明确声明门，不是签名或权限令牌；runner 不自行写授权记录或联网补造 Git 发布证据。
固定启动方式为 python3 -B source/run_reference.py，无额外 CLI 参数。
H 稳定执行 key 建议固定为 ndu-native-finite-bellman-algebra-282018167c22-v1；实际 job identity、argv、资源与终态由 root 留存。
先核验授权中的 manifest SHA、manifest 内每个源文件的完整 bytes/SHA，再独占创建 run_v1；随后才导入自有代数模块。
若已有 run_v1、授权缺失、源字节不符或 H UNKNOWN，不重放/重置/换 key。H UNKNOWN 的原身份按既有规则保留。

## 固定实验序列

PLAN.json 的 12 个图案例必须按列出顺序运行；随后才运行 4 个固定 bridge 负例。所有输入先保存，再做验证和备份。
前六个分别是原 Adaptive/Clean/Committed[Text]、固定 fee、gain、tiny 对照；节点/原子/结构工作门预先写定。
后六个分别是缺合法动作、未知后继、不降 rank、后继预算错误、结构完成不足、eta=64 算子域外。
域外是 operator_unresolved_as_declared；其他预定坏图按实际 error code 记录拒绝。不能把域外错误说成模型不可行。
四个 bridge 负例固定为 missing_entry、wrong_eta_word、nonzero_terminal_with_rehashed_packet、wrong_target_digest。
完整 graph、fixture 来源/原子 serial、全部状态区间/argmax、F64 packet、残差、旧冻结对照、拒绝/未运行状态和每阶段费用全部保留。
某个固定预期比较无法由区间证明时，predeclared_checks_all_true=false 原样记录，不增精度、不改夹具。
若出现未预定异常或资源超限，保留已完成记录和失败 traceback，剩余案例记为 not_run_due_prior_failure；不把它们算成拒绝通过。
completed_predeclared_schedule 仅表示序列记账完成；all_predeclared_checks_satisfied 另列，且任何 unresolved argmax 都不冒充政策最优性已闭合。

## 发布分组和源码审阅

每个源/协议组在 SOURCE_MANIFEST 中登记，新增文本总行数严格少于 500；数据身份记录使用 canonical JSON。
01：不改字节的固定 interval 原语及边界审阅、冻结元数据。
02：MP1 完整图 validator、有限 interval Bellman 核心及条件定理。
03：F64 packet/bridge、预定夹具及 Native readback 契约、来源绑定。
04：授权 runner、固定 PLAN 和本协议。
冻结时对 Python 文件仅 ast.parse/compile，不执行或 import，并记录 AST 结构、非动态 exp/log/ce 调用检查。
发布后如 root 审阅发现确定缺陷，应新版本冻结并重新审阅；不能在已有授权实验中静默修源码或补跑新参数。

## 明确保留项

Native target/model 实际构造和 readback、Native F64 运算误差、收费前证书选择器、真实多模态 backend 及 deadline/receipt 均未运行。
本轮不是大模型训练或 USPS 端点评估；general_recursive_NDU_closed 与 native_backend_closed 都保持 false。
