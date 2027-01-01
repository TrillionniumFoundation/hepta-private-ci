# Daemon 生命周期六件全文审阅（SOURCE_ONLY）

固定审计提交：`85f378d4738b655294ff3b31647a2817ba87232c`。本批六件为完整正文阅读，合计 72,863 字节、2,223 行，含文件内测试。三个外置测试文件尚未读，不纳入覆盖。此前仅作支持片段阅读的 daemon lib.rs 在本批补齐全文；没有把旧片段当成旧全文信用。

## 真实调用链与主要结论

公开 run(Start)/bootstrap 经 Daemon 的一次 operation flock、socket 探测和 PidBackend.start 启动实际 app-server。设置、PID 文件、已运行 socket、updater 与安装身份均有真实消费者；这条链没有把生成质量或 token/物理费用事件接到 NDU backup。本批是运行服务的资源与生命周期审阅。

最明确的新 P1 位于 `backend/pid.rs::read_log_tail`。4096 只决定 stat 时的读取起点，后续 `read_to_end` 未限定剩余原始字节。stderr 在 stat 后追加时，生产诊断实际读取可超过该目标。它由 Daemon.app_server_not_ready_context 和 PID start-time 失败诊断消费，故不是仅有未调用 helper 的问题。最小候选应固定 stat 观察的末端，在 seek 后以 `take(len-start)` 限定实际读取，维持 NotFound、空日志、首行裁剪、UTF8 lossy 与原错误上下文；最终 UTF8 字节可能因替换字符膨胀，不能把 raw cap 等同最终字符串 cap。本包仅给修复与回归设计，尚未修改源码或执行。

另有发布前取消窗口：PidBackend 在 spawn 后仍 await 查询进程开始时间、写 PID 临时文件及 rename；没有覆盖这一段的 armed child owner。公开 Future 的取消可留下未发布身份的 detached child。六件源码闭合了公开入口和该窗口，但尚未证明某个上层 timeout 会固定触发取消，也没有执行事故。socket 已就绪时后续 start 的探测可能避免再次 spawn，故报告不宣称每次取消必然重复启动。后继设计应明确 spawn→PID 发布的所有权交接，保留成功 daemon 的存活与异步文件操作的恢复语义。

## 时间、持久性和错误范围

operation-lock 的 75 秒是取锁期限；readiness 的 10 秒在每轮已有 probe 返回后检查。它们不是整个操作的硬墙钟。PID stop 的 60/70 秒也在子调用返回后检查。managed `--version` 使用 output，best_effort 只转换错误，不新增期限；更新脚本下载、stdin 写入、等待执行不共享外层延迟处的 TERM select。

settings 先写入再重启；bootstrap 是多阶段效果，后续错误保留早先成功前缀。设置直接 fs::write，没有本函数内的原子替换和文件/父目录 fsync。updater 的 try-restart 区分 NotRunning 等状态，不把 daemon stop 自动解释为重新拉起服务。详细逐函数范围与限制见 SEMANTIC_NOTES.json。

## 身份与覆盖接合

六条 source path/OID/size 均在已接受的 2,224 条 remaining 中精确出现一次。仅移除这六条，顺序保持，拟 remaining 为 2,218；MEMBERSHIP_DELTA.json 保存父完整列表 pin、父不可变包、精确六条差集及后继 compact/pretty pins，不重复打包大型父列表。当前固定观察 main `1f4b36e10492642234e8a1e828376612c6e3c65a` 的六件也逐字相同。这是该固定头的六路径适用性，不声称当前移动 head 或全仓完成。

本批 49 项仅为已保存原文字节、集合、身份及完整阅读区间检查，不能替代任何 Rust 测试。Root 接合前仍保留正式计数 1,674 / 3,898；本批请求六条新增，不自行更新全局数。全部原文字节、原 Git 工具回执对象、notes 和 ledger 均封入本包。

## 执行状态

0 H，0 Rust 编译/测试，0 模型/数值科学，0 源码修改，0 普通 Git ref 写入。无新正常 gate 启动。后续源码修复需要独立全文 rules/caller/test 接合与正常资格；本包不预填 PASS。
