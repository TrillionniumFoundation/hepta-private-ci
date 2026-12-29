# 持久化 session v2 独立只读复核

**结论：已发现的返回值校验关闭缺口已闭合；本次范围内未发现新的阻塞项。** 本人读取了新 driver、资格脚本、测试、冻结 native wrapper、与旧 state 的差异，以及修复前后已有运行的回执、日志、完整输出轨迹和 checkpoint；没有重新调用原生核、运行测试或重跑资格实验。完整文件 SHA-256 见同目录 INDEPENDENT_REVIEW.json。

## 缺陷、反例与修复

初版 [session_v2.initial.py](history/session_v2.initial.py)（SHA-256 `da60953df196bb7f7e1473b85c6aeaf9f8ba204f06ae90d3df61ca647716106c`）在 advance 的原生调用 try/except 之后执行 `_output_words`。额外状态校验一旦拒绝，批次旧状态虽不提交，session 和 ELF 仍保持打开。

主线程先在旧 driver 上执行新增回归：真实原生调用成功返回后，测试注入一个超出状态域、但 margin 和其余字段仍一致的输出。旧代码在 `session._closed` 断言处失败。本人读到了保留的 [失败日志](review_counterexample_v1/unittest.log) 与 [反例回执](review_counterexample_v1/RESULT.json)；这不是原生核本身产生错误输出的证据。

最终 driver（SHA-256 `f6fe761a17d3a41ad8b13090ee70ff754509768a853c29d68ab6343694b62460`）将该校验移入同一 try/except，且保留 finally 中的 table 核验。新增回归验证一次真实原生返回后发生校验拒绝时，旧 state/cursor 不变、session 关闭、dlclose 恰一次、实际映射消失、后续 checkpoint 被拒绝。已读取的 [最终测试回执](local_tests_v2/RESULT.json) 为 10/10 通过、0 跳过、4 次已返回原生调用；原 9 项/3 次回执及原源码快照保持独立。

## 迁移与生命周期

外部调用方提供的 checkpoint SHA、session、branch、generation 和游标均在原生加载前验证。普通 restore 不接受旧 driver；显式 `fork_retained_v1` 只接受保留的 `844cfc64…` 版本及相同 kernel/profile/table/wrapper 绑定，再转换到新 branch、generation + 1，并把原独立引用写入 forked_from。原状态、最后八个输出、游标、session 身份与旧 checkpoint 字节保持不变。

公共 advance/checkpoint/close 的 session 锁与内部 native 生命周期锁按一致顺序使用。关闭等待执行中的调用；先关闭入口、摘除 handle，随后恰一次 dlclose 并清理临时文件。符号查找失败、FFI 异常、table 异常以及修复后的额外返回值校验都具有相应拒绝/关闭路径。数值 forward 仍只调用冻结 HIA wrapper，没有加入 Python 数值替代实现。

## 对已有实验的只读核对

对修复前后两轮，逐个读入 16 个 worker 的 receipt、完整 TRACE 和 checkpoint，检查了文件摘要、8 个精确整数输出、每 worker 调用次数和汇总。最终轮 384 次为 **256 次 managed 调用 + 128 次旧 driver 对照调用**。各场景的 16+16 次独立进程恢复与整段 32 次、旧 driver 的 32 次输出逐字相等；两条新 driver 路径的最终 checkpoint 原字节相等。四个旧对照 worker 明确记录关闭后映射仍存在、由进程结束释放；新 managed worker 记录映射已移除。该区别没有被掩盖。

[最终迁移回执](local_migration_run_v2/RESULT.json) 的 16 个 worker **全部在本地运行**。名称中的 cloud 指保存的 Colab 来源 checkpoint；它不表示本轮在 Colab 重新执行了 v2。原 archive 与输入来源、旧 driver 和当前 source manifest 均有单独摘要。本人的核对是读取现有产物的一致性验证，不是第二次科学实验。

## 适用边界

范围是保留的 Linux x86_64 固定 Q24 phase、本地持久化、显式分支迁移与句柄生命周期。它不证明完整浮点 stem 等价、独立 native refinement、生产 CellStateOwner、分布式写权限、权重更新、采纳或严格 RSI。已有回执对此保持 false/未建立，本次独审不扩大其范围。
