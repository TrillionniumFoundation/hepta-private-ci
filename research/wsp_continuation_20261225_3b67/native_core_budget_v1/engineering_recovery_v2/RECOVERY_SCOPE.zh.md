# Core 预算工程入口 v2：原始资源根标记恢复

此版本只准备，尚未暂存或执行测试。`STAGE.py` 和 `RUN_TESTS.py` 保持 q1 原字；六个 Python overlay、两份目录协议、12 个测试方法、测试算序和资源上限均不变。原 q1 目录、终态、失败输出和源码不修改。

## q1 已发生的事实

原 source stage 作业 `1a2b0238179-d253-2b421` 可信成功，完整输出已持久化。第一次启动 RPC 超时，随后完整同字请求与原幂等键返回 `reused=true`，因此未产生第二个 stage 作业。其 `STAGE_RESULT.json` 为 151,498 B / `59134ecb056266843c7626912cb19d78ea7e0e674f4677d503cd24fe2f8e2085`：原 310 个 package 文件、203 个支持文件，新研究 311 个 package 文件、203 个支持文件及 121 个依赖逐字核验通过，并完成 stage 的 after 门。

唯一工程作业 `1a2b0288ca1-d253-2b483` 可信 `failed/exit=1`，不是超时、取消或未知终态。`RESULT.json` 为 2,376 B / `69f6796f737c89ef50fa63a73032c4cc70b7c16af2e44c5f603ca91205c06ce5`。它在 `installation_manifest()` 内失败，尚未导入测试模块或构造测试 suite。保存的 direct 和 child attempt 数都是 0，`CALL_RECORDS.json` 两列表为空。原 `Core_calls_executed` 仍为 `null`，不回写这个冻结字段。实际内部墙钟 0.860075453 s，CPU 0.198901052 s，RSS 28,932 KiB。

这个失败意味着没有 `INSTALLATION_BEFORE.json`、`INSTALLATION_AFTER.json`、`unittest.txt` 或 `TRACE.jsonl`。不能提供并不存在的安装身份或声称工程资格已通过。失败前已保存完整 `SOURCE_AND_DEPENDENCY_MAP.json`（150,742 B / `280d930e2fa8aaa0dc22176950affca5c84b176c8242d472c8fa995cb17bcb33`）。

## 原因与最小恢复

未修改的 `hia_agent_store._agent_resource_path` 经 `hia_json_preflight_native._source_resource_path` 调用 `hia_native_admission_io.source_resource_path`。POSIX 与备用实现都以源码根下 `pyproject.toml` 是否为文件选择数据根：存在则使用该源码根；否则固定使用 `hepta/_data`。它不会逐项回退到另一个源码目录。

ROG 原合格安装实际含有 `pyproject.toml`，426 B / `97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e`。已由有版本绑定的 binary read 原字取回；内容为真实 HIA 项目元数据。q1 的 310+203 复制清单不含这个根目录文件，导致存在于新 `docs/` 下的资源仍被解析到不存在的 `hepta/_data/docs/`。

v2 仅把上述实际原件加入 `INPUTS.original_files` 并在 `additional_original_runtime_routing_files` 单独标明，源路径和 binary-read 收据一起冻结。原 514 项 Git 恢复清单不曾包含它，不能把该文件的这次运行时来源伪称为旧 Git 清单证明。未制造空标记、未改 resolver、未复制整个其他环境，也未放宽数值或安全门。

新暂存目的地为 `/home/qian-qi/hepta-wsp-3b67/native_core_budget_v1_recovery_v2`。其 package 仍为 311 文件；支持数据为原 203 文件加这个单独路由标记，共 204。原 package 代码 SHA 与 q1 新研究 package 相同；完整 worker/backend/catalog 安装身份必须由新执行实测，尚不预先声明。

## 失败后的独立只读回收

作业 `1a2b02c423b-d253-2b4d5` 可信成功，仅读取并核对 1,173 个指定 source/dependency 文件的当前字节；没有导入 Hepta、测试、Core 或 native。`POSTCHECK.json` 为 230,830 B / `6ee38e3b3a90749a69c58e50d34e457fea13d2d11880eea99fae2570cf24b8dd`。它明确证明 q1 失败后指定字节的再次核验，不替代 q1 未完成的安装身份与 after 流程。

原失败包 `FAILED_Q1_RAW.zip` 为 235,316 B / `69210046eb8824574fa0476636140e1b03263a8d05447f0ded86e89196e5beaf`，已在本地逐成员原字复核。本地 514 项恢复原件和 20 项冻结 patch 文件也已另做 after 核验。H 资源请求与实际 RLIMIT 分开保存；没有把请求值冒称已独立证明 cgroup 的运行中 enforcement。

v2 是否执行、何时执行仍需根代理审阅新的 INPUTS/protocol/差异并授权。它不是自动重试；后续只允许新冻结协议的一次原键执行，不能修改 fixture 或扩大预算来凑通过。
