# 128 个保护 hidden 的实数满秩：唯一实际验证

## 结果与直接含义

固定原始矩阵的**实秩为128**。唯一运行在模数65521下得到128个主元，完整变换矩阵E与RREF已保留；独立整数矩阵乘法核得EA≡I。两个F32到整数模表示逐词一致，四个手写2×2控制全部通过。

[完整140176B原stdout](ACTUAL_STDOUT.json) 的 SHA256 为 `28af33650f72d4296a59e8f9e1453239f277c4bc55a97ec89e24f0ac202437d6`，包含完整E、RREF、控制与计数。[Root原记录核查](ROOT_POSTCHECK_V1.json)的29项均通过；只重读原记录、比较字面控制和序列化见证身份，没有再次执行F32解码、消元或EA乘法。

矩阵行是同一128维特征中的旧32保护、旧32新增父hidden和新retention64父hidden。它们全部已经曝光，来源及原件身份见[固定输入](../input/INPUT.json)。

对于这一固定特征提取器，若只修改一个共同静态线性head、不改bias，并要求这些保护点的理想实数logits完全不变，则
`ΔW Hᵀ=0` 与 `rank(H)=128` 推出 `ΔW=0`。
因此，严格精确保留约束下不存在非零的共同head更新。输入依赖Cell选择属于不同函数集合，可以在不同输入使用不同更新；本次结论为这种区分给出一个具体实例。

这不是原1/5000非零容差的不可行性结论，也不推出FP32逐位输出保持只能由零更新实现。它不限制更换body、bias或使用条件patch，更不证明历史全参数唯一可辨识。满秩也没有给出条件数或最小奇异值的数值下界。

## 固定对象与独立检查

原输入JSON为95559B、SHA256 `04756c8354112a3c43253864760d30a3c1b3a204e5f4739f62f8f20e866add04`；矩阵65536B、SHA256 `1db117d13202d56df5c1f2e3f8acab5aee292ffd62f8ddd7c5caa71775c7957e`。有限F32按精确dyadic解释，A=2^149 H为整数矩阵，没有浮点秩容差。

| 已完成检查 | 数量或结果 |
|---|---:|
| 固定实际128×128消元 | 1 |
| F32词：每种独立解码 | 16384 |
| 两条逐词模表示核对 | 16384通过 |
| 原旧段row SHA核对 | 64 |
| 固定2×2控制 | 4通过 |
| EA逐项等式，含控制 | 16400通过 |
| 主元逆的乘回核对 | 132 |
| 额外模数 | 0 |
| 模型、NPZ、gate、RNE、候选构造 | 全部0 |

规范u16LE的E为32768B、SHA256 `456062d3e827d82807ad21b627484100db2a2b670ef02160a4996477805eb9e6`；RREF同为32768B、SHA256 `b6bd95d326d7f6f3afe38b7bb84b05b9e3607dd0e909ad9a889bdfff6305ac63`。Root核对完整RREF为字面单位矩阵及两个序列化身份；原程序的独立EA乘法是实际科学验证，二者口径分开。

四控制包括换行、冗余行、零矩阵以及diag(1,65521)。最后一例模秩1而实秩2，阻止把模秩不足误读为实亏秩。协议允许该弱结论正常完成；没有按结果替换模数或输入。

## 原实现、资源和费用

[原core](../source/rank128_core.py)、[原runner](../source/run_rank128.py)、[源冻结](../SOURCE_FREEZE_V1.json)、[完整推导](../THEORY_AND_SCOPE_V1_ZH.md)及[协议](../EXECUTION_PROTOCOL_V1_ZH.md)均保持执行前字节。

实际主要算术16,843,555，低于固定解析上界16,852,218和预操作门20,000,000。每种组合算术的attempted/admitted/returned/validated一致；未把位操作、比较、哈希或解释器指令列入该计数。实际解码整数最大156bit，理论固定上限277bit。

ROG正常H进程终态succeeded/exit0，stdout140176B、stderr0，完整持久，无截断。运行器最后序列化前快照为：

| 快照口径 | 实际值 |
|---|---:|
| user CPU | 2.8400119999999998 s |
| system CPU | 0.00899 s |
| CPU合计（六位小数） | 2.849002 s |
| 峰值RSS | 21272 KiB |
| runner主体wall | 2.8237882600005833 s |

CPU为同PID累计值，包含此前staging；wall从runner初始化后计。两者都不是H控制器整体成本，快照不含最终序列化/最后stdout。完整H进程CPU/RSS未知，不能补零或把这次运行当其它方法的速度对照。

资源限制为单CPU、nice15、CPU30/35秒、AS256MiB、runner内部45秒、H整体50秒、stdout256KiB。正常H MemoryMax为384MiB；更严格的进程AS仍为256MiB。

## 同PID运输和完整留存

[STAGE_AND_EXEC_V1.py](STAGE_AND_EXEC_V1.py)在新独占目录create-only写入两源和固定输入，完整核SHA，随后复核同fd输入、回卷并继承为stdin，再以os.execv进入原runner。没有额外Python子进程或科学重试。[独立运输审阅](../../protection_hidden_rank128_stage_peer_v1/STAGING_STATIC_PEER_V1_ZH.md)和[Root准入](ROOT_ADMISSION_V1.json)分别保留。

原[STAGING_RECEIPT.json](STAGING_RECEIPT.json)仅表示即将exec，不用它宣称运行成功；成功来自[H权威终态及完整传输记录](H_TERMINAL_AND_TRANSFER_PUBLIC_V1.json)与原stdout。两件科学源的运行前后身份一致；完整输入stdin身份与冻结原件一致。

stdout按独立字节offset完整读取九段。中途两次只读连接关闭，没有返回科学字节；随后只补读相同两段，0重跑。保留公开的失败类别和计数，省略私有网络地址和启动nonce。原stdout已完整保全，不能把一次执行误计为多次统计样本。

本地计算在正常Colab所有权拒绝和Kaggle认证未就绪之后进行，未绕过云所有权或修改账号。它是有界普通线性代数验证，不消耗模型环境。
