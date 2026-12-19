# EPIC16 V10：历史 prefix 观测身份的限定适配

## 实际问题与新阶段

V9 已实际运行：正常 H job `1a28c476652-774e-71b3`，exit 1，0 objects，完整 stdout 4271 B、stderr 0。回执原件 `80691ea0f8664bad57d2e5bc1beb7574cb0cf1a5`；权威状态 `638fa44df0715585e996a3e273ad1731a776c2c4`；读取原文 `665f510aecb37b72f5cf4cc65e1ea78368e40640`。
原错误是 `EXTERNALLY_BOUND_COMPLETE_ORIGINAL_REQUIRED`。当时 graph 已读 16 份 metadata、335841 B，尚未组装媒体；这次失败不是 1 MiB 输出门触发。
V10 是新 source、新 schema、新 idempotency key 与 `assembly_epic16_10` 独占目录。V9 源、失败目录、回执、历史评审全部保留；本包只准备，作者没有启动、导入、AST 检查或执行候选。

## 限定适配与完整原件

21 份实际 producer receipt 全文形状扫描发现：仅 phase10、phase11_successor_01、phase12 的 `prefix_receipt` 含 `bytes,sha256,git_blob,stat` 四键。原 helper 的 stat 顺序是 dev、ino、size、mtime_ns、ctime_ns、mode、nlink。
新增逻辑仅位于 `copy_original`，仅匹配上述三个完整 TASK 子路径及 `prefix_receipt.original.json`；先要求精确四键、七个真正整数、非负 dev/ino/size/时间、正 inode、size 等于声明 bytes、regular file 类型及 nlink=1，再创建局部三字段字典。
局部结果随后仍经过原字不变的 `pin_required`：精确三键、bytes 真整数/正数/原 cap、完整小写 SHA256 与 Git blob。ASM 还实际全读复制正文、核证据 SHA/size、与冻结 prefix 原字比较；P 沿原 shared graph 完整核 source context。
三份历史 receipt 的正文、stat 纳秒原数字词都不改写或丢弃；不要求原 prefix inode/ctime 等于后来复制文件的 inode/ctime，不把历史 stat 当持续 immutable lease。
其余 metadata 身份不投影。1612 个带 md5/stat 的 payload identity 仍走原完整文件/hash/stat 检验。全局身份门不接受任意附加字段。

## Graph 行数与精确差分

Graph b52f6bf55ac10d7b5944a970f6bfd664b8da8a53 为 64673 B / 767 行，SHA256 bc5384c5336db9467340eab0fbf42958a7f8a99046228a70f11c93e1c939ddcf。
V9 的 58 个括号内多行 guard 仅合并续行空白；全部字符串内容和非空白字节逐项相同、正反替换恢复原件。合并后的 guard 单行至多 240 字符；原有固定常量长行保持原字，没有把程序压成一行。
机械 checks 的 64051 B / 758 行是加入局部适配前的中间态，不是最终 graph。最终源仍小于 800 行和 65536 B。
语义增量只有限定历史观测适配与 binding v10；driver/P/closure/shim 仅身份、版本、独立路径级联。精确 graph delta 为 2f7bb85e8d14ee695219b56ab5c8c932a86b2e75。

## 输入、原行为与输出

原 21 个 producer job、173 个 canonical extent、708 个被选 part、16 个视频、1956384776 B、publisher MD5 与全文件 SHA 校验保持。旧 failed、unknown、future fence 与未量化成本保持，unknown 不计成零。
新组装不发起网络、不下载、不自动启动 P/E、不运行模型。既有缺失或变化的原件仍失败，不从已完成下载日志推断完整媒体。
三类新生成 JSON 继续紧凑编码；历史 H strings、receipt/plan/source 原文仍逐字保存。最终 receipt 中两项 typed reference 指向完整保存的 fragmented_sources/failed_attempts sidecar；P 必须全读核其身份和类型后恢复原 consumer 校验。
源身份及真实 normal-H 终态认证仍由 ROOT 独立完成。源码哈希不证明实际 runtime 环境、文件存续或已成功执行。

## 不变预算与纯数据投影

ASM normal H：900 s / MemoryMax 1073741824 B / CPUQuota 100% / nice 5；程序共享检查点 840 s。未提高 profile、RLIMIT、完整媒体文件上限或并发；本阶段 HTTP=0。
输出 metadata 总门 1048576 B、单件及最终 receipt 262144 B 不变。两次 resources 编码各须 <=8192 B、每个成功 final stat 编码 <=160 B；失败仍按原 bounded save 规则保前缀，不保证硬终止后有最终完整 receipt。
V10 68 个已知输出文件合 858694 B；最终 receipt 已知 shape 115586 B；合 974280 B。保留完整 40668 B reserve（resources 16384、stat 3804、数值宽度 4096、shape 16384），成功上界 1014948 B，距 1 MiB 余 33628 B；最终 receipt 保守上界 156254 B。
投影含 5 条 history_definition_sources、4 个唯一来源、22 条已知成本；其余 source/对象字段宽度沿 V9 独审边界。此为纯 JSON 尺寸推导，未来文件 identity/stat/运行结果不是实际观察值；程序原总量与单件门继续独立执行。
V9→V10 文件总量减少 859 B（graph -862、driver +2、binding +1），最终已知 receipt 因 v10 schema 增 1 B；没有添加或删除生成事实字段。

## P/E 闭包与仍未准入的条件

P 使用新的 P/graph/ASM/closure 身份与 `assembly_epic16_10`；同 PID affinity+exec shim 固定对应新目录。E、support、media、codec 四个原科学源码 tuple 完全不变，P 的科学 run 仅 schema 常量级联，不增加 forward 或改自然 target。
P 的完整唯一 metadata 输入 cap 8388608 B 继续明确保留：旧 4194304 B、已知至少 305 路径/4265845 B、额外项尚未知；超过新 cap 仍失败。P 输出 4194304 B/152 件与 E 输出 8388608 B/295 件不变。
P/E 的 600 s 外层、原剩余 <=576 s 扣 shim 实耗、原科学限额不变。两份 P/E PROCESS 只是模板：MemoryMax、未来 ASM/P 结果 SHA/正常 job 仍 null/REQUIRES，不可派发。
39 包科学环境恢复尚未完成；本 V10 使用已恢复的传输标准库解释器执行无网络组装，不把它称科学环境恢复。

## 发布与执行边界

CREATE 仅使用已支持的 host/path/data_base64/expected_version 四字段，expected_version=absent；每个源一份精确 body。ROOT 正常 staged readback 后决定唯一 PROCESS。
作者只做原件读取、纯文本/JSON/哈希核对及 Git create_blob+原字回读；0 H mutation、0 ref 更新、0 候选执行。组件按独立提交发布，不改旧失败事件。
