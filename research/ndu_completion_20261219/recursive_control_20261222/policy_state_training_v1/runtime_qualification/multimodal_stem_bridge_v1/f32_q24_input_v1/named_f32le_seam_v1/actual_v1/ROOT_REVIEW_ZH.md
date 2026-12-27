# F32LE 按名称绑定接口：Root 实际接受与源码交付

Root 对完整原件执行了 1079 项独立检查，全部通过。最终四份源码已进入现有集成分支 research/ndu-stem-shared-encoder-282018，最终 head 为 b8ef87dd9f037a80702c501abac077a87707c685。每次 ref 更新使用旧 head 校验、非强推，并完整回读。

## 已闭合的接口问题

接口按模态名称绑定 F32LE 输入、tensor 语义、源模型/合同、目标 Encoder、generation 和 stem manifest，统一原 wire 顺序与既有 stem 顺序。它逐词采用已通过的 F32→Q24 RNE，然后交给既有 stem；不截断高维张量来伪装投影，不把 raw 与 unit 拼接向量当作同一 768 维输入。错误发生在 driver 调用前时调用数为零，输出验证失败后不重试；同一请求只调用一次既有共享 owner。

原完整测试首次在编译阶段失败，30 个 E0659 诊断均保留，未运行任何测试。唯一修复是在 ignored 子模块显式导入 pretty_assertions::assert_eq。Root 双向重构了单行修复补丁，并检查另17份源/锁/工作区未变。

继任完整 crate 测试为 347 passed、1 skipped；原332个 PASS名称全部保留，差集恰好是15个新固定测试。原请求无选择过滤，私有 fixture 环境未设置。日志只打印 skipped 总数；其对应新增私有测试的判断来自唯一 #[ignore] 声明与完整 PASS 集合，并非日志中的逐名 SKIP。

之后 scoped fix 未改变18份被核文件或 metadata；fmt 仅改变3份新模块。Root 已全文审阅三个格式diff并双向重构最终字节；API只有排版与可选尾逗号变化，测试另有3个无语句尾表达式闭包块。遵循原开发规则，fix/fmt后没有重跑测试。

## 原件与仍存在的缺口

原10个H的请求、终态、42页读取响应和双流完整接合。首次失败键未重放，继任使用新键。旧dirty-format差分、Cargo.lock和workspace保持原身份。一次读取传输失败中有3份响应未保留的范围在原TRANSPORT_RECOVERY.json明确记录；随后同一job完整输出和终态已恢复，不将其写成全程无传输错误。

原自然包可从 ORIGINAL_MEMBERS.jsonl 逐条读取 metadata/files 后，按两空格缩进 JSON.stringify 加末尾换行精确重构：3167478字节，SHA256 936b3a71584359b1dac785a98f664a3db18f3d2589a5d94302c68451afd26c9d。文件内容保持原字，没有把大整数经浮点重写。

私有E64 archive与fixture仍未取得，ignored样本路径、提取器及新的encoder前向均未运行。未来该路径总F32原语上界为99072次，不能仅报project侧49152。CaptureDriver是固定功能测试桩；本轮没有学得768→目标维度投影，没有给出真实共享模型质量或NDU收益。

本次接受本地实际测试和最终源码；远端新head的CI、合并资格与main集成另行跟踪。旧CI的prospective merge失败发生在旧event BASE_SHA与实时merge父不一致处，不冒充新源码Rust失败，也不改写为CI成功。
