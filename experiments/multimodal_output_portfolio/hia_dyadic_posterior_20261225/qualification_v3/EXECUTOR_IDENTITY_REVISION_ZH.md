# v3：单一请求身份与证据存储隔离

## 真实前置失败与修补范围

v1 的 Core、emit、encoding 与 independent lowering 已完成，但唯一 evaluate 返回
E_HIA_BUDGET；总 context 预算 180 秒未覆盖实际 MCP 多阶段往返。原件、未知费用和
未完成评价的状态不改。v2 请求总预算改为 600 秒，native 仍 30 秒，执行了新的
345 组 oracle 与 14 项 host 类型检查。它随后在 source 的本地工具前 guard 失败：
make_request 使用 v2，保持原字的 mcp_execute 却要求 v1。只读 discovery 完成一次，
没有 source 上传、context、candidate、emit、proof 或 evaluate 调用。

这不是 Bayes 算术失败，也不是服务资源拒绝。旧 guard 正确阻止了不一致身份。
先前 v2 静态检查分别核了新请求键和继承执行器，却漏了二者的实际组合；旧审查收据
保留，不能把现在的增补测试追溯写成当时已完成。PRIOR_V2_PRETOOL_FAILURE.json 是
原失败原字副本；RESOURCE_ONLY_AMENDMENT 两文件是 v1→v2 的历史预算说明，
其中 v2 前缀不是本轮运行指令。本轮以 PROTOCOL 和本修订合同为准。

## 一个版本值，两端同一来源

发布的 PROTOCOL.request_identity.prefix 是唯一活动版本值。builder 通过
identity_contract.expected_identity 读取它及同快照 CONTEXT_PROFILE 的 catalog。
executor 在验证 publication、source manifest 原 SHA、每个 source/prepared 成员后，
才从这个已验证快照读取同一函数的期望身份。实际 JavaScript guard 继续固定 11 个
stage/tool 映射，并逐项核 request key、catalog 与 tool；它没有通配工具入口。

prefix 必须是固定 ASCII grammar 且最长 stage 拼接后不超 192 字节。
对尾换行、非法 stage、错误 tool/catalog、旧版本 keys 的拒绝没有放宽。
调用前仍先 create-only 保存 intent/request/started 并 fsync；accepted/unknown 仅观察
原 key，发现 completed/rejected 后不可再调用；没有自动重试或 adoption。

原 functions store 只用 stage/index 会在不同资格中覆盖同名快捷键。本轮原件键明确为
prefix/source_manifest_sha256/stage/index。每个真实结果回传它的 response_store_key，
读取只用该键；旧 v1 stage 快捷键不是 v2 或 v3 的结果。每次入口先清空活动键指针，
若 guard 失败，不能把前次活动键误认为本次调用。

## 实际离线成对检查

identity_precheck 只构造合成 artifact references，绝不提交它们，也不伪造发布回执。
它调用真实 builder 的全部 11 个 stage，分别产生正确身份、旧 v1、旧 v2、错误 catalog、
错误 tool 五种输入，Python 检查 55 项；又抽取实际 executor 正在调用的纯 JS guard，
检查相同 55 项、20 个 namespace 项、11 个非法 protocol 身份。
原输入、逐项结果、JavaScript 原 stdout/stderr 和第一异常前缀先保存；timeout 前缀也保留。
这不是 mock HIA 执行，不运行 oracle/prepare/ELF/VM/solver，也不证明服务必会准入。

首次离线预检 2026-12-25T20:10:02Z 实际 exit 0、wall 0.402998288 秒。
完整结果在外置 identity_precheck_first_v1；原证据绑定实际被测源的 SHA。
此后只有本文与 source manifest 的元数据完成，不改变被测构造器/guard/协议/资源。

## 新 prepare 和后续实际执行

完整 Git 发布与新授权后，才做新源闭包下的一次 fresh prepare，实际再计 345/14。
它不是复用 v2，不是零成本，也不覆盖 v2 的付费准备。原数学/HIA/workload/oracle、
objective/cost、600 秒 context、30 秒 native、单 candidate、warmup 0、repetition 1
都未变化。所有阶段 keys 为 v3，新建空 references/calls/retained 目录。
正常 discovery/admission 仍必需；先看每项真实 claim 和 lowering 原证据，再提交评价。
额外诊断与完整批量归档在终态后进行。未知只观察原操作，首次拒绝保留，不自行换参重发。

本轮仍只声称整数有理 Bayes 原语的待执行资格；没有 HIA 浮点、全 400 物理、学习策略、
硬件加速或生产采用结论。服务实际 ledger 未给出的费用仍为未知。
