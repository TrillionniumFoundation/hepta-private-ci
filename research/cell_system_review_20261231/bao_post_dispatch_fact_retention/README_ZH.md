# Bao 派发后事实保留：R0 候选

## 问题与变更

原 Bao 消费者在 durable dispatch 之后生成辅助时间或结算凭据失败时，可能直接返回辅助错误，丢失已交付的 receipt 或覆盖原 provider 的不确定结果。候选改动三处已有错误分支：保留原 reservation_id、原 receipt 或原 provider_error；依旧使用已有 SettlementPending/Indeterminate 返回类型。

权限、FinalUse、签名验证、金额、成本、过期时间、操作身份与结算规则保持原合同。未知结果保留原占额；本补丁没有添加自动请求、退款或新的 owner。

## 三项回归与实际验证

新增独立 sibling test 文件通过原 Unix-gated TLS 测试模块接入。三个 authored 测试分别覆盖 terminal time 失败、terminal evidence 生成失败，以及 consumer 已看到字节后返回不确定且辅助时间同时失败。原真实本地 TLS fixture、原签名 fixture、同一 SQLite/外部 checkpoint、同一 reservation 和幂等 settlement 都被保留。

root 已在隔离工作目录用原两个父文件实际执行 git apply --check 和 git apply，均 exit 0；三件输出逐字节等于候选 Git blob。此结果见 ROOT_APPLY_RESULT.json。独立源码审查见 BAO_POST_DISPATCH_FACT_RETENTION_INDEPENDENT_REVIEW_ZH.md。

Rust、rustfmt、TLS 测试实际执行均为 0；原 workspace 必须继续执行 just fmt 和 just test -p codex-hepta-bao-adapter。当前本地没有 Rust/just，HeptaRuntime 连接返回 tunnel_client_not_seen；将候选推送到 draft PR，由原 CI 接续，未合并到 main。作者 MANIFEST_R0.json 的 git_apply=0 是作者交付时的历史范围；root 的后续实际检查单独记录。

## 适用范围

测试恢复是在同一进程中关闭原 AuthBus host 后重开同一存储，已交付 receipt 仍由调用者内存保留。跨进程保存 receipt、独立观察 decoder、有效科学符号、成功槽位 h 及 Cell 当前性都仍需原业务流程接线。Completed/Settled 仅表示原结算状态，不自动成为成功观察或模型收益。

固定原源码基点：d9510860b5238cfa7aab6b9f272104bfba8c4d4d。送审父提交 1f4b36e10492642234e8a1e828376612c6e3c65a 的两个源父 blob 已独立重新读取，身份相同；新增 sibling 文件不存在。
