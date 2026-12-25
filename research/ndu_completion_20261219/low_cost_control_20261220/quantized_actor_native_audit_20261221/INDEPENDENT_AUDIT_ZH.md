# 18 个真实 HIA 整数 actor：保存结果的独立审计

## 结论与执行边界

独立审计首次执行通过，实际审计进程退出码为 0，没有解析失败或补跑。审计仅读取已经完成的资格原件，以标准库 Python 整数、Fraction 和保存的随机数状态重新计算；没有加载 ELF、调用生成器、导入 NumPy、导入科学原 oracle、编译或运行新资格。审计自身约 5.15 秒的耗时不能作为部署性能数据。

科学源发布身份为 c4af43003921c5f4a7635deeb09b907d2fe5b01e。原始运行清单 SHA 为 c1689a6d26cc8fb101eb26399990774c1e9c4554d5930812825a0a161f9a5568，执行收据清单 SHA 为 659d5a4e8e3dcb8efd4ee13bd9cb944f43504593f6e6033062cb6230c71ec21f；两者与公开投影逐字节绑定。原始目录未被修改。

## 实际核验结果

| 范围 | 独立复核结果 |
|---|---:|
| 原运行成员，不含最外清单自身 | 1,051 个，81,538,805 字节 |
| 分层完整清单核验 | 113 份 |
| 完成阶段 | 18 build + 18 integer + 1 fixtures + 18 paths = 55 |
| 每阶段父进程 wrapper 返回、driver 返回 | 均为 0 |
| 55 阶段及最外层最终子进程状态 | 均为 ECHILD，complete=true、observed=[] |
| 整数资格调用 | 4,104：3,564 正常、540 预声明拒绝 |
| 非 native fixture | 978 输入 + 414 动作边界 + 55 菜单 = 1,447 |
| 路径请求 | 1,080：288 准入拒绝、792 实际路径 |
| 实际路径 native 决策 | 1,318，全部满足严格动作判据 |
| 实际路径 F64 回退 | 0 |
| 政策 Linear MAC | 6,704,256 |
| 独立复算 token 抽样 | 1,318，token 与完整最终 RNG 状态均一致 |

审计执行了 2,920,269 个内部断言，包含逐乘积、逐累加和字节身份检查。这不是新增科学样本、训练步或实验数量。

## 终态和字节完整性

文件集合与每个成员的字节数、SHA-256 均重新核对。dispatch COMPLETION 记录实际 wrapper 返回并绑定 SPEC、stdout/stderr 和 owned-stage 清单；owned-stage 再绑定科学输出清单及 RESULT，分别核 wrapper、driver 和科学结果，不将某层 passed 单独当作全部完成。

每个 owned 阶段和最外层均核对 9 个有序事件：初始 ECHILD、创建自己的 leader、观察未 reap 的成功退出、同命名空间与进程组前置条件、SIGKILL 尝试和返回、reap、最终 ECHILD、结果发布。成功 signal 系统调用不能解释为杀死活跃计算，日志此前已经观察到 leader 正常退出；这也不是任意超时或逃组后代都能被终止的证明。

可回读的最外执行证据是 collector 的实际 Popen.wait 返回及完整 stdout/stderr。执行代理另在会话中观察到工具 session 92283 / chunk 7c477d 的 exit 0，但未另存原始工具回包。本审计没有补造工具原件、查询或操作进程，也不将会话观察升级为已保存工具证据。

## 整数核与判据

每 profile 的 cases.jsonl 恰有 456 行：228 个 before_call 与 228 个 returned，索引和标签完整配对。独立重建全部自有输入、输出分配区及前后保护区、结尾字节；正常调用只允许写 24 字节输出，拒绝须保持两块分配区全部字节。完整 u64 返回再拆分高 32 位 ABI 和低 32 位 Core 状态。

