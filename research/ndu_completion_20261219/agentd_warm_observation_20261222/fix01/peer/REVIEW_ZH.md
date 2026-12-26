# Agentd observation FIX01 独立补审

## 结论

限定本次两 Python 差分、依赖身份和既有原审范围，F1 晚期输出 close 错误漏报已在源码层关闭，未发现新的确定阻断。没有执行候选、故障注入、宿主、H、HIA、编译器或 Git ref 操作。结果仍是 source-only；不声称现场观察或 warm 构建已通过。

最终源码 index：d647b0e6d288bf004433b4c79765b00c20c0f7b3，11664 B，SHA256 bdc4c6511c18e09b5e917ab18a60cfe08dbae7fff241552e861178173a8ef47a。
最终 MF：e2944d053c2ad04a265f876f5bfee3a3de0bf0c9，4098 B，SHA256 491d358467fd5ff977bc034226b4364189f2988132681840500ee21d2c0b99c8。
18 payload /115418 B；连 index、MF 共20对象/131180 B，全部首末全文同。
原 F1 报告与前身不变：独审 index d3f2f60fef53abaafd9d9ebe4327e30a346748fc；原 source index 4f877bf35b3966d31b3a0ecf8581314c0a5eee84 未执行。

## 差分与身份

两个执行源：
- observe_agentd.py ed67e7f5480399018c399fb8a31609960d8e8694，34044 B，SHA256 d087fcc49114cff02d483ddd25529f02a67e53af85e0fd6e3b808a304dd1abb9，564行。
- observe_io.py 5ac4e58a8302d461edabb4958f5219207481776a，11903 B，SHA256 9cd52c543183da1f318a1aa70b124cd444c090af0eba813b230dfab9b98f689d，317行。

FIX01_CORE.patch 0f48ec0041a7514868736be605e3daada9a78b48：5hunk +10/−2。它与 FIX01_ALL.patch 2db51deb9dd8751608ae59b01409882ddaa66444 的两源码投影逐字相同。
全 patch 九目标15hunk +70/−41，含七元数据目标；全部对原已读文件做无模糊、逐行和EOF完整保留的正反重构，均等于各自原件。46项本次静态身份/计数/差分检查成立，不是程序测试。

observe_process.py、OBSERVATION_PLAN.json、UNIT_OBSERVATION.template.json、BUDGET.json、SOURCE_BINDINGS.json 原字不变。原 failed H、原 RESULT/PREP/MF/receipt、source/cache门、/proc范围及所有数值帽均不改。

## F1 控制流补核

observe_io.put 入口记录 CLEANUP 长度；完成创建、写入、fsync、全部 close、完整读回、原字节相等并登记 OUTPUTS[name] 后，才核 CLEANUP 没有新增。此前若有输出 fd/目录 fd/读回 fd 的 close 异常，原 close 仍记录错误，但新增 guard 必定抛出 RuntimeError。把完整 pin 登记放在 guard 前，使失败报告能保留已经完成读回的真实文件前缀。

observe_agentd 在成功 stdout 之前另核 CLEANUP 全空。外层处理顺序是：
1. 已有 LAST_RESULT.first_error 优先；
2. 若当前异常确是两个显式 cleanup guard，取真实 CLEANUP[0]；
3. 其他先发的写入/读取/序列化等异常仍作为主错，cleanup 列表另存。
随后独立保存当前 late_error 和完整 retained_output_prefix，退出1。

手核以下源路径：
- 全部成功、无 cleanup：正常观察内容与原流程相同；
- 某次输出完整读回后仅 close 出错：新 guard 抛出，stdout/exit 不能成功；
- 写入或读回先抛错，同时 close 出错：原异常不被 close guard 替换，完整 cleanup 列表仍输出；
- 主体先有 first_error，之后输出又失败：原首错不被覆盖；
- RESULT 已完整落盘，后续 MF/收尾失败：旧 RESULT 原字保留，最终 H/stdout 是失败。不能单凭已写 RESULT.observation_complete=true 将该次 late failure 判为通过。

这些是静态控制流推论，没有注入系统调用错误。未知内核异常与未完成的输出仍必须以实际 H 收尾为准。原稿 F1 的负面记录不回改。

## 工作量与授权边界

五固定 native 文件现在64302 B，比旧63717 B增加585 B；ROOT 填 AUTH 和 UNIT packet 仍是另外两个输入。代码不增加读写路径、输出件数、进程采样或任何 compiler/Owner 调用；新增只是 cleanup 长度/空列表检查与失败 JSON 字段。observe_io 本身首读、源码核与末读会多118×3 B，entry双读多467×2 B，合计1288 B，仍在原4MiB新源/bootstrap保守预约内。原总完整成功读取上界1925385728 B、2GiB总帽、180/150/170秒、1GiB MemoryMax/CPU100、96MiB输出及所有calls帽不扩。

新 freeze cd87dce151062f4721f4754200989c818173b0ef，2710 B，SHA256 28850211d385484898dff4c057a67fd0d1107746393c5ff3cf9b3157673270ea，精确含四 payload。map、AUTH、request 均绑定该 SHA。AUTH.approved=false、source/failed-publication/MF/unit pins仍null；request AUTH SHA仍null；warm_compile_authorized 与 warm_permission 始终false。

使用同 source_v1/run_v1 路径的前提是 Root 已明确旧前身未部署/执行，新目录按原 create-only合同处理；不能覆盖已存在实际。Root 仍需填当前三工具 raw packet、时间、原MF与正常publication，并完成固定源完整物化和后续实际核收。

## 继承的限定审阅

原独审的26对象/5295061 B、91静态项及完整 original RESULT/receipt/PREP 读取仍按原 index引用，本次不重复运输大原件。本次只补20当前对象和差分；原只读/敏感信息边界、当前unit不等于无所有writer、target/tmp只有metadata、顺序free/headroom不是独占/原子/连续保证等限制全部保留。新的 warm runner 不由本报告自动放行。
