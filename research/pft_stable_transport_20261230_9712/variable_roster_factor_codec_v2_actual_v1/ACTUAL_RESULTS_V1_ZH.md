# V2 可变 Cell 因子格式：唯一实际资格与完整保全

## 实际结论

固定准备树 `71ee38ffb901cc6540fd22e46fc27dbcae4480d5` 的 46 次公开 API 调用已完成：12 次正常返回，34 次指定非法输入拒绝，46 个样例全部符合冻结预期。独立静态审阅完成后仅派发一个科学子进程；没有重跑旧 V1、旧资格、真实模型、门查询或优化器。

原始 [CHILD_STDOUT.json](CHILD_STDOUT.json) 共 321670 字节，SHA256 为 `95744b3b46ba001da6759cf736f4d51549c030edfbf6e6eb25103833f701c15e`。完整 [OUTER_RECEIPT.json](OUTER_RECEIPT.json) 共 5034 字节，SHA256 为 `fa50a4ccaa15cbf601a26115da51242686009e9f0e9b8f64e1f021c499d172da`。stderr 为零字节。H 正常终态为 succeeded/exit0，两流完整、持久、无截断；启动键和终态投影见 [H_TERMINAL_PUBLIC.json](H_TERMINAL_PUBLIC.json)。

[Root 后验核查](ROOT_POSTCHECK_V1.json) 的 128 项检查全部通过。该核查只读原存记录，核对冻结原文、指定错误码、完整字面浮点词、packed body、原 payload 前缀与资源记录，没有再次调用科学 API。

## 实现已经覆盖的合同

[原始实现及 API](../variable_roster_factor_codec_v2_prepared_v1/API_AND_BOUNDS_V2_ZH.md) 定义 N=1..64、允许零平方半径的版本格式，容器大小 192+544N 字节。每个原 544B record 保持其定义；parent/context/roster/generation 绑定显式检查，结构编码与数值解码分别报告。

五个入口分别为结构编码、精确数值解码、12 项旧载荷导出、结构追加及新 packed gate-body 编码。精确解码使用固定整数尺度与 F32 ties-to-even，全部候选由整数表达式生成；该版本不调用 GCD。

有限资格实际覆盖：

| 项目 | 本次原结果 |
|---|---|
| N1、R0 解码 | 384 个输出词与完整字面期望相同 |
| N64、R0 解码 | 24576 词、98304B patch 与固定字面期望相同 |
| 打包 gate-body | N1 为552B，N64为33312B，完整字节符合独立布局期望 |
| F32 边界 | ties-to-even、奇偶舍入、负微小数舍为负零、精确抵消为正零 |
| 非零次正规 hidden | 范数整数单位为1，量化中心为零，零增量输出为零 |
| 原真实12项载荷 | 只进行6528B原字节包装，容器6720B；未重新数值解码 |
| 追加第13项 | 容器7264B，generation 7→8，原6528B前缀和旧roster条目原样保留 |
| 格式半径上界 | codec接受2^57；gate-body接受2^55并拒绝更大值 |
| 非法输入 | 长度/数量/重复键/字段/布尔整数混用/代际/非有限数/零原型/溢出等34项按指定码拒绝 |

结构追加没有执行几何分离证明、owner 授权或原子 CAS。body 编码没有实现或执行 V2 HIA gate，没有证明绝对 patch 的 native 输出。V2 的 packed-u32 布局和高位错误码也不能直接交给旧的固定12项 Core。

## 成本与资源口径

| 口径 | 实际值 |
|---|---:|
| 主要操作尝试总数 | 362231 |
| 单调用主要操作最大数 | 215053 |
| 显式检查点整数最大位长 | 2247 bit |
| 完整科学子进程 user CPU | 0.256094 s |
| 完整科学子进程 system CPU | 0.010961 s |
| 完整科学子进程 CPU 合计 | 0.267055 s |
| 完整科学子进程峰值 RSS | 20128 KiB |
| 子进程至确认终态的观察 wall | 0.2675559780000185 s |
| 外层最终回执前快照 wall | 0.288265532002697 s |

完整子进程成本包括解释器启动和最后输出，外层快照不包括最终回执序列化及最后 stdout。两种 wall 重叠，不相加。H 控制器整体 CPU/RSS 和工具通信成本没有直接测量，保持未知；这不是与其它方案的速度比较。

每 API 的 2000000 主要操作门位于 Work.op 执行前；3000000 聚合门在每次调用完成后准入。固定46例的保守解析上界为843326次主要尝试。主要操作不包括所有解释器、哈希或机器指令。详细区别见 [RESOURCE_CLARIFICATION_V1.json](RESOURCE_CLARIFICATION_V1.json)。

外部限制为一个CPU、CPU20/25秒、AS512MiB、wall40秒、唯一5秒清理阶段，stdout准入1MiB、stderr64KiB。实际结果均在限额内。

## 执行与保全

实际使用修订 [SUPERVISOR_V1R1.py](SUPERVISOR_V1R1.py)。原 V1 在静态审阅中发现两个清理等待阶段和超时部分输出丢失问题，从未执行；修订及原件分别保留。[独立外层审阅](../codec_v2_qualification_outer_peer_v1/OUTER_V1_R1_STATIC_PEER_ZH.md) 核对三处精确替换及12件 bundle 身份。

实际目录为 create-only，12件源与输入在执行前后 bytes/SHA 全等。子进程终态已确认并回收。原 stdout 按同一文件 version 读取五段，原外层回执一段；各段、覆盖区间、EOF和全文SHA均核对，见 [BINARY_TRANSFER_V1.json](BINARY_TRANSFER_V1.json)。这项传输只读取已生成文件。

[准入时原件](ROOT_ADMISSION_V1.json) 保留派发前事实，包括当时完整算法 peer 报告尚在保存的状态，不用后来的结果改写历史。

## 与原研究目标的关系

本轮闭合了有限 N、零半径、版本绑定、F32 精确物化与第13项结构追加的实现资格。端点信息本身仍不足以唯一恢复历史全参数；Cell 的结构可表达能力也不自动建立泛化、分布式收益或活动模型采纳。

下一层需要把新 body 合同接入真正的 HIA 索引 gate、独立权重选择和 typed owner 发布；12个真实局部补丁的模型验收单独记录。上述实测不替代这三层。
