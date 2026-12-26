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
