# Root 单次实际入口
当前环境由 Root 只读确认 Python3.12.16，Torch缺失；本包不假定 NumPy/SciPy 版本，不导入它们。本轮采用明确的 ROOT_REVIEWED_LOCAL_TIMEOUT 新路线。正常云私有路线仍可后续独立绑定，但当前不冒已取得任何云准入或改profile。
1. 将完整冻结源码解压到新的固定 package 根，不从私有数据内嵌脚本；核 manifest/sourcefreeze。任一已存在 actual_once 阻止重跑。
2. Root 通过 ROOT_REQUEST.template 中 verify-before-exec bootstrap，执行 entry --mode metadata。外部元数据timeout30s/kill1，entry成功18s、CPython alarm20s、CPU10/12、AS256MiB。入口仅源hash与stdlib运行时hash，没有 same12pkg导入或TRAIN解析。
3. Root审真实 metadata终态，保存runtime模板原件；新的 RUNTIME_EXPECTED.json 仅 qualified_by_root 从false改为true并记录依据。FINAL_SOURCE_REVIEW.json 要绑定当前sourcefreeze和entrySHA，ROOT_ADMISSION.json要绑定review/runtime/entry/外部request。不能改旧metadata。
4. Root写 ROOT_EXTERNAL_REQUEST.json 原件，external_owner.kind=ROOT_REVIEWED_LOCAL_TIMEOUT，success_seconds600，cleanup_seconds1，timeout_binary为真实GNUtimeout的path/bytes/SHA。argv模板中的 CONFIG_SHA 在prepare返回后由Root确定性代入，保存实际argv及外部返回；请求模板不冒已执行。
5. prepare_local.py --package ABS --control-sha HEX --freeze-sha HEX --original-archive ORIGINALZIP --source-package SOURCEZIP --runtime-expected RUNTIME --review REVIEW --admission ADMISSION --external-request REQUEST --input-root NEWABS --artifact-root NEWABS。
它只读字节和CRC、创建五个私有输入与 config，不派进程。完整五输入总<4MiB，每文件<4MiB，源码ZIP<1MiB，解压源码<3MiB。
6. Root用实际timeout和Python唯一执行 science entry。示意argv: timeout --signal=TERM --kill-after=1s 600s PYTHON -I -B -c VERIFIED_BOOTSTRAP ENTRY ENTRY_SHA --mode science --package PACKAGE --control-sha CONTROL_SHA --freeze-sha FREEZE_SHA --config-sha CONFIG_SHA。
7. 真实外层终态是最终事实；Root收原stdout/stderr、actual_once和全部part/index。正常终止也不等于两算法完成；必须读 RESULT 的比较状态。

一CPU：owner先收窄到实际允许CPU集合最小CPU，再spawn；worker继承，nice至少15。子worker CPU480/488、AS512MiB，父spawn后CPU20/22、AS256MiB；受控两进程CPU硬上限相加510s，外部timeout/bootstrap成本另列。所有计时为完整阶段/前缀，非两臂实际同墙钟承诺。
worker工作515s，实际退出观察525s；owner含打包成功门540s、CPython alarm570s；Root外部owner成功600s+cleanup1。CPython信号不是OS watchdog，实际系统调度/阻塞仍由Root外部合同与OS限制共同覆盖。新namespace失败不得自动重试。
