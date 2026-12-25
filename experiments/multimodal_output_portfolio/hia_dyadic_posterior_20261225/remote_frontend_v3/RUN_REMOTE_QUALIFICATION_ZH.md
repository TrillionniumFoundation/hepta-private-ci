# 远端文件与进程前端：执行合同

本目录是独立的 controller/environment 修订。本绑定的科学 v4 固定 commit 53ff686b7077bcffc27117cebc9b6c1ba5902630、source manifest 4deb41e9de606383216cbf1cb4747663b16d2986e11df728529dd14828af77d3。原 mcp_execute.mjs 的 8277 字节、SHA 8cac32d6c8a597e442841719a7d9eef04ec9ac23344cb3ec935ed4bd6817ecf8 不修改。此前 v1 的预算拒绝、v2 的工具前拒绝和 v3 的55+55身份预检均保留。

## 改动范围

原模块仍作为完整字符串交给 AsyncFunction。新的 tools 兼容对象仅转换三个 exec_command：admission、bookkeeping、save。适配器从原模块提取三个 Python body，要求原 shellQuote 字符串可逐字往返，按原顺序、参数数量、配置和输出预算匹配；实际正常调用 h_process_start，以显式 /usr/bin/python3、-I、-c 和原参数执行。不存在任意 shell 或替代科学后端。

原模块内的 HIA tool name 和完整 arguments 必须等于实际 admission 返回的 request，正常转交真实工具。raw CallToolResult 原样返回。模块仍执行自身的 stage/tool/key/catalog 检查，来源只取其已验证科学 PROTOCOL；适配器不重建或改写 HIA 请求。

唯一 exit 环境修订是局部 sentinel：原模块调用 exit 时先中止该模块，适配器 finally 保存原 journal，再调用真实 functions exit，结束当前 cell。原模块源码不变，但这确实是新执行环境，不能描述为旧本地前端已经执行。一个 functions cell 仅运行一次本适配器，不在其返回后隐式推进下一科学阶段。

## 唯一纯 I/O 资格

完整新源先发布并取得实际 Git receipt。先运行 transport_precheck.mjs 的56个纯接口案例：同一已发布适配器中提取的 parser、page、terminal、successor 和 deferred-exit guard。它只处理明确的接口夹具，0进程、0科学调用；旧55+55不能代替这次资格。第一次结果无论通过或失败都保存，不自动重跑。

之后只启动一个正常 operator I/O job，固定请求为：

    executable: /usr/bin/python3
    args: [-B, remote_io_qualification.py,
           --root, ABSENT_OWNED_ROOT,
           --source, EXACT_SCIENTIFIC_SOURCE,
           --publication, ACTUAL_SCIENTIFIC_RECEIPT,
           --adapter-source, EXACT_ADAPTER_SOURCE,
           --adapter-publication, ACTUAL_ADAPTER_RECEIPT]
    env: {PYTHONDONTWRITEBYTECODE: "1"}
    timeout_seconds: 30
    idempotency_key: ndu-post16-io-ADAPTER_MANIFEST_SHA256

host、cwd 和绝对路径在私有配置中固定并保存。脚本核对两份真实 publication、两份 manifest 的每个成员与字节；不 import 科学源码。它创建缺席的独立 root，以及 adapter/control/requests/references/retained/calls/io_gate 子目录，prepared 仍不存在。

stdout 为含6000个欧元字符的 JSON，stderr 为5000个“雪”字与换行。这是明确的 Unicode、多页、跨 UTF-8 字符边界的传输夹具。磁盘保存 expected.bin、OUTPUT_MANIFEST 和真实 ENVIRONMENT。它们不是 PREPARATION，也不代表345个后验样本已经执行。

readback 模块提取实际适配器的同一 guard/collector，只读取这一个实际 job。每个 stream 独立 cursor，使用 bytes_hex 保留原字节，不能依赖可能被分开的 text。要求原 job、成功状态、exit0、未取消/超时、完整 durable/synced、无日志错误和截断；逐字节对照完整 binary_read 原件，并将其 SHA/bytes 与磁盘 manifest 对齐。Python version/platform 来自这个实际 immutable probe 的观测；resolved executable 另外通过正常 file_info 校验全文件 SHA。没有伪造环境锁或额外 Python 版本进程。

纯I/O成功后写真实 IO gate RESULT，绑定 host/root/science/adapter/job、56例预检和原件身份。它仅准许控制面文件适配；科学执行仍遵循下节授权。原输入输出、全部状态/页、额外控制成本和失败前缀保留。第一次 I/O 失败或 unknown 不自动启动第二个 job。

