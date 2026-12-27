# CJ04 最后取消原件与资格结论

本次提交封存完整回归第五次取消后的原始资料。root 已直接读取原 h 权威终态、V11 取消记录、12543 B 只读取证结果、增量打包原执行回执和三个不可变对象的实际上传回执。完整回归未通过；原 12 项定向通过来自各自原命令，不与取消的完整命令混计。

原 V11 job `1a2a5cf24ef-d253-175ae` exit=-15、cancelled=true、timed_out=false，输出 complete/durable。原 stage stderr 88201 B 全量保留。没有新的 Nextest run/result，没有本 stage 的完整 JUnit/GATE/RESULT；取消来源仍为 UNKNOWN。一次限定系统日志查询 exit1、两 stream 均为空，不排除未观测事件，不据 memory peak 显示值推断 OOM。

增量 archive 562888 B、SHA256 `c18e65b26da5468adef8e50227dcdfbdb334cfae09c8af08fca6589799d62c2c`，按 PARTS_MANIFEST 的 offset 顺序拼接两个原字节分片即可重建。完整 MANIFEST 已作为实际 Git blob `ce74adb5b34ddc8ab81bef60c4b454c40fc032c8` 发布；root 已直接读取该远端完整内容并核对 268 个逻辑映射、67 个旧内容引用、138 个唯一新 payload。140 个包成员包含元资料。15 个明确列出的 advisory/transport lock 路径不属于科学或日志内容。

旧内容引用只复用相同原始字节，仍分别保留每次原执行的路径、请求、nonce 与来源。旧 99 成员 archive 的 SHA 为 `7ae0e35f0414806b7fb00fc914bd90c16ead1176bcd5cc035805f2f75e905ba9`；其 11 个分片已位于同级 `cj04_v7_cancel_originals_v1/`，提交 `2d61799849d607467efebbe83280fcb6264603ab`。MANIFEST 中逐项给出原 archive member 和 Git blob，不能把旧 PASS/JUnit 当作本次执行结果。

原 SESSION、deadline、源快照及所有失败保持不变。本片没有新增 Cargo、native、scoped fix 或 fmt，也没有续期或 V12。后续完整 ordinary 及其依赖的 native/finalize 仍是未闭合工程项。
