# Q13 固定后置传输适配 v1：source-only

唯一入口：

```
python -I -B <package>/source/split_workloads.py <ACTUAL_BINDING.json> <NEW_OUTPUT_DIR>
```

作者只做源/AST/身份封口，没有运行此入口，没有读取尚不存在的实际Q13结果。根先完成原一次资格及完整归档/normal准入，再填新的实际binding。模板中的null不予准入。源显式固定原97成员资格MF b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871；若该资格另版，必须另版适配，不冒用旧身份。

## 输入和语义

输入仅四份已经保存的文件：资格RESULT、外层RECEIPT、两份376-case workload，均要求实际绝对路径、完整bytes/SHA。RESULT/RECEIPT必须共同给出原成功763请求/返回、752类、8组、全档SHA/EOF/CRC，以及archive inventory中同一RESULT和两份workload身份。此适配不重新读取原大ZIP，不以receipt的存在替代根对正常作业和全档的独立准入。

每份workload原字先完整保存再核SHA；JSON用Python int解析，拒绝重复key、float、NaN/Infinity、bool冒充整数及范围外u64。必须是原生成器的完整canonical JSON，固定376cases、函数text_q13、六u64入参和一u64期望返回、warmup0/repetitions1。

原行按[0:188]/[188:376]固定拆分。每份实际JSON写入后完整回读，逐case结构相等、canonical case字节相等，并把两片重拼同原完整case列表比较。没有执行量化、Core、整数reference、argmax、模型、codec或HIA。原expected值逐整数复制，未计算或替换。

## 输出和失败

保留两个原workload、完整绑定、两个原控制文件、实际输入身份比较、四个新JSON、四份完整base64、每片CHECKS及RESULT/FILE_MANIFEST。每个新文件create-only、fsync后全字回读；检查结果先保存再判定。失败保留真实前缀，不自动改成94批、不重跑资格、不尝试另一个服务接口。只有完整本适配RESULT成功并经根准入后，四份输出才可交给HIA。

本包不是新的HIA权能或模型资格。四份188共752case与原两份376覆盖完全一致；zero new samples。若后续每批实际HIA执行一次，真实工具调用和实际return须由根另留，不写成本包已经发生。

## 固定资源

一个进程，CPU soft10/hard15秒，AS256MiB，wall30秒，单文件2MiB，总输出16MiB、最多64文件。输入每件最多2MiB。输出JSON每份必须不超过43141字节且65536字符；base64每份不超过57524字符。资源是上限，不是实测完成保证。无需任何非标准库依赖、网络、远端、GPU或目标文件。

源码可搬迁；数据源路径仅由实际binding指定。旧97成员资格包、原两个376文件和原HIA profile绝不修改。本源码尚未运行，未给任何实际binding填写成功字段。