## 配置与来源

remote_host_adapter.mjs 读取以下 actual stores：

- hia_posterior_execution：原模块的 published_commit/source_manifest_sha256、stage、submit/observe、request_path/request_sha256、prepared_directory、execution_directory 与真实首次授权。
- hia_remote_host_adapter：已发布 adapter commit/manifest、授权 host/root、唯一 invocation、operation、实际 IO gate SHA，以及需要时精确 predecessor_invocation、continuation_kind、authorized_recovery_continuation。
- hia_remote_original_executor_read：正常 binary_read 获得的原8277字节回执。
- hia_remote_io_gate_read：真实 I/O RESULT 的完整 binary_read 回执；不得手写 passed 对象代替。

科学路径固定为 root/prepared、root/calls、root/requests/STAGE.json。所有原配置字段除获准的 submit/observe 外，在同一阶段后继中必须不变。host、kernel、私有绝对路径与完整控制回执只留私有原件，公共衍生结果明确匿名改写范围。

## 未知操作与合法后继

每个阶段另有 stage ledger；它将 adapter/science/stage 与当前 active invocation 绑定。每个 I/O phase 在发送前保存完整 request 和稳定 idempotency key，收到 job 后只跟踪原 id。record 与 raw journal 在解析前保存。

recover_io 只对 active 原 invocation 的指定 phase 执行 status/wait/read，不调用 process_start，也不恢复旧 AsyncFunction，更不调用 HIA。缺失 job 时先通过正常 durable API 查原请求；不能猜 job、补造命令或换 key 启动。非零、未决、截断、超 cap、身份错误的前缀不产生成功后继。

恢复之后不会自动继续。需要新前端 invocation 时，它必须显式指向 ledger 的原 active predecessor，匹配 successorPlan，且 continue_after_recovery 需要明确授权：

1. 原 submit 停在 admission 后、未创建 bookkeeping，原 job 已完整成功：可重做同一只读 admission，再首次创建 intent；这是额外真实控制面工作，不是零成本复用。
2. 原 observe 停在 admission 后：后继仍为 observe，不能降回 submit。
3. 原 bookkeeping 已成功、HIA 尚未尝试：沿原 request key/arguments 进入原模块 observe 路线，原 bookkeeping 记录新的 observation index，不重建 submit 目录。
4. 原 HIA 尝试中断、没有已知返回：只有原 I/O 均明确完整成功后，才能明确授权沿原服务 key 做 observe。原尝试的实际效果和费用仍待原服务核定，不宣称0执行。
5. 已知实际 HIA 返回、保存尚未确定：先仅恢复原 save；如果没有 save job，不通过重发 HIA 修复存储。
6. 已保存非终态响应：正常原 key 的 observe 可继续；若经过恢复则需要显式恢复后继。已保存 completed/rejected 响应禁止再 dispatch，只回收 artifact/证据。

新 observation 是原合同既有的幂等观察，不是换一个科学 key。每次新前端 invocation、重复的只读 admission、bookkeeping observation 都单独计数并保留。上述机制不能用于对明确失败的源代码或资源合同做隐式重试。

局部 exit 保证执行 journal finally；journal 发布拒绝/unknown 的完整请求、原文与响应留 store。只能读取同目标确认状态并保全原件，不能再次运行科学模块来补日志。写入前缀和 journal 自身发布结果分别保存，避免把自引用文件 SHA 当成完整自包含日志。

## fresh prepare 与实际 HIA

只有实际 I/O 门通过且 root 继续授权后，才能在同一已观察环境运行未改 prepare_qualification.py。新 prepared 必须缺席；传真实科学 publication，完整再算345个固定域案例及14个 host type 拒绝夹具。它们是新源闭包所需的新工作量，不能称作复用旧v2/v3或零成本。v1/v2/v3原件不覆盖。

之后按原 make_request.py 生成各阶段新请求文件，references 初始为空。原11阶段采用新科学PROTOCOL的全v4 keys；catalog、工具、proof claims、objective、cost、workload合同保持，实际新ELF由本次正常emit返回。检查真实 core/encoding/lowering 原证据后，再进入唯一固定 evaluate；完整批量归档留到终态，避免无关控制面读取耗尽 context。

HIA本v4预算为 context1200000ms、native30000ms、256MiB、1candidate、345 unique inputs、无warmup、1次repeat。baseline 与 candidate 各345 native和345 VM，预定总690+690。不能拿 host Fraction 解码充作 HIA 浮点执行，不能把 proof PASS 替换为实际数值评价。

