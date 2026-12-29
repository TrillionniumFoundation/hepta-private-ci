# 整数 HIA 的 RN-F32 最小资格切片

## 目标与当前状态

在既有整数 HIA 和直接 x86-64 ABI 中实现有限 F32 的 RN-even 加法、乘法、固定 64 项顺序点积。新增的是 HIA 程序，不扩展语言类型、opcode、Rust MCP 或生产 provider。源码、独立 Fraction oracle、481 个固定案例和单次资格入口已准备；冻结时尚未执行 oracle、Core、native 或模型。

本轮已成功的 q2 仍是**原生权重字补丁 + Torch 语义评价 + 自动 inverse 回滚**。不能把本设计写成 q2 已有纯 HIA evaluator，也不能从字补丁能力推导浮点算术已存在。

## 依据的已有能力

固定 Hepta package 中，`hia_opcodes.py`、`hia_program.py`、直接 native emitter 和 ctypes scalar ABI 都只提供整数/bool/unit 及资源类型，没有 F32/F64 加乘或 FMA opcode。原 `patch_f32` 以 u32 检查有限编码、编辑原始字节，它本身不做浮点加乘。Runtime 既有 weight artifact patch/restore 等工具也继续存在；这里没有把它们重新命名为新能力。

本实现以 F32 原始字为整数输入，显式进行指数/尾数拆解、精确 48 位乘积、guard/round/sticky 与 RN-even。三个约定的数值入口和错误状态详见证明文件。辅助函数仍属于同一个 Core 程序；当前资格只按固定 workload 调三个数值入口，不声称任意 helper 输入都有浮点语义。

## 最小实际资格路线

唯一未来调用是 `/usr/bin/python3 -I -S QUALIFY.py --protocol PROTOCOL.json`，由既有 ROG bounded job 启动。入口依次核新源码、固定 Hepta package、官方 helper/发现文档/构建资源、已成功 q2 的 121 文件 JSON-schema 私有依赖闭包；无下载、无安装、无 Torch/NumPy 依赖。

随后生成一次固定 oracle 与 workload，通过原 `HIAAgentService` 和官方 `Session`/`ToolClient` 完成：候选导入、Core admission、实际 emit、encoding 重发比较、一次 workload evaluation、逐页取回原结果与原生共享产物。使用全新目录、全新服务状态与唯一 operation key，不 adopt、不申请 owned lease，不接入 live worker。unknown 状态保留原 key、journal 和目录，不发新 key 重试。

资格只能在 root 静审批准后执行。任一编译、依赖、预算、结果或身份失败都使整次资格失败，原失败保留。不得用改期望、减少固定案例或容差接受去消除失败。修复需要保留旧源与旧结果，另立版本。

### 计数与成本

| 项目 | 成功路径预定数量 | 说明 |
|---|---:|---|
| case generator | 1 | 234 add + 234 multiply + 13 dot |
| 独立 expected 构造 | 481 | 每个顶层案例一次，dot 内部实际步另存 trace |
| Core 数值执行 | 962 | baseline 481 + candidate 481 |
| native 顶层数值入口 | 962 | 两个批次，warmup 0、repetitions 1 |
| 候选导入 / admission tool request | 1 / 1 | 内部静态 verifier 可能重复核验，不能混作数值执行 |
| emit / encoding rederivation request | 1 / 1 | 实际构建与重新链接成本保留 |
| 零负载 evaluation / 预热数值探针 | 0 / 0 | 本驱动没有另一项隐含测试 workload |
| owned slot / 模型 / backward / optimizer | 0 / 0 / 0 / 0 | 不含模型素材 |

计数描述成功路径，不把未知中断记成零调用。失败时以 phase、官方 journal、服务原件和可信 job 终态核实实际完成部分。初始化、oracle、编译、Core、native、结果读取、cleanup 分开记录；不报告训练加速比。编译器使用已有 GNU ld 只链接整数 emitter 生成的对象；实际 linker 路径、版本、SHA 和命令来自原构建收据。

协调器 `-I -S` 仅启用固定私有依赖。官方 runner 子进程仍使用既有 `-B -E -s -m hepta.hia_agent_runner`，这是当前源合同；不冒称它也采用 `-S`，不为此改动已发布 Hepta runner。所有 Hepta Python 源均绑定同一 package 身份。

## 机器语义门

scalar 比较完整 `u64` 数值状态和 F32 低字，不做近似数值比较。dot 比较 Core 数值状态、原只读输入完整 SHA、输出完整 SHA；输入和输出长度拒绝及数值失败必须保留原 `a5` 输出。13 个 dot 案例包括消去、次正规半点、中途溢出但最终实数和有限、末项 NaN、非 FMA 反例、511/513 字节输入和 3/5 字节输出。

原生 buffer observation 由现成 ABI runner 提供，并由独立 oracle 构造的预期完整摘要核对。源码 after-check 包括新源、Hepta package、支持文件和依赖原字。任何 source identity 变化失败；当前协议不允许另一 provider 或环境 manifest 自动接管。

## 与真实 ACT2 evaluator 的接续边界

q2 实际 head 是

`base(x) + F.linear(F.linear(x.index_select(-1, col_index), A), B)`。

固定模型为 base Linear(256,2,bias)、A=(1,64)、B=(2,1)，当前逐行输入 shape=(1,256)。base_hook 的 2 个 logits 来自真实 base 分支。两次 Linear 和最终加法的舍入位置属于原合同；把有效权重合并成一次 Linear 会改变舍入，不能直接替换。

源审所见当前 Torch 为 2.15.0+cpu、AVX512/MKL 可用。其数值配置不能证明实际 BLAS 归约次序等于本 dot64；本原语通过也不证明 base256 的归约或 bias 累加次序，更不证明整个 head 位相同。未来可以研究预先记录 base 与内层 64→1 的真实输出，以对 B-only 更新单独建立更小机器语义合同；目前没有取得该内层输出，也没有执行这项新实验。

原 v2 先把 logits 转为 F64，温度 `T=2688.9150390625`，计算实际 F64 `softmax(z/T)`。OOD 条件是 `abs(z0-z1)>10*T`；推荐 ACT 的门是 Python binary64 的 `5/6`，tie 与等号沿原源。还须区分不支持 profile 时整体 `None` 与单行 OOD 的 `[None]`。这些浮点除法、指数、归一化和边界并不在本切片中。

后续若实际比较：

1. **逐字等价门**必须逐字比较实际 logits、base_hook、概率和完整 v2 对象，并保持现有 PRICE 字节门。任何差异都不能用小容差改判。
2. **有界误差的决策等价门**必须另外命名，先证明两端算术误差界、再验证 raw margin/实际温度/OOD/推荐阈值的区间。临界区间相交则保持 unresolved；不能拿理想 logistic 阈值代替实际 softmax 机器语义。

因此这次成果的最大合格表述只是“既有整数 HIA 中三个受限 RN-F32 原语，在预注册固定域的 Core 与 native 资格通过”，且必须等真实结果；不宣称模型增益、全域 native compiler soundness 或 Torch-free ACT2 已完成。
