# Joint v3 本地实际：独立全字节与执行关联复核

## 结论与唯一身份

结论为 **ADMIT_COMPLETE_LOCAL_BYTE_AND_LIFECYCLE_REVIEW**，本次范围内没有未闭合的必须修复项。已独立读取完整外部 exec 原件、owner 与两个 child 的全部保存产物、完整源和输入，并对 165 个压缩片逐一检查长度、SHA-256、原始片长度与 SHA、连续 offset、zlib EOF、无附加尾部及 119 份逻辑 JSON 的完整 SHA。没有重新运行 producer、reader、模型、风险函数、构根或梯度计算，没有调用 H 或 Git。

本报告仅覆盖已经完成的本地执行。carrier SOURCE_MANIFEST 为 `4826e816cc33eb8e6dcea225a4ff561e0eefe6b7e89655737db1aab52d8a724f`；数学来源 MF 为 `27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98`。根最终实际准入仍由 root 独立创建，本报告不替填 root_actual_admission。

完整机器报告为同目录 `VERIFICATION.json`：1,714,234 B，SHA-256 `d079ffe3d58d2c1ea9ba2f2e099bfcdb42a145d8e80fed2ee16a93d9db113d95`。其中保留全部 11,986 项元数据关系、每个实际文件与 source/input 的 pin/token、所有 ZIP 成员 CRC/EOF 核验、119 份逻辑原件及全部 165 片的完整索引。这一数量只表示已执行的元数据关系，不用来替代数学论证。

## 原件与执行链

| 范围 | 本次完整核验 |
|---|---|
| 实际目录 | 287 文件，17,664,542 B；其中最终 manifest 登记 285 文件，另外两件为 manifest 自身及最终 RECEIPT |
| 数学逻辑原件 | 119 份，原始内容合计 145,596,136 B；无筛选或截断 |
| 物理数学片 | 165 片，合计 14,588,912 B；每片为独立 zlib 原始 chunk，不把压缩片误称完整逻辑文件 |
| carrier 源 | 原目录 27 件、任务内副本 27 件、完整源码 ZIP 三者原字一致 |
| 数学源 | 39 件完整安装源与嵌入 ZIP 的全部成员一致 |
| 固定输入 | 3 件完整原件与输入 ZIP、角色输入快照、逻辑保存副本全字相同 |
| producer 原件 | 178 件；INDEX、RECEIPT、PROCESS、RESULT、请求与全部流均闭合 |
| reader 原件 | 16 件；保存的 producer-before/after 全 178 件与当前原件 pin/token 一致 |

来源链为：保存的真实 exec 请求与 session 86785 的原 start/两次观察/terminal → EXTERNAL_PROCESS → 完整 stdout/stderr → owner RECEIPT/manifest/process → 两个角色的正常请求、独立进程 lifecycle、binding、请求、结果和完整日志。外部 terminal 为 exit 0；stdout 与 owner RECEIPT 的 627 B 原字相同，stderr 为空。外部 `/usr/bin/timeout` 进程 PID 4、owner PID 5、producer PID 6、reader PID 7 的角色不同，没有错误地要求这些 PID 相同。

外部完整 elapsed 为 210,016,399,721 ns。producer 保存的工作 elapsed 为 68,609,779,227 ns，reader 为 138,656,927,515 ns；它们分别处于各自已保存 lifecycle 内，reader 在 producer 终态后启动，两者均处于 owner 的实际时间范围内。两个角色 returncode 均为 0、complete=true、无 TERM/KILL、无截流、stderr 为空。所有数值来自实际原件，未按计划时间替代实际观察。

root plan 明确使用 `root_local_process`，provider/account/resource_profile 均为 null。四个 root 许可字段严格为布尔 true；所有源/输入/入口/运行 namespace 与实际 argv 精确对应。保存的机械 reader binding 是事先批准的规则，不声称发生了当时尚未进行的人工审查。源及全部输入 before/after 与当前完整原字、六字段文件 token 均接合；最终再次核对所有已读原件 token 未变化。

## 已保存结果及其准确范围

保存的 producer/reader 结果一致记录 13 个新图、7,332 节点、27 个值表、13 对固定策略方向结果，以及 16 个完整、非空变异的精确拒绝。producer 登记 7,488 次构根；独立 reader 登记 7,488 对平方关系和 0 次新构根。此次 peer 没有重放这些数学关系，只把完整原始数学输入、迹线、结果和实际 reader 的通过记录逐字关联。

每份负例的原 base pin、完整变异正文 pin、注册 operation/path、预期 code/path 与实际拒绝 code/path 都已核对。负例并非只保留摘要，完整 N01–N16 的逻辑内容也已全量解压核 SHA。正例 MATH_INDEX 的 101 个条目、索引自身及额外负例索引与全部 119 个登记文件相符。

实际选择为 `theta3_plus_1_64`，保存 own 值来自 `P09.SELECTED_OWN.json`，没有拿 optimal 上界替换 own 策略评价。候选表、27 份完整值表的 root/choices、moment/reverse 的完整 policy identity、SUMMARY、pending state、独立 reader review 及最后 reference-state commit 均精确关联。保存的同目标相对旧参考 gain 下界为：

`2060679263341749637742427792817 / 25353012004564588029934064107520`。

保存的有限登记集 gap 上界为：

`121 / 5070602400912917605986812821504`。

这些是原独立 reader 已核验结果的转述，不是本次新求出的界。参数门仍为 `candidate own lower > baseline optimal upper`。已提交的是 reference state；`project_weights_modified=false`，没有写入模型权重。登记范围为基点加 12 个候选，共 13 个参数点；`continuous_parameter_global_optimum_claimed=false`，不能据此宣布连续参数盒全局最优，也不能把 NDU 增益全部解释成生成质量增益。

## 保全方式和局限

`VERIFY_METADATA.py` 只使用 Python 标准库，未导入任何项目模块。全量字节校验程序实际 exit 0；原请求、start/session 及终态、探索性读取原封套均在 `TOOL_ORIGINALS.json`。早期探索输出有截断标志的记录原样保留，不将其计作全文语义读取；最终结论依赖独立程序完整读取的原件。

最终证据包由已用过的通用 complete-evidence builder 制作，包含整个实际根、完整源和交付、来源差分 peer、本报告/程序/原工具返回。实际逻辑原件保留原压缩片与完整索引，可无损恢复全部 145,596,136 B；不会额外创造一份声称由 producer 写出的解压副本。封包的完整成员/CRC/SHA/EOF 另行读回。封包只保存证据，没有重新计算数学。

本 peer 不授予 Colab、HeptaRuntime 调度、完整 HIA 或任意模型训练资格；不把有限正确退出外推为所有 OS/I/O 故障都可关闭。root 的最终实际批准保留为空。
