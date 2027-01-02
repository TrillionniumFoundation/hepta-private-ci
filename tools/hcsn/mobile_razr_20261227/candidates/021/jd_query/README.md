# JD021 已合入修复：先完整准备，再生成 HOME 提案

本目录保存 JD021 的冻结源码、精确 ASM 配方、测试和公开资格摘要。相关修复已在实际 021 组合 JAR 上完成 HOST 资格；**本发布包没有取得 JD021 手机业务成功的验收，不能据此声称手机任务通过或全部 blocker 闭合**。整理本包没有运行测试、模型、手机操作、签名或 Git 写入。

## 证据的时间与范围

- `frozen/README.md`、`FREEZE-JD021.json`、`HANDOFF.json` 和原 `PUBLIC-HOST-SUMMARY.json` 保持首次冻结时的原字节，其中“尚未安装”及“组合待验”是该历史快照的状态。
- `PUBLIC-COMBINED021-HOST-SUMMARY.json` 从后续真实组合 JAR 资格原报告提取，标明原报告完整 SHA、实际 JAR SHA、执行范围及未证明事项。它不是重新执行的资格结果。
- `PUBLICATION-PROVENANCE.json` 列明 29 份恢复原件的去向、保留或排除原因，以及两份独立审阅的原始哈希。四份完整构建/资格报告仍留在 HOST，私有证据载体不复制到 Git。
- 两份 `reviews/` 文档分别审查 C21 控制器门禁和独立 leased QNN r5 数值组件，均不代表 JD 设备成功、模型泛化或硬件 NPU 验收。

## 修复边界

原 020 真实轨迹中两次 HOME 输入目标宽度变化为 441→531、354→316，旧提案均被完整当前性检查拒绝。新入口先做原完整准备，让模型从该次新的活观察生成提案，随后仍由原最终 AX/current-target 检查与单次 claim 决定输入。旧失败图的序列化文本不能成为输入 authority。

提案受原 16 秒准备窗、前后 proof 到期、任务期限和 lease 的最小值约束。1500 毫秒选择窗口只会被原 scope 缩短。没有重放输入、延长旧 proof、重置循环状态或放松 UID / window / VD / task 同一性。模型后再次发生 UI 变化仍须拒绝。

## 已执行的 HOST 范围

实际组合 JAR SHA 为 `4deb2717dffc446b62c1548795231a70a702639b38528182fa6e93327979cfd5`。其定向 Java 行为检查为 68 + 34 + 95 + 108 = 305 项，字节码边界 50 项（含 6 个损坏反例）；原记录的 169 个 accessor 及严格非 private ABI 闭包通过。控制器 consumer 的原独立资格为 57 项正向/保留检查与 75 项拒绝检查。两类资格分开记录，不重新合成新“全量通过”计数。

HOST 中的活对象、时钟与 callback 是显式夹具；原始手机 JSON 仅提供被钉住的历史状态。完整 Android capture、真实模型调用、手机输入和业务目标成功未由这些 HOST 检查证明。私有历史证据未入仓，重跑完整历史反例需要合法持有原件。

## 构建与复现

`source/` 的两份 Java 和一份 Python consumer、`tools/` 精确 patch/边界检查及各测试保持原 SHA。原 R 路径配方与 tmpfs 输出适配器均保留；`QUALIFIER-OUTPUT-DERIVATION.json` 记录两处仅输出路径的变更。继承测试放在 `inherited-tests/`，其原路径和 SHA 由 provenance 对应。

这些脚本是实际资格使用的固定环境配方，依赖 canonical013 工具链、精确 020 父 JAR、原 ASM preimage、闭包检查器和私有历史夹具。本目录不宣称完整独立冷构建，不包含 SDK、JAR、APK、DEX、SO、签名材料或截图。现有 Observation 字节码仅作窄变换；恢复的历史 Java 用于分析，不冒充完整当前生产源。

## 模型与采用状态

本 JD 修复没有增加模型参数、训练新 checkpoint 或接入外部模型。单独的 leased-stem / phone-head / QNN 研究组件不会因本包入仓而成为 App 策略。QNN r5 明确区分 tensor I/O 与 FP16 math；HOST/mock 通过不等于真实 HTP、手机工作流或 FP16 数值容差通过。设备业务验收须由后续原始回执另行记录。
