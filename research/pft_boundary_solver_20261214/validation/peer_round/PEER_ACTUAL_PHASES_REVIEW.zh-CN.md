# 两宿主实际包与独立 raw oracle：阶段 1–2 审阅

本次审阅使用已经收回的真实 ROG/Colab 包，没有用本地 preflight 包替换实际输入。ROG 最后接收 Colab 包并独立求解的阶段 3 回执在写作时尚待审阅，因此这里只给出已经核实的阶段 1–2 结论。

## 1. 收回内容与输入路径

ROG phase 1 的 ZIP 为 27,104 B，SHA256 `40faf84403985d2df227bf56d2d24d94c3b91f205cce9adfb52ec17acd2ae008`。独立核对了全部 9 个成员的长度、SHA 和提取文件原字节，以及五个输入与冻结源/ROG 配置的原字节一致性。summary 与 core result 解析后完全相同。

Colab phase 2 的 provider receipt 为 `COLLECTED`、compute succeeded。独立核对 3 个 provider artifacts、ZIP 全部 10 个成员及其提取文件；ZIP 为 44,966 B，SHA256 `1159a9b9ffd73043b1a13f5ce674c634c86e7ef6e350353a157ede1be221acc9`。六个实际输入与对应冻结输入逐字节一致。

| 实际包 | 长度 B | SHA256 |
|---|---:|---|
| ROG own packet | 27,804 | `e19a5ea799c42657fe48d202c41d187ada09c615567e8d01bc511a7249b013d4` |
| Colab own packet | 27,830 | `cfaa075450b9d42e1a70665173f4bde033ba5c5425b2794bf7e033087daabacd` |

Colab 实际 `peer_packet.json` 就是表中的 ROG 包，逐字节相同。实际 `own_config.json` 只含 Colab 角色配置；冻结 worker 的 AST/PAYLOAD 静态审阅与实际收回输入一致，未放入 ROG seed 或 ROG 原始行。两端共同契约、peer 核与 affine 核均与既有冻结源相同。

ROG/Colab 分配各 384 个不同 ID，两集合不相交。core result 中 `own_raw_rows_present=true`、`peer_raw_rows_present=false` 与核对的输入路径一致。这里证明的是指定程序的输入内容与计算路径，不能据此推成数据隐私或开放参与者身份认证。

完整 JSON 记录为 `PEER_ACTUAL_ROG_AUDIT.json` 和 `PEER_ACTUAL_COLAB_AUDIT.json`。前者中最初的 worker 输入审阅状态保留当时仅做静态检查的含义，阶段 2 的实际收回结论以后一记录为准。

## 2. 唯一一次实际包 raw-row oracle

在审阅宿主调用冻结的 `qualify_peer_round.py` 四参数模式，提供两个 actual packet 文件。执行前写定 `peer_actual_oracle_20261214/input_manifest.json`（SHA256 `78a2d0f77fa6c9d574bb5eb2891bfab44a397d542dec9f64413de8dc0636caab`），固定科学源、参考配置与两个真实包。

这一模式只在审阅宿主重建参考规范原始行，不在远端重新生成 peer 的行。它把收到的两个统计包交给原求解器，又用独立 raw Gram/RHS 构造与 Gauss–Jordan 消元验证全部结果。没有再跑 `actual_packets_used=false` 的 preflight。

已检查且全部成立：

- 768 行计数符合协议；
- 全部规范 Gram 和 RHS 与独立原始行计算精确相等；
- 9×3 的全部 27 个权重与独立消元精确相等；
- 两种包次序产生相同的完整候选规范字节；
- 该候选的完整规范字节与实际 Colab result 内的 candidate 相同。

候选 SHA256 为 `a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5`，normal residual 为 `0/1`。原有 7 个拒绝控制与一项对称 Gram 造假重哈希后仍被接受、改变权重的反例保留。actual oracle 的 wall 为 0.172225600 s、CPU 为 0.172225706 s；此数值不作训练加速对照。

`peer_actual_oracle_20261214/results.actual.json` 的 SHA256 为 `17ccac4d221d5b1410fd279e3200d198a677d3f02a49a66089d19e856611072a`，`actual_packets_used=true`。原始行生成律与 worker 共享，因此这验证独立代数/求解路径，没有独立证明合成数据规律或真实任务质量。

## 3. 实际时间口径

| 阶段 | generation/statistics wall ms | solve wall ms | core main wall ms | 外层子进程跨度 ms |
|---|---:|---:|---:|---:|
| ROG 生成 | 52.501617 | 不适用 | 53.572818 | 94.461104 |
| Colab 生成并归并 | 138.792776 | 17.145747 | 271.904523 | 341.727522 |

局部 timer 的已知范围仍按 `PEER_TIMING_ERRATA.zh-CN.md`：generation 不含后续包/ID size 编码和写盘；solve 从 `check_common` 之后开始；core main 包含额外故障控制但不含自身最终结果写盘；外层子进程跨度包括子进程写盘，排除随后 ZIP 和完整控制面。不能把某一列写成完整训练或通信成本。

## 4. 接受结论与剩余边界

在固定共同契约、真实可逆仿射坐标关系、明确 ID 分配和固定二次读出目标下，已验证 ROG 生成统计量、Colab 接收该真实包并与自己统计量归并求解，且结果和独立全行参考一致。统计包结构和 SHA 不能证明统计语义真实，保留反例已明确展示这一点。

阶段 3 仍需核对实际 ROG 输入包、无重新生成 peer 行、完整候选字节及回执，而不只比较摘要字符串。该有限合成目标还没有成为全模型参数求解、任意异构特征对齐、开放网络共识或端到端训练加速结果。
