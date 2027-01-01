# R11 创建返回未知与死亡信号读回修订

基线：e63173dec28b51a86e803ae52c436d0060648dd4。仅修改 run_isolated.py 及执行清单中的该文件字节数/SHA；原 variance_core.py、qualify.py、builder、固定输入、科学面板和资源预算不变。

## 精确行为变化

- 记录 worker_creation_attempted、worker_creation_returned、worker_creation_unknown。Popen 调用前进入 attempted 状态；若未取得 child 对象，则记录 unknown，owned_worker_reaped=false。只有从未尝试创建，才能用 child is None 确认没有 worker。
- 若已取得 child 但身份记录阶段中断，只对当前父进程的 direct child 读取 /proc PPID/PGID/start_ticks，核对它是本次 Popen 返回的 session leader 后补齐身份。无法核实时不发送组信号，不把未知写为已回收。
- PDEATHSIG 设置成功后实际调用 PR_GET_PDEATHSIG，要求数值为 SIGTERM；真实读回数值写入 WORKER_READY，父进程在唯一 gate 前核对。
- finally 和最终运输收据保留以上创建状态；未知返回强制失败，仍尝试 postflight 和原件归档。

旧 wrapper SHA256 e473087d074529280cf891caaa38b3f5d8ddaf273b61f902c8121aaecf7a0da7。
新 wrapper SHA256 917759fa568fbfba89ae3c0e8a1fcdd246b960a3fe2e59dffd28b9454297cbe7，39308 字节。

原四源 AST 检查保持其原始身份；新修订另启源级 AST 检查，不将旧字节的检查冒充修订版检查。两者均不导入科学模块。基线 payload 构建仅生成明文代码运输包，0 wrapper/科学执行；后续须以新清单重建，旧包保留但不准用于科学任务。

本变更不把外部进程终止、文件写满或未知调度状态自动解释为成功。实际科学执行仍等待本修订的主审放行。