新的 I/O job 每个30秒、每stream128KiB、4096B页、最多64页；最多8次原job的3秒wait。这些限制不会延长服务 context。先记录真实I/O资格的控制耗时；若证据表明不足以覆盖正常交互，须另作明确资源版本，不能在本pin擅增预算。HIA首次拒绝与unknown按原协议保留，不自动第二个candidate/evaluate。

## readback接口与交付

remote_io_readback.mjs 需要 actual start request/response，adapter与validator/body的完整正常 binary_read回执，实际56例预检结果以及完整已发布身份。remote_io_readback_body.mjs 只能从其已绑定SHA的正常读取获取，不能直接注入任意替换body。IO gate validator由独立代理供稿，当前版本的运行时说明收窄为本次真实probe观测与独立可执行文件SHA，不声称额外版本实验。

本目录还记录旧未执行draft的SHA及静态修订原因；新SOURCE_MANIFEST绑定当前完整源。所有执行原件、归档与公开派生JSON都另存，不回写这些冻结源。测试、实际 I/O、科学 prepare、MCP、native/VM、终态只读校验分别计数；未返回的实际成本维持null/unknown。

当前新绑定候选尚未运行56例、I/O probe、fresh prepare或任何新HIA调用。JS只有语法构造检查，Python未在离线本地编译；这不是已通过的执行门。

I/O readback 的 readback_observation 首次为0；只有此前明确的传输unknown或非终态原job，才能明确授权同job的后续只读observation。每次READBACK原件分别create-only保存。已校验gate但发布unknown时，只恢复原存储；实际字节/身份不符的已知失败不重跑。readback还核自身使用的adapter/validator/body SHA属于同一真实adapter manifest。

## 第2版：进程完成与逻辑准入分别保留

原94e0完整候选及40例计划从未执行，原字保留。根代理静态审查发现：远端进程已完整exit0之后，admission的JSON解析或bookkeeping的root/index校验仍可能失败；此前该错误只在journal中，而successorPlan只看进程记录，存在错误放行新controller的路线。本版不给原候选追写通过，也不把源审问题写成远端科学失败。

新的execution_state含known_failure、pending_io与逐phase_validation。同步command/source/tool/arguments和实际完整stdout的JSON/identity失败在抛出前持久化；第一个known_failure永不覆盖、清除或因后来成功读回而恢复。admission再使用从原8277字节提取的同一checkedRequestIdentity，不复制其实现；bookkeeping只接受当前root/calls/stage和0..99整数index，save只接受原脚本的saved=true。非零进程退出也留下已知失败，同时仍把原结果返回原模块，使其既有exit语义保持。实际HIA异常仍由原模块保留unknown响应，不由本修订变成虚假的确定失败。

未知tool传输、未确认终态或未完整发布只保留pending_io；recover_io只能观察原job。原job明确完成后，使用同一checkedExecOutput重新作逻辑准入，并记录这些真实控制面读回。只有所有既有phase均accepted、pending_io为null且known_failure为null，才进入既定successorPlan。已知失败可继续只读取回原件，但没有后继dispatch许可。实际完整log的job/page/cursor/cap、terminal或UTF8不一致也保留为已知collector失败；未完成publication不据此猜测科学效果。

纯预检在旧40定义上增加16个固定案例：3类合法output；6个JSON/tool/bookkeeping/save反例；完整exit0仍受永久失败阻断；3个未逻辑准入phase拒绝；unknown不误标逻辑失败；同一原job已确认并通过同一guard后的合法延续；第一个失败不可覆盖。计划56例仍为0执行。发布后才进行一次新预检和唯一真实I/O门，不隐式重跑任何先前科学。

## 第3版：仅绑定已发布v4科学闭包

本修订原样保留228de控制状态机、纯guard、collector、logical失败、unknown后继、INTENT和原8277B模块；只替换代码内科学commit/manifest、纯预检fixture prefix及与实际科学manifest一致的成员数41→44。新科学源53ff686b/4deb请求context1200000ms，native30s、345矩阵/256MiB/1候选不变。旧228de的56纯预检和真实I/O是旧身份的真实记录，不移作新门。新绑定发布后按一次66+66科学身份预检、一次56接口预检、唯一实际I/O依次门控，全部PASS才fresh345/14；失败原件保留不自动重跑。旧v3预算拒绝母档802a46完整保留。
