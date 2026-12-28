# 两宿主分片统计与双副本求解独立审阅

日期：2026-12-14。审阅阶段为冻结源、冻结输入、ROG 生成 worker 与本地 preflight。实际远端统计包收回后，才补记真实两端执行/归并的一致性；本地 preflight 的 `actual_packets_used` 明确为 false。

## 1. 身份与源码范围

本次逐字节核对共同 `source_manifest.json` 的全部六个文件，并静态解析 ROG worker 的 AST，解码五个 PAYLOAD 条目，没有执行 worker 或重复 preflight。

| 对象 | SHA256 |
|---|---|
| peer-round 核心 | `03a817f01cf9d4a7a5f008e0cdefae719c8e6f03e92c9fbf1a67c4d9875c83a9` |
| 已审 affine 核 | `8ea1f0609840d660a145e295c47359c9dcac25515f48a1b78a064acc1d13db2c` |
| 协议 | `991348ce2fb6b43b476c1f80758826c176693d72702cae5a81bc1b46e808791e` |
| common.json | `b6a10a9c2b3855d643118e9fad397c9ca6407c39aedffab15244594f0c9a70b5` |
| raw-row qualifier | `35dbfb6a3e97e1f65b5273de51e8088e5bc1f788fd7c05da5427a4fe620c11a8` |
| ROG 生成 worker | `196b142457171778221c0e8a8e6ce6ce0d16b071bd6cd8c2defee57ca843c111` |

raw-row qualifier 的 hash 由 preflight 结果单独绑定，没有作为远端 worker 共同契约的一部分。完整静态输入核对记录在 `PEER_INPUT_AUDIT.json`。

## 2. 非正交仿射运输与先验处理

Colab 的明确坐标关系为

\[
 x'_0=x_0+x_1+\tfrac12,\qquad x'_1=-x_1,
\]

其余坐标保持，末尾 bias 坐标为 1。线性部分行列式为 −1，映射可逆且非正交；逆关系是 `x_1=-x'_1`、`x_0=x'_0+x'_1−1/2`。

worker 的规范行矩阵 Z 右乘 L^T 得本地 X，因此本地 G=X^TX、T=X^TY。接收端调用已审 `AffineShard.canonical()`，使用 L^-1 G L^-T 和 L^-1 T 运输回规范坐标，方向与乘法次序正确。这个映射关系由生成步骤明确构造，不是仅根据维度或有限 anchor 拟合假定成立。

两个角色的 ID 分配不重叠、各 384 个，合并 n=768。共同目标是按 n 取均值的平方损失，λ=1/16，故正则精度应为 `nλI=48I`。代码先合并未正则化统计，再只加一份 48I；bias 同样正则化。冻结 prior 为非零 9×3 矩阵，RHS 使用 T+48W0，没有遗漏非零先验或给每个角色重复加入完整先验。

## 3. 独立 raw-row oracle 的范围

qualifier 在审阅宿主读取两个角色配置，重建全部规范原始行，然后单独计算 Gram/RHS、构造原始均值目标正规方程，并用 Gauss–Jordan 求解。远端核心使用已有 affine 的精确 LDL^T。对照同时检查规范 Gram、RHS 和全部参数，强于只比较两个候选摘要。

oracle 与 worker 共享固定数据生成函数，因此它验证独立统计/求解路径，没有独立验证该合成数据规律的科学意义。两角色的数据确有非线性项和确定性噪声，任务仍是固定特征读出；没有真实模型或 held-out 任务质量实验。

本地 preflight 的两种包次序产生相同 candidate canonical bytes，候选摘要为 `a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5`。候选内包含共同契约摘要、代次、排序后的 ID 摘要、n、参数、规范 Gram/RHS 和精度矩阵；时间与接收次序在候选外，所以合法次序变化不会人为改变候选身份。

## 4. 封包信息路径检查

实际已冻结的 ROG worker 只有以下五个输入：

- `peer_round.py`；
- `affine_transport.py`；
- `PROTOCOL.zh-CN.md`；
- `common.json`；
- `own_config.json`，逐字节等于 ROG 角色配置。

