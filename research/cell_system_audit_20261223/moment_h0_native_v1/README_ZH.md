# h=0 七矩动作值：真实 B3 整数核 V1

本片已完成一次真实 recovered B3 构建和原生资格：**2,492 个合法输入、57 个零写入拒绝，共 2,549 次 `f0` 入口调用全部通过**。三个动作的精确整数值和选择与独立有符号整数参考、固定版本的 Fraction 参考一致。源码在执行前冻结，执行后与恢复后的字节均一致。

这里交付的是当前时刻 HOLD、WRITE、RESET 的动作值核。它没有运行观察器、未来规划、MEM 原生状态更新、生产 Cell owner 提交或训练，也没有取得新 D/E 数据。7 个矩的充分性在本片仅用于 h=0 的可分二次及有效性损失；不能据此删去 h=1/2 所需的隐藏 tag。

## 精确合同

输入七个整数坐标为 `(W,V_f,M_f,S_f,V_l,M_l,S_l)`，满足 `0<=W<=4096`、`1<=L<=2048`、两槽共同有效质量以及整数网格矩凸包。坐标描述非负有理测度，不要求原子权重为整数，也不是声称有 W 个实际样本。实际 first/latest、有效位与 payload 使用同一个整数域。

成本系数 `lambda=p/v` 满足 `1<=v<=2^22`、`0<=p<=v`，允许未约分。对动作后继 `x_i,y`，输出共同分母和三个分子：

\[
D=10L^2v,
\quad N_a=v\!\sum_i[x_i^2W-2x_iM_i+S_i+L^2(yW+V_i-2yV_i)]
 +2L^2p\,c_aW.
\]

`N_a/D` 是精确值，没有浮点、Q24 舍入、饱和或分子截断。平局按 HOLD、WRITE、RESET 取第一个最小值。HOLD 的 projected MEM calls 是 2；WRITE 在旧实际状态有效/无效时分别是 4/5；RESET 是 4。这些属于损失模型，不能计为本资格实际运行了 MEM。

`W=0` 仍验证所有字段，返回零分子、正分母与形式上的 HOLD。输出 `positive_mass=0` 显式区分零测度；该位及任何数值输出都不是生产效果授权。

原生实现使用偏置编码和 checked u64 运算。长度、全局范围、依赖范围、整数 hull 逐阶段验证；负均值的 hull 用绝对值形式及固定 12 位商搜索，独立整数参考则使用原始有符号 floor 公式。二次误差用已证明非负的 P−Q 展开，两个累加量各小于 `2^38`，最终 `N<2^61`、`D<2^48`。完整证明、逐中间量界和缓冲前提在 [CONTRACT_ZH.md](CONTRACT_ZH.md)。

## 实际资格结果

| 固定案例组 | 合法调用 |
| --- | ---: |
| L=1、W=0/1 的小域穷举 | 1,620 |
| L=2/2048、W=1/4096、数值端点与最大未约分系数 | 600 |
| 固定 LCG 构造的合法有理测度 | 256 |
| 正负非整数条件均值的 hull 两端点 | 16 |
| **合计** | **2,492** |

另有 57 个预注册拒绝输入，覆盖缓冲长度、schema、标量及 u64 大值、配对有效性、无效零值、均值/二阶矩界，以及满足连续方差条件但不在整数网格 hull 内的反例。全部实际返回 `0xffffffff` 并保持完整输出和 guard 不变；合法调用返回 64 bytes。输入与 workspace 也逐次检查不变。

2,402 个正质量输入分别对照 `W * normalized_h0_cost` 和 `4096 * unnormalized_h0_cost(root_mass=W/4096)`。90 个零质量输入通过合法虚拟归一化 belief 与 `root_mass=0` 对照形式零值，不把非法的零总概率交给旧归一化 API。共记录 2,402 个归一化参考值向量与 2,492 个未归一化参考值向量，每向量含三个精确 Fraction。源位置和身份在 [REFERENCE_PINS.json](REFERENCE_PINS.json)；预注册规则与 57 个具体拒绝帧在 [PROTOCOL.json](PROTOCOL.json)。

