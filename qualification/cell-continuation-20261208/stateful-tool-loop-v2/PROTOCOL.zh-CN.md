# 新 v2 公开学习、条件规划与后续工具任务：预冻结工程协议

本阶段关闭可执行链条中的一个具体缺口：完整公开反馈形成新状态，保存成新 artifact，另一个冷进程只从当前公开输入与 artifact 恢复，再用真实 owner read 和双版本 CAS 完成后续任务。它是可复用的普通学习基线与工程验证，不是七 Cell 优势实验、隐藏 API 发现、native CURRENT 采用或 RSI 证明。旧 v1 二十条工具输出、六文件 child ABI、旧 53d、外部有限事件 count profile 与两个 reserved cohort 都不迁移、不改写、不复用为新实验样本。

## 入口与身份

创建一个新的 stage-CAS v2 数据库和新的 context/world/episode/source 非派生随机标识。公开 profile 为 `hepta.closed-eight-integer-transforms.stage-cas.v2`，实际工具 profile 为 `hepta.sqlite-tools.stage-cas.v2`。完整 policy-eligible body 为 `hepta.policy-eligible-tool-exposure.v2`，精确八顶层字段：schema、source_id、context、world_id、episode_id、request、observation、origin。stage/commit/discard 请求包含 expected_version 和 expected_stage_revision，read 与成功修改回执保留 stage_revision。

私有 owner 核对原始请求、SQLite 持久曝光及回应关联后，单独产生完整公开 body；原始世界承诺、未加盐世界/receipt 哈希、配置映射、数据库、私有 PLAN、owner 审计目录均不交给 learner/planner。子进程使用明确公开源码闭包和 stdin 原字节，不获得私有模块或路径。公开 ID 独立随机分配，不能以低熵私有状态的哈希替代。程序身份只绑定公开源码与声明的运行时语义；此隔离不是 OS sandbox，不授予 native authority。

完整公开正文保存 UNKNOWN、replay、拒绝和冲突。错误世界的 scope_rejected 从未安装原请求身份，只计曝光，不污染同名合法请求。相同 source ID 不同 bytes 隔离所有受影响支持；真实请求隔离和矛盾的原始/回放结果删除其功能支持但保留原件。不同 episode 不能让同一 world/request 变成两个独立新结果。只有被核对为 new 的真实 OBSERVED probe 提供函数事实；所有分母照存。

## 条件正确性与新鲜观测

假设同一明确 context 的八个公开 token 与八个注册整数函数保持双射。学习器枚举与全部有效 probe 一致的双射；不一致时 UNKNOWN。给定一个真实当前 read 的 x、version、stage_revision，只有一个 token 的全部仍兼容函数都将 x 映射到目标值时，planner 才能提出 stage。这个有限假说空间中的条件结论不是校准风险或外部成功概率，也不表示真实世界必然遵守假说。

任务入口的 owner 先冻结本次 read intent 与新 request ID，再发起真实工具 read；planner 必须绑定这个 intent 和完整 new/OBSERVED public body。checkpoint 内的旧 read、原回执 replay、缺失回应都不能冒充当前 read。typed 当前观测本身是数据，不是 native 签名或调用方布尔新鲜性证明。

没有现有 stage 且具备条件 token 时，先按该 read 的双版本提出 stage；随后以另一个新 request ID 实际 read，核对 durable 值未变、stage 为目标、base 与 version 相同、stage_revision 为预期下一值，才提出 commit。commit 使用这次实际 read 的两版本；任何并发成功修改会令实际 SQLite CAS 拒绝。最终再次独立发起新工具 read，只有该 read 的目标值和 clean stage 同时成立才返回已观察目标与 stop。此停止表示这个 read 时刻的观测，不保证之后永不改变。

## 固定真实工程序列与预算

固定公开映射 k0..k7 = increment、decrement、double、negate、square、floor_half、mod_five、add_seven，新 world 只有 a=13/v0/r0。这个映射是公开工程 fixture，不作为隐藏任务难度。训练阶段实际 probe k0、k1、k2、k3，输入全部为 11：严格四次真实工具调用，每次返回后才导出公开 body。新 learner 从这四个完整 body 产生 v2 artifact；预期条件空间为 24 个双射，不能硬编码该答案代替实际更新。

两个后续 task 使用独立冷进程与各自新的 episode/request/source ID，目标先 26、再 27。每 task 严格五次真实工具调用：初始 fresh read、所选 token 的 stage、fresh staged read、commit、最终 fresh read。token 必须由新 artifact 和本次 read 推导，不从 fixture 映射取答案。目标 26 对应由四 probe 识别的 double，目标 27 对应 increment；实际结果照录，发生 UNKNOWN/拒绝/不满足条件时停止该任务，不额外抽样补足成功。

计划实际调用总预算为 14 = 4 + 5 + 5；每个实际尝试在调用前持久化，完整原回应、公开正文、子进程 stdin/stdout/stderr、源码/运行时 pins、实际导出与规划操作数、CPU/wall 及失败均保留。第一次目标验证后第二 task 必须从新的 read 建立当前版本，不能复用前 task 结束 read。实际 OS 进程数、原请求曝光数、完整返回和 UNKNOWN 各按实际报告，进程 CPU 与内部 CPU 不重复相加。

所有强 ordinary control 都可获得同一个条件学习器、同一 planner、同四 probe 和调用预算；本阶段不执行重复同算法四臂找差异，不把公共反馈重复计科学 N。假设相同 belief/update/plan/scheduler 与相同环境观测，逐步归纳给出相同动作和输出；模块拆分自身不提供收益证据。完整七 Cell 科学对照须等真实 adapter 和不同可检验机制成立再另冻协议。

## 判据与边界

工程通过需要：四真实 probe 经公开准入→新完整 artifact→真实冷恢复使用→两次由当次 fresh read 驱动的条件 token→实际双版本 stage/commit→独立 fresh read 验证两目标与 stop。中间每条完整反馈都须对应原 request/owner journal；任何私有字段进入 child 失败。若失败，报告具体缺口及原成本，不重抽此 fixture 修饰结果。

新 artifact 的 Python 读写和恢复不是 native ModelUpdate/Artifact CURRENT 采用；原生 Memory/Artifact 权利由 root/runtime 工作线另接真实 owner。当前 native_authority=false、qualified_risk=null、NO_ADOPTION、independent_science_n=0。本轮单元边界全部为公开 literal 数据与纯推导，不调用工具或新增环境标签。后续真实十四调用必须在完整代码、来源 pins 和本协议已封存后才执行。