其中没有 Colab seed 的字面值、另一个角色配置、完整数据行、qualifier 或包含两角色生成配置的 packager。命令固定为 local 模式和自己的 config。每个输入的长度与 hash 都与 worker manifest 一致。

packager 的后续 generate 模式同样只加入对应 own_config 与指定 peer_packet；replica 模式只读取 own/peer 两个包而不调用行生成。实际第二/第三阶段 worker 仍应按各自冻结 manifest 核对，而不能只根据这一通用生成器宣布实际执行已经完成。

这是程序输入路径的具体核对，不是隐私保证。配置和生成算法可以公开，操作者可以查看两方产物，角色名和 SHA 都不是独立组织身份认证。最终物理宿主结论还需要真实运行与收回记录，不由 `ROLE` 字符串或相同候选摘要单独推出。

## 5. 消息绑定与语义真实性

固定接收路径检查共同契约、source SHA、代次/epoch、角色配置摘要、分配 ID、映射、矩阵形状、规范 Fraction 字符串与 Gram 对称性，并拒绝重复角色、缺失参与者。七个冻结故障控制的拒绝原因与源码一致。

重新计算内容 SHA 后，合法形状的 Gram 对角造假被接受并改变参数。该保留反例准确说明内容绑定不能证明统计量由声明数据产生。当前接收路径没有提供样本真实性、真实 worker 身份、数据质量或开放参与者语义验证。不能把七个受限故障控制扩展为一般对抗网络消息的完整资格。

接收器比较的是规范 JSON 内容摘要。实际 raw 文件的字节摘要和大小仍应由传输 manifest 核对；只有 worker 按 canonical bytes 写出且字节未变时，整包 canonical 摘要才等于实际文件 SHA。

## 6. 字节比较需要同样的 ID 口径

本地测得的 raw JSON 只有 rows 和 targets；统计包则包含完整 ID。每角色的 ID 数组 JSON 为 25,729 B。向 raw JSON 增加同样的 `sample_ids` 字段，新增字节恰为 `14+25,729=25,743`，其中 14 为新 key、冒号与分隔逗号。

| 角色 | 统计包 canonical B | 测得 raw 本地坐标 B，未含 ID | 补入相同 ID 后的派生 raw 本地坐标 B | 派生 raw 规范坐标 B |
|---|---:|---:|---:|---:|
| ROG | 27,804 | 32,906 | 58,649 | 58,649 |
| Colab | 27,830 | 32,880 | 58,623 | 58,695 |

后两列是对同一个 canonical JSON 格式的精确长度推导，不是已经发送的原始行文件。统计包还包含其他元数据；部署 worker、控制面、归档压缩和故障重试均不在这张逻辑载荷表内。因此不能从此表直接推出完整通信、端到端吞吐或训练加速比。

## 7. 计时范围勘误

冻结版本的局部 timer 不能称为完整成本，完整说明另存 `PEER_TIMING_ERRATA.zh-CN.md`。

- generation/statistics 计时从共同契约与角色配置检查之后开始，包含生成、moments、body/packet 构造和两份 raw JSON 编码；在返回字典前部取值，未包含后续包与 ID 的 size 编码、调用方包写盘和结果写盘。
- solve 计时在 `check_common` 之后开始，排除此前的源与共同契约检查；额外故障控制、最终结果写盘及外层归档也不包含在内。
- 外层 worker 子进程跨度和控制面 request/collect 跨度应分别报告。外层的子进程时间也不自动包含随后归档和输入部署。

不更改已发出的冻结源，只修正报告口径。这不影响求解结果与内容身份。

## 8. 当前独立审阅结论

未发现阻止这份固定两角色二次目标继续实验的实质代数错误。ROG 第一阶段封包的角色隔离与输入身份已经静态核对；本地 preflight 的 7 个拒绝、1 个语义造假接受反例及两次归并一致性记录有效。

实际两端包、各自候选与传输回执尚须收回后按冻结协议核对，并用实际包运行一次审阅宿主 raw oracle。这里不重复当前 preflight，也不提前把计划中的两宿主交换写成已完成生产去中心化训练。
