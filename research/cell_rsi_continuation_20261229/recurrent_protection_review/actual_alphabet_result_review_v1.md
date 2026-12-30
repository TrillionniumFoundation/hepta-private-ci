# 实际双输入 HCSN 唯一运行：独立结果回读

**原始结果、外层执行回执与原 NPZ 一致，15/15 检查成立。** 本复核没有重新调用模型、affine producer、A/C、closure、SVD 或 head oracle；仅读取原 JSON、用标准库解码现有 NPY 数组并核对身份、已有状态差和 head 差。

## 运行身份与真实计数

实际模型运行的 ROG job 为 `1a2c5eef6c3-49c7-1ef98`。权威状态为 succeeded、exit 0，output_complete/output_durable/terminal_publication_confirmed 均为 true；无超时、取消或自动重试。外层回执记录 actual_child_launches=1、automatic_retries=0。

- result.json：14,338 字节，SHA-256 `cccad5f7debf03f2e352602f1ba1877019cbf7a3cc1f5ee74ae92dae554ae9a5`。
- traces.npz：15,507 字节，SHA-256 `80fcfd8a57cc92b74bf7560000f72cad04cfec585c710723e888d634258f6188`。
- 源 manifest 前后均为 `86287ced10ca9abde593ae75af506e080d5a21b5bfd99a1015fc0f38089ee931`，五个源文件前后 SHA 与已静态核验的冻结包一致。

原计数是 **8 次 forward attempt、8 次成功 HCSNStem forward、264 requested/成功 tokensteps、2 次直接 affine_coefficients 调用、10 次 closure 构造队列转移像**。没有把失败尝试计成功。10 不包含后续矩阵残差检查和 SVD 的全部算术成本。原记录 training_updates、optimizer_steps、native_hia_calls 均为 0。

## 固定观测与原数组核对

| 词 | 记录长度 | 旧/新 head 差的最大绝对值 | 末项有符号差 |
|---|---:|---:|---:|
| a64 | 64 | 0 | 0 |
| b64 | 64 | 2.7755575615628914e-17 | 0 |
| ab | 2 | 0 | 0 |
| ba | 2 | 0.0016776405739327982 | −0.0016776405739327982 |

这四组差已由 NPZ 中**已有的** old/candidate head 数组逐项核对，完全匹配原 result 的 actual_head_shifts；没有重新求值 head。ba 符号与静态机制一致，显著越过预先冻结的 −1e-6 门；a64、b64、ab 满足原 2e-12 容差。

NPZ 的 47 个数组名、形状、F64 dtype、字节长度与结果声明一致，存量标量全部有限。完整 b/readiness 与已保存 reference_state 的最大差为 **0**；hidden 与已保存 reference_feature 的最大差为 **1.1102230246251565e-16**。四词各自 old/new 的 boundary、ready、hidden 共12对 NPY 原件哈希逐对相同，因而这里也核实了存量 body trace 的逐字节一致性。

原 head/reference oracle parity 标量为 **3.469446951953614e-17**，已核对其在 RESULT 与 SUMMARY 中一致；为遵守只读范围，本次没有重新执行产生 expected_head 的 oracle。其原始求值公式和真实 head 路径已在执行前静态审过。不能把这次回读计为新的独立 oracle 实验。

## 实际存储增量与共同空间

已重新解码原 head_storage 中的 F32 字节并核对各自 SHA：旧权重为 (1/8,−1/4)、候选为 (5/32,−9/32)，bias 都为 1/16。以实际存储值相减，精确有效增量为 **(1/32,−1/32,0)**，与结果一致。执行 dtype 是这些存储值无损提升后的 F64，不能称为 F32 前向资格。

原数值共同空间记录 state_dimension=5、feature_rank=3，feature 奇异值约为 3.02419、2.61188、1.37821，rank 阈值为 3.02419e-12；state invariance residual 为 2.220446049250313e-16，stored edit feature residual 为 0.06117382895728645。短实际 feature 的最小奇异值约 0.0294819，short rank=3。这些记录与 SUMMARY 一致；本复核没有重跑 closure 或 SVD，也没有将 numeric rank 提升为全词精确证明。

## 外层限额与成本

RECEIPT、RESOURCE_OBSERVATION 与实际命令相符：2,147,483,648 字节 memory limit，CPU quota `100000 100000`，affinity `[0]`，NumPy/BLAS/MKL 环境及 Torch intra/inter-op threads 均为1。**实际外层回执列出150秒超时限制**，比准备阶段的180秒更紧；不把180秒写成实测限额。

child wall 为 **0.968871103 秒**，outer wall 为 **0.970655028 秒**。runner elapsed 为 **0.153397564 秒**，明确排除解释器启动、最终报告写入、传输和发布；wrapper 已预先导入依赖，因此不能用 runner elapsed 代表完整冷启动。原峰值 RSS 为 **243,852 KiB，即249,704,448字节**。原子程序 stdout 为948字节、stderr 为0；权威外层 job stdout 为2563字节、stderr 为0，二者层级不同。

环境为 Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0、Torch 2.9.1+cpu。既有环境被复用，没有本次安装或云运行声明。

## 证据与结论范围

独立读回明细保存在 `actual_alphabet_result_readback_v1.json`，包含六份原 JSON 身份、权威终态白名单、47 个 NPY 头/哈希和存量数组核对。只读归档检查自身另有 job `1a2c5f42426-49c7-1f0cb`，它仅运行标准库文件解析，不能计为第二次模型实验。

这次实际执行验证了固定源、固定初态、两个输入和所声明四词上的模型/状态/存储 head 对应关系，并给出 ba 的真实失效见证。没有运行全短词枚举或 d4 正控；没有证明无限时浮点相等、所有输入覆盖、并行 scan、原生 HIA、真实任务收益、生产采用或 RSI 闭环。
