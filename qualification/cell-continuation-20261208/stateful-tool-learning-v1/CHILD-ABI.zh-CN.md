# 公开工具学习子进程：预冻结 ABI 与三进程验证

`public_child.execute(raw, expected_sha256)` 与 CLI `--request-sha256` 只接受一个完整、规范 JSON 加换行的 stdin（最多 6 MiB）。没有数据文件路径、owner PLAN、数据库路径、原件 SHA 或 native outer envelope 参数。请求 schema 为 `hepta.public-tool-learner-request.v1`，字段仅有 schema、operation_id、mode、expected_identity、prior_artifact、sources。

每个 source 只有 `body_utf8` 与 `body_sha256`，body 必须是已经定义的完整 policy-eligible ToolExposure。多余私有字段在做参数推导及读取实现身份之前拒绝。不同 source ID 对应的实际曝光完整保留，同 ID 不同 bytes 的冲突由 reducer 保留隔离；同 bytes 的多份列表拷贝拒绝，不增加信用。

原生 owner 必须在启动 child 之前检查所有正文的真实来源访问权、CURRENT、Observer 证据与预算。Python 只验证 bytes 与自声明 SHA 一致，不解释签名、不接受授权布尔值。实际未来 Memory 正文本身就是这份可训练正文，私有审计和 native 接收/授权记录另留 owner 端口。

mode=fit 必须 prior=null，从当前完整正文重新计算。continue 必须提供同实现 epoch 的完整旧 artifact，并且每份旧正文都在当前显式 sources 中逐字节重新提供；不能仅通过 prior 复活已不在当前准入集合的资料。restore 进一步要求当前来源集合与 prior 完全相同。旧 checkpoint 重新推导验证，而非信任其派生值。原生权限撤回时，owner 不得把失权正文装入 stdin；如需移除资料，另从允许的完整正文集做 fit，并保留外部撤回历史。这个动作不宣称全模型 unlearning。

artifact schema 为 `hepta.public-tool-learner-artifact.v1`，包含 identity 与完整 public checkpoint。没有反向引用最终 artifact digest，身份无环。响应提供实际读取的公开 source ID/body SHA/字节数、完整 artifact/其规范 bytes SHA、状态是否变化、实际算术函数次数和 DFS 节点数，以及 CPU/wall。恢复旧状态和当前新状态分别执行的重复计算也计入成本。内部计时排除 Python 导入、stdin 读取及最终响应序列化；进程边界另测完整成本。

实现身份只绑定 child 实际 project import 闭包的六份文件：`__init__.py`、`store.py`、`public_exposure.py`、`public_belief.py`、`public_child_identity.py`、`public_child.py`。全部逐字节 SHA，拒绝链接/逃逸。另绑定实际 CPython 可执行文件及声明的标准库模块。它不是全系统依赖证明、OS sandbox 或 native custody 证明。`store.py` 中的 SQLite 定义不被 child 调用；既有 owner 准入与原后端 fixture 文件不进入运行副本。

接下来只执行一次三进程工程边界：第一进程读取原 source01/02，从空状态得到 720 个兼容双射；第二进程读完整原二十份公开正文及第一 artifact，条件集合缩小为 24；第三个新进程读取相同二十份正文和第二 artifact，完整恢复且 artifact 字节相同。预计真实实际读取正文条目为 2、20、20，唯一既有曝光仍是二十条；参数推导的函数求值为 16、48、32（包含第二、三进程重算 prior），合计 96。若任何值不符，保存失败，不改旧观测或重跑原工具。

运行副本只包含上述六份源码；测试、owner 准入模块、原 PLAN/SQLite、私有审计目录均不复制。每次进程启动前持久保存完整实际 stdin、预定参数和来源/运行时身份，返回后保存原 stdout/stderr/退出状态/PID/成本；任何中断不自动重发。父进程允许读取 owner 审计检查输入泄漏，但这些原件与检查结果不回流进 child。仍无新的环境工具调用、神经 forward、确认 cohort、native Artifact 采用或七 Cell 收益宣称。
