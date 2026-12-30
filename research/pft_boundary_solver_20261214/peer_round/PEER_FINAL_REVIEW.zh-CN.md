# 真实双宿主统计交换与独立副本求解：最终独立审阅

三阶段实际产物均已收回并完成独立 readback。**Colab 和 ROG 分别收到对方实际生成的统计包后，按相反的接收顺序得到完全相同的 3,794 B 候选规范 JSON；该候选还与唯一一次实际包 raw-row oracle 完整字节相同。** 这闭合了本固定二次目标的真实跨宿主统计交换、可逆仿射运输与副本求解一致性检查。

本结论限于共同契约固定的 768 行合成固定特征读出。它没有证明全模型直接求权重、任意异构特征可对齐、统计量真实、开放参与者身份或总训练加速。三阶段由同一控制面顺序协调，本实验没有声称已经实现开放网络的去中心化共识。

## 1. 实际数据流

| 阶段 | 实际工作 | 输入中的角色数据 | 收回 ZIP 成员 |
|---|---|---|---:|
| ROG 生成 | 用自己的配置生成 384 行并形成统计包 | 只有 ROG seed；没有 Colab seed 或行 | 9 |
| Colab 生成和求解 | 生成自己 384 行，接收真实 ROG 包，运输和归并后求解 | Colab seed + 实际 ROG statistics；没有 ROG 行 | 10 |
| ROG 副本求解 | 接收真实 Colab 包，使用原 ROG 包独立归并求解 | 两份 actual statistics；没有任一 seed/config 或行 | 9 |

最终 ROG worker 为 115,793 B，SHA256 `251f5f0a26fd34bbe1aaa84e4c22cc9831203d3d7e595cfba353554aa2fcff20`。外层 phase 名称是 `merge`，核心命令模式是 `replica`。已逐行核对核心该分支只读两个包，不调用行生成函数。实际 result 的 `own_raw_rows_present` 与 `peer_raw_rows_present` 均为 false，与 frozen PAYLOAD 和收到的六个输入一致。

两角色的 384 个 ID 各自不重复，集合互不相交。实际包身份为：

| 对象 | B | SHA256 |
|---|---:|---|
| ROG own packet | 27,804 | `e19a5ea799c42657fe48d202c41d187ada09c615567e8d01bc511a7249b013d4` |
| Colab own packet | 27,830 | `cfaa075450b9d42e1a70665173f4bde033ba5c5425b2794bf7e033087daabacd` |
| 最终 ROG ZIP | 44,463 | `b318d023e76573fe6fd7d4c712d9a57b86566b62ac4a68735c0af19eec667fd2` |
| 最终 ROG result | 8,814 | `6598c7ee8f47e96a7ccd1a50bed0613efc1ea5bafa688ced9c9d54d0b9316dbc` |

Colab 收到的 ROG 包与第一行完整原字节相同；最终 ROG 收到的 Colab 包与第二行完整原字节相同。共享源、common、明确非正交仿射映射和非零 prior 均保持冻结版本。接收包不是由审阅宿主本地 preflight 包替代。

## 2. 检查了哪些身份与结果

分别核对了三阶段的原 artifacts。ROG 两阶段的三项 artifact 长度和 SHA 与远端 controller 回报相同；Colab 三项 artifact 与 `COLLECTED` receipt 的 provider manifest 相同。每个 ZIP 的成员集合、全部成员长度/SHA 和已提取文件原字节均一致；没有把内部空 stderr 当成缺失 provider artifact。

ROG 最终顺序为 `[rog, colab]`；Colab 顺序为 `[colab, rog]`。独立比较的是完整候选规范字节，包括权重、规范 Gram、RHS、精度、共同契约摘要、代次、样本集合摘要和 n。先验本身保存在双方相同的 common 中，由其摘要绑定；没有把候选内不存在的 prior 字面字段当作已比较字段。

