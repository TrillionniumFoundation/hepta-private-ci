# Native176 Actions 供应适配独立静态审阅

## 结论和固定身份

未发现阻止这份新供应适配进入 Root 准入的源级必修问题。没有执行供应、安装、解析器控制、科学源、模型、H 或 Actions；没有改 ref。Root 仍须把独立的 ADMISSION 改为明确准入、绑定真实 fresh parent，并同步模板中的 admission hash 后才能发布触发。

审阅对象为公开仓库未引用树 `ac44882916b3e68c16289b474df84710a7aac393`，前缀 `rank_one_actions_matched176_v1/`。owner 为 41129 B，SHA256 `7416c13603c246cacfbc87f33a12d361e164ff0aa557706f7676156d9f08bf34`，blob `9834d47c801fae9da1886dad1e368eafbcd39790`。source freeze 为 4309 B，SHA256 `75425d6429d3a03bd944bcfb59df8470b066f838903e50c042fb3e8a54a23f1c`，绑定 28 件加自身共 29 件、386953 B。

完整阅读了新 owner 的修改函数和全部剩余路径（前半以完整 V5 正文加精确 diff 对照）、owned-children helper、workflow、admission、协议、三份 diff、来源清单。新科学 20 件沿用刚完成的全文审阅。其余五件复用供应文件本轮以与已审 V5 的完整字节相等为依据，不冒称重新全文审计整个供应实现。

## 独立核对结果

`STATIC_DELTA_IDENTITIES_V1.json` 记录 29/29 冻结匹配、6 个供应原件与 V5 逐字相等、20 科学原件与已审树逐字相等。12 资产的名称、长度及 SHA 与科学 PROTOCOL 的输入集合完全一致；仍为 39 wheels、一个 CPython source、12 资产，共 52 对象/335617260 B。

`LITERAL_DELTA_CHECK_V1.json` 从旧新原文重新生成三份 unified diff，全部逐字相同；新的 PROVISION 中 20 个科学文件的 bytes/SHA/Git blob 全部对应真实源。owner 有 21 个顶层函数不变，另 CapFile 类未变；只有 list_native、scientific、main 三个顶层函数变化。作者按包含 CapFile 的代码单元口径写 22 个未变，不应与纯顶层函数计数混用。

六个供应阶段仍为 A、B、venv、install、pip_check、installed。既有 V5 根层 wheel metadata/bundled-pip selector、依赖/Tag 检查、固定 32 项 B 检查、原下载锁和无 owner 重试保持。第七个 direct phase 才调用新 matched_native_outer；其下仍只有一个科学 child。未增加另一个构造或模型派发。

manifest schema、outer 文件名、science freeze、176/2272 参数和 20 源数均接到新合同。旧 patch 只是历史来源，不因供应复用重新安装为新候选。owner 只读取 outer 回执，不解析 NPZ 数值或重算构造。正常负面科学终态允许 owner 完整成功；matched、historical、combined 三门分别保留，兼容 scientific_gates_passed 字段明确指 combined。历史漂移不能被 exit 0 或 matched 成功隐藏。

## 预算、成本与归档

原 A/B、共享 180 s 安装窗口以及每个 wait4 阶段预算保持。科学单独 600 s 包含 prep≤30、outer 观察≤550、cleanup≤5、archive≤10，实际各截止由共同 end 收紧；末端仍检查 600 s，不因终态已返回而忽略超时。供应时间不并入这 600 s。workflow 36 分钟、owner step 26 分钟及各 action 时限保持；setup-python 内部重试/缓存与 CPU/RSS 仍没有伪填成 owner 观测。

owner 仍验证 subreaper、直接 child 身份、pidfd、wait4 和 owned-tree empty；无 handle 的 attempted 启动保持 UNKNOWN，即使后来 children 为空。正常阶段结束仍检查 deadline，异常只收尾，不重派。wait4 是外层拥有树的成本，内层科学 wait4 不可再次相加。RSS 是记录的 high-water 最大值，不是同时聚合峰值。

科学目录观察界升为 48 MiB+128 KiB，科学 ZIP 52 MiB，主 artifacts 64 MiB；每个 native 文件仍≤32 MiB，单个 NPZ 不受影响。科学 ZIP 在 owner 中写入，不受科学 child 的单文件 32 MiB 限制。20 源、完整 native、provider science stdout/stderr、输入 manifest、archive manifest 和固定头开销的保守总和低于 52 MiB，不依赖压缩。主 artifact 还留足≤4 MiB 日志、512 KiB receipt、intent 和 seal 预留。workflow seal 的门同步为 67108864，而非残留旧 32 MiB。

所有科学源及输出按 ZIP_STORED 保留；每件读前后 stat 和 SHA 检查、create-only .part、完成 fsync 后 link-promote 路径未改变。完整 source/input/executable 前后身份及 source freeze 自身再次检查保持。部分 ZIP 不会被写成 promoted success。失败下载前缀另有≤200 MiB 的单独 artifact，明确不属于主 64 MiB；不能把总下载/留存量都说成 64 MiB。

## 必须保留的失败范围说明

新协议有一句“只有已知 owned child 终态后执行归档”比代码更强。scientific 的 finally 实际总会尝试 archive_science，包括 phase 已标 UNKNOWN 的情况；这是原 V5 继承行为。整体 completed 仍因 errors/UNKNOWN 为 false，workflow 的 main artifact seal 又要求 terminal_unknown=false，因此 UNKNOWN 时不能保证完整科学 ZIP 上传，明确保证的只是能写出的 delivery/失败回执。建议发布时把这句改为“正常已知终态路径完成归档；UNKNOWN 不获完整主 artifact 验收，保留可得回执”，不必为正常接线修改冻结算法或补跑测试。

同理，磁盘超量、写入/fsync 失败、归档超时、upload 失败或外部强杀都不能预称完整 raw 已保全。source 中对此没有成功兜底或自动重跑；最终保全仍以实际 upload/下载原件为准。该限制不影响正常已完成 negative 科学结果的全量收取路径。

准备状态仍 root_admitted=false，expected_before 为显式占位，workflow 只有 .template；本审阅没有把它当作已获授权执行或已供应成功。全部来源与科学源保持不变。
