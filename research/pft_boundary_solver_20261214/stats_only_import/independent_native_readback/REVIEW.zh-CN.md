# 无行输入的 SDD 原生路径：实际结果独立读回

## 已闭合的具体连接

commit `25cd3427e015c2a751617d6f6501c55cc375f951` 的实际 ROG 执行已验证：两份真实 peer packet 还原出的 canonical 统计量，在**不向原生进程提供原始行、generator seed 或 consumer probes**的情况下，分别经 SDD 数值准入、合并、共享 ridge 核心，得到与前次真实行见证原生运行完全相同的 CellHeadV1 候选。

本次独立读回的 36 项检查全部通过。它只读取原始返回字节并重算整数/Fraction/hash 关系，没有重新执行 binary、qualifier、fixture、行生成器、solver 或 consumer。完整源码和首个读回记录分别为 `readback.py`、`READBACK.first.json`。

该结果将“原生只能从完整行建立 HeadStatistics，因此无法直接接收本次实际分片统计”这个具体连接，闭合为一个**显式受限的数值声明接口**。它未改变旧 `from_rows` 的含义；一般非 SDD 的 PSD Gram、样本真实性、ID 所有权和联合有界整数行存在性仍是各自独立的条件。

## 实际运行与固定门

原始日志显示 `just test -p codex-hepta-neuron` 运行 334 项：334 通过、0 跳过。baseline、只改一个 off-diagonal 的非对称输入、只改一个 feature diagonal 的非 SDD 输入的 exit codes 分别为 0、1、1；错误分别是预定的 `AsymmetricGram` 与 `NotDiagonallyDominant`。三份输入 SHA、完整 stdout/stderr 与运行 manifest 相符；两个反例确实只变更原协议规定的单一字段。

新请求 SHA256 为 `a45fa6d51359b4646752fec185693385e1511bcb1a2f4d302487d90c79216ead`，57,164 bytes。它的顶层/子对象形状只含 profile、provenance、contract、prior、config、两片的 sample IDs 与 Gram/RHS；不存在行、seed、预测探针字段。

| 数值项 | 实际读回 |
|---|---:|
| 两 shard 样本数 | 384、384 |
| 去重后总数 | 768 |
| ROG 最小 canonical margin，Q48 word | 26951229020045312 |
| Colab 最小 canonical margin，Q48 word | 24048518322716672 |
| 合并最小 margin，Q48 word | 62505037015810048 |
| 最大 normal residual，Q72 word | 52565451900715008 |
| 各动作向上参数误差界，Q24 word | 32、32、36 |
| 固定每动作误差预算 | 256 |
| 参数变化平方和，Q48 word | 312585986475541 |
| 固定变化预算，Q48 word | 1125899906842624 |

独立重算了每片与合并的对称性、SDD、按坐标幅度、bias=nQ²、bias 整除、ID 数量和去重。每个 canonical Gram/RHS 条目与此前独立 actual packet 读回相同；合并输出也与先前真实 native 的 G/RHS 逐整数一致。Colab 本地坐标最小 margin=-219/4、canonical 最小 margin=1367/16 的对照保留于冻结准备记录；该坐标还原没有被省略。

## 数学与身份核验

新 merged statistics digest 为 `3fc073d98e3e2553dd3dfbfb882679b097991407987eafb63ecc0cd1ae7308cc`；同样数字和 ID 在旧 row-witness domain 下的 digest 为 `41b2eddbfc67f245d93423da2fa3857503c0d4bb54af5aaa897831b831e2d0d1`。独立重新拼接两个 domain、contract、n、排序 ID 和 signed-i128 big-endian G/RHS 后，均与各自实际结果相符。新类型没有冒用行见证身份。

contract、objective、prior、source head、candidate head 的原生摘要 framing 也独立重算相符。候选完整对象等于前次实际返回对象，其 head digest 为 `8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`。非动作参数、generation、encoder identity 和阈值都保持原有绑定。

对冻结 exact Fraction 最优参数逐项代入整数 normal equations，残差全部为零；实际候选的每动作 residual 向量、向上误差界和参数变化平方和再次精确重算。三个动作的真实参数误差平方均严格小于 1 Q24 word²，且各自小于报告上界的平方。这里没有使用浮点 epsilon，也没有只认可原检查脚本的布尔标记。

本次没有重跑 consumer。完整候选等于先前实际 native 候选，因而连接到此前保存的 6 个成功/1 个输入范围拒绝的 synthetic consumer 记录；不能将这些旧探针计为本次新执行。候选仍未安装，action execution 也未开启。

## 原始包和阶段身份

原 ZIP 80,849 bytes，SHA256 `bf5f48249a4d51d9ab9ce141c0c338b7cbb54dcda8e7f28e50946db357754063`。51 个成员的原字节、大小、SHA 与 manifest/解包文件全部一致。结果 JSON SHA256 `134698de2c9c116007583d4d82446e15d892c209cc459e10f4792cc8bebc9faa`，baseline stdout SHA256 `d813e8164351d9e4314765f17fc35e1e65d37dab7beeb6f4acb1630fb43fc95e`。

编译前 5 个 Rust 源与此前独立静态审阅所绑定字节完全相同；冻结 Python 源为 `1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2`，协议为 `62e6162e8f610d7716d6cb2939509ae522852f81dc3980dbedf4e6e856f93964`。运行记录中的 binary 为 16,461,792 bytes，SHA256 `3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399`；本回收包不含 binary 本体，所以此处验证其记录一致，不称已本地逐字节重核 binary。

测试/执行之后按仓库规则 fix/fmt，没有随后重测。5 份 pre/post-format 源分别保存在包内，逐 SHA/bytes 核实；本读回不将后格式字节称为之前已重新编译执行的源码。预算和固定输入均没有变化。

## 保留的范围

Rust provenance 仍是摘要格式、去重和 request 字节绑定；原 packet/common/candidate/affine 关系由冻结 prepare 与上游实际证据支撑。矩阵 PSD 与数值 digest 不能单独认证来源、owner 授权或隐私。该受限 head 的 stats-only 编译结果没有证明全 LLM 的一般参数恢复、任务质量提升或去中心化训练效率优势。
