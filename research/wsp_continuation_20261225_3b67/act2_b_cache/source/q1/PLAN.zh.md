# B-only 准备与唯一执行顺序

本文件属于冻结准备材料。当前 capture/native 科学调用均为0。完整源码/协议先交根代理静审；未获该冻结版本执行批准，不运行两入口。

## 文件和准备状态

CAPTURE.py 捕获原 eager class 实际72行base/A/B/head；COMMON.py执行来源和实际cgroup门；BIND_CAPTURE.py核原durable终态并create-only生成CAPTURE_BINDING.json；BUILD_B2.py为纯文本emitter；REFERENCE_B2.py只定义参考；QUALIFY_B2.py严格依赖捕获成功执行222例及绑定质量门。

reference保存原RN源码/参考/emitter/证明与原q2 coordinator，后者只复用package_identity而不调用main。PROOF_AND_SCOPE、PROTOCOL、FREEZE给出本轮范围及完整源身份。

preparation_history保留未执行step1终态文件名/字段草稿及参考计数改动，不属于最终执行源集合，也不是科学失败。前序真实RN q1与semantic q1失败均另存，未被修改。

当前没有capture_q1、CAPTURE_BINDING.json、native_q1或新native binary。AST parse不是HIA admission；文本emitter不是编译/算术资格。

## 1. 获批后唯一capture

在configured ROG process_start使用PROTOCOL.capture_process_key、capture_command，将{protocol_sha256}替换为冻结PROTOCOL原字SHA。资源4GiB/200%/nice19/180s，不复用活动worker。

保存原start/status/read和可信终态。未知只读reconcile同job，不新key重发；失败保留capture_q1且禁止native。

## 2. 原终态绑定

capture trusted succeeded0后，以小型辅助作业执行BIND_CAPTURE.py，参数同protocol path/SHA及刚完成capture job。辅助作业128MiB/100%/nice19/60s；不导入Torch/HIA、不构造参考。

binder核request.json、started.json、child.json、exit.json、exit.witness.json、stdout.log、stderr.log原字，核实际capture结果和输出，create-only写CAPTURE_BINDING.json。该动态文件在准备时不存在，不能提前填写job id或result hash。原始tool status回执也封存，不以binder替代。

## 3. 唯一native资格

仅两步真实成功后，另一个process_start使用native_process_key和native_command；填同protocol SHA、原capture job与实际binding SHA。资源2GiB/200%/nice19/420s；不与capture并发、不沿用4GiB unit。

完整参考222/871、Core444/native444、新增Torch capture72是预声明成功成本，不自动填作失败时实际数。每个intent/return、UNKNOWN与journal原记录按实际报告。

## 4. 封存与公开

收native原job request/exit witness/logs、RESULT/ORACLE/WORKLOAD/MEASUREMENTS/JOURNAL/服务SQLite/编译receipt/实际.so，收capture原job、四组buffers、trace、binding及源前后证据。全部失败与partial原件保留。

独立只读复核可重算artifact SHA、逐记录比较、读SQLite immutable私有副本，另计审计而不冒称原始model/native执行。追加helper必须单独冻结，不列成此前已执行。

发布区分原native patch+Torch evaluator、本轮条件成立的B-only native evaluator、尚未接通的正式quality role；不贴新holdout、质量提升、完整native model或通用训练加速标签。
