# Linux 集成复验

在仓库根运行 `sha256sum -c research/cell-r10/rust/changed.sha256` 验证这 17 个变动文件。源基底为 81c32a6919b4db97d1077e5c410025177c1b2588，加这组文件后，与 15bcef428334d8af90779463bf1aab84e7480193 相关源码一致。格式化包含 BUILD.bazel。仅测试了 Cargo 路径。重放入口为 `bash research/cell-r10/rust/qualify.sh`，需要 Linux、C 编译器、Rust 1.96、Python 及仓库构建依赖。入口根据分步执行的命令整理，增加了过滤后非空断言。直接实测的是分步命令。

summary.json 的 accepted 为通过的各次计数。合计 1304，扣掉普通 Agentd 中重复跑的 3 条与 release 复跑的 87 条记忆测试，按测试名覆盖 1214 条。Agentd 的 270 条普通测试和单独启用的 3 条 HIA 测试分别通过。4 条目录同步故障、1 条增长曲线、5 条记忆测试和 3 条 owner 测试也单独启用。learning-artifacts 的 2 条子进程入口保留为忽略，不加到分母。三条 capture 集成测试首轮缺少 codex 二进制，构建后单独重跑成功。这里只覆盖脚本列出的包和目标。

初次重放暴露 PreparedEvidenceExpired。把准备离线输入的冷编译移到签发测试证据之前，保留原有效期。在最终 192 对签名事件测试中，前 8 列对应 events.expected，后 2 列合计 384 个互异标识，具体值随运行变化。summary.json 中长轨迹散列只记录该次观测。三种队列路径和分片路径都逐字节匹配 native.tsv。签名 socket 接入的两条 ObjectiveStart 是另一项集成试验，二者范围见 [宿主核验](../host/README.zh-CN.md)。
