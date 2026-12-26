# Actual peer 到原生 CellHead 行见证连接：独立审阅

审阅状态：静态源码审阅与首次准备产物的独立 readback 已完成，未发现阻止本固定目标进入原生执行的实质数学或连接错误。Python、协议、实际输入与首次 fixture 已核定；Rust example 的仓库格式化和 ROG 编译/执行仍待回执。本文不能用作原生执行成功记录。

## 1. 接口范围与构造路径

新入口 `head_ridge_compile.rs` 保留 `HeadStatisticsV1` 的封闭构造：先把 `canonical_rows` 送入原 `from_rows`，再要求 n、完整 Gram、action-major RHS 和统计 digest 与 expected 值全部一致，之后才调用 `compile_head_ridge_v1`。没有新增从外部 moments 直接构造 statistics 的路径。

所以这里是独立验证宿主提供全部合成行见证的 conformance 核验。之前 ROG/Colab statistics-only 的真实交换结果保持原样；不能把本入口描述成网络矩阵直接进入 native compiler，或把验证宿主拥有两份 seed/全行写成此前远端已经汇总了原始数据。

## 2. 独立标度推导

令 Q=2^24，原 peer 的规范特征（含 bias）为 z_i、目标为 y_i；原数据均须能精确转换为整数 a_i=Qz_i、t_i=Qy_i。定义原 Fraction 统计 G_r=Σz_i z_i^T、T_r=Σz_i y_i^T。

原生 Gram 和 RHS 应分别为

\[
G_Q=Q^2G_r,\qquad T_Q=Q^2T_r.
\]

原 peer 的 G 为 9×9 行主序，T 为 9×3；原生 RHS 的数组索引是 `action*9+feature`，因此必须按动作列转成 action-major，不能简单 flatten T 的行。

本问题 n=768、λ=1/16，原生 λ word 为 ℓ=Q/16。原生加到含 bias 的每个对角的整数为

\[
d=n\ell Q=48Q^2,
\quad H_Q=Q^2(G_r+48I),
\quad h_Q=Q T_Q+d p_0=Q^3(T_r+48W_0).
\]

这里 p0=QW0，所有 action 的 bias 同样正则化，完整全局 prior 只加一次。原生参数 word p 的实系数是 p/Q，原生正常残差

\[
g=H_Qp-h_Q
=Q^3[(G_r+48I)(p/Q)-(T_r+48W_0)]
\]

具有 Q72 标度。对每个 action，原生应报告原整数 g 的最大绝对值及向上整数界

\[
B=\left\lceil\frac{9\max|g|}{48Q^2}\right\rceil.
\]

因为 H_Q≽48Q²I，该 B 控制参数 **word** 向量的欧氏距离；独立 Fraction 检查应验证 `Σ(p_j−QW*_j)^2≤B²`，或等价实单位式，不能错把 B 当作无量纲实数权重误差。固定 256 word 上限对应实参数行误差不超过 2^-16。

固定改动预算 `4*Q²` 对全部 27 个 action/bias 参数等价于实系数 Frobenius 改动平方和≤4。保留的 value/uncertainty 两行不属于原 peer action 最小二乘目标，应原样保留，不能混入这一 action 改动和误差比较。

## 3. 原生布局、摘要和 consumer

原 peer prior 为 9×3（最后一行为 bias）。CellHead 的前三行是 action，故每个 action 的前 8 个值放在其连续权重行，最后一值放该 action bias。再追加两行 zero weights；协议固定其 bias 为 1/8、1/4，threshold 为 1/2。

原生 prior digest 按动作 ID 排序，顺序是 call、continue、put；实际 wire 参数顺序仍为 call、put、continue。统计 contract digest 绑定声明的 wire 动作顺序。两个摘要目的不同，Python 不能把 prior 排序顺序误用到 RHS 或 consumer 参数排列。

`CellHeadV1::evaluate` 对每一行先以 i128 累加 `bias_word*Q+Σweight_word*feature_word`，最后只做一次向零截断 `/Q`。负数不能用 Python 的默认 `//` 代替；应该对绝对值整除后还原符号。所有 action/value/uncertainty 输出均要求 [-8Q,8Q]，uncertainty 另要求非负。范围违反是 consumer 的真实拒绝，不是拟合失败或允许夹紧的机会。