| 对照 | 结果 |
|---|---|
| 实际 ROG candidate 与实际 Colab candidate | 全部 3,794 B 相同 |
| 两实际候选与 actual raw oracle candidate | 全部 3,794 B 相同 |
| 两端 exact normal residual | 均为 `0/1` |
| 固定共同目标样本数 | 768 |
| 正则精度 | `nλI=48I`，只加入一次 |
| 固定故障控制 | 每个副本均记录同一 7 个拒绝类别 |
| 对称 Gram 造假、重新计算摘要 | 仍被接受，并改变权重 |

三份候选的 SHA256 均为 `a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5`。摘要相同之外，已实际做完整字节比较；最终 readback 没有再运行求解器。

唯一一次 actual raw-row oracle 用两个已收回的实际包执行冻结 qualifier 的四参数模式，结果 `actual_packets_used=true`。它独立从规范原始行构造全部 Gram/RHS，用 Gauss–Jordan 对照 affine LDL^T 求解；全部矩和 27 个权重精确相等。原始行生成律仍与 worker 共享，故这是独立代数路径而非独立数据规律或 held-out 质量验证。结果 SHA256 为 `17ccac4d221d5b1410fd279e3200d198a677d3f02a49a66089d19e856611072a`。

## 3. 真实执行成本的有限口径

| 阶段 | generation/statistics wall ms | solve wall ms | core main wall ms | 外层子进程跨度 ms |
|---|---:|---:|---:|---:|
| ROG 生成 | 52.501617 | 不适用 | 53.572818 | 94.461104 |
| Colab 生成并归并 | 138.792776 | 17.145747 | 271.904523 | 341.727522 |
| ROG 副本归并 | 不重新生成 | 7.506990 | 33.858447 | 70.665161 |

ROG 最后外围 controller 的 worker 跨度为 100.466572 ms，和外层记录的 70.665161 ms 子进程跨度不是同一个量。generation timer 排除后续包/ID size 编码、包写盘；solve timer 排除此前 `check_common`；core main 含故障控制但排除最后 result 写盘；子进程跨度排除归档和全控制面。这些数值不能替代包括部署、排队、回收和失败重试的总成本，也没有用来声称模型训练加速。

## 4. 已分配 ID 的独立传输增量

同一轮另外固定了 `allocated_id_codec`，对两个真实包在审阅宿主完成无损字典编码：ROG 27,804→2,072 B；Colab 27,830→2,098 B。两者均恢复原完整字节，再运行原验证器。它仅消除 common 已分配且原接收器逐项强制相等的 ID 列表冗余，不改求解目标或原验证语义。

基线实际交换仍使用上述原包；codec 没有替换已发出的 worker。其 9 个固定拒绝控制和 Gram 造假重哈希仍可接受的反例分别保留。原核心和第一次资格源没有为 Colab readback 改动；新 Colab 输入另冻结，由薄调用器只运行新输入，不重跑 ROG 或 9 个已记录控制。

完整源码、证明、输入、结果、计时和 15 文件清单见 `allocated_id_codec_20261214/README.zh-CN.md` 与 `DELIVERY_MANIFEST.json`。逻辑载荷减少不等于总网络时间下降：额外编码/解码、生成 ID 和原验证仍有成本，owner/common 的可信分发前提也保留。

## 5. 交付和状态

本报告是对先前阶段 1–2 文档中“等待最终 ROG 回执”状态的追加闭合，旧记录与旧 manifest 原样保留。可直接复核：

- `PEER_FINAL_ROG_WORKER_INPUT_AUDIT.json`：最终 worker 的六个冻结输入和 replica 分支；
- `PEER_FINAL_ROG_AUDIT.json`：最终三项 artifacts、9 个成员、实际包顺序及完整候选比较；
- `peer_actual_oracle_20261214/input_manifest.json` 和 `results.actual.json`：实际输入的唯一一次独立 raw oracle；
- `PEER_REVIEW_FINAL_MANIFEST.json`：本次完整审阅交付入口。

未发现阻止该固定目标接受本轮结果的实质数学或输入绑定问题。闭合的是明确前提下的一次真实统计交换/副本求解链路；统计语义造假、开放环境身份与共识、任意非线性表示对齐及全模型端到端训练仍超出本实验结论。
