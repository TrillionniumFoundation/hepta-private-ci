# 新 8 内容：编码、同预算方法与三节点停止盲测

这是已冻结八幅新内容上的异质压力测试。图像名单在生成前固定，全部 8 项均保留；不是 iid 自然照片总体，也不能证明排除模型预训练重叠。coins、ihc 的许可依据保留上游原文 “No known copyright restrictions”。公开原件的独立获取已成功，生成尚未执行。

## 不可改变的数据和数值基础

复用已实际运行的 CPU float32 CLIP ViT-L/14、MUNI image encoder、image decoder、原始 feature mean/std、原始 upstream sampler、PrefixCursor、TerminalAction，以及已验证的 Euler8/Heun4 实现。Q.load_muni 仍逐 tensor 绑定原 checkpoint 和 inventory；不使用替代网络。沿用原三枚固定 seed 已保存的 flow noise 和 posterior epsilon，只重新计算新内容的真实 CLIP/encoder 输出。没有新随机抽样，没有训练，没有跨设备对照。

原图、解码 RGB、官方 224×224 预处理与旧 8 图的字节重复检查均已完成；全部新图通过。进入编码前与编码后再核查同一固定 acquisition receipt、图像字节及来源 manifest。CLIP 特征不作输入端 L2 归一化，先按原统计标准化，再调用原 encoder 和 split_posterior_features(encoded, -2.)。sampled context 严格使用 mu + exp(logvar / 2) * 原 posterior epsilon。

## 分阶段信息边界

1. **编码**：一次 CLIP batch8、一次 encoder batch8。context/noise 写入各 cohort 独立 policy 输入包；raw CLIP、standardized target、mean/std 写入 `EVALUATION_ONLY_TARGETS.npz`。只保留编码证据，不生成端点、不计算质量。此阶段可早于旧 8 拟合完成，但新 8 编码值也不得参与参数拟合。
2. **固定生成**：只读取 context/noise、模型、固定时钟和成本。旧 8-only 训练规则及系数必须先冻结并由精确 SHA 绑定启动请求。生成 12 cohort 的全部 5 类端点，保存真实 trace 和每节点状态，不读取 target、不计算/打印质量。
3. **盲决策**：law 的已冻结策略逐次只接收当前节点观察。只读该节点的 x、同一 cohort 的 c/z、当前 u、owner/revision/budget/remaining/terminal reserve 和有效 eta。未来节点、FINISH 端点、seed、posterior/condition 标签及全部质量均不进入 selector。先冻结所有新 8 decision receipts。
4. **解封评分**：独立只读评分程序在绑定完整 decision receipts 后，才读取 evaluation target/endpoint 包。完整报告所有 cohort 和所有方法，包括失败、不改善、相反指标方向和全部预算支出。旧 8 规则/参数与新 8 决定均不因评分修改。

存储隔离是可审计的信息边界，不宣称 operating-system 安全沙箱。生成程序本来可以访问用户输入，但此实验禁止把 reconstruction target 偷渡给动作选择；policy 的实际文件访问记录与源码需独立审阅。

## 共享 prefix 的真实分支执行

每个 cohort 只创建一个 master PrefixCursor，预算上限 16，固定 25-step clock。保存 k0，推进至 k1 后保存，再由同一 master 推进至 k7。该 master 总共只做 7 个 Euler 小步，即 14 batch NFE。

每个 k0/k1/k7 checkpoint 都用原 PrefixCursor.save 保存、核查并恢复到独立一次性分支。分支继承已付款 prefix state，不调用任何之前的 model step；分支各自只调用一次原 TerminalAction.finish，分别以 cap 2/4/16 约束路径总费。FINISH 是当前 u 直接 Euler 到 1，不把中间状态改名为终点，不复用未许可的缓存 velocity。三个 FINISH 都实际新增 2 NFE，原 checkpoint 字节保持不变。一个 branch 消耗不会关闭继续生成反事实数据的 master；这是明确的离线数据采集分支所有权，不是线上策略可以同时消费多个相互排斥动作的承诺。

