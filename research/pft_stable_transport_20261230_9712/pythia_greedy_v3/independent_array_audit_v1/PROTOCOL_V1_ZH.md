# V3 独立数组核验协议 V1（待 root 审阅准入）

## 状态与授权边界

当前仅准备源、数学、固定输入清单和资源封装。新控制与实际数组核验均尚未执行。原 V3 模型执行已经成功并收取；本协议不重放它，也不重跑此前 8/71、8/38/434 或任何旧 suite。

准入后仅允许按本目录 SOURCE_FREEZE_V1.json 与原 REQUEST.private.json 启动一次 operator_audit.py。冻结后不得修改这批源；若发现问题，保留本版并另建新版本及明确审阅。失败或未知不得自动换输出目录重跑。

## 固定输入

1. 原 V3 OPERATOR_RESULT.json：23,573 B；SHA fa14a7edc1d7b15a6f72d3cb7c736717abc94e308a217babfdbbcd684cd404c5。
2. 原 V3 RESULTS_ARCHIVE.zip：23,020,326 B；SHA d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484。
3. 原 operator source_before 的完整 25 项 source closure。准备时按原字节复制到本目录 scientific_source_original，私有请求保存原 locator、复制身份和 25 项名单；实际核验不导入这些源。
4. 原 operator 的 21 项 artifact_inventory 与 ARCHIVE_CONTENTS.json（3,583 B；SHA 6043b0d033b90655f4b0bba418dec5a7357f902ffaa7158e22e02a447a28cc76）共同构成外层完整 22 成员列表。
5. 六 NPZ 阶段：PARENT_TARGET、PARENT_PROTECT、PARENT_FREE、CANDIDATE_TEACHER、CANDIDATE_PROTECT、CANDIDATE_FREE；各包含 call_ids/hidden/logits。补丁另有 row_ids/original_rows/rows，共 7 个 NPZ、21 个 NPY。

不读取任何 checkpoint、其他原候选、无关目录或网络位置。Library locator 只作为恢复身份，不触发此执行内的下载。

## 实际核验范围

- 完整 source freeze、输入、原 operator、两层 archive/array/调用 SHA、76 字段状态记录和唯一 head 角色绑定。
- 原加载 76 tensor 唯一 rename、F16→F32 和 strict 1/1 的记录一致性；不再次加载。
- 112 个调用、900 token positions、224 started/returned 事件和六阶段顺序/数量。
- 5,634,048 个有限原生 logits 位模式，14,336 个有限 hidden 位模式；全部逐调用 raw SHA。
- 完整词表 argmax、目标 margin 与压缩竞争项恒等式；12 个教师和 12 个自由候选 margin≥1。
- 四条实际自由链的输入递推、真实 argmax token、EOS/长度停机和精确最终 token 列表。
- 56 组候选与父模型同前缀的全词表差/hidden；2,817,024 个坐标全查，J 外 logits 逐位不变。
- 32 个保护前缀完整最大差≤1/5000、argmax 相同；每个保护前缀的精确 oscillation²/8 KL 上界。
- 384 个保存写入差的整数平方范数，并与原有理数结果逐值相等。
- 原参数恢复只能依据已保存全字段 hash 与 source 语义，不写“重新读取完整 head 证明”。
- 原 fetch、加载/调用、资源、成本和已计量逻辑 I/O 的完整范围；未知物理 I/O/网络流量/计费不填零。

## 新微型控制

同一 audit child 先运行 small_controls.run，一次、七组、计划 34 断言：

1. 手算 finite F32 解码与 signed zero 排序。
2. 四类 Inf/NaN 位模式和扫描拒绝。
3. 全/压缩 margin 的精确边界、相邻 F32 下界与最低索引并列 argmax。
4. 1/5000 两侧相邻 F32、手算 oscillation/KL、signed zero、J 外变化与不存在零差时的真实区间。
5. 3 坐标手算范数 1+2^-46（含 signed zero 位变化）。
6. 微型 NPY 的原字节、整数读取、重复键/布局/dtype/截断拒绝。
7. 微型三成员 NPZ 与重复/缺失名单拒绝。

全部用新手算合成数据，未调用原模型或旧 suite。控制先行失败就停止，不解实际 NPZ。控制计数单独报告，不能加到 7 个实际 NPZ、21 个实际 NPY 的计数中。

## 预算与唯一入口

- Linux little-endian；一个可用 CPU 的 affinity；nice=15。
- child RLIMIT_AS=512 MiB（非 RSS/cgroup 配额）。
- CPU soft/hard 90/95 秒；文件 8 MiB；FD 64；core dump 0。
- outer child wait 最多 120 秒；TERM 后最多 2 秒；必要时 KILL 后最多 3 秒，正常路径无信号。若清理仍未知，保留未知且不再循环。
- 所有输出 create-only；单个 JSON 上限 4 MiB。
- 外层 ZIP 原压缩大小及展开总量≤32 MiB；每个 NPZ 压缩与展开量≤8 MiB；NPY header≤4 KiB，固定 dtype/shape 门。
- 没有 pip、网络、子科学进程、旧控制或数值库。operator 只派发一个本任务 child；child 的 Python 事件门拒绝所列数值库导入、网络与 subprocess。

入口由待冻结 SOURCE_FREEZE 的真实 SHA 和 REQUEST 的精确输出目录生成，保存在 READY_TO_REVIEW.json。当前不执行该入口。root 完整审阅后单次授权，若由 root 自行执行则本 agent 不另外派发。

## 文件与成本留存

child 创建 audit/V3_ARRAY_AUDIT_PRIVATE.json 和 V3_ARRAY_AUDIT_PUBLIC.json，保留部分计数与异常；operator 创建 stdout.log、stderr.log、ARRAY_AUDIT_OPERATOR.private.json。所有此前失败原件不改。

核验前读与后读的逻辑 filesystem bytes、外层 ZIP member bytes、NPY decode bytes分字段统计，避免把不同层重复字节当成物理传输。新 tiny controls 与实际逻辑解码计数分开。whole child 成本由 owned wait4 计量；若未取终态，CPU/RSS 为 null，保留启动/清理尝试和子进程累计 usage 差，但不冒用后者作为确定的 owned terminal 结果。

最终公包只包含明确白名单的新源码/数学/协议、公开 freeze 投影、公开结果、去路径 operator 投影及中文报告；完整调用细节、私有状态/原输入 metadata、精确本地 locator 和原回执放私包。公私包分别 Library 保存并核 SHA/xattrs，Git 由 root 统一发布。

