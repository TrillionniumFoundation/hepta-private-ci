# 原 Native29 三产物恢复合同

这是 CLI7 缺失文件的独立恢复阶段。只执行一次原 three-lib Cargo --lib --no-run，零测试、零源码 overlay。旧 unit29_v5 的29项通过与 CLI7 的零测试失败保留；本次恢复成功不会新增29/6/40项测试结论。实际槽仍为空。

## 原字节与 Owner

命令、cwd、空 stdin 在新H中与旧已认证 argv.json 相等。environment 函数与原 v5逐字相同，仅将 OUTPUT/tmp 表达式命名为 ORIGINAL_TMP；绝对 TMPDIR 仍是 unit29_v5/tmp。toolchain/target/profile/default features/offline/locked/-j1 均不改。原 owned_command.py、worker_checks、byte_inputs、artifact selector 与进程关闭链复用。

三个固定文件合计496730512B；完整 path/bytes/SHA逐件必须等于旧unit29。Cargo compiler-artifact整行也须相等，只有boolean fresh缓存标记记录实际值。必须真实取得唯一closed编译回执：exit0、wait、ECHILD、group_absent、双EOF及完整流/回执读回。当前存在的目标先验完整原pin；缺失可进入一次编译，错误现存字节拒绝。

旧50文件manifest不含这三件副本；旧四artifact_backup属于更早构建，不能替代。没有广域搜索，不能断言未知位置绝无副本。

## 获准写范围

新source/output/transport都在既有native35根内。Root明确许可原Cargo及受管子进程在既存 unit29_v5/tmp生成临时项：进入前与结束后必须canonical、0700、owned、同device/inode/mode/uid/gid且完整为空；每次观察内部完整metadata稳定。跨编译不强求目录mtime/ctime不变。runner不创建、清空、替换、unlink/rmtree旧tmp。

所以旧unit29整根并非零写。其OUTPUT_MANIFEST（6759B）及清单50原文件（合计5687093B）（RESULT、树、两compiler、45command、source_backup/S00）必须全读首末bytes/SHA/metadata相同。残余tmp或任何证据变更均失败并保留。两个历史短根v1/v2固定inode身份、完整空目录及当次metadata不变；无新tmp根。

## 不改原门与预算

保持10494文件/110737433B完整树、2268cache+固定aliases、97对象compiler profile与旧四备份首末门。cache仍用原guard：非pair metadata相同，固定pair保留原nlink/双名字/全字节规则，不凭新文字增加或放松例外。无下载、cache repair、Cargo clean或新target。

23根=1assets+20retained+2active，短v2由active变retained。原unit29合同H1800/work1680/final1760/Cargo1500秒、8GiB/CPU200，以及8GiB Python读/200000calls、1GiB写/输出、8MiB metadata、20GiB总盘/12GiB活动/2GiB free reserve不变。CLI7的600秒是零编译阶段，不能当本编译的父预算。

BUDGET.json给出约5.15GB可求和固定成功路径payload小计及排除项；全实际Python读仍受原8GiB门，子进程文件IO单列。历史855秒Cargo/892秒全程只是旧观察，不能保证本次耗时或可复现字节。磁盘与/proc采样不证明无外部writer，Root串行控制已知任务。

## 输出、失败与消费

正常9文件：唯一Owner的argv/stdin/stdout/stderr/receipt、两compiler snapshot、RESULT与OUTPUT_MANIFEST。保留首错、全部实际尝试、partial流/文件/费用；不重跑、回滚、清理或改旧期望pin。原FINALIZATION_FAILED路径保留，晚期写失败和非零H不能被部分RESULT的passed掩盖。

CLI8必须等待本次实际H和完整RESULT/MF/receipt闭合，再核三件当前字节；CONSUMER_CONTRACT给出字段。测试状态刻意是未运行。SRC绑定明确本作者全文与认证分片范围，不把Root全文读取写成本作者重复审阅。

仅静态源审、补丁正反逐字重构、Git不可变blob全文回读；0候选import/parse/exec、0H/Cargo/模型/主机读写/ref。
