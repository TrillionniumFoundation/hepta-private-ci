# HIA 原始质量 Bellman 行验证器：36 项原生功能资格

本次唯一冻结执行完成 **36/36 功能用例**，包括 15 个行条件成立、5 个数学条件不成立和 16 个预写入拒绝。所有实际输出与已保存的独立 Python 大整数参考逐字一致；预检拒绝保持完整输出缓冲区不变。本文的“通过”指实现按合同接受或拒绝输入，不表示每个数学条件均成立。

执行键为 `wsp601614-rawmass-bellman-functional36-20261220-v1`。由根节点执行原请求一次：工具 dispatch 2f03e0、session 68157，终态工具 e87bc1、退出码 0。执行前完整准备已经保存 Library；本轮未重跑既有 finite-DAG 32 项门。

## 实际闭合的原语

唯一 public ELF 入口为 `hia_bellman_rawmass_f64_potential_v1`，接收 graph、expected_header、out 三个缓冲区，物理 ABI 为六个指针/长度 u64 字。读取完整 u64 返回，区分高 32 位 wrapper 状态和低 32 位 Core 状态。

对 continuation 行，输入原始非负有限 F64 质量 m、逐边费用 fee、同一节点表中的势函数 W。至少一个质量严格为正，M=Σm。核心在整数网格上精确计算

\[
 Z=\sum_j I(m_j)\left(I(W_j)-I(fee_j)-I(W_s)\right),\qquad I(x)=2^{1074}x.
\]

因此 Z/2^2148=M(TW−W_s)。下界门检查 Z≥0，上界门检查 Z≤0。返回的 continuation 整数不是除以 M 后的归一化残差。终端行检查保存的单个 F64 reward−W_s。输入允许负势函数与 signed zero；不将每个概率先近似归一化，也不执行 F64 乘积、除法或 FMA 来替代该精确整数关系。

乘积采用 53×53 有效位分解，符号独立，幅值使用 66 个 u64 肢，共 4,224 位。方法给出的有效域界为：单乘积幅值小于 2^4196，最多 64 边的 192 个乘积项及其顺序部分和幅值小于 2^4204。完整图预检限制 n≤1536、e≤16384、每行最多64边，并绑定动作 mask、CSR、严格后继、tick 和 header 字段；验证全部完成后才写输出。

数学界的来源是冻结 METHOD、ABI 和源码静态审阅；本次有限机器执行提供对应实现的功能证据，没有把有限用例说成整个编译器的形式化正确性证明。

## 冻结与实际计数

| 项目 | 冻结上限 / 实际 |
|---|---:|
| 编译器闭包 | 52 文件，695,781 B，原字复用 |
| assembly parse / 实际 emit / shared link | 1 / 2 / 1 |
| 合成 fixture 矩阵 | 1 |
| 独立大整数 reference / native target | 36 / 36 |
| 外部 scalar helper 调用 | 0 |
| fegetenv / fesetenv | 109 / 37 |
| 只读 mprotect / 匿名 mapping | 72 / 108 |
| hostile MXCSR 安装 | 1 |
| Actor / body / DP / RN32 / solver / training | 0 |
| 新模型候选 / MCP / owner publication | 0 |

实际公共导出集合仅含上述一个缓冲区入口，内部辅助函数未作为额外实验调用。完整源码入口计数与返回计数均等于冻结上限。

20 个合法输入用例包含下界与上界、终端与 continuation、负势函数、±0、最小 subnormal、最小乘积网格位、跨 63/64 位移位与进位、最大有限数乘积与精确相消、64 边最大项、逐边不同费用，以及 n=1536/e=16384 的最大图。其中 5 个用例按合同产生数学拒绝。另 16 个用例覆盖格式、容量、长度、commitment、非有限字、负质量或费用、质量总和为零、非法动作、CSR、后继和 tick 等预检拒绝。

每次调用均保存 durable intent、完整 graph/header、独立参考、真实输出、完整返回值、fenv 快照及计数。完整输出比较包含所有逐行 66-limb 数值和工作区。输入映射物理只读，输出两侧 canary 经核验不变。hostile MXCSR 用例的调用前后 MXCSR 相同且原环境恢复；完整 32 B fenv 原字保留，验收声明只覆盖 MXCSR，不扩大成整个 fenv 同字保证。

## 实际成本

| 口径 | CPU | Wall |
|---|---:|---:|
| 唯一 child 的 wait4 总量 | 1.285623 s | 1.349068488 s |
| compiler 阶段自身 | 0.406914 s | 0.483128127 s |
| compiler 已回收子进程 | 0.062840 s | 已包含在 compiler wall |
| 36 次 native 调用累计 | 0.219896496 s | 0.219474856 s |
| 36 次独立参考累计 | 0.040516 s | 0.040481220 s |

