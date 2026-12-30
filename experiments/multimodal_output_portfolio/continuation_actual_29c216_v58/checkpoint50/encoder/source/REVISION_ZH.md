# AR-B01：仅关闭期限的独立 v1r1

## 1. 原问题保留

原 a243 源完整保存在 `provenance/a243_parent/SOURCE_ORIGINALS.original.zip`，其中38成员逐字与父目录核同。父 manifest 为6238 B、SHA256 `a243e9b91036ad53caecf1ce39a38076f1231faea529a295c1a2db7275b9fcbe`；原 `ar_runtime.py` 为17160 B、SHA256 `22506398cd2d754d0e7a9baba153d6ed6a42184f3157879b65c926c49820362c`。单独原 MF/runtime 也保留，旧包未修改。

根全文源审指出 AR-B01：原 `work_alarm` 只抛 TimeoutError，真正不可捕获的关闭 handler 要等 finally 才安装；但 except 先格式化错误并写 `ERROR.original.txt`。若该 I/O 阻塞，代码不能保证其声明的开始后45秒关闭；外围 H60 是另一层上限。普通异常也有同一窗口。

这是静态确定的生命周期缺口，不是已观察到本实验数学失败或一次实际挂起。原 a243 actual 仍未填，不能伪造已执行故障测试。

## 2. 唯一行为修改

在同一 `execute` 调用开始时固定 `absolute_close=started+45`。新增 `arm_hard_close()` 安装 SIGALRM→`os._exit(124)` 并按该固定 end 重设剩余时间；已经到期则立即 exit124。

- 工作 alarm 先 arm，再抛原 TimeoutError。
- 普通异常进入 except 后先 arm，之后才格式化 error、生成 traceback 和执行 ERROR 写入。
- finally 只调用同一函数，不能产生新的45秒，也不能给新15秒。

没有模型、native、外部子进程或新 handler 任务。原 CPU soft30/hard40、AS256 MiB、FSIZE4 MiB、NOFILE48、单 CPU、nice15、work30/absolute45/H60 全部不变。较早的 CPU 硬终止仍可能只留下前缀；本修订不是完整归档必达保证。Python handler 的实际交付还依赖平台调度，不能声称对不可中断内核 I/O 的硬实时证明。

## 3. 数学及原接口保持

原 `ar_core`、`ar_producer`、`actor_forward`、两份独立 saved 数学核、RUN/READ 两入口、全部固定输入、九例、十六负例、28次正整数 actor 推理和完整父 Bellman 选定原件均逐字不变。不新增优化、开方或模型调用，也不降低任何数值判定。

新 KEY 为 `ndu-phi-linear-actor-29c21622-v1r1`，producer/saved/source/install 全部独立路径与 operation key。保持原数学 PROFILE/schema，实际新 source manifest 必须通过完整新源/安装/input/root review 绑定。旧 a243 的 actual、review、normal 和 job 不能充当新包的实际。

合计五个父文件变化：runtime 只有上述行为修改和 namespace；EXECUTION_CONTRACT、README、producer request模板、saved request模板仅替换 namespace。完整父差分与每件旧新pin在交付中。新增文档、完整父ZIP和静态核验是来源材料，不是候选函数执行。

本包顶层 `READSET.json`、`STATIC_METADATA.json` 是保留的 a243 历史原字记录，**不是 v1r1 当前身份**；当前差分/AST/源统计以 `V1R1_STATIC_METADATA.json` 和当前 `SOURCE_MANIFEST.json` 为准。原 ACTUAL/root 模板继续 false/null。

## 4. 有界验证合同

本次只做全文差分、AST、输入和数学文件字节核同，不调用任何新/旧函数或测试。

未来根可先做一个不执行数学的短生命周期故障检查：在独立测试副本中触发 work alarm；或先抛普通异常，再令 ERROR 保存阻塞。要求捕获退出124不晚于同一绝对关闭 end；所有事件必须保留原始 clock/normal/log，不能重置 started。该测试尚无源或 actual，不能因为补丁静态成立就填已通过。

正式数学执行仍使用原完整两阶段入口与原九例/十六负例。根应同时核 H exit0、全日志、完整source-before/after、WORK_STATE、receipt和全归档；任何保全错误或外部非零终态都拒绝。单独较早 `work_completed=true` 不能替代最终准入。所有成功/失败原件按原规则完整保存。

## 5. 关闭次序证明

设 t0 为 execute 的 started。所有 `arm_hard_close` 都只使用 D=t0+45；所以重新进入 except/finally 不会延长 D。work signal 在抛错前装好不可捕获 handler；错误保存发生于其后。普通错误在任何 `str(exc)`/traceback/ERROR I/O 之前做同样的安装。若这些保全代码捕获 BaseException，也不能捕获 `os._exit`。正常完成也在 finally 安装同一 D，再关闭来源/归档/receipt。

这闭合 AR-B01 的确切顺序缺口，不把“有硬退出”误写成“所有原件一定完成”。未改原成功语义或数学输入。
