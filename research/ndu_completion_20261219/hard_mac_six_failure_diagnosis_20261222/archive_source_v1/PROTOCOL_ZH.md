# 两代诊断完整字节归档（SOURCE ONLY）

26件原件共31918133 B，v1为12件14729885 B、v2为14件17188248 B。INPUT_BINDINGS列完整文件名/大小/SHA；作者已只读核全部实际完整SHA。两份原MANIFEST、5+6 trial、全部ROWS/PREFIXES/NPY gzip字节均保留，不去重、不删负项、不重跑代数。
v1原H1a2a68b9cc5-d253-18906 actual1；v2原H1a2a6a0b239-d253-18b82由Root报告actual0。v1 cap失败原件与v2保存重折叠成功共存；原6科学候选/3seed拒绝不变。

## 一次固定流程

源码 /home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-source-282018167c22-v1/source_v1。
输出 /home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-result-282018167c22-v1，必须不存在、create-only。两根完整目录集合及全部26件前后SHA核对，单链接普通文件/读前后身份不变；原MANIFEST逐字段对冻结全成员表。
未压缩USTAR直接复制gzip原字节，不解压。archive路径v1/原名与v2/原名；tar元数据mode0600、uid/gid0、mtime0、空uname/gname。原文件及元数据不改。
精确archive31948800 B；163片、每片≤196608 B、最后98304 B。每片有ordinal/offset/bytes/SHA256/Git blob SHA1。全部实际parts重新组成顺序流，逐tar成员与原文件逐字比较，完整26成员、无额外成员、完整重组长度和SHA必须一致。
两个RESULT/两个MANIFEST逐字复制为core，原JSON不重编码。完整FULL_ORIGINALS.tar本地保留；公开parts含其全部字节，避免重复发布整档。

## 公开H、资源、首错

Root独自提供 /home/qian-qi/.cache/ndu-hard-mac-six-failure-diagnostic-archive-control-282018167c22-v1/ACTUAL_H_PUBLIC.json；template实际槽全部null。
只允许schema/jobs及每job的host/job_id/request_digest/exit_code/五项真实complete-durable-terminal-EOF字段。v1原job/exit1、v2原job/exit0固定，实际其余值由Root填。文件≤16384 B，须json.dumps(sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)加一个换行；实际SHA填请求占位。不会读取private envelope/凭据/session/endpoint。
一次H180s/256MiB/CPU100；工作150s、失败记录175s。start free≥512MiB/keep≥256MiB；读512MiB、写96MiB、≤192文件/1024 fsync；metadata≤1MiB。无子进程、provider、Git、模型、梯度、LP、端点、exp/log或Fraction。
成功输出174件：archive+parts63897600 B，另10小件。主要输入四遍127672532 B、split/parts重组各31948800 B、最终输出读回约64MiB、解释器两遍约15MiB；小读另计，实际全部I/O与fsync登记，原上限不变。磁盘/合作时限不冒充原子配额或OS I/O硬截止。
失败保留部分输出与首错、不覆盖/删除旧根、不重放；只有本次mkdir成功的新根才能写FAILURE。RESULT为收尾前费用快照；Root必须联合actual H0/完整持久终态/双EOF、无FAILURE、完整库存和重组证据采纳，不能单用complete。

## 发布与状态

源码8件两组<500行：package_once.py单独，其余7件一组。代码仅AST语法核、未执行归档。
结果173公开件：10文本一组、163binary按32/32/32/32/32/3六组。Root仍核真实git numstat<500、不force、不重放旧ref。
建议结果前缀 research/ndu_completion_20261219/hard_mac_six_failure_diagnosis_20261222/results_v1/。
实际派发与Git由Root独占。本包是SOURCE ONLY，没有打包结果或资格结果。