launcher 自身另用 CPU 0.334863 s，其总 wall 为 1.538215407 s。wait4 最大 RSS 为 49,824 KiB，采样 RSS 总和峰值为 51,019,776 B；这不是 cgroup 峰值。原限额为每进程 CPU 30 s、child wall 45 s、outer timeout 55 s、child AS 1 GiB；跨 session 后代采样与终态 wait4 均保留，没有把采样上限描述为硬件聚合配额。

逐项计时还显示：maximum_nodes_and_edges 的原生 wall 为 218,338,643 ns，占原生累计 wall 219,474,856 ns 的主要部分；该用例参考自身 CPU 为 0.038201 s，参考 wall 为 0.038221873 s。两种实现的这些阶段口径不能直接当作严格的整体速度比，也没有提供原生更快的证据。其余 35 个用例的 process_time_ns 差均为 0，全部 219,896,496 ns 原生 CPU 读数落在最大用例；零读数仅代表本次计时差为零，受计时分辨率与计费粒度限制，不表示这些调用没有成本。此次没有为补速度数字追加 benchmark。

本次实现验证的成本不能用来宣称训练加速比。构建、参考和原生调用分别列出；未运行任何实际 checkpoint 的新价值验收。

## 字节保全与关键身份

在执行原终态之后，另一次只读核验检查了 completion 清单中的 **169 文件、3,191,071 B**，以及 36 对完整保存输出/参考的原字。持久 claim 中的 RESULT、调用记录、事件流与实际目录镜像完全一致。该核验没有加载 ELF、调用参考函数或重算科学结果。

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| 冻结 protocol | 23,607 | 892e5c1c7744b60c2984fe8eb7a27670108ad9a2383708a9a914085508b9d250 |
| 唯一 request | 1,491 | 4d2494851bf27111155167e5fc57ad5901294d7f77240f7f56e2b893ab94a2f8 |
| 实际 ELF | 75,904 | b4583ade25928955507dbbc588dc8e0eb2770d335ba153530d9c91fbf50b4d6a |
| worker RESULT | 14,500 | 797334102e30e4383795e2aec845fee792876d97a2349d560fd9ec95c7fd77fc |
| LAUNCH_RESULT | 3,587 | af40e14c3907163089d0b114ded734b8702b94fb2f845150c9562f8dfd05976a |
| COMPLETION_RECEIPT | 25,337 | c250a4b9eb85d9c987ce52b243422667a0eb946fa1d8585588371e1990bbf938 |
| CALL_RESULTS | 58,957 | 5ed01c35a9e075233d203583669118dd150576fba43a0c7869cdb532a42b2f54 |
| 本地保存字节核验 | 15,724 | 812471e5e2a18385c4cc7f88e6faa364276158a74e528959778d8f539047e127 |

完整准备包为 Hepta_Rawmass_Bellman_Native36_Preparation_20261220_V1.zip，363,253 B，SHA-256 c3fdd6e7782055279e19728ea573209da7da2454763efbc1a29345038423d3a1；Library ID：libfile_fde3_f-2e65d8dd421c81918056c3879e3a24cf_8da960a3c0b48191a74898256d846263。源码已在 runtime commit abf2408260c83bef3dbb6469f6598fce55d69185 保全。实际完整证据包与 Git 发布的最终身份由同行 ACTUAL_LIBRARY_RETENTION.json / GIT_PUBLICATION_FULL_READBACK.json 记录。

## 适用范围与下一来源门

本次是固定合成原始质量/F64 势函数算术门。source_provenance、whole_DAG、NDU 和 production 标志保持 false。它未构造 Fraction 的 floor/ceil 势函数，未验收原 177 世界的精确 Fraction 值，也未读取或修改模型权重。

后续真实值桥必须先绑定已保存 world、law、action、tick、完整图、逐边 raw mass/fee 和原精确 V，并检查终端奖励能否忠实表示为本版的单个 F64 字。若真实终端奖励是质量加权的有理数，不能先舍入成 F64 再冒称同一原问题。此处的 header 相等仅执行调用方给定承诺的匹配；真实来源和 whole-problem 的准入仍需外层完整验证。

拟议真实下/上势函数即使逐行通过，也只给其明确图与固定策略上的界。不同策略根的区间分离可支持严格负差证明，零差根则可能因有限网格包围而无法分离。不会把单个图或 24 个图的成功扩大成整个 177 世界资格，也不扩大为全 Actor 原生化。
