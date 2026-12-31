# PFT 标量边界实际控制结果

固定源码：`9c05c37663202dc693411978b51fa5c08a50afc3`，基底 `cfd765bee95f5beff7a4985ab5b9d11f890d0e39`。

仅执行一次新增八项有限接口控制，实际 8/8 通过，exit 0；unittest 0.117 秒，完整子进程 0.5855675739994695 秒。环境是 Python 3.12.16 / NumPy 2.3.5。stdout 0 B，原 stderr 1,566 B，SHA256 `6f4723e6ec91023f1299ae0bd2dfe54397b13a9c5871710aaef7ef3653b2cd12`。完整 argv、冻结意图、19 项工作快照前后身份在 `controls_v1/INTENT.json` 和 `EXECUTION.json`；前后字节完全相等。

测试覆盖非实数/非有限及溢出输入的无 warning 拒绝、Python/NumPy/Fraction/Decimal/零维实数组兼容、可选 None、零非负界、原 rcond 范围、Summary 消费者、metric/completion no-op 和 standalone imports。需要求解的接口只检查到明确的分解拦截器；没有模型前向、拟合或科学面板。原 baseline 的 96 次诊断调用独立保留，不能与八项函数测试相加冒充科学实验。

原始 formatter 收尾尚未完成。唯一 H 准备请求返回 `tunnel_client_not_connected` / HTTP 404，没有返回 job 身份；该准备脚本只建立两个隔离稀疏工作树，不包含 formatter 执行调用。原 spec/key 与完整错误保留在 `formatting/`，不换键重投。没有运行 fmt，因此本次测试并非 fmt 后复测；后续若通道恢复，将使用同一准备身份恢复并执行原 `just fmt`，再保留真实结果。
