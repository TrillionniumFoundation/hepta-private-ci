# HIA renderer finite12：单次有限执行协议 V2

当前状态为 SOURCE_ONLY_PENDING_ROOT_V2_DELTA_REVIEW。当前作者实际计数：
AST/import/fixture/oracle/candidate/compile/VM/native/model/provider/ref-write 全为 0。
唯一实际执行者为 Runtime；本包不含新的 runner、进程监管器或 provider 客户端。

## A. 准入前绑定

绑定完整候选 13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc（45024 B，
SHA256 8b7dc8c5647f6c8e45099a73ed574ad0cda301de48d7fa6513d2dd9f4951339a），
合同 2fb658cad9fa74d419a73181dffd81acef7f0ddd、ROOT cb8ec6f979c2ffda7cea892a350311e7052b704b。
候选头是 hia-asm.v1 / hepta.hia.program.v9；禁止翻译成其他候选、修改或迁移。
完整 parent18 与 V1/R1 历史原字节保留。四新 Python 模块按完整 SHA/Git 固定，
materialized source 目录是唯一新增 import root；实际 module.__file__、源前/后身份
由 Runtime 原有收取流程记录。只用 stdlib，不导入 HIA、旧 renderer、Torch 或模型。

实际 installed catalog/implementation/compiler/target/backend/lowering/validation/artifact
profile 全由已获授权的 Runtime 观测绑定，不用仓库源码 SHA 冒充安装身份。
当前已知 selected_profile_permits_target_execution=true；checked_release.available=false、
whole_native_delivery_qualified=false，buffer 独立 refinement unsupported。
严格 release 缺项不自动禁止普通有限验证；若实际选定 profile 拒绝，则原样停止，
不修改 owner 配置、不要求 unsupported proof、不以裸 native 调用绕过服务。

## B. 一次准备与原件

从本轮第一实际数据准备前建立统一单调时钟 T0。
source/renderer_workload_preparation.py:prepare 的 checkpoint 绑定同一绝对截止，
retain 由 Runtime 既有 create-only 原件 writer 提供；无假 writer/no-op/mock。
一份 fresh caller partial、一份 oracle work 从第一案累计到第十二案，不能清账。
固定顺序为 renderer_fixed_cases.NAMES；不得增案、重选或更换随机种子。
完整 52 文件和 PREPARATION 的真实计数/SHA 先落到不可变原件，
其中 expected_observation 与全 expected bytes 在 evaluate 前冻结；
再生成允许的 HIA artifact。预期数据尚未物化前，binding 明确 unresolved，
不能填入声称已计算的 SHA。

每案 input.bin、initial_output.bin、expected_output.bin、ORACLE.json 原件全保留；
prefix/异常/retention failure 也保留。准备失败后不导入/编译/运行候选，
不重新调用 prepare 去补齐丢失原件。末 deadline 失败不能接受看似完整的数据。

## C. 既有服务的最小顺序

通过现有 hia_artifact 保留四项：候选原文本、完整 WORKLOAD、OBJECTIVE、COST_POLICY。
候选原文本 45024 B 可在允许的 UTF-8 门内；完整 workload 超过 inline 65536 字符门，
必须沿实际 artifact_profile 允许的路径捕获，expected_sha256 与 max_bytes 精确绑定。
本包不猜 host/路径，不增加权限、不把大 workload 塞入 inline 字段或截断。
Runtime 若没有受支持的路径入口须明确阻断，不换私有目录、payload 或权限。

随后 context 一次（baseline_program=null，所有 profile 精确绑定）；
candidate 一次，change.kind=import、format=hia-asm.v1、原 source；
verify 一次，subject.kind=core、claims=[core_admission]；
emit 一次，原 canonical lowering、output_kind=shared；
evaluate 一次，同一个已保留 artifact 同时作为 baseline_artifact/candidate_artifact，
引用同一 build_receipt、已绑定 core-admission receipt。没有第二次 compile 或 evaluate。

完整计划的改变型调用为四 artifact + context + candidate + verify + emit + evaluate，
共 9 次；provider 自身异步作业/原件分页读取另如实记账。
该数量不是原生 helper 的调用总数：24 次 native 专指 dr_render；
编译器/序列化器/安装 owner 的内部原生工作仍属于实际成本，不能删除。

## D. 共同预算与不重试

总体原件闭合截止 T0+600000ms；科学/context 截止至多 T0+540000ms，
最后 60000ms 是原件收取保留空间，不允许再生成候选或补跑案例。
context.max_total_wall_ms 取创建当刻到固定科学截止的正整数剩余值，
不可每次重新给 540000/600000；创建时若无正剩余即停止。
max_native_wall_ms=min(60000,当刻科学剩余毫秒)，且原服务按 baseline/candidate 共用
execution_budget 累计，不能两边各领取新 60000。
max_memory_bytes="536870912"；max_candidates=1；max_model_tokens=0。
原 reference 每 case max_steps=10000000、heap=16777216、depth=256 原样。
这些是有限预算而非运行必在其内完成的预测。

before/after wall/CPU、原上下文/构建/执行账全部保留。
COST_POLICY.external_costs 全 null，external_costs_complete=false；
作者/模型/先前发现成本未知，不写成 0。expected_invocations="0" 只指无计划未来采用。
对 accepted/unknown 仅观察原 host/job/request；不新 key、换 route 或重新提交科学。
任何超时/失败不退款、不重置计数，不用通过一次后再跑“更快”一次。

