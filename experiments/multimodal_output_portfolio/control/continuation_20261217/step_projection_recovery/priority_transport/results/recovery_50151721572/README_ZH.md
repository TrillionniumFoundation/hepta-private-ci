# 原 priority 制品已恢复；集成夹具目录冲突已定位

原执行 run50141019854 / job154613164265 / attempt1 / source e226be5debb3fce0dff3cfe1c3c8c70bae51695f 的失败保持不变。
恢复执行 run50151721572 / job154650868988 / attempt1 / source0996ed27008d16693646f477a7155224e44ff1dd于2026-12-17 16:41:46至16:42纽约时间完成，所有step成功。
只进行了正常GitHub内部actions:read制品下载、严格文件与原36-source核对；科学、训练、模型与原gate重跑次数均0。

## 制品身份

- 原artifact17158357988：2794076B；SHA256 0b1c9674d422d015094729220d4905c05aab849d9c6224e15e07d0e4b520ceed。
- 新恢复artifact17166946516：5169321B；SHA256 681f6ed1d8b106df20ff1ab27e2420269c58f074d72f2721aa7c6d5cde62afd9。
- 新ZIP保留原ZIP、原文件和新恢复回执。此目录通过原恢复日志完整取回13个原成员，共21077B；根逐件核SHA256并重新建Git blob，全部与原身份相同。
- scope_gate/receipt.json在日志显示中被截断；完整14078B仍在恢复artifact内。它的截断显示只放recovered_evidence_display.json，绝不伪装成完整原JSON。原scope verification.json的9643B和launcher receipt的1977B已经完整恢复。
- 原integration_gate/verification.json不存在。这是原失败结果，不补造。

## 原失败的确切原因

原803B stderr指向verify_priority_integration.py的real_phase_checks第253行：
folder.mkdir()尝试创建同一临时root/success，但wrapper_checks此前已创建root/success。

这是两组测试夹具使用同名目录。不是科学模型输出差，也不是超时/OOM。原bounded gate用时0.31681919100003597秒，child user/system CPU为0.239873/0.034408秒，Linux峰值child RSS29780KiB；CPU5/6、AS256MiB、whole10秒和cleanup2秒未变。原step exit1，进程组已消失；它没有完成I1–I5结果发表，不能追认为五组通过。

计划的最小修复只给真实短进程测试目录加独立命名空间，保留原三个mode、128B日志限制、完整五组、CPU/AS/时间预算。另以新source、新执行身份验证受影响集成组；不重跑已经通过的scope组或旧T1–T8。

## 原scope检查实际通过

原scope fixture完成20项：5项正向、15项拒绝，NumPy2.4.6、CPython3.12.16。
完整verification与原launcher receipt相互吻合，scope bounded gate日志用时0.5619608959999596秒。
它验证合成元数据/制品接口，real_science_arrays_examined=false，scientific_source_executions=0；不计为真实媒体或自然质量实验。

## 证据链边界

根此次通过原恢复日志读取并验证上述13件。原archive全量核对和剩余完整文件的保管来自已固定源码的恢复job及其原回执；根没有另下载新恢复ZIP，也没有把日志的截断显示当全件。源代码、原负结果与原缺失保持。
