# Pocket4 V93 只读状态：内存门已满足，当前受训练与前瞻窗口约束

**本次正常 HeptaRuntime 只读检查显示，没有正在运行的训练或预测 worker。训练状态为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，当前原因是 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。** 队列为 114 个完成、2 个失败、0 个 RUNNING、0 个 ADMITTED。不能把累计完成数写成 114 次连续参数优化：原控制记录明确每个 job 从指定父模型起步并重置 optimizer。

| 项目 | 本次实际观察 |
| --- | --- |
| 可用内存 | 11,814,334,464 B |
| 最低内存门槛 | 8,589,934,592 B |
| resource blockers | 空 |
| 当前训练阻塞 | 训练与 forward 观察窗口无法同时容纳 |
| active prediction workers | 0 |
| 自动交易 / broker orders | false / 0 |
| adapter | 9,988 B；原 SHA 未变 |

旧 V90 的内存不足状态保留为历史观察，已不描述这次读取。当前没有资源阻塞不代表行情源已修复或前瞻质量合格；状态内日历/窗口门与数据源资格是不同条件，不能由内存恢复相互替代。

adapter 的完整 SHA256 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，仍是本研究冻结分析的同一对象。evaluation 累计记录 71 个 rejected、1,005 个 observed、3,431 个 censored；这些计数不替代候选级前瞻有效样本。当前旧候选登记仍有 NO_FORWARD_TRIAL / 0 future observations，不能将其读成已经经历前瞻质量拒绝，也不覆盖主分支另封存的 WATCH226。

两个完整状态文件分开读取，adapter 另做 file_info，所以这不是跨文件原子快照。control 文件 7,236 B，SHA `a984a4ba5bd5ccf026ea8115edf9424cd0fe5d034b09664b82d6f4558c00de5e`；evaluation 文件 2,893 B，SHA `b178369974468491335351c2ff2cf9f6afdad6ff632e812da6723617083ee225`。版本 token 与完整公开投影见 [PUBLIC_SUMMARY.json](PUBLIC_SUMMARY.json)。设备生产时钟原样保留，不当作用户日期或本轮持续研究时长。

## 后继输入快照：进程存活但没有报价

另外一次完整读取input/status.json，2,837 B，SHA `f0dc7b529ed0c3b46b3148e4920ec2ed505baeb08785150fd2b2f4d3a8488ab8`，显示collector进程RUNNING，但其当前segment为230条FAILURE、0条QUOTE，230次均归类 `SOCKET_CONNECT_FAILED`，有效捕获比例为0，data_state仍为CAPTURE_UNAVAILABLE。这些是捕获尝试数，不是230次独立市场更新。[完整安全投影](INPUT_FOLLOWUP_PUBLIC.json)

独立只读network_inspect发现现有broker常用TCP端口有监听，但采集器使用的是Unix tool gateway；TCP监听不证明tools.sock、execution恢复或authoritative quote已就绪。原始网络详情私有保存，不公开无关地址或设备。

此前[采集根因链报告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/hepta-pocket4-capture-diagnosis-20261221-0b80-r1)将当时故障收窄到execution恢复校验拒绝、gateway未就绪和tools.sock缺失。本轮新快照仅确认连接失败持续，未重读原账户/订单生命周期，也没有将旧catchup具体分支冒充新的已证明根因。修复采集必须沿真实恢复合同处理，不能把清空账本、解除hold或放宽校验当作权重研究步骤。

本次观察无训练启动、无模型加载、无前向、无参数写入、无服务变更、主动socket连接、broker请求或订单。ACT末层诊断使用已保留研究输入，并未对Pocket4生产进程施加计算或修改。
