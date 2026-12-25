# builder v4：阶段最后扫描与结果持久化后的截止门

父 v3 SOURCE_MANIFEST a4270aa982027a8528e83f88d9383f830016b4f13496219e61557e57c4fc3180 保留；Native v6 manifest a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b 及所有运行模块也不改。

## 确定的源码边界

v3 的 per-command 最终检查已经覆盖最后 EOF/poll/wait，但阶段最后 Guard.scan 只在入口核时间。扫描结束、报告形成、RESULT fsync 或 stdout flush 期间仍可能跨过程序期限。
这不等于断言旧 v3 实际超时；它尚未 build/Native。v6 metadata 已实际三阶段成功且 phase wall 均小于既定限额，不重跑。

## 最小补丁与真实退出

build/readback 最终 scan 之后立即加 guard.check，位于原先捕获首异常的区域中；超限写原有 failure/traceback 和 succeeded=false。
RESULT 写入及 fsync、stdout 摘要 flush 之后，拟返回 0 时再核同一个阶段 guard。失败不捕获成成功，RuntimeError 经过原 OWNER finally 后使实际 H 非零；旧 RESULT/摘要即使已有 succeeded=true 也只代表当时尚未收尾的临时判断。
后继 seal/readback/state build 均已有实际 H0/完整持久确认/双EOF门，必须先满足才读结果成功门。不能只凭旧 RESULT 或先前的 stdout 进入下一步；post-report 原异常保留在 H stderr。
原 v3 per-command final_postcondition、10s case、90s readback 程序、290/890s build 程序与120/300/900s H预算、内存/CPU/目录/字节配额都不变。没有新增child、scan或Native实现。
控制器根/key 改为独立 v4；源码模块中除固定根路径外，实质变化只有 build.py/readback.py 各三个新增源码行。

## 观察与准入

V6_METADATA_PREREQUISITES.json 保存 prepare/core/state 的真实 H投影及结果身份，source-only冻结再次读这些既有字节并核 v6 source pins，不触发 metadata。
该记录不自动授权本控制器；根独审/发布并完整远端回读后，仍需具体 AUTH 和原始 H确认。core/state各六个 prepared案例不变，原 Native/原tests保持原字节。
验证仅 AST、精确源码diff、既有字节读取和归档逐成员反读；无合成超时运行、编译、Native或模型。
