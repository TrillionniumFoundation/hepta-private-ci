# 正式 wire 的后续收口

本附注补在初步 query/source 分析之后，不改初步记录。

根已保存完整工具目录 `CATALOG.complete.json`，451,950 B，SHA `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。本审阅独立核其全字 SHA、完整 JSON 可解析和字段字符串计数，并全文读 `hia_verify`、`hia_emit` 的说明及 inputSchema；其它工具 schema 只作整档身份保存，未冒称逐条语义审阅。

`final_refinement_strategy` 与 `terminal_partition` 两字符串在整档出现次数均为零。`hia_verify` 顶层和 `subject.kind=native_artifact` 都是 `additionalProperties=false`；native subject 只接 kind/backend_profile/native_artifact/build_receipt。完整 17,930 B 的当前 manifest 也仅声明原 `hia-validation_scalar_calls-v1`，原 SHA a5e07e3b…，没有另外暴露可选终态分区合同。

因此，本轮不把检查器内部已有 `terminal-cross-product.v1` 称为现有可合法切换的服务入口。根已明确不启用该内部策略。即便其数学拆分保持全部义务，也必须另有正式路由、profile/receipt 和 replay/evaluation 消费批准；不得给现有请求添未声明字段，不得手改服务配置或自行用 SDK/local checker 替代。

当前实际可交给根审阅的表示候选是独立 affine V3：源层先做两套完整 affine，再 select。这不需要扩展 wire、profile、假设或 timeout。它仍需新正式 Core/native/proof，当前只记录 SOURCE_ONLY。

工具目录承认 `hia_emit.codegen.kind=agent_plan`，要求 plan_profile、plan artifact 和 verification_receipt；它也没有在工具 inputSchema 内列具体 select/CMOV 选择。已部署 x64 decoder 接受并建模 register CMOVNE，仅能说明检查器词义范围，不能推出当前 machine plan 允许请求它。`machine_plan_guide` 和 `plan_schema` 的真实 locator/SHA 已在 MISSING_CONTRACTS.json，未取到正文时不创造 `select_strategy` 等参数。

sum 的原第五查询尚待完整原字。sum 当前 UNKNOWN 和零 evaluate 不改；在读到其具体表达式前，不推荐再拆分 workload 或自动生成第三份 sum 表示。
