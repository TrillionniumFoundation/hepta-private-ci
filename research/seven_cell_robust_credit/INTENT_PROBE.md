# 两层计时怎样定位可省的工作

[首次计时](INTENT_LOAD.md) · [外层探针](intent_marks.py) · [内层探针](intent_driver_marks.py) · [原始分段](intent_strict_marks.json) · [驱动分段](intent_strict_driver.json) · [独立复算](intent_probe_audit.json)

先在单核条件下生成一份独立 Rust 夹具，按语句逐个插入观察点，去掉插入必须逐字节回到原文件。再在隔离的研究副本中对 `native_app_server.rs` 和 `native_terminal_learning.rs` 做同样处理，编译后从原件恢复并核对摘要。两种构建各测限额与常规条件下的六批，常规原件见[外层](intent_standard_marks.json)和[内层](intent_standard_driver.json)。每一批重新建立服务，用同样的 16 个任务、一次公用初始化和完整的末端确认。24 批均与预期回执一致。计时器访问单调时钟和本范围 `cpu.stat`。读取计数器、写诊断和系统调度都有代价。诊断构建不参与截止时间通过率。

| 限额下的区间 | 中位墙钟 ms | 中位范围 CPU ms |
|---|---:|---:|
| 外层启动与配置 | 488.40 | 107.27 |
| 外层公用首个任务执行及学习 | 199.87 | 60.91 |
| 外层另 16 项登记 | 11.51 | 9.19 |
| 外层另 16 项执行及学习 | 3,094.87 | 773.85 |
| 外层另 16 项快照读取 | 1.80 | 2.56 |
| 内层另 16 项连接与初始化 | 1,089.9 | 290.61 |
| 内层另 16 项创建线程 | 204.1 | 54.32 |
| 内层另 16 项开始回合 | 177.7 | 63.98 |
| 内层另 16 项观测 | 1,435.4 | 351.66 |
| 内层另 16 项提交 | 47.8 | 10.69 |

两层来自不同运行，表列的是各段中位数，不直接相加。复算程序检查每个驱动段和对应请求的外部范围。CPU 是范围内所有并发工作之和，可能跨线程，也可能在两个读数间批量更新。0 微秒不能解释为真正零成本。外层限定在计时标记内，内层只合计后续 16 项。

外层六批计时区间耗用 5,788,933 CPU 微秒，其中 4,676,125 微秒用于后续执行及学习。内层两段合计占该次驱动计时的约 78%。在同一运行范围，对一项优化若要求总 CPU 减少 $r$，且只有这两段的工作可改变，按该次分解必须让两段合计至少减少 $r/0.78$ 的相对工作量（当 $r$ 按内部总量计）。该估计依赖不改变其余开销的假设。

[初始化处理](../../codex-rs/app-server/src/request_processors/initialize_processor.rs)与 [HTTP 客户端](../../codex-rs/login/src/auth/default_client.rs)都会构造 User-Agent。平台识别依赖 `os_info` 3.14.0，在 Linux 上可能启动外部程序。于是优先测试[仅固定平台信息](PLATFORM_PLAN.md)，而保留每次新连接、新线程、独立许可与签收。分段数据本身不能确定具体函数贡献。进一步归因需要改动前后同负载比较。

复核汇总可运行 `python3 -B -S intent_probe_audit.py "$PANEL" | cmp - intent_probe_audit.json`。重新计时需在独立工作树中生成试验源，`intent_marks.py` 接收原测试和新测试文件，`intent_driver_marks.py` 接收 worker-host 源目录和新输出目录。只在内层构建时使用生成的两个文件。用[同一构建选项](INTENT_LOAD.md)编译新测试，再将原计时命令中的程序分别改成 [intent_segments.py](intent_segments.py) 和 [intent_driver.py](intent_driver.py)，同时传新测试二进制、新测试源、原面板、新输出路径及条件名。
