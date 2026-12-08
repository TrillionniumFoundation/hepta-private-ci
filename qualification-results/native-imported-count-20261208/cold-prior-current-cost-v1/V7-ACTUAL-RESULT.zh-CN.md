# 原生导入计数状态更新与冷恢复：v7 原始结果

执行源码：7257cdd600a03ef7b0426263d2ef7d20b3cf8ffb。
原始任务：desktop 1a255475964-e37d-1bd1c，权威终态 exit 0、输出完整且持久。
本轮仅改变受保护时间戳的真实 token 组合方式，保留所有管道分段与当前来源检查。
实际 1973 个已记录源文件执行前后 SHA 全部相同。

## 验证与原始进程

- `just test -p codex-hepta-agentd --retries 0 --success-output immediate`：
  405/405 PASS，21 skipped，nextest 83.856 s；包含编译的完整命令 327.174828626 s。
- 唯一 ignored 的实际 count 链：1/1 PASS，425 skipped，
  test 56.225 s，完整命令 60.515165705 s，0 重试。
- 初次实际 worker PID 2129353：252271 B request，加摘要 framing 共252336 B全部写入；
  exit 0、无signal/refusal；5.139426892 s。
- 第二个真实冷 worker PID 2130164：284475 B request，framing共284540 B全部写入；
  exit 0、无signal/refusal；10.898614377 s。
- 两进程都保留完整 request/stdout/stderr、source与PREPARATION/STARTED/TERMINAL。
  预备源码复制分别2.906382713与2.874463255 s，不能遗漏；它们不在child计时内。

本轮仍为原来25 s worker、30 s Replay、60 s ModelUpdate、600 s Memory预算。
没有改变时钟值、换掉真实注册表或扩大预算来取得成功。

## 实际发布、冷恢复与撤销

真实 Artifact 发布并被第二个进程读取的 checkpoint 为29691 B：
`88a14688a69ff8b32bb7f59c6553c39cb7e9987e581c91375ab35518953df00a`。
CHAIN记录6条原始导入来源、1次改变状态的更新、1次幂等冷恢复、两个真实更新进程。
它们指向以前5个suite/20次solve的原执行，并没有重新运行这些程序。

原实际 Memory lease 被真正撤销，revision从1升到2；
callback已发生的结果保留，之后当前读取明确以RevisionMismatch拒绝。
LIVE-REVOCATION.json SHA：
`1a0618b1ddf4044e85e0fe554ed49e6cf4f8dbd0d8515c6cbf1fdd162a805955`。
这验证后续使用的拒绝，不把已经发生的效果回写成“未发生”。

## 时间瓶颈的实测变化

| 原始作用域 | v6 | v7 |
| --- | ---: | ---: |
| 恢复预览完整作用域 | 15.309657530 s | 4.612622744 s |
| 恢复实际完整作用域 | 37.299104519 s，失败 | 12.867849051 s，成功 |
| 第二worker | 25.420252645 s，deadline、仅65536 B送入 | 10.898614377 s，完整输入和终态 |
| 实际Artifact Memory检查 | 22次/16.143345004 s | 39次/5.673876045 s |
| 实际CURRENT读取 | 7次/0.333435454 s | 13次/0.590573444 s |

v7因完成更多实际传输和终态检查而有更多检查次数，不用较少检查冒充提速。
这是同一工程链的两次实测，不能从一次对比推出普遍性能分布。
各计时大多嵌套：full_scope、callback、Memory和CURRENT不能相加。
v7完整Dataset准入1.483720600 s；dataset-current13次/3.575183134 s；
prior-current11次/8.406515589 s；callback7.760162056 s。

## 本结果闭合和仍未闭合的边界

已闭合：这条外部原件导入的计数状态，通过真实原生许可、Memory、
ModelUpdate子进程、Artifact发布和独立冷恢复；真实撤销能阻断后续使用。
该工程阻塞此前有多次真实失败，所有v1–v6的失败和部分执行原件继续保留。

未闭合：正常产品入口的新神经读出学习、原生独立Dataset、采用、
下一任务模型收益、预算匹配的七Cell优势、结构发育与递归改进。
本轮神经forward=0，新程序执行=0，新增科学独立样本=0，
qualified_risk=null，adoption_status=NO_ADOPTION。
全包其他测试的模型/程序次数未逐项核算，保持null，不能把唯一实际count正例的0代替全包成本。

后续正在按仓库规定执行 scoped fix 和 fmt；本页的通过结论精确对应上面的as-tested源码，
不是尚未结束的格式化后快照。格式化后不重跑同阶段测试。
