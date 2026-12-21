# B36 接收器：绑定真实 B35 v2 正式前序

## 当前交付

本包将已冻结 B36 静态模板 2f3a59c3369914c8f005c91c80a35066bb38af1d 绑定到实际 B35 v2 正常结果和 ROOT 正式接受。B36 receiver、RUN、作者原验证器、项目和科学执行次数仍为 0。所有产物只在正常不可变 Git 中保存并全文回读，不声称已落本地。

前序实际 RESULT 为 651919dd12779c764f83b52c13e2557e9afe8b67，ROOT_REVIEW 为 b03903e41eb81f56db45a2bc7ede6251544efae4，DD25_REVIEW 为 e796b3e0be1e3bef06b7c10787ed06314953e00f，完整 DD25 集合为 dba02d0885599207e261d3af856a24b445b3fab1。四件均独立正常全文取得并核 bytes/SHA/Git。

真实正式前序是 1743 个固定 9b849 路径、1745 个 DD25 路径。固定集合仍使用原 61369c299bb71f1ef975ec23b79afb5f7de75d7f，原件中 pending 历史不改，由新 ROOT receipt 明确接受。DD25 不是后来 7e606 main；本包未做新 main 转移。B36 的 1793/1795 仍是候选，须原 receiver 正常和 ROOT 最终完整接收后才能接受。

## 唯一源码增量

旧 B36 模板在前序准入处仍写 B35 v1 的 source/input/attempt。现在单个 hunk，2 行增加、1 行删除：

1. 精确改为实际正常 B35 v2 source a31adff14f401e5454782ad7bb2c7adf2e22ffff、INPUT 077245dc7a28cc8cc2ffec85fee9d33aa6214bcc、attempt batch35-git-js-independent-reception-v2。
2. 显式核 ROOT formal review 的 result/source/input/attempt 四者与该实际 RESULT 及固定 INPUT pin 一致。

完整差分在 SOURCE_BINDING_DELTA.patch，前后全字节正反重建相等。原 376 行静态全审基础上，仅核这两行增量，新源 377 行。JSON 解析、重复键拒绝、大整数、Unicode/LF 原字切片、hash cache、98 次独立 postimage、完整集合/树/原件门和失败出版全部保持。

B35 v1 的七字段传递 schema 曾导致真实失败。本包没有把错误的三字段假设复制到 B35：前序读取的是正常 v2。另实际 B36 DD25_TRANSFER_CANDIDATE 全 150 行确为 path/git_blob/bytes 三字段（8d82483464a5e0a769c2382778d737a5f50d5ca0），因此保留 B36 自己的三字段完整比较，不能把 B35 schema 误套到它。

## 输入、运输与执行

四个原空针填入真实原件；prior RESULT 的逻辑路径改为 batch35_git_js_reception_v2。原 94 个已知依赖整行不变，合计仍 98 个逻辑路径、98 个 Git objects。完整一遍 15614886 B，两遍 31229772 B，最大单件 2639260 B。

可优先复用 b35-git-js-independent-reception-v2:transport_files 的完整正常双读缓存；保留旧完整缓存作为候选，因为缓存原文的身份不等于失败 receiver 的结论。每个复用对象仍按正常双读身份检查，所有 98 个 originals 和 98 个 postimages 在新 core 独立完整 hash。缺项才正常双 fetch；绝不重跑前序 receiver。

INPUT、DEPENDENCIES、PROCESS 的字段差分见 JSON_BINDING_DELTA.compact.json。正反应用后分别与三个旧模板、三个新正文全字节相等。完整数组形式的早期同义差分也保留 immutable pin；它不改变程序。

RUN 仅替换一个具体 INPUT_PIN，原已有 attempt state guard 和先保存 ROOT_ATTEMPT 再唯一调用的顺序保持。PROCESS 已给完整可审 bootstrap，ROOT 直接执行其函数体即可，不需猜外层；T 没有执行该正文。B36 使用尚未运行的 batch36-git-js-independent-reception-v1 管理身份，遇既有 state 必须对账，不可重放。

## 预算与证据边界

预算保持原 60 秒 Date.now 合作 work、4M checks、单件 8 MiB、输入 64 MiB、输出 8 MiB；失败出版另 5 秒/32 checks/128 KiB。CPU/RSS 未测、不等价 Python/RLIMIT。正常网络取件和 Git 出版延迟在 core clock 外；不承诺实际一定完成。

50 原源 418691 B/11125 行、34 payload、102 完整阅读段、2 截断零信用及2替代均沿用旧完整静态设计。分类 43 implementation、5 tests/support、2 pending；精确剩余路径 10843 与部分分类和10845不同，不能补造两项分类。新 receiver 只核字节/阅读证据/集合，不增加语义全读信用，也不执行原两份普通补丁或测试。

完整旧语义补审、范围和 parity 原字随包引用：4 件新全文源28780 B/793行，2件继承8670 B/268行。没有声称 T 独立重读全部50源。

## 纯绑定元数据结果及历史

PREPARATION_METADATA 正常159项，仅核 artifact pins、前序 schema/link、94+4绑定、预算和精确正反差分；不是 B36 实际结果。ROOT fixed review 记录9059 checks，DD25 review记录9061；这是同次ROOT最终另核两项后的原件差别，没有强行改成相同数。前序 core1772180/publication1772196均保留。

原 B35 v1 ROOT/FAILURE/ATTEMPT 及 B34 两次失败保留；成功 v2 不抹去失败。制备末尾一次状态 text() 使用未定义 bootstrap 变量报 ReferenceError；当时 RUN/PROCESS 已正常 create/fullfetch，后续只读核存储确认，未重复写入或执行。该制备错误完整记入 PREPARATION_METADATA，不是 receiver 或科学失败。
