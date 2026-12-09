# 原生 fixture 修复：实际结果与覆盖范围

本条目补充原静态准备阶段的 `README.zh-CN.md`。旧说明、源码补丁、失败日志和输入清单原字节保留；本条目是最终结果入口。

## 修改及实际测试

候选基底为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`，包含十份源码/构建/测试配置文件。八份复用 `211dee7384275f10d68d3e6bd084ce20dde3a17a` 的 fixture 修改，两份补充 Matrix control 与 Supervisor daemon 测试的显式短 socket 根。所有十份发布字节与实际测试、最终格式化后源文件完全一致。

原受控 child handler 从测试 executable 抽为专用小型 binary；六个 handler、三个测试函数和等待/关闭/config 区块与旧版逐字对应。生产 Supervisor、UnixProcessDriver、FleetRegistry、完整 release 文件校验、真实 PID/Unix socket/SIGKILL 路径保留。指定 nextest 场景串行；原 deadline、retry 和 skip 规则未放宽。短根 override 不合法时明确失败。

| 真实阶段 | 结果 | 范围 |
| --- | --- | --- |
| 原 49-package 运行 | 3582 run、3574 pass、8 fail、28 skip | 原失败保留于审计 PR #8293；此表不把旧全包结果改为绿色。 |
| 十文件 selected 首轮 | 9 run、5 pass、4 fail、0 skip | Matrix control、Supervisor daemon、closed-probe、两对和五对生命周期通过；四项因缺少 CLI executable 失败。 |
| 同源真实 CLI 构建并固定后的指定续跑 | 4 run、4 pass、0 fail/skip | 只重跑原四项；不是同一轮9/9，也不是新的完整49包运行。 |
| 实际 scoped `just fix` | exit 0 | 涵盖 Agentd、infer-worker-host、Matrixd、Supervisor；两份无关自动 lint 修改不进入本候选。 |
| 最终实际 `just fmt` | exit 0 | 之前缺 dotslash 的失败和下载依赖超时均保留；实际使用已核官方发布摘要的 dotslash，原格式过程日志归档。 |

九个目标用例分别取得通过记录。实际运行组合为 **7b19 + 原 identity/overflow CellSplit V2 + 本十文件**，并不是只含十文件的独立 pristine tree。CellSplit 实现由独立 PR #8290 交付；最终 PR commit 的正式 CI 仍须单独完成。格式化后行为重测次数为0。

固定 CLI 来自同一7b19源码，其 SHA-256 为 `350f09fdb6bc74995e558751ea09debc198d98f32d79352055a7a82c8431bc02`。原 CLI 消失的具体删除者未查明；先前超时/未知执行记录没有改写为成功。

## 证据及成本

`native-final-evidence.tar.gz` 为292,941字节，SHA-256 `fbc3e949105ce71c9af0641157404355ba6f2c70180e62cc685b7bc90b351a29`，60个 regular-file 成员；独立检查全部成员清单与十份源码身份。`finalization/` 提供可直接阅读的原始阶段结果和最后四项 JUnit，完整历史见 tar。原 source patch 仍为37,491字节、SHA `baee3b9d599be4556c623ca54f2b1a4173908caab53e2bbf0c9e170e6e3a03c3`。

指定四项通过轮含编译 wall 1338.1652398秒、reaped-child CPU 1679.809297秒，实际测试8.616秒；scoped fix wall 360.8634秒、CPU 687.612572秒；最终格式化 wall 83.158631163秒。构建、原失败、工具准备、传输都另有原日志，不能用8.616秒充当本项全部成本。

`independent-review/REVIEW.zh-CN.md` 为独立只读审查；检查脚本按 `.py.txt` 保存原字节，避免历史源码被后续 formatter 改写，Python仍可显式读取该文件。副本身份见 `CURATION.json`。

## 未由这些用例证明的事情

7b19 的旧 paired fixture 本就使用受控协议 child，并固定回报连接健康状态；新版本没有删去原有真实双产品 daemon 路径，因为旧用例本身没有运行那个路径。此处绿色证明生产 Supervisor 对受控原生进程的生命周期契约，不证明真实 Agentd、Matrixd、Synapse 的完整联动。

五对测试原有的一个精确覆盖缺口仍在：Matrix-only crash 后，未专门断言受害 pair 自身 Agent PID及代数保持；其他四对 PID已有断言。后续应补精确 owner/lease/fence断言，不能比较本来应改变的Matrix incarnation/epoch为相等。

仓库的 `real-synapse-e2e` R4另行覆盖真实两对产品 daemon 的加密流量/故障隔离，但本轮未执行；其现有 recover 发生在启动前，也未覆盖活跃双产品 pair 的 Supervisor冷接管。Bazel、macOS和Windows未由本Linux测试轮重新验证。没有合并、生产采用或科学RSI结论。
