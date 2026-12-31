# 八项时间一致置信界 Rust 测试的实际证据

本目录记录一次隔离运行和随后一次只读补收。八个固定测试全部通过；原运行的收取步骤失败，原 H 状态仍为 `failed/1`。补收任务是 `succeeded/0`，没有再次编译、格式化或运行测试。

## 实际结果

原任务为 `1a2cb80d80b-13a23-3249`，nextest run UUID 为 `3c88ccc4-c3d0-499b-90fa-961bc647093b`。原测试子进程和监督器均退出 0，完整进程树已回收。精确选择的八项测试通过，失败 0、重试 0，其他 136 项被过滤。旧 UNKNOWN 六项资格没有顺带执行。

源码声明的覆盖为 23 次 radius 与 4 次既有 budget helper 调用，共 27 次；这是固定测试源码的静态计数，原运行没有单独记录内部调用计数。不要将它写成新仪表测量。

子进程的构建加测试时间为 51.56310956197558 秒，nextest 测试部分为 0.031 秒，原外层约 57.48542890298995 秒。这些时间互相包含，不能相加。原资源记录为单 CPU、own cgroup 2 GiB、AS 16 GiB；137 份 regular source pins 前后一致，另有一条声明的 Python symlink。

## 原收取失败及恢复

原 collector 在 CARGO_TARGET_DIR 下寻找 JUnit；该 nextest 配置实际将报告写在 workspace 的 `codex-rs/target/nextest/local/junit.xml`。原 TERMINAL 的 passed=false、scientific_tests=null 和预留的零填充 JUNIT_REVIEW 文件全部保留。

只读恢复 `1a2cb8a21f2-13a23-3348` 收取了同一 UUID 的既有 XML、完整日志和原文件。29 份原件共 285,484 字节；XML 为 2,047 字节，SHA256 为 `dd76ba703b65e1b76bbedd15993b916165862b3c31303ba4bd2f928cca6fe1ac`。ROOT 最终验收与 259 项元数据检查接受八项测试结果，同时保留原整体收取失败。ROOT 首次读取器的 schema 误判及修订记录也一并保留。

## 文件结构

- `frozen_source_v2/`：原资格源码、数学说明、V1 历史和原交付映射。
- `format_originals/`：实际格式化的五份 Rust 源、冻结记录和精确格式差异。固定 n 源码作为依赖存在，不表示其旧 UNKNOWN 测试通过。
- `transport/`：本次原运输源码、RUN 和唯一调用。
- `original_actual/`、`original_host/`、`recovered_existing/`：29 份原始字节，包括原失败终态和既有 JUnit。
- `recovery/`、`reviews/`：只读恢复方法、完整审阅、首次审阅误报和最终接受。

这些都是独立研究快照，未覆盖当前主仓的生产模块。原源码中 SOURCE_ONLY、pending 或 NOT_TESTED 等冻结历史文字保持不变；后置实际证据和最终接受文件说明当前状态。

## 结论边界

通过范围仅为这八个有限整数算法测试及其来源和资源证据。没有自然数据校准、完整模型收益、完整项目回归或旧 UNKNOWN 的新结果。原私有控制器记录保存在 Library，Git 只包含允许公开的原件和安全状态投影。发布过程没有重跑任何科学调用。