action digest 的实际字节序列不含 probe request_id；它绑定 cell、代次、encoder/head digest、input/feature digest、action logits、value、uncertainty 和 abstain。独立 checker 应按实际 framing 复算，不能自行添加 request_id。纯 identity driver 的 input/feature 数值相同，但二者 digest 使用不同 domain 字符串。

## 4. 输入上界与源关联层次

首版共有 8 个 Deserialize 结构：Provenance、Contract、Prior、Config、ExpectedStatistics、Row、Probe、Request，均带 `deny_unknown_fields`。stdin 使用 16 MiB+1 上限读取，再显式拒绝超过 16 MiB；packet 身份限 1..256，probe 数量≤16。由原 `from_rows` 继续保证 n∈1..65536、feature width∈1..64、action width∈1..16、非零不重复 sample ID、严格行形状和所有 feature/target 的 ±8Q 范围。

这是静态检查结论，没有把每个 parser 分支都写成新增运行测试。固定科学资格仍是协议已有的两个破坏控制，不额外扩充随机样例。

Rust provenance 只解析并检查摘要格式/非零/包身份去重，随后原样回显；它不读取 packet/common 文件自行验证这些字节。实际来源关系必须由 prepare 对 actual 文件的 SHA、canonical digest、样本/统计关系和真实 raw-row SHA 核对，再用 Rust 输出的 `request_sha256` 绑定执行的完整输入文件；checker 必须核对回显 provenance 和 request 原字节摘要。

已读取真实 `hepta-types/src/digest.rs`：`Digest32::of_bytes` 使用 SHA256，parser 只接受 64 个小写十六进制字符，大写直接拒绝。因此先 parse 全部 digest 再对原字符串去重，不存在大小写别名通过的情形。改成对解析后 Digest32 去重可使类型语义更直接，但不能把它写成已经复现的大小写问题。

## 5. 转换与独立 checker 的逐段核对

已读取 `native_conformance.py` 的 prepare 与 run/check 路径。prepare 对输入 manifest 的每个文件核对原长度和 SHA，再核 actual oracle passed、actual_packets_used 和全部原 checks；从两角色的冻结 seed 独立实现生成律，和各自实际 result 的 raw canonical rows SHA 相比。对非正交 L 使用有理 Gauss–Jordan 求逆，核 `L^-1 G L^-T` / `L^-1 T` 与规范行统计逐项相同。完整合并后又核 actual candidate 的 Gram、RHS、48I、样本集合摘要和 Fraction 最优参数。

Q24 转换要求乘 Q 后分母为 1；Q48 统计同样精确整除，没有近似量化输入。RHS 先转置再 flatten，prior 权重按 action 外层/feature 内层排列并把第九行分离为 bias，均与原生存储一致。`write_new` 在 JSON 后加一个换行，request SHA 随后取该文件的完整原字节；Rust 的 `Digest32::of_bytes(&input)` 因此会包含同一个换行，不会混淆 canonical 对象摘要和实际 stdin 字节摘要。

Python 重实现的 head、prior、contract、statistics 摘要 framing 与真实 Rust 一致：域字符串的 NUL 有无、长度 u64 大端、λ 的 u32 大端、Q24 word 的 i64 大端、Q48 moment 的 i128 大端均正确；样本按小写 hex 排序与 Digest32 的字节序排序相同。

check_output 用返回候选的真实 words 在原整数 G/RHS 问题重算每个 action 的全部 residual、向上 B 和总改动平方和；再用 exact Fraction optimum 核各行参数平方误差≤该行 B²。它没有要求候选必须等于一个预先猜定的逐 word 舍入，也没有把浮点 Cholesky 的提议精度当作结论。

七个 probe 的预测由返回候选实际 words 独立计算；action digest 不增加原实现没有的 request_id，input/feature 的不同 domain 得以保留，负数除法明确朝零。末个幅值 8 的 broad-domain probe 要求原 consumer 真正返回 `OutputRangeViolation`，不是在 Python 侧夹紧输出。非 action 两行和 threshold 另检查未变。

