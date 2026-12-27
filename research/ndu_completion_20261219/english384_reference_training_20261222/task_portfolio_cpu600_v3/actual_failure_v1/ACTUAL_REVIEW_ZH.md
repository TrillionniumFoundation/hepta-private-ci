# Colab task272 v3：实际失败、完整回收与资源释放

## 实际结论

任务 `ndu-colab-ndu272-cpu600-282018-v3` 已经正常 Router plan→execute→collect，最终状态为 **COLLECTED，科学计算失败，资源释放已确认**。控制器 H 返回0只说明操作正常终结；provider 明确报告 failed / compute_succeeded=false。

当前失败为 `ValueError("loaded source origin")`，发生在科学核之前。实际 core_attempts=core_returns=0，新增 fit/Gram/encoder/critic/oracle 调用为0。不能据本次运行声称新训练或新 NDU 收益。

## 原调用与实际输出

| 阶段 | 原 H 身份 | 结果 |
| --- | --- | --- |
| plan | rog/1a2b87c4bf9-49c7-33d | PLANNED，原意图冻结 |
| execute | rog/1a2b87cd360-49c7-352 | REMOTE_TERMINAL，provider failed |
| collect | rog/1a2b881dffc-49c7-3d4 | COLLECTED，release confirmed |
| 原失败日志解包 | rog/1a2b884aa24-49c7-407 | 只解码已有5记录，0科学调用 |

四项 H 均完整终结、输出持久化、双 EOF，无超时、取消、自动重试或日志截断。plan/execute/collect 共享原 request、intent、provision、account 及 code/input 身份；原 allocation、kernel submission、run、release 各有一次确认记录。

云侧完整解包26个源/配置文件，共773060字节，并建立272数据原件、10825509逻辑字节的索引。26个源/配置的原始内容pin及元数据首末一致。科学输出只有5条完整失败记录，共16003逻辑字节；science.frames为5896字节，无未完成尾部。五条记录是 SUMMARY、SCIENCE_STATE、RUNTIME_OBSERVATIONS、RESULT、OUTPUT_MANIFEST。

已保留的物理产物还包括 SCIENCE_INDEX、SCIENCE_SUMMARY、provider输入attestation、进程资源报告，以及完整stdout/stderr。所有内容均与collect manifest对齐。实际应用报告约0.496秒，只描述失败前应用区间，不是完整云任务墙钟时间。

## 来源检查的精确边界

原模块扫描已通过当前模块的字符串、绝对路径与 strict resolve 检查，随后在 allowed(resolved) && is_file() 拒绝。失败对象在写入 modules 字典之前被拒绝，因此原记录没有其模块名或路径。

`__main__.__file__` 已成功记录为该次实际 code.py，不能将它写成根因。失败前共保留54个模块、19个已存在缓存，运行时文件正文扫描尚未开始，files为空。不能根据排序后的JSON还原原插入顺序或补造未知模块。

诊断修订将先保存待检查模块及阶段，保持原允许集合和拒绝行为。后续独立诊断任务提供的是新进程的观测，不能回填成旧进程的事实；原v3请求不重放。

## Root 核对及状态区别

Root 独立完成145项保留字节与身份接合，包括四项H请求/状态/全分页输出、原Router意图、绑定/释放身份、全部产物pin、26源首末状态及五条逻辑记录。

provider最终attestation记录输入在子进程前全部核验、退出后字节未变。Router自身 input_verification 仍为 not_confirmed，并附 compute_succeeded=false；本报告保留该状态，不改写成任务成功。资源报告实际为 Python3.13.18、CPU550/560秒、AS16GiB、单CPU affinity、nice15、FSIZE4MiB、NOFILE64；这些是该次报告的进程限额，不是聚合cgroup或训练速度结论。

LIFECYCLE_ORIGINALS.jsonl逐条保留准确请求与H原响应/标准输出；OUTPUT_ORIGINALS_BUNDLE.json保留7份物理/上下文原文和5份逻辑原文；OUTPUT_READ_RECEIPTS.jsonl保留全文件读回及science.frames的完整base64。原JSON大整数保存在原文字符串中，未经 Number 归一化。ROOT_CHECKS逐项列出本次145项结果。

源包为 Git blob be6b5ede3e080c5fa07ecbd1c156c6b12e97933b；实际12文件包为 e33cd4deadfc631ddabf3b39d7eb1a290c3cd922。当前报告关闭的是这次执行的证据回收与资源释放，源码来源兼容性和科学任务成功仍需后续修复与实际验证。

