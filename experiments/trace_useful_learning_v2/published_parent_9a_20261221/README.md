# 已发布父模型与唯一 Decision 行：§9A 实际实现

日期：2026-12-21（America/New_York）。本提交安装9个实际生产/测试文件，新增5个文件。实现从真实 Memory、Ledger、artifact owner 与参数文件读取已发布 g2 父模型，编译有界的新唯一 Decision 行，保留原授权范围与 V1 首跳训练限制。

同一实际 Ledger 范围内以 record_id + event_digest 识别成员：重复快照、包装、续授不会增加训练行；独立 Decisions 即使数值相同也保留；同成员数值冲突拒绝。旧来源保留，实际撤回、修正、unlearning 与祖先过期会关闭使用路径。错误后不可复用消费者；无新成员返回 NoUpdate；来源并集上限64。

[父模型读取源码](../../../codex-rs/hepta-agentd/src/shared_ridge_parent.rs)和[有界来源编译器](../../../codex-rs/hepta-agentd/src/shared_ridge_continuation_sources.rs)已经安装到生产源码目录。

## 验收结果

macOS arm64、Rust 1.96.0 正常 just test：37项Agentd回归通过，其中8项新增真实owner用例；129项Ledger回归通过。默认跳过2个子进程helper与1个可选增长曲线。该集合与之前213项有重叠，不能直接相加。

required scoped just fix与just fmt均通过。fix未改变9个目标文件；无关旧样式建议恢复原字。最终6个文件仅格式改变。Root在独立目录以相同rustfmt、配置和参数转换全部9份测试前源码，输出逐字匹配最终源码，没有重跑功能测试。

Root独立核验62文件封包、61项manifest、原日志及8个新增用例名，并对当前父提交应用补丁。整个codex-rs的10,461项path/type/mode/blob与6个辅助入口逐项相同；最终子树c08390009d692f44e1f194abfd721649198aba5d。

首次只读日志解析错误地要求Nextest逐项打印SKIP，原日志实际上只在Summary给出skip数。修正后全部PASS行和Summary精确核对通过；原拒绝保留，没有重跑训练或功能测试。

## 证据

- [完整原始封包](PUBLISHED_PARENT_9A_EVIDENCE_20261221.tar.gz)，2,420,288B，SHA256 b0305246f6bc64bf737ded40856565fcc4258419794fbb24cb80ee716746c9ff。
- [实现报告](PUBLISHED_PARENT_9A_REPORT_20261221.md)、[源码清单](FINAL_SOURCE_MANIFEST.json)、[原始执行记录](EXECUTION_RECORDS_V1.json)、[独立代码复核](INDEPENDENT_9A_STATIC_REVIEW_20261221.md)。
- [Root安装核验](ROOT_INSTALLATION_CHECK.json)、[逐项功能记录](ROOT_FUNCTIONAL_CASES.json)、[实际Root核验代码](ROOT_VERIFIER.py)、[原核验请求摘要](ROOT_EXECUTION_REQUEST.json)、[核验历史](ROOT_VERIFIER_ATTEMPTS.json)。
- [原封包回执](PACKAGE_RECEIPT.json)和[封包事件](PACKAGING_EXECUTION.json)。

完整包保留生成时尚未推送的状态；本目录记录实际安装。原报告中引用的内部路径以解开的完整包为准。

## 下一层边界

当前父读取支持dataset-independent g1 genesis到g2，不接受任意祖先深度。新统计使用真实g2 prior，尚不提供固定g1 anchor的累积训练或g3 fit/publish/install。每批仍执行原profile/grant。双轮owner复验和固定now不提供跨owner原子安装。

此提交关闭published-parent与唯一行来源闭包的实现缺口。Linux成功路径、实际安装、多代闭环收益与公开useful-work奖励另行验收。
