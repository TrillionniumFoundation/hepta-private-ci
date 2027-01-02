# Runtime 只读 owner 观测补丁：Root 单次构建审核

最终准备树 a64951d3197cc5c0225f9fa0181d9c6e9d00c79c 的 20 件已完整读取；freeze16/16、prepared manifest19/19身份通过。Root 已全文读最终 launcher/phase、profile、sealer、模板、预算与协议；五 Rust overlay 保持此前两方已审原字节。独立 peer 亦已逐行重建 draft→final 的8个变更块，并核对原测试源码与固定 nextest0.9.137 list/JUnit 接口。

本次实际发布把 ADMISSION 从 false/null 填为 true 与父提交 fc673e64628f205ad23dd8fbfa634f6aa046b184，source freeze SHA 为 2fb823cfa4037d91f35d29efc73d2f23f42bd1f6202c587aaa9fb98715342769。具体 workflow 仅替换唯一 admission SHA，并把第一个 delivery checkout 限定为本准备目录以避免物化无关研究产物；第二个 Runtime837d checkout 仍完整。未改变任何编译、features、锁、测试或资源门。

用户已授权本任务研究、计算和自动推送。本次一次 push 将启动真实 Rust1.95.0/all-target/all-feature locked 构建与新7+原23 nextest 测试；发布时结果未建立。源名单不是实际通过，必须核实际 list、JUnit30/30、原件、退出与后验身份。原全目录迁移、全CI、no-default、release/clippy及生产部署仍未闭合。

TERM/INT 现在在首 phase 前安装并进入有界清理；原 leader 未 reap 前保持group身份。短写先计真实前缀，write/close错误 sticky 失败，另读落盘文件 SHA。原 PDEATH fixture 使用内层 subreaper，自行回收 controller/child，未改它的语义。逐进程限额不冒称整树总CPU/RSS配额，raw prefix、phase wait4、owner CPU和Actions成本分开报告；硬终止/保全不完整不能通过。无真实 SSH/provider/模型调用、无原 owner reset/replacement、无 Runtime ref 或生产状态修改。