## E. 实际验收与交付范围

完全执行时，expected status 序列为八个 0 后 11、11、10、10；
完整参考为 baseline12 + candidate12，完整 native 同样 12+12；
每边 warmup=0、repetitions=1，measured_calls=12，累计 native measured_calls=24。
不能用预定数覆盖实际中断前缀。独立 Python oracle 的 12 次也单列计费。
HIA workload 不含可选 expected，独立预期在 PREPARATION/ORACLE 原件。
保存全部服务结果后调用 renderer_result_check.check_retained 一次（纯只读），
所有 12 个 VM/native 观测分别匹配其 values 和两个完整 buffer 摘要；
readbuf 不变、ABI 拒绝不能当 Core 成功。正常 8 案 count=n/commit=1 的检查
由 expected 全缓冲绑定；拒绝 4 案明确以原 initial 全缓冲为 expected。

保留完整 context、source/canonical Core、candidate诊断、verification、build、
原 native image、measurements（含 reference_runs/native_runs）、evaluation receipt、
full_cost_ledger、原异步操作身份/错误，以及源前/后身份和统一时钟事实。
普通服务原件中实际缓冲以长度/SHA 观测；完整 expected bytes 已另保留。
不把“已保存 expected”改写为“已取得 native 全部原字节”。
在已有工具只给摘要的地方照原范围报告，不为捕获再补一次裸 native 调用。

Objective 为 artifact_bytes / allow_unchanged=true / min_improvement_ratio=0 /
required_claims=[core_admission] / require_net_benefit=false。
同 artifact 大小严格相同；正确且完整时预期服务 outcome=unchanged。
这不是一次优化比赛，不根据 latency 挑结果；仍记录全部真实 latency 和成本。
planned_workload_complete、report_complete、termination_confirmed、双标签全部事实、
独立预期匹配、统一末期限与实际原件完整性全通过后才标有限 PASS。
没有全域机器精化、模型校准、bank/owner 接线、收益或 adopt 结论。

固定 data 准备为 52 件，64 件/4MiB 硬门。实际 service 原件收取单独给有限
64MiB/256 件总帽（其中 data/source 计入），单件依既有原件能力不超过 8MiB。
该帽只限制收取，不声称任意异常诊断必能装下；超限保留现有完整原件/服务引用、
原失败和确切缺件清单，不删诊断或缩小 scientific cases 后宣布完整。
server retained identity 不是已成功转存到 Library/Git 的替代证明。
使用 Runtime 已有 Git/Library 原件流；没有新增 ZIP decoder/runner/publication 器。

## F. 公开源码依据与安装边界

服务：Hepta@1865c09114f039395a7e6f9060cb10e9e8dfb91a，
hia_agent_service.py bc5ff81a47e0b10070f3712941a15d4ff9af8d57，
_context/_hia_context、_required_claims、_hia_evaluate 相关原文已读。
重点：_hia_evaluate 3461 两个 reference 标签；3510 两个 native 标签；
3488 起独立 expected 比对；3518 累计 native budget；3587/3588 保留两边原报告。
buffer schema 来自 hia_agent_contract.py 2a08a206f6e7e6f8b4104e85c75e7d7b5e2688cb；
reference adapter 8c1074a9437d4343f0d00c36b8dc3c24c68ce2a0；
runner 20d6e54eb9ea582db31fbc13aea95f14abddf85b。
源仓 catalog 98504daeb14de9c560091bc0f024bf35867995d0 只用于静态字段依据，
不是当前 installed catalog 身份。不得因此绕过实际工具/profile 检查。

## G. 已定位的提前拒绝留存缺口

bc5ff81… L3488–3492 的内嵌 case.expected 不匹配会直接 reject，reference_runs
直到 L3588 才进入 measurements；_error L1182–1203 不附带该局部数组。
因此本包使用原 schema 允许的 optional-expected 缺省，不改服务代码、准入或预算。
服务按原规则比较两边 reference/native 并保存报告；独立检查发生在这些原件留存后。
即使独立 checker 发现错误，原报告和完整 expected 仍在，不重跑科学。
此接法仅避开这个已定位分支，不保证服务任意内部异常都已完整保存所有局部变量。
若服务异常没有返回完整 observations，留存实际错误/身份/成本，报告缺失范围，
不能宣称完整有限资格通过，也不能据缺失断言调用没有副作用。

## H. V2 首错和末期限修订

本版活动四源码generation为 0a6cfcb63fc9a0b3111e1df8b00d4db82a12bf9a4f99dcadb85294d51198835c，具体bytes/SHA/Git列于RUNTIME_BINDING_TEMPLATE_V2.json。
只用source/作为新import root；候选HIA原文本与全部V1原件保存于history_v1/，不将旧source加入sys.path。
V1准备器R1与独审完整保留。V2的准备器先保存原primary/tb，再分别尝试失败时间诊断。
secondary记录失败只置lost（仍失败则保留诊断缺口），不能覆盖原primary。
成功的wall/cpu只称before_final_checkpoint；唯一原最终checkpoint正常返回后才置completed。
没有新数值案例、参考、测试、fault injection、runner或服务调用。原prepare数据schema与独立checker均不变。
