# V3R1：原进程组清理、有限排空与 EOF 验收

本修订保留 V3 的全部科学定义和上限。原 V3 manifest 为 `e788b9c846ae69808a8b42668d1eaa2cd98842ad2e25a81e20903c2e760daeab`，原完整 ZIP 为 `6b904ec4c4b2ee76f92cde1b99ac426ee0b1e0db5b72451f92d4f723d434c476`；二者不被覆盖。V3 的 H2-PIPE-01 / SUPER-01 是源码确定路径，未宣称已发生实际科学超时。

## 原阻断及修复

V3 的 `proc.poll() is None` 同时被用作是否 killpg 的条件。leader 已退出而同组后代仍持有 pipe writer 时，selector 仍非空，wall_limit 虽设置 reason，却不能终止原组，也没有独立的最终排空期限。异常分支有同一条件。

V3R1 在 `Popen(start_new_session=True)` 后记录 `owned_pgid=pid`。pipes 开放时不 poll/reap leader，避免把 leader 返回状态当作整个组消失的证据，也不提前释放 leader PID。timeout、日志超限或 supervisor 异常第一次触发 `stop_group` 时，对该原 pgid 尝试 SIGKILL，与 leader returncode 无关；`ProcessLookupError` 原样记为原组已不存在，其它 kill 失败单列。只清理本调用建立的组，不搜索或操作其它进程，不声称能收回主动离开该组的任意 daemon。

停止时设置同一起点的 5 秒 drain/join deadlines。selector 排空每轮检查剩余时间，至期记录未 EOF 的流并返回；finally 关闭这些读端，但不把 close 记为 EOF。只有实际 `os.read` 返回空字节才能设置 `eof=True`。如果 pipes 已正常 EOF 而 leader 仍未退出，先等至多 5 秒，随后启动上述停止阶段。两个有限等待均处于原 outer 7400 秒内，不提高 math、reader、native、CPU、AS、日志或 normal 额度。

## 成功与失败返回

成功必须同时满足 exit0、没有 termination reason、没有 primary error 或清理/同步/回读错误、stdout/stderr 两流都存在、均真实 EOF、没有截断、seen=stored=完整回读长度、文件和目录同步完成。发生异常时保存 primary error，随后清理错误进入独立列表，不能替换首错。readback 能够完成时，已收流字节及 SHA 全量返回；未 EOF 或被截断的流不通过。

所有 request/START/PROCESS 与原始流文件仍采用旧命名和 create-only 接口。PROCESS 增加 owned pgid、cleanup events、preservation errors 与 EOF 字段；原 caller 只消费 `passed`，该成功条件在本版收紧。原 source schema 和数学 profile 保持 v3，完整 manifest 与实际 normal key/目的目录显式采用 v3r1，旧绑定不能冒充新批准。

## 静态范围

本交付只检查完整源、AST/compile、原件差分和条件控制流。没有启动进程 fixture、候选、native、codec、模型或数值资格。没有用静态路径推导声称正常实际或异常路径已运行通过。根与独立同行需按新 manifest 复核后，才决定唯一实际资格。

固定五个 N2 前向、一次 N2 reverse、360 LINEARIZE、72 VJP、两方向 FD、584 payload、原 paired 187 件以及九核都不随本修订改变。数学意义、两行 development 范围和资源可行性限制继承原完整协议。
