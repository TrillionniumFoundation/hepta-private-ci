# 有限计数 6 项与受控漂移 10 项的独立原生资格

生产源固定 `f71fba26d3a9eb751ed3ecd4f1e2b9e966fb5eb0` / tree `ffe686e6b77ead93bce0ee1f131423ff74aac1ce`，只在其直接子提交新增精确 5 个 CI 文件。原默认完整 workflow、原 profile、两个 lock、原 runner 与 formatter 均按 blob 固定，不修改权限或测试 timeout。

实际执行矩阵是同一 event source 上的两个 `codex-hepta-bellman-operator --lib` 过滤器：`research_count_confidence::tests::` 恰 6 项、`research_drift_ledger::tests::` 恰 10 项。每次命令独立保存 clean before/after、完整 stdout/stderr、退出码与 6/10 个精确完整名称；全部通过才对该 crate 执行 scoped `just fix`，再以模块接入前的 `6e5fed6ce09d198b2f3332e2e0bca40ad6a59a60` 为基底 `just fmt`。不运行后测。零测试、编译成功、缺少名称或额外名称均不能准入。

控制器沿用实际 journal r2 成功资格的日志、时间预算与后处理顺序，仅调整固定 source、依赖 roster、两个目标和范围字段。命名解析器仍为根实际冻结的 `65518d2981d4ed267d1f068904eec2d21ebe8523`：本对象的完整计数固定为 6 和 10，均使用原已支持的复数日志；不把它描述为已具备单数修复。原 19c 单数问题及其独立 fix/fmt 作业不混入本资格。

12 个 Python 编排控制使用明确标注的合成日志/模拟命令，检查固定身份、两个过滤器、全部名字、失败/缺失/重试、任一组失败阻断后处理、共享预算及修复/格式化后无测试。它们只验证编排，不代表 Rust 已执行。原生输出仍以新唯一 run 为准。

环境为 GitHub-hosted Ubuntu24.04，Rust1.96.0、nextest0.9.103、just1.51.0、uv0.11.3、local profile。共享6600秒包括 setup、两目标与后处理；job120分钟；编译并发2；单命令日志限64MiB。没有借用原未派发 ROG 的1CPU/2GiB/540秒身份，也没有声称编译并发值是 CPU 硬限。

16项只覆盖这两个研究级数值接口及其真实 crate 接线。6项中的22次公开API调用和10项中的55,550个有限律前缀要由 Rust 真执行后才记录。两函数不自动使 iid 固定样本置信半径对自适应/漂移数据有效；真实统计覆盖、行语义与计数来源、条件律变化界、持久 owner 与生产部署仍未由此资格闭合。没有模型 forward、BP训练、自然采样实验或 foundation model 性能声明。

本文件在执行前冻结。source-only、编排控制、原生测试与后处理派生身份分别报告，保留所有实际失败和未启动状态。
