# 原生 stats-only SDD 导入：固定资格协议

日期：2026-12-14。本协议在首次 prepare 和新原生执行前写定。旧 peer、旧 row-witness native、冻结数学源与其原始失败/通过记录均不改动。

## 信息条件与预定输入

本次验证进程接收的请求只有固定 synthetic contract/prior/config、两份 canonical Q48 Gram/RHS、sample ID 列表和 provenance 摘要；**不接收原始 sample 行、generator seed 或 consumer probes**。新类型是受限 PSD 二次型声明，不冒充 `HeadStatisticsV1::from_rows`。

只使用 `INPUT_MANIFEST.json` 的 5 份真实原字节文件：common、ROG packet、Colab packet、前次 actual oracle、前次返回的 native baseline 输出。前四份来自已完成的真实两宿主实验；最后一份来自 commit `936a122c9ee85e34fbc6c1125b38578f52d4b198` 的真实 native 运行。两个 packet 含本地充分统计和声明的 affine map，不含 sample rows；common 的 role config 只有 digest，不提供 generator seed。

Python prepare 按 source manifest 逐字节核验，核对 common/body/candidate/generation/source 关系和 declared allocation，精确反演 affine map 后得到 canonical Gram/RHS。所有转换使用标准库 Fraction，Q48 必须精确整数可表示。**不读取旧 row-witness fixture，不导入旧 prepare，不生成样本**。新请求只保留 native wire 必需字段；新研究脚本在准备和核验时也不接触 seed 或 raw sample rows。

## 固定科学条件

- 两片各 384，合并 n=768；feature=8 加常数 bias，action 顺序为 call/put/continue。
- 正则 λ=1/16，`regularization_q24=2^24/16`；非零 prior、bias 正则和额外 value/uncertainty 行与前次 actual native 相同。
- 固定参数变化平方预算为 `4 * Q^2`，每动作 row 的参数误差上限为 256 Q24 words。
- 每片均先经新 `HeadSddMomentsV1::from_declared_moments`，然后 merge；不投影、不改矩阵、不调 λ。
- prepare 另记录 packet 本地坐标与 canonical 坐标的精确 margin 对照；真实 Colab 本地矩阵不满足 SDD，规范还原后通过。该记录不改变准入门或固定预算。
- 新摘要 domain 是 `hepta.head-moments.sdd-declared.q48.v1\0`，其余 contract/n/sorted-ID/G/RHS framing 与 row-witness 的数值 framing 对齐，但必须有不同身份。

## 固定执行三例

1. baseline：两份原 actual canonical 矩阵通过新接收门，merge 和 shared ridge compiler 返回尚未安装的候选。
2. `bad_asymmetric`：只把第一个 shard 的 Gram `[0,1]` 增加 1 word；保持其他字段，预期 `AsymmetricGram` 拒绝。
3. `bad_sdd`：只把第一个 shard 的 Gram `[0,0]` 改为 0；其他对角/对称项、幅度与 bias 条件不变，预期 `NotDiagonallyDominant` 拒绝。

不重复旧 lambda/zero-budget 远端测试；新 Rust 单测可覆盖共用路径继承。三个输入在看到新 binary 输出前冻结。

## 通过门

保留三例完整输入 SHA、exit code、stdout/stderr bytes SHA，原结果不可覆盖。baseline 必须 exit 0，两个负例必须非零且有对应固定错误。

独立 checker 从实际 canonical 统计和 prior 建立并求解 exact Fraction normal equations，必须与已冻结 actual peer candidate 的 exact weights 相同。检查本次输出的全部 G/RHS、n、两个 shard 的 margin/digest、merge margin、contract/objective/prior/source/request/provenance 摘要和全候选对象。候选必须与前次 **实际返回的** row-witness native candidate 完全相同；不同则保留失败，不在事后放宽成近似相等。

对每个动作从输出参数重算 Q72 residual、向上整数误差界、真实 Fraction 参数误差平方和参数变化平方和。所有固定预算保持原值；error squared 必须不大于该动作的整数上界平方。检查参数 word 范围、形状、身份和非动作行未改变，且 `head_installed=false`、`action_execution_allowed=false`。

本次不再调用 consumer。完整 candidate 等于前次真实 native candidate 连接到已保存的 6 个成功/1 个范围拒绝结果；不把这说成本次又运行了 consumer 或真实服务 encoder。

## 可声明与不可声明

若通过，可声明本例真实两 packet 的 canonical 统计已由**无行输入的新原生路径**完成分片准入、合并和编译，并与先前实际行见证路径产生同一个候选。原始 peer 协议和来源校验由 prepare/既有证据支撑；Rust example 的 provenance 是请求中绑定的声明，它不读原 packet，不认证 source truth、teacher truth 或 ID owner。

SDD 只是 PSD 的充分条件；有效但非 SDD 的 Gram 可能被拒绝。PSD 及矩范围不保证同一有界整数样本实现或真实来源。不传行不构成隐私保证。该固定合成 head 闭环不等于全 LLM 去中心化训练的质量、效率或安全采用。

## 冻结与执行阶段

prepare 前保存 Python/protocol/input manifest 的 SHA 与首源快照；Rust code 由实现分工在编译前另记 commit/SHA。不得把 fix/fmt 后未重新编译的 source 字节称为此前 binary 的执行源。按 AGENTS 使用 just test/指定构建与 fixed fixture；fix/fmt 后不额外重跑。
