# HIA 与 HCSN 算子集成：已执行能力与数值契约缺口

2026-12-30。本轮已完成一个真实 HIA 原生小核：对独占同步的 16 字节缓冲区，比较两个旧 u64 位型后替换两个新位型。冻结的 16 个案例在两臂同产物评估中产生 32 次原生调用和 32 个 VM 参考案例，逐项返回码及全缓冲区长度/SHA256 全部匹配，22 次原生拒绝调用保持全范围摘要不变。它没有执行 F64 神经动力学、模型前向、训练或实际 checkpoint 编辑。[完整原件与独立核对见功能资格包](hia_pair_edit_v1/README.zh.md)。

**当前不能直接把本轮 Torch FP64 renewal 算子或三态解析传播式声明为已 HIA 原生化。**准确的限制是：本次发现的公开 HIA Core v9、所选直接后端和运行时导入合同，没有提供 F32/F64 数值类型、浮点算术或所需特殊函数。这个限定不否认仓库已有整数、定点和混合原生核，也不否认宿主工具另行提供的受限 F32 运算。

## 1. 证据范围与身份

已完整读取当前授权实例发出的 discovery、语言注册表、Core/后端定义、借用缓冲区生命周期和机器验证说明、工具目录及相关 schema。依据是服务器实际发出的内容和引用，而不是凭旧仓库说明猜测安装能力。主要身份为：