run 模式只调用给定已编译 binary，记录每个输入、stdout/stderr 的 hash 和退出码；既有两个破坏控制分别检查具体行见证失配错误和 `TrustRegion`。baseline report 同时核真实 request SHA、回显 provenance、全部 native 摘要、候选形状/范围、integer residual/B/delta、固定预算及消费端结果。若异常，保留 failure 与已产生 stdout/stderr，结果不会伪装为成功。

冻结前提出的显式关系补齐已纳入并复核：prepare 直接核 candidate 自身 `common_sha256`/`generation`、Colab replica 的 candidate SHA、oracle 的 source SHA 与 common 关系。此前固定 actual 原件的这些关系在前轮已核正确，没有实际输入失配；新增等式让该脚本自行表达协议声称的完整关联，没有增加样例或改变阈值。

## 6. 首次准备产物的独立 readback

独立读取首次 snapshot、INPUT_MANIFEST 和 fixture，没有重新运行 prepare、peer solver 或 native 程序。8 件输入文件的长度/SHA 全部符合 manifest，且逐字节等于其来源的实际回收文件；4 个 native core 的真实 SHA 保持 CORE_BASELINE 不变。

| 对象 | B | SHA256 |
|---|---:|---|
| `native_conformance.py` | 21,330 | `1191f7dfff4c452622b0297b6ee559bd2cc42d2d4fac1b4cb2faab1bba0ddf07` |
| 协议 | 3,949 | `af35a3537f3bf7fe101a052f059c66127ffc3acf7f56264b1485f37621f6af47` |
| actual INPUT_MANIFEST | 2,517 | `a09dad8b4aa8922a60ad2881b87d93142cc1c2672ff8a50ecc5b575cd12d607d` |
| 格式化前 Rust example | 10,645 | `316cc7994e70c14d5d16658f7e1de222f75492bc0cd94913ce67bb97a8876ce9` |
| 实际 native stdin 文件 | 162,125 | `0447f369153a3111f84a60a5c28a3e2b56a282e859e0e5e98b1beb6debd01307` |
| expected.json | 5,680 | `f7f8d0eb23066eb313294c7e20ce906d12d12ebc64f43e22f59db5221ae814ba` |

stdin SHA 与 expected 和 preparation 两处记录相同，prepared expected 的 provenance 与 8 件输入 manifest 相同。将 stdin 中 768 行整数见证分别除以 Q 并补 bias=1，再按原 raw JSON 格式编码，得到的两个 SHA 恰为实际 ROG `e7f4d51c3e7903e3dc03a9d425977eb1106db28b9cb5ac376c7d5c0a3d7aa2c7` 和 Colab `80aaa7633959d77cfc0fdad7787ad6e202e4c7aef73a5d465c06fd40e35b9aff`；这一步没有调用 seed 生成器。

另直接将 actual candidate 的全部 81 个 Gram 元素、27 个 RHS 元素乘 Q²，与请求中的 Gram 行主序/RHS action-major 整数逐项比较；prior 的 action 权重和 bias 也与实际 common 乘 Q 后完全一致。7 个 probe 的坐标与协议指定的行、零、一及幅值 8 符号向量一致。两个故障文件各仅改变协议声明的一处 expected Gram 元素或改动预算，其余 JSON 值与主输入一致。

完整 readback 记录位于 `native_peer_readback_20261214/INPUT_REVIEW.json`，明确标注 `native_executed=false`。这些是准备内容身份与转换检查，不能替代真正 native 对这些输入的接受/拒绝结果。

## 7. 剩余执行门槛

原生成功仍须核对真正 ROG 编译/执行的源码 commit、格式化后的 example 身份、binary SHA、退出码和收回 stdout/stderr。格式化导致的字节变化应另记实际版本；这里不把格式化前 SHA 冒充最终执行源。输入转换成功或 Python Fraction 比较不能代替原生执行成功。

原生执行通过后，结论仍限于带完整合成行见证的固定 action 目标、原生不可变候选及 synthetic identity consumer。它不新增 statistics-only 构造 API，不改变已完成 peer 数据路径，不证明真实服务 encoder、教师语义或任务泛化收益，也不调用安装、代次推进或 action execution。
