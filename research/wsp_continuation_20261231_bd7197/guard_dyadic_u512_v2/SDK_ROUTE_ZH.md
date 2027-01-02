# 固定 329f API 与下一阶段接线

本包没有可派发 science request。它提供原生 author、字节 ABI 和严格域证明；源审、生成后的 Core 审查、实际环境及完整输入仍是独立门。

## 原生字节 ABI

固定 Hepta@329f2fa161091262ae6f24bff91256a66047e4f5 的 hepta/hia_native_byte_abi.py，blob 1c5e935b9544f824b1f589c36d34c8bf8a3aadce：_reference_normalize_exports 允许最多128个显式 borrowed-byte exports；每个参数范围上限1MiB，1至8个readbuf/mutbuf，返回u32，Core不能带 nominal exports。当前两入口均为readbuf+mutbuf，分别816/1024和1184/1024字节。

_reference_emit_wrapper 在进入Core之前检查extent、null、地址加法溢出、任一mutable范围的重叠；失败不触碰输入/输出。它打包ABI status与Core u32返回值。所有成功消费必须确认ABI status=0和Core status=0，不能仅截取低32位。真实指针必须由原缓冲器注册、分配、持有，数值检查不证明任意指针活性。

正式profile为 hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1。新workload对row入口指定max_buffer_bytes=1024，对budget入口指定1184。用现有默认直接后端的真实selector/环境；不能清空选中项、打开 installed selfhost_execution 或冒用已释放lease。

## 每组355，不可合成710

固定 hia_agent_contract.py 的 BUFFER_WORKLOAD_SCHEMA：cases最大512，foreign_buffer_exports最大128。每case独立指定function和arguments，因此两个入口可以在同一个355-case工作量中声明。按每表示354原保护行+1原父预算分两组，各355。

原 Session.evaluate(build,build) 对baseline/candidate各执行一次：两个subject若完整完成，4 compiler（每subject emit一次、encoding真实重编译一次）、4 VM batches与1420 VM case calls、4 native batches与1420 native case calls。warmup=0、repetitions=1。生成、独立边界fixture、任何后续lease读取不包含在这些数字里。本包没有调用这些接口。

## 正常 path artifact

复用原 qualification_phase.py 的 capture 方法：

1. 通过 Session.discovery/profile读取该新实例真实接口；profile refs不复制历史实例。
2. client.result("hia_artifact", session.arguments(context=False, artifact_profile=..., source={"kind":"path","path":固定绝对路径,"expected_sha256":冻结SHA,"max_bytes":冻结上限}))。
3. 对冻结Core与每组冻结workload执行该捕获，保持artifact_roots和普通source上限；不使用大于inline上限的source.text。
4. hia_context绑定实际compiler/target、workload artifact、artifact_bytes objective、原始预算。
5. hia_candidate change.kind=import,format=core-json,source=捕获Core artifact。
6. Session.verify(candidate)、emit、encoding、evaluate(build,build)；read实际measurement/cost/ELF。
7. 每INTENT/RETURN、失败前缀、实际provider/owner退出、所有缓冲SHA、输入前后身份均须保存。未知不能重试或写成0。

上面是按已读原源码列出的调用次序，不是已产生的receipts。当前生成Core为0、SDK/VM/native为0。

## 输出与权重路径

本核的输出为1024字节scratch，仅保护数学与原父预算报告。标准Session测量保留buffer SHA，不自动返回完整raw native输出。若未来权重owner要据此接纳，必须经真实注册buffer及有效lease读取实际输出，并核独占/不可变输入、来源、返回状态及当前任务身份；不能只用Python参考值当作已读native结果。

原field/parent/input容器只读；该核不修改稳定checkpoint，也不代替原parameter owner的stage/CAS/AlwaysRestore。原old24、原354行角色和符号、原RMS、F64消费者实际误差核、完整权重恢复均仍属于外层闭包。失败scratch可改变，非零Core返回必须整块丢弃。

## 来源

完整原作者、原Core、原qualification_phase及其SOURCE_BINDINGS随包原字保留。另保存此次逐字读过的四个官方文件，见SOURCE_BINDINGS.json。实际492编译源、198资源补充、原marker、运行时和GNU ld必须在新环境重新绑定；旧资格不能自动授权当前实例。