| 对象 | 固定身份或来源 |
| --- | --- |
| 当前工具目录 | SHA256 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9` |
| 后端实现 | SHA256 `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98` |
| worker | SHA256 `66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498` |
| 原生辅助设施 | SHA256 `7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc` |
| 本轮 renewal 生产源 | `tools/hcsn/renewal_boundary_20261230/operator.py`，SHA256 `6d97b05d4c34adbf419029419a2ff4e2874aeb637667d344577a4088b8c6fa48` |
| 三态解析式 | [CLOSED_LOOP_ANALYTIC_PROPAGATOR.zh.md](CLOSED_LOOP_ANALYTIC_PROPAGATOR.zh.md)，SHA256 `8b70568a279fd2439c928888b3dbd9601b961971f5be027d60991b656837d856` |

完整 profile、原始定义的 artifact 引用、primitive type/opcode 列表和借用 ABI 限制保存在 [DISCOVERY.json](hia_pair_edit_v1/DISCOVERY.json)。[SOURCE_BINDINGS.json](hia_pair_edit_v1/SOURCE_BINDINGS.json) 区分本地冻结源、此前 main3 固定审查和 main4 的定点核/兼容资格说明。本次没有刷新 GitHub，也没有再次声称全仓源码逐行审阅。

## 2. 真正可用的能力

| 层次 | 本次发现/实际验证的合同 | 对 HCSN 的含义 |
| --- | --- | --- |
| Core 数值类型 | bool、8/16/32/64 位有符号/无符号整数、isize/usize、字节资源；无 F32/F64 primitive | 可以表达整数/位型协议，不能把 u64 载荷直接当浮点加乘 |
| Core 运算 | checked/wrapping 整数加减乘、受检除余/移位、位操作、比较、select、CFG/call | 有限整数核可组合；溢出、除零、移位范围仍需明确合同 |
| v9 word memory | LE/BE u64 load/store；完整 8 字节范围检查，允许未对齐访问 | 可在固定布局缓冲区搬运双精度位型，但不执行双精度数值语义 |
| 特殊函数与矩阵 | 无公开 exp/log/sqrt/erfc/log_ndtr/cosh/sinhc 或矩阵指数 opcode | renewal 尾概率和解析传播所需标量核尚缺直接合同 |
| 运行时导入 | abort、calloc/free/malloc、memcpy/memmove/memset | 当前公开导入合同不包含 libm 绑定；不能默认为可任意外调数学库 |
| 目标与发射 | Linux x86-64 直接机器码、object/shared，shared 使用 GNU ld | 本轮实际已发射并执行；不是 LLVM/C/Rust 模拟替代 |
| 借用 ABI | 显式 readbuf/mutbuf 快照和一个 u32 返回值；调用者提供字节，runner 创建独立同步分配 | 固定布局原语可有清晰的输入域与调用后全缓冲区观测 |
| 验证入口 | Core admission、同实现完整编码重发射、固定 workload 原生/VM 对照 | 每层证明对象不同；当前 borrowed-buffer Agent profile 不提供独立普遍 native refinement |

公开 Core 也没有原生 u128 类型。本轮 renewal 中“128-bit Fraction profile”是对宿主精确分数分子/分母身份的限制，并不是已经存在一个 HIA u128 算术实现。若用两个 u64 limb 实现相关整数判断，还需重新规定进位、乘积宽度、比较、拒绝条件和完整功能资格。

另有两个独立的宿主工具，见 [HOSTED_WEIGHT_CAPABILITIES.json](hia_pair_edit_v1/HOSTED_WEIGHT_CAPABILITIES.json)：`h_weight_artifact_patch` 可以对一个 F32/F16/BF16 safetensors tensor 做 1–1024 个 exact-byte 替换，要求完整源 SHA 与旧字节，在私有存储中生成另一个候选和逆补丁清单，不自动激活；`h_weight_linear_forward` 在 Rust 中提供有界 F32 单层 CPU Linear、顺序有限值累加。后者最多 64 行、4096 维、1,048,576 个权重及 16,777,216 个乘加对。它们没有为任意 HCSN 图、F64 特殊函数、BP 或“凭知识产生正确权重”提供合同。本轮没有调用这两个工具。

## 3. 既有定点原生核必须保留的边界

固定 main4 `cbb73c85bbee1fc699976cb714ede78dcd5d0a9b` 的 `tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py` 已有 Q24 两状态 affine 原生入口；本次只读查看了模块声明、`NativeRenewal.step`、`prepare`、整数参考步骤等相关部分，以及 B01 完整说明，未重跑它。当前文件 SHA256 为 `8d6e69ecedf5558a01a735390c0532b5171a88a320ca7737aa7721b3fe993608`。

该源明确将矩阵投影、通道值、指数函数和系数准备放在外部；原生部分处理给定 Q24 状态/系数的 affine 更新。其 `prepare` 用宿主标量 Float64 计算 exp/expm1 等，再量化系数。因此“已有整数/定点 native 状态更新”与“本轮连续首达分布的 F64 特殊函数已在 HIA Core 原生执行”是两项不同事实。不能用后一项缺口否定前者，也不能用前者直接填补后一项。

main4 的 B01 是来源兼容、当前参数加载/导出与状态延续资格：实际为 6 次 F32 模型 forward、4 次 loader、25 个拒绝案例，backward/optimizer/native 数值调用均为 0。它修正可执行来源身份，不是本次新增的 HIA 数值执行证据。历史 profile 归档通过也不授予当前 profile 执行许可。相关来源路径与版本列在 SOURCE_BINDINGS 中，原始结果没有被本报告改写。

此前 [MAIN_ADVANCE_3_REVIEW.zh.md](MAIN_ADVANCE_3_REVIEW.zh.md) 已区分旧第五个 SMT 查询的 UNKNOWN 与后来针对同一固定 gate/映像的有限规则/BDD 证明路线。新路线的有效进展保留，旧 UNKNOWN 仍是那次旧查询的历史结果；两者都不自动覆盖本次新 ELF、v9 word-memory 或 F64 神经网络。

## 4. 新数值算子缺什么精确合同

### 4.1 首达、reset 与确定不应期

`renewal_boundary_20261230/operator.py` 固定 65 项，输出期望计数 M、流率 j 和首 spike CDF F1；静态边界包装器还含 B、Vreset 到 log-distance 的链式关系。当前实现依赖 Torch CPU float64 的平方根、除法、log、exp、erfc 和 `torch.special.log_ndtr`，并将非活动项的时间替换为安全值后置零。它需要的不仅是整数循环或缓冲区布局。

要获得可审阅的 HIA 数值替代，至少须先固定：

1. F64 基本运算的舍入模式、FMA/中间精度、signed zero、subnormal、NaN/Inf 与异常行为；或者明确采用新的定点/有理近似模型及其输入域，不能沿用原 F64 名义。
2. erfc、log_ndtr、exp/log/sqrt 的尾部及近边界稳定算法和误差合同。直接把数学等价式翻成普通运算，不能解决概率尾部下溢、指数乘积或相消。
3. 65 项截断的适用盒域、s≤0 分支、精确实数导数与实际浮点程序导数的区别，以及 B/V 的 log 链；现有资格边界不能因换后端而消失。
4. 若需要训练，明确导数/VJP 的数值合同，包括全部五个或六个参数，而非只返回 M。原数学严格单调与逆范围不能代替实际根计算的拒绝、端点、容差及来源绑定。
5. 固定输入/输出布局、长度、所有权、别名、同步、失败状态、资源界和候选版本，随后用独立参考覆盖原值、导数和域外拒绝。

整数运算足以构造软件浮点或多项式/有理近似的理论可能性，不等于这些算法和误差合同现在已实现、验证或具有速度优势。本轮没有以 Python/Rust 模拟一个同名函数冒充 HIA 原生结果。

### 4.2 三态解析传播与闭环记忆

解析稿给出所选 Q 的

\[
p^+=p+A_h(pQ)+B_h((pQ)Q),
\]

以及 κ²=s(20−3s)/64 的 cosh/sinhc 或整函数表达。固定三态布局确实允许把矩阵传播化为两次稀疏乘法和少数标量系数；这减小了将来原生核的范围。

但 A_h、B_h 仍需稳定的标量实现：小 h 时 B_h 的直接分子相消；κ=0 的重根不能通过含 0/0 或 sqrt 零点的程序表达草率求导。现稿的正积分与整函数级数是后续算法设计依据，并没有自动给出有限截断/浮点误差界或 HIA 实测。

完整闭环还需要同步 old-state 的所有 cell 读出、三个正谱记忆模态、固定输入时间采样和参数身份。传播 Q 的数值近似必须与连续时间误差、固定步离散图的 BP 和闭环小增益条件分开验证。固定布局或原生版本切换不会使相关随机边际自动闭合，也不会让时间冻结图等于连续 SDE。

## 5. 本轮已经做成的最小 HIA 原语

新核不需要数学库：一个 mutbuf 加四个 u64，展开为六字 ABI，检查长度后比较两个旧字，匹配才写入两个新字。输入域、完整字节预期和错误返回在执行前冻结；准入、直接共享库发射、编码检查、一次原生评估均完成。实际 ELF 13,720 字节，SHA256 `88336b8b505219feb498f0f7d08d9eefd6e9f7a19a922a0957571bc4ca0055cd`，已按原 artifact 字节回取并留存。

独立报告核对仅用标准库，检查 64 组已保存观察，没有新增原生调用。后端公开观测是**完整范围的长度与摘要**，并非返回调用后原始字节；公开文档保持这个区别。两臂是同产物，结果 `unchanged`，没有优化收益结论。

原生调用内层合计为两臂 81,801 ns 与 81,928 ns，含 ctypes FFI；子进程 wall 为 219,918,634 ns 与 225,056,792 ns，包含快照复位/哈希等。评估前四个 context 步骤加评估到报告为 4,824,545,759 ns，但模型推理、通信、报告下载等未完整归属，不能称端到端总成本。完整成本账本原件已核对，公开只展示当前 context，外部成本保持未知。[成本与计数证据](hia_pair_edit_v1/COST_EVIDENCE.json)。

Core admission 证明的是指定检查器接受输入；encoding check 证明同实现完整重发射及链接字节一致；固定工作负载验证实际调用。三个事实不能合并成“任意调用者/全部输入都已形式化机器精化”。本轮没有 adopt、没有覆盖现用工具，也没有接触真实 checkpoint。

## 6. HIA 在整个构建中的现实作用

当前 HIA 最明确的作用是将**已定义的执行合同**变成可追溯的实际机器产物：绑定参数/程序/布局身份，区分准入与执行许可，控制拒绝路径，保留全缓冲区观测与成本，并把已验证小核作为后续数值算子的实现基础。本轮两字核提供了这一能力的真实例子。

它不负责凭语言模型知识判断一组新权重是否满足原 NDU 目标，也不取代训练目标、固定特征接口、预算凸域或独立验证。此前真实 WSP 末层编辑的数学/任务证据仍须按原冻结 checkpoint 与目标解释；把其候选 bytes 搬运到一个 buffer 不会额外证明泛化或优于零输出基线。

可直接复用本核的范围是：在满足同步独占条件的私有候选缓冲区中，执行两字“旧位型匹配后替换”。扩展到整个 tensor/file，需要另行保证完整源身份、布局、所有变更的前置检查、文件发布和模型激活合同。并发 CAS、崩溃事务和当前线上模型切换不在本核保证内。

后续最有价值的数值适配应围绕一个固定对象完成闭环：先选三态稀疏传播或已明确范围的定点 affine 核，冻结稳定标量算法、舍入/误差与 ABI，再做同输入域的独立原值和完整反馈导数资格。当前公开 Core/runtime 的 F64 缺项是准确的接口边界；已有 Q24 native 和本次位型编辑能力均应保留为已具备的基础，而不能被改写成浮点神经训练已经完成。