原生运行使用 `ctypes` 加载真实 B3 生成并链接的共享库，调用导出的 `f0`。辅助函数 `f1/f2/f3` 在同一个原生对象中执行；2,549 是外部入口调用数。Python 只生成测试输入、调用原生入口及核对参考，没有替代原生计算输出。

本片没有非预期构建失败或重试。实施前设计 V1 曾修订为 V2：固定 LCG 取高 16 位避免最低位的固定周期覆盖不足；端点组以 `p=v=2^22` 覆盖未约分最大系数。两项均发生在 HIA 实施和任何资格执行之前，原稿、修订说明及归档完整保留。科学源码 V1 冻结后未改任何案例或算法。

## 成本与存储口径

| 本次真实回执 | 数值 |
| --- | ---: |
| B3 构建 wall time | 120.587 ms |
| 资格过程 wall / CPU time | 383.577 / 381.899 ms |
| 2,549 次 ctypes 调用区间合计 | 3.138 ms |
| 含两个子进程的 wrapper wall time | 587.155 ms |
| 共享库字节数 | 25,384 |
| ABI 输入 / 输出 / workspace | 120 / 64 / 0 bytes |
| 输入中的七矩字段 | 56 bytes |

这些只是本次资格的计时记录。ctypes 区间含调用边界开销，资格过程还含两个 Fraction 参考、日志和检查；没有同负载性能基线，因此不报告加速比。ABI 的零 workspace 也不意味着原生栈、寄存器、加载器或 Python 总内存为零。

正常拒绝路径执行零次写入，所有成功输出计算完成后才进入唯一写出块。调用者仍须提供可访问、互不重叠且调用期间不被并发修改的缓冲；本合同不承诺进程崩溃或异步中断时的硬件原子提交。

## 固定身份与证据

| 对象 | SHA-256 |
| --- | --- |
| 10 科学源的封存 manifest | `af33c676e3413a16e7d1f6a8f97a4f3e74bc2f16837454fa18793423ef5011fb` |
| 生成的 HIA | `cc50bf136719b829f2ec9be5ccaf1b581c2d2cf1fa8ff2410bf966f519b4bae0` |
| 原 recovered B3 | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |
| 实际 ELF object | `4fbf86abf85dadd97de1ab55c7c67143edaef90103a23e40533c123ad806a370` |
| 实际加载的 shared library | `5dff95df60c484f85f0b041b43ce68196e2aa666642ef6a4c5683b7d0a0b4d31` |

编译器 revision 为 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`。原始 ROG 证据包为 213,540 bytes，SHA `e08df9630513b073c324617cf5a8a4c12d7e3655224ebe0754b214a55199b9d9`，包含 71 个成员。发布用扩充包为 294,711 bytes，SHA `ab066b31f1e18949c579b77d3525bda58f92f4d257854b3da8581019e439a585`：原 71 个成员逐名逐字节保持，只增加 8 项收集检查、回执、封存及环境恢复记录。两包不是同一对象，详细映射见 [EVIDENCE_PACKAGING.json](EVIDENCE_PACKAGING.json)。

运行后数据审计独立核对了 70 个 manifest 成员哈希、5,098 条前后调用记录、14,682 个已记录 Fraction 标量与实际输出的对应关系，以及源码/引用/库身份。该检查没有再次调用原生库、规划器或资格器。环境切换曾删除本地任务目录，恢复使用远端原包及已固定版本的四个读取块；科学结果没有因恢复而重跑。

主要文件为 [SUMMARY.json](SUMMARY.json)、[BUILD_RESULT.json](BUILD_RESULT.json)、[QUALIFICATION.json](QUALIFICATION.json)、[COLLECTION_CHECK.json](COLLECTION_CHECK.json)、[SOURCE_MANIFEST_V1.json](SOURCE_MANIFEST_V1.json) 与 [evidence.tar.gz](evidence.tar.gz)。仓库格式化由根代理统一执行；按 AGENTS，不在 formatter 后重跑资格。

这个结果闭合了声明整数域上的 h=0 原生动作值计算及拒绝语义。观察器矩到整数 ABI 的转换、h=1/2 原生规划、真实 MEM/生产 owner 消费、编辑学习与整体 RSI 均不在本片已验证范围内。
