# Owner64 已保存结果的独立只读审阅

## 结论

**已保存记录支持本次 64 个固定合成接口控制全部满足原字面预期：20 个返回、44 个精确 SchemaError 拒绝，0 个意外异常、0 个 mismatch。** 这闭合的是已冻结研究 schema 的有限执行检查，不是生产 owner 发布、真实 CAS、跨主机线性化或授权认证。

本审阅没有重新调用 validate_bundle / validate_inference / validate_transition，没有 compile/import 待测模块，没有重跑资格、模型、云或真实 owner。只读取原结果和静态源码，解析 JSON、核原字节 SHA，并对已保存字段作独立比较。Root 的原实际与本次只读复核分别计数。

准备树为 9a4c40ad24519776977e54f75dc66dba9e9d9215。原 freeze 为 cc4b1c86576df684fe52e89022d197f405208119fbd650e6ea59fde6c6f75d61。只读文件位于 /workspace/scratch/9712401570d1/pft_owner_qualification_v1/。

## 1. 原件身份与完整性

| 原件 | bytes | SHA256 |
|---|---:|---|
| actual_v1/stdout.json | 71950 | c2d3ac417299f6d5a9a8597785025014cebeb4fe1dda7c6b1dfe4f4fe035699a |
| actual_v1/OUTER_RESULT_V1.json | 3868 | 0967eab9d5df3cfd75467c15f24c6a22f8b1070b81545fba1b01a72f98bbb513 |
| actual_v1/STARTED_V1.json | 1623 | 51958e30c7cd45fc60f3186ccd276798e9cc6cfa06d679de573bfc61d6350ff2 |
| actual_v1/stderr.bin | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| RUN_ONCE_V1.py | 5610 | e5de454a9df3c32880520b34e518cac0d692af2362d01b07142ba8c2646af521 |
| ROOT_ADMISSION_V1.json | 2665 | 5c4149573e30892fd1d8ba484626b2a65093efdf6d01ceb34d7b2545406e587c |

完整 8 源身份均与原准备件相同。独立核对本地源、child source_pre/source_post、child freeze/freeze_post、outer source_pre/source_post，以及 STARTED 的准入源清单，未发现改动。fixture 仍是 253261 B / 0173db2788df62c9bc43d69612e11ad637bd9a919eb65e92cbe243184686e8ad，原 core 为 20534 B / 9e0cf74a6fb1a800cc4612acc250328ac171b9c177cb19d6e04b7f213b38e149。准备文件的 SOURCE_ONLY 标签保留其历史身份；没有把旧文件改写成结果回执。

61 份 literal 文档分别按原 ASCII 字节重新计算元数据 SHA，与 stdout.document_identities 全部相同。64 条记录的 index/name/API、完整返回对象或错误类型及 message、输入前后 bytes/SHA、clock 前后 SHA 均与原 literal fixture 一一对应。比较没有调用待测函数，也未从待测函数重新生成 expected。

I/O 记录 16 attempted/returned/completed、628550 B，恰等于原 8 源（包含 freeze）的完整字节总量乘 2。stdout 完整 64 records、report_complete、record_capture_complete、all_planned_calls_completed 与 source_post_complete 均为 true；errors 为空。outer 记录的 stdout/stderr 长度和 SHA 与本次读取原件一致。

## 2. 全部有限控制的结果

| API | 次数 | 返回 | 预期拒绝 |
|---|---:|---:|---:|
| validate_bundle | 31 | 13 | 18 |
| validate_inference | 19 | 5 | 14 |
| validate_transition | 14 | 2 | 12 |
| 合计 | 64 | 20 | 44 |

完整逐条对照见 RECORD_COMPARISON_V1.json，未仅采用 stdout 内的 passed 布尔值。