198 次正常调用覆盖零向量、上下界、每坐标正负边界、交替符号与相邻自有区域；这些是预声明调用，不一定是互异向量。独立整数从 profile.integer_weight/integer_bias 重算三列点积，并核每个乘积与累加界。30 次拒绝包括长度、foreign extent、空指针、重叠和整数越界，状态按实际选项独立推导，未只信任 expected 字段。

另从保存的 F64 权重/偏置十六进制值重新计算选定 s/t 的 ties-even 系数、输入盒、累加上界、三个误差界和严格 gap 阈值，没有重新选择 s/t。414 个动作 fixture、978 个输入 fixture 和 55 个完整 576 MAC 责任菜单均与独立计算一致。

## 路径、费用、公开信息和随机序列

每条实际路径由原始 features_hex 独立精确 RNE、整数点积，再用 Fraction 重算原始 F64 参数代表的精确实数线性 logits。1,318 次访问的严格 gap、实数 argmax、输出整数及原生自有缓冲区均吻合；公开 token、图像、used、剩余预算坐标和可见 confidence 与保存轨迹一致。

菜单用实际 B 计算，每次调用前预留当前 576 MAC 和必要后继责任。本次每次实际只执行 288 MAC native 点积，因此只计 288，未将回退预留当成已发生费用。逐条核所选 refiner、Linear 次序、batch-one 形状、STOP 载荷、强制结束和累计预算，均在预算内。独立观测含 4,242 次生成器 Linear；政策 actor 合计 379,584 MAC，生成器合计 6,324,672 MAC。

对 F64 影子，只从已保存 logits/probabilities 核对应 argmax 与同状态动作差异，没有重做 BLAS 点积或 NumPy softmax；对精确实数 logits 则完整独立 Fraction 点积。三种同状态参照动作差异均为 0，不能推导整个输入域与旧 F64 softmax 普遍等价。

RNG 从每条保存的 PCG64 state/inc 开始，独立整数递推 uint64 并转 double，再按保存概率逐项浮点累计、末项归一化、严格右侧 CDF 查找重算 token。完整最终 state 与缓存字段全部相同。六个 seed/input 组的初态在所有对应请求间一致；没有重新构造 SeedSequence，因此不是 seed 到初态映射的独立复算。

固定一手依据为 NumPy v2.3.5 的 [pcg64.h](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/src/pcg64/pcg64.h)、[_common.pxd](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/_common.pxd)、[_generator.pyx](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/_generator.pyx)。primary_sources 保存读取回执和字节；_generator.pyx 保存的是准确的 740–1000 行窗口，其内容摘要不冒称全文件摘要。这仅用于功能互操作核验。

## 覆盖限制和交付

实际路线为 STOP 266、T 515、TI 11；I、IT 都为 0。没有真实路径进入 ambiguous-margin 或 outside-domain F64 回退。fixture 的判据边界检查不能替代真实回退执行覆盖。792 路径仅使用两个先前已用训练输入及预声明预算/坐标，不构成新泛化证据。

审计未读目标图像或标签，不评价生成质量，也不重执行生成器推导终端图像。图像只核数值域、字节身份、输出事件和 STOP 载荷保持。整数 actor 闭合不表示完整生成器或 encoder 已原生化，不证明全局 NDU 最优。原路径时间含诊断、资格和持久化，不能据此宣称部署加速或端到端延迟收益。

run_v1 保存首次结果及逐项记录，source_v1 与 SOURCE_FREEZE_V1.json 绑定实际审计源码。ORIGINALS_RECEIPT.json 记录对 raw、execution、public 共 1,072 个文件、81,993,675 原始字节的完整归档与逐成员解压校验。最终交付包直接从这些原件和本审计目录生成，未复制原目录或执行文件；中间压缩包装不重复嵌入。最终包名为 Hepta_NDU_Real_Actor_Qualification_20261221.private.tar.xz，精确成员、字节和包摘要由随附 DELIVERY_RECEIPT 单独记录。归档承诺文件字节，不声称保留原文件模式。