Master checkpoint 以 cohort_000 等不含 seed/condition 的 collector path 名称标识。k0/k1/k7 节点分别记录 snapshot_revision 0/1/2；它只计采集快照顺序，k 计 master model steps。采集器没有调用 shared-owner begin/commit，不能把这个 revision 冒充线上 owner 的 0/2/4，也不能由采集快照恢复可花费预算。后续 policy 在受核验的增量账本上进行离线盲决策；线上 owner 执行是单独的合同与实验。节点 observation 单独保存，不打包未来节点供 selector 一次读取。保存全部实际 master velocity 供独立账本复算，当前策略无需额外 field 或未来 velocity。

Euler8 与 Heun4 均从该 cohort 的同一原 noise/context 出发，沿用已验证的固定实现；每条完整路径新增 16 NFE。Heun4 的最后第二斜率确实调用 u=1 的原 v-field。所有方法返回真实 u=1 端点。

## 完整费用

| 每 cohort 实际采集项目 | batch NFE | sample NFE |
|---|---:|---:|
| 唯一 master prefix 到 k7 | 14 | 112 |
| FINISH(k0)、FINISH(k1)、FINISH(k7) | 6 | 48 |
| Euler8 | 16 | 128 |
| Heun4 | 16 | 128 |
| 合计 | 52 | 416 |

12 cohort = 3 个原 seed × mean/sampled × matched/cyclic-shift-1。所有8图共享一次 cohort 动作，不作逐图路由。总计 **624 batch NFE、4992 sample NFE、312 次实际 CFG field**。60 个 batch 端点、480 个图像 feature 端点；没有生成真实像素、音频、文本或视频。

每 conditional batch8 的 Linear MAC = 553,648,128；每 unconditional = 544,210,944。312 对合计 **342,532,030,464 decoder Linear MAC**。真实新内容编码另加 **648,102,150,144 CLIP dense MAC** 和 **239,075,328 encoder Linear MAC**，已知范围合计 **990,873,255,936 MAC**。这些计数不包括非 Linear 操作、I/O、完整媒体 decoder、服务开销、内存或硬件指令，不称完整 FLOPs。

按单个策略部署路径归因，停止在 k0/k1/k7 的路径费用是 2/4/16 NFE，增量分别为 0→1 的 2、1→7 的 12、FINISH 的 2；prefix 不重复扣款，继续必须保留 terminal reserve2。这个部署路径归因不能冲抵实验已实际花费的 624 NFE；未选的反事实分支不退款。

## 可验收证据

保存原始网络获取与执行请求、start/status/read 以及失败响应；封存原件 ZIP 和全部成员 SHA/CRC。科学阶段保存每个真实 enter/complete 事件、逐层 Linear MAC、条件/无条件 trace、全部实际 velocity 与 accepted state、所有节点与 checkpoint、全部端点、前后模型 tensor hashes、实际资源与全 stdout/stderr。

预计 flow trace 624 事件，master/FINISH/两个 integrator 共 312 个 field；accepted states = master84 + FINISH36 + Euler96 + Heun48 = 264。Heun 在 u=1 的实际 model calls 共24。所有浮点状态采用原源码运算顺序逐字节校验；无新增模型调用用作“验证”。各源文件、protocol、encoder manifest、policy freeze 与 runtime request 独立绑定 SHA。

有界 CPU 计划：encoder source300s/outer360s，generation source600s/outer660s，分别 aggregate MemoryMax4GiB、CPU100%、nice15、单 torch 线程。继续优先检查正常 Colab/Kaggle；目前正常 Colab exact-input/file-size 合同不能容纳原 1.315GB MUNI 权重，不能把 readiness 当成资产已可用，更不改账户、锁、quota 或资源上限绕过。现有原 CPU venv 是已验证的具体 fallback。

唯一 idempotency key 和 create-only 目录约束每一阶段。任何异常、部分完成或 unknown 原样保留，只调和同一 job，不重新采样、重启科学阶段或换参数修饰结果。独立 reviewer 不导入 producer，不重跑模型，用原始数组、trace 与 source arithmetic 复核；学术结论不能由自报 complete 或 summary 单独支撑。

本试验不证明全模态能力、全局 NDU 最优、收敛阶对实际网络的统一误差界、统计总体泛化、训练有效性或墙钟加速。它关闭的有限问题是新固定内容上的真实编码、同预算积分对照，以及旧内容训练策略在新内容三节点停止决策上的前瞻评价。
