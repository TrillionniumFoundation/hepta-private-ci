# B01：Direct Stem 来源兼容修复及唯一实际资格

本次把经过审阅和实际资格的四个改动应用到正式 `tools/hcsn/direct_stem_20261227` 入口：`source_profiles.py`、`program.py`、`consumer.py`、`hia_renewal/native_renewal.py`。当前 upstream 的 `model.py` 和 `config.py` 保持原字节。八个资格模块保留在正式入口的 `compatibility_qualification_v1` 包中；公开执行源通过 [PUBLIC_MEMBER_MAP_V1.json](PUBLIC_MEMBER_MAP_V1.json) 对应到同一份正式源或已有依赖，未再复制一套20源。

唯一实际作业为 `1a2c64a072f-49c7-200a0`，权威状态 succeeded、退出码0。完整 [QUALIFICATION.json](actual/results/QUALIFICATION.json)、[RUN_RECEIPT.json](actual/RUN_RECEIPT.json)、[ROOT_ACTUAL_GATE_V1.json](reviews/root_actual/ROOT_ACTUAL_GATE_V1.json) 与 [COMPACT_RESULT_OVERVIEW_V1.json](observations/COMPACT_RESULT_OVERVIEW_V1.json) 一并保留。该资格验证当前 V2 的加载、状态延续、参数导出和来源拒绝行为；不构成生成质量提升、旧权重兼容或原生数值性能结论。

## 修复的问题与正式行为

旧入口的来源声明与仓库当前 upstream 文件不一致。形状相同不能证明数值实现相同；历史声明也不能使旧 checkpoint 获得当前实现的执行许可。本次使用两种明确的来源 profile：

| profile | 用途 | 执行边界 |
| --- | --- | --- |
| `direct-renewal-normalized-143a05e-v1` | 已知旧编译器和旧来源声明的归档核验 | 归档/清单核验不授予当前执行许可 |
| `direct-renewal-stable-gap-3e9df1af-v2` | 当前逐字冻结的 upstream 实现 | 只有当前 profile、编译器、布局和来源身份全部通过才进入加载 |

当前 `model.py` SHA256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，`config.py` 为 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。当前来源含负 gap 时 affine integral 的 stable-gap 求值；本次没有把它改写成旧实现，也没有声称两个 profile 逐位等价。

`program.py` 输出当前 V2 schema 和精确来源声明。`consumer.py` 分开提供 `inspect_direct_stem_manifest`、`verify_direct_stem_archive` 与 `load_direct_stem`：清单核验、完整 payload 核验和可执行加载各自报告实际完成的范围。manifest-only 不称已经读完 payload；归档通过也不称获得执行许可。`load_direct_stem` 在请求 Torch 模型加载前拒绝不适用的来源 profile。

`native_renewal.py` 对可选 upstream comparison 增加实际导入来源门：文件 SHA、已缓存父包的 `__path__`/`__file__`、模块 origin、指定两个入口函数的来源和 code object 均须匹配同一冻结根。它不清理或替换已有缓存来强行通过。该门限定于受控且源码不变的资格过程，不能扩大为任意动态 globals 或恶意解释器变更的认证。本轮实际验证了 Python 准入和跨根拒绝；没有进入 native constructor/step，也没有执行 HIA/native 数值资格。

## 实际工作量与门

| 项目 | 原件观测 |
| --- | ---: |
| 模型 forward 进入 / 完成 | 6 / 6 |
| Linear 进入 | 96 |
| Dense linear MAC | 1,830,400 |
| Cell-coordinate updates | 6,400 |
| 返回 Tensor 逻辑字节 | 30,688 |
| 模型参数 | 37,212 标量，32 个参数 Tensor |
| 实际 loader 调用 | 4 |
| 合计赋值标量 | 148,848 |
| 解析式参数构造 / 参数导出 | 1 / 1 |
| 固定拒绝案例 | 25 |
| Backward / optimizer update / native 数值调用 | 0 / 0 / 0 |

MAC 和 cell 计数不包含非线性算子、导入、I/O、哈希和编排成本，不能当作完整端到端 CPU 成本。报告中的 `root_entries`/`root_completed` 是模型顶层 forward 计量字段；这里不是 NDU 标量求根。

四组比较 `cold_original`、`cold_export`、`parallel`、`resumed` 的逐项原值、误差、容差和门均保存在完整资格 JSON。当前参数导入、导出再导入、原实现比较和 fresh-process 后缀延续均通过各自预先冻结的门。父进程 PID 为4170482，恢复子进程为4170529。输入与初始状态身份、原参数前后身份、CPU RNG 保持检查均通过。报告没有用总通过字段替代这些分项。

