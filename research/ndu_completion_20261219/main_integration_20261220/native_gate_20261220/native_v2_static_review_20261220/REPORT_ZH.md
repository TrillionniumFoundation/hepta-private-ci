# Native V2 静态审阅与原回执归档

## 固定身份与结论

源码固定为 054cc78a4c32295b627f464f465b5c44ebefd54d，tree 为
f060280a92bba94f7b4be2ef5ddb76e6cba2e198。本轮检查没有发现 native V2
新增的明确模块导出、依赖、Bazel 源文件纳入或 CLI 接线阻塞。
这不是完整 CI、Rust 类型检查、运行资格或生产启用证明。

SOURCE_IDENTITIES.json 绑定实际检查入口、关键辅助脚本、架构入口、
native 文件和构建输入到该固定提交。整个 tree 身份固定其余仓库输入。
归档期间只读取固定 Git 对象和已有工具表示，没有重跑任何检查。

## 已完成命令的实际结果

以下命令均在固定源码仓库根目录运行，并设置 PYTHONDONTWRITEBYTECODE=1。

| 命令 | 退出码与结果 |
| --- | --- |
| python3 scripts/hepta-module-docs.py refresh-derived --check | 0；无派生索引漂移 |
| python3 scripts/hepta-docs.py verify --profile development | 0；development 文档门通过；原输出明确 historicalEvidenceRevalidated=false |
| python3 scripts/verify_hepta_callers.py verify | 0；6,641 个 Rust 文件、50 个声明边界；authorityGranted=false |
| python3 .github/scripts/test_hepta_blocking_ci_fanin.py | 0；原 9 项 Python 测试通过 |
| python3 .github/scripts/verify_cargo_workspace_manifests.py | **1；环境未决**：本地没有 cargo，未完成最后的离线 cargo metadata --locked --offline --no-deps |
| MODULE_SCOPE_PROBE.py 所保存的原 stdin 命令 | 0；五条模块路径存在且 opaque=false |

清单脚本没有报告其他 TOML、名称或 workspace 继承违规，但整个门仍是 exit 1，
没有转写为通过。上述六项包含五项通过、一项环境阻塞；不是全部 required gates 通过。

## 模块与 CI 合同

Core 通过 durable_control::native_candidate 导出类型。Host 的实现模块保持私有，
必要类型经 native_generation、native_app_server 显式重导出。CLI schema 1
保留 run_generation，schema 2 调用 run_generation_exact_candidate；
profile 解析先于 authorizer、driver 与 journal 初始化。

新增 core/host 模块分别为 337/349 行，profile 为 457 行，CLI 为 157 行。
既有大模块只增加必要接线，主要新逻辑已独立。相对固定 33136ec68171a7a074135ac307884652deda8ee6，
两个 crate 的 Cargo/Bazel 声明、workspace Cargo 清单与锁、Bazel 锁和 defs.bzl
均没有变化。新模块没有新增非 Rust 编译期资源读取，既有 src/**/*.rs glob 能纳入源码。

原 scope selector 对这两个 native package 的 16 条增量路径选中全部五个架构组及
native=true。这是限定包的映射核对，不是实际整个 PR 的 scope 判定。

blocking-ci.yml 的 CI required 仍需所有适用依赖成功；
Architecture required 仍需 exact-candidate qualification 汇总成功。
静态通过不替代 source-head/base-merge、原生测试、其他适用门或保护要求。

## 唯一 GitHub 观察

同一批观察中的时钟读数为 **2026-12-20 11:38:01 UTC**。GITHUB_OBSERVATION.json
保留该次实际结果：

- blocking-ci，run 50619823455：queued，conclusion 为 null。
- Hepta architecture convergence，run 50619823477：pending，conclusion 为 null。
- v8-canary，run 50619823422：pending，conclusion 为 null。
- legacy combined statuses 为空；该 SHA 的 push runs 为空。

未取得 required checks 成功终态，也没有推断排队原因。归档没有新增 GitHub 查询，
没有 dispatch、retry 或 cancel。

## 原输出、恢复表示与计时边界

outputs/*.captured.txt 保存执行工具当时返回的单个 output 字段。
工具没有分别提供 stdout/stderr 文件，因此 RESULT.json 将这两个字段保留为
null 并明确 stream_separation_available=false；没有把未知 stderr 写为空。

权限调用点检查的完整终态文本从本轮对话中已观察到的工具响应恢复；
其证据来源标为 conversation_recovered_complete_terminal_tool_representation。
其余结果和 GitHub 响应来自当时保留的工具值。这里没有声称恢复文本是另一次下载的宿主原日志。

较长的权限调用点输出以 mtime=0 的无损 gzip 保存。可用
gzip -dc outputs/privileged_callers.captured.txt.gz 读取；RESULT.json
同时给出未压缩文本与公开 gzip 的 bytes/SHA，解压已逐字节核对。

原工具没有完整进程耗时或逐命令起止时间，本目录不补造这些字段。
fanin 原输出中的 0.008s 只是 unittest 自报的舍入测试时长，不是进程总耗时。
工具等待耗时、会话和执行路径只在私有操作表示保留，没有把等待片段求和作为运行耗时。

MODULE_SCOPE_PROBE.py 是原已执行 stdin 源码的事后保存，没有再次执行，也不作预注册声明。
本次归档没有 Rust 编译/测试、模型调用、native 业务、blob gate 或新科学实验。