1. 三个基础 generation/bundle 声明及第 64 项原始读者声明均返回正确、固定 bundle identity。第 64 项证明本次纯输入声明未被前序调用改写，不证明生产并发读者的线性化。
2. 全部 12 个 artifact role 被覆盖。非固定角色变更形成不同 bundle identity；它们在 schema 上允许成为新声明，并不等于实际 payload 已加载或获得发布权限。三个冻结 gate/body/patch 身份变更被 FROZEN_GATE_OR_PATCH 拒绝。缺失 role、部分 patch、bool generation、错误 Q24/F32 词表合同、额外字段及相同 witness owner 依各自精确错误码拒绝。
3. duplicate key、float/NaN、负整数、raw bytes、深度/节点数、u64 溢出、非 ASCII 字符、bool clock 的拒绝结果与原声明逐条一致，不能只以“抛了某个异常”替代目标错误。
4. dispatch 仅返回建议计划；pending、既有 observation、过期、lease owner/fence/generation、durable intent/scope/time 不符均拒绝。unavailable/unknown/succeeded/failed 四种 readback 返回对象都保留 original_request_only=true、may_redispatch=false、executed=false。unknown 不会在本接口中成为新任务。
5. 正常 publication 与 rollback 都只返回 publication_plan，mutation_performed=false。陈旧 snapshot、pending、未递增 fence、permit/witness/Outcome 绑定错误被拒绝。rollback 需要 retained payload 证据且建立新 generation，不能复用旧 generation 或把另一 payload 冒充回滚目标。
6. 全部 20 个返回对象的 payload_bytes_verified、authority_verified、durability_verified、native_output_verified、dispatch_authorized、publication_authorized、production_adoption 都是 false。没有伪造真实 owner、Outcome、授权或成本回执。

## 3. 终态、预算和成本

完整阅读了 Root 新 RUN_ONCE_V1.py：create-only 输出目录及 STARTED 留存之后，只有一次 os.fork；子进程 setsid、nice15、设置外层 CPU9/10s、AS192MiB、FSIZE131072 等门，然后以同解释器 -I -B exec 已冻结 harness。harness 自己将 CPU 收紧到5/8s、AS128MiB，单 CPU affinity，18s alarm。父进程原 pid 的 wait4 终态是完整 child 成本来源；此次未触发 timeout/kill 分支。

原 OUTER_RESULT 明确 terminal_reaped=true、exit_code=0、timed_out=false、retry_dispatched=false，child PID 为 5，stderr 为空。实际成本：

| 量 | 原回执值 | 作用域 |
|---|---:|---|
| child user CPU | 0.265912 s | wait4 |
| child system CPU | 0.015735 s | wait4 |
| child total CPU | 0.281647 s | 两者之和 |
| child peak RSS | 12912 KiB | Linux wait4 ru_maxrss |
| fork 至 reap wall | 0.3008386129995415 s | 父监督观察区间 |
| outer wall prefix | 0.3271525680002014 s | 最终 receipt 序列化前 |

完整 child CPU/RSS 包含 imports、limits、64 calls、后置检查、最终 JSON 与 stdout。它不包含父级 staging/传输；whole_workflow_cost_complete=false 正确。child 自报 observed_prefix_cpu_seconds=0.15593025700000002 只覆盖其 main 内的有限区间，不能替代 wait4 完整 CPU；其 getrusage 累计字段也不能再与 elapsed CPU 相加。whole_process_cost=null 的 child JSON 与另存 outer 完整 child 成本并不冲突。

本次输出 71950 B 低于131072 B，记录没有走超限摘要分支。此 peer 核的是已经观测到的正常 reaped 路径及保存结果，不冒称对 outer 所有可能异常/资源故障分支另做过故障资格。

## 4. 可接纳结论及未闭合事项

可以接纳：固定版纯 schema 在这 64 个合成入口上按原预期工作，所有原输入与 source 身份未变，完整记录和单 child 终态成本可核。

不可以接纳：真实 production owner/CAS/跨主机 durable publication 已完成；本包认证了 synthetic lease/witness/Outcome 的真实性；研究通过等于模型质量或 LLM native 的通过。原实际零模型、零云、零真实 owner、零真实 mutation，与源码/记录中的明确 false 范围一致。后续真实接入仍须由既有生产 owner 与授权接口完成，本次没有绕过它们。

本报告与身份、逐条元数据对照保存到独立未引用 public tree；原 source/fixture/actual 内容不修改，不新增任何资格执行。