状态导出只属于 `research-local continuation; no owner authority`。公开记录里的 `session_id="direct-compat-smoke-v1"` 是固定研究标签，不是 provider 会话或执行凭证。该本地 continuation 不能被解读为 durable owner、跨账户授权或外部服务事务。

本轮没有提供历史 checkpoint：`historical_manifest.available=false`、`historical_payload_qualified=false`。旧 payload 的真实加载和续算未获得本轮资格。当前 profile 的通过不能覆盖这个缺项，也不能推导跨 profile 数值等价。

## 资源、时间与归档

冻结环境为 Python3.12.3、Torch2.9.1+cpu、CPU float32、一个 affinity CPU、Torch/interop 各一线程。先前正式云环境为2.14.1，已通过的 image/speech FP64 迁移不能替代本 F32 existing-consumer 资格；本轮按具体版本兼容证据在 ROG 执行。

科学子进程 AS soft/hard 均为16GiB，实际 FSIZE 为4MiB；内部活动门120秒、科学整树180秒、H 外层300秒。原件观察 `cpu.max="100000 100000"`、`memory.max="2147483648"` 且 driver PID 位于该 cgroup。与此同时原资源记录明确 `aggregate_enforcement_established=false`，本说明保持“整树2GiB执行证明未建立”，不把 H 请求或单 PID 观测升级为额外证明。

监督器记录科学阶段3.3648464160069125秒，退出码0，subreaper 读回通过，完成 owned tree 清理并确认静止后才读回/归档。不同 driver 计时字段的起止点以原 RUN/summary 为准；完整 H 墙钟时间未仪表化，保持未知。

实际29件用户交付包含 artifact manifest，共895,615字节；每件均满足4MiB门。按已声明预留8MiB平台容量计算也低于96MiB。此 ROG 执行没有额外测得平台保留文件实际字节，不把预留上界写成观测值。逻辑归档64公共成员、142私有成员共206件均已按成员 CRC、字节和 SHA 核验。公开64件通过映射完整保存；私有 checkpoint、Tensor、原 chunk 和恢复状态只公开身份，原字节留在 ROG。完整归档/输入/身份复核见 [ARTIFACT_REVIEW_V1.json](observations/ARTIFACT_REVIEW_V1.json)。

## 版本与失败历史

科学源、资格源、运输源的 V1/V2 历史各自保留原 freeze、候选、差异、审阅和原件身份，不能把旧 SOURCE_ONLY 文档改写成当时已运行。

- 核心 V2 只收紧 `native_renewal.py` 的实际导入来源检查；其余来源修复字节不变。
- 资格 V2 只修复恢复子进程清理取证：保留首个异常，逐项记录 kill/wait/flush/fsync/close 的次要错误；阈值和六次 forward 数量未改。
- 运输 V2 在归档成功门加入 supervisor return code0 与 `supervision.passed`，使归档成功和 RUN 成功条件一致；失败科学仍须保留。
- ROOT 实际审核脚本先后错误假设“所有模块路径绝对且父子均18模块”和“归档相对名就是 work 原路径”。实际记录为规范化相对路径，父18、子14，公开源通过 `sources/` 别名对应47包件。两次审核失败、三版审核脚本及精确补丁完整保存。修正的是审核脚本，没有改科学结果或重跑模型。

首次发布准备脚本以默认三行上下文重新生成历史补丁，与原四行上下文补丁的字节格式不同，因此在创建快照前退出1。V2明确使用原四行上下文并逐字核验，保留原失败和两版脚本；科学、原补丁和实际结果没有变化。

历史大模块通过已公开当前源、原 Git blob、原字节身份和精确差异绑定；没有为归档重复复制所有旧 upstream 文件。机器生成的 diff 记录对已逐份计入逻辑提交的源的差异，不新增另一份算法实现。原 ROG 路径和所有 SHA 仍在发布清单内。

## 正式集成和验证边界

正式改动前逐项核验 `program.py`、`consumer.py`、`native_renewal.py` 的旧 Git blob，确认 `source_profiles.py` 不存在，并核验全部八个未改依赖。新正式源逐字对应实际运行的20源集合；没有把不断变化的 main 当作原科学依据。任何并发目标修改须停止在前置身份门。

本次发布按逻辑组执行正常 fast-forward，按仓库要求运行 `just fmt` 并核对文件前后身份。原六次模型 forward 已用于实际资格，出版阶段不重复科学。新资格包是显式命令入口，不加入自动 test discovery。

本包结论限于被冻结的 smoke 参数、数据、F32 环境和上述来源/加载/续算门。没有训练更新、生成质量比较、真实历史权重覆盖或 native 数值执行结论；此前各自然任务的负结果与未知状态不受本修复影响。
