# 均匀有理 NDU 盒域保序门：冻结原生资格协议

状态：源码、输入序列及一次资格协议已准备，尚未导入 HIA 编译器、生成机器码或调用新原生函数。准备阶段只做两份 Python 的 AST 语法解析、固定参数序列枚举和散列；没有评价 Fraction oracle，没有模型、solver、权重编辑、远端暂存或 Runtime CI 改动。必须先完成 root 的源码/协议审查，再进行独立单次资格，不能把本文件写成已通过的结果。

## 数学身份和范围

固定 root 最终数学稿 `MATHEMATICAL_SOURCE_ZH.md`，6808 字节，SHA `12fb844972e1f6b55be82af493f81fec3105423c9430dc60da19531e2e2c6eb8`。独立数学审查为 6265 字节，SHA `e26addf826d175c06c85f367963df746f26ccfd9b5b2b812151cc4182c39a9e1`。不使用更早的 53186 或 00a603 身份。

均匀 n 个正概率原子、固定整数 δ、非负有理 β=b/d 和整个独立坐标盒 `[-M,0]^n` 下，式 (6) 为：

\[
b^2(n-1)^2M^2\delta\le d^2n^2\delta+d^2(n-1)M^2.
\]

本函数只评价给定有理 profile，不接收 y、实际概率、模型输出或 checkpoint。真实值域、均匀律、真实 β 被 b/d 覆盖、h 递增、共同初始律、完整成本和 Reset 动力学由调用层证明。参数依赖的概率或 δ 逐点满足判据，不自动保留联合参数凹性。n=1、M=0 或 b=0 均按同一整数式自然通过。

## ABI 与整数边界

唯一导出 `ndu_box_monotonicity(n,b,d,M,delta) -> u64`，五个参数均为 u64，没有指针、数组、状态、packed word 或浮点转换。使用现有 Linux x86-64 LP64 标量 C ABI，ctypes 五个 argtype 和 restype 明确是 `c_uint64`。

| 参数 | 含端点的允许域 | 意义 |
| --- | --- | --- |
| n | 1…256 | 均匀原子数 |
| b | 0…256 | 精确分子 |
| d | 1…65535 | 精确正分母 |
| M | 0…256 | 整数盒界 |
| delta | 1…256 | 数学式同尺度整数 δ |

entry 只比较并组合 bool。五项全部合法后才进入 calculate，所以 n=0 不会先执行 n−1，非法大 u64 不会先做乘法。减法、乘法、加法均为 checked。有效域左端小于 2^56，右边每项小于 2^56、和小于 2^57，中间乘积在 u64 内。协议将最大值写成十进制字符串，避免外部 JSON 客户端转 binary64 丢失精度。

返回 1 表示通过（含等号），0 表示给定独立盒不满足判据，2 表示输入域非法。**准入必须是 `status == 1`。** 2 不能按一般非零真值接收；0 不是模型质量下降的实测，也不排除实际耦合子域仍保序。

host transport 在 ctypes 前要求恰好五项、`type(x) is int`、0≤x≤2^64−1。负数、超宽、bool、float、str 和 None 拒绝，不转换或回绕。host 类型检查与原生域检查分别计数。

## 后端绑定

沿用 `hepta.hia.program.direct-linux-x86_64.v1`，现有 Hepta checkout `62649f3b05e84ef1309837de52958ca6df8fb923`。assembler/native emitter 两个源 SHA 与已有 PRICE 资格所用字节一致，固定于机器协议。后端预期 SHA `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`，获准 emit 时重新检查，不从旧结果继承新组件资格。

同一外部 linker 路径与 SHA 在编译前后检查。生成后核唯一 export、profile、object/ELF SHA 和 linker 回执，才加载 ELF。保留 core、object、shared ELF 和原始 build receipt。本组件只需要既有整数常量、bool、比较及 checked 算术，没有软件 IEEE 或新浮点 profile。

## 预声明一次资格

`cases.py` 固定输入顺序，不根据 native 输出调整。预期 **9380 次 ABI 调用**：

| 类别 | 调用数 | 目的 |
| --- | ---: | --- |
| 小整数完整笛卡尔积 | 1200 | n=1…4、b/M=0…4、d=1…4、δ=1…3 |
| 边界笛卡尔积 | 6048 | 极值、零值、临界盒宽与分母 |
| 固定 seed 内部点 | 2048 | 两种预定分母范围 |
| 精确等号有理缩放 | 51 | (2,5k,6k,3,4)，k=1…51 |
| 具名数学对照 | 18 | 旧/新盒界、β 上界、等号邻域、单原子和零参数 |
| 原生非法域 | 15 | 单轴越界、0 和最大 u64，必须返回 2 |

参数流 SHA 为 `1c88920faabcbda41218a7feedde626dccc6abbcf34399e23870883aa9c2e8f2`。运行日志的五个 u64 均为 16 位十六进制字符串。等号基例两边都是 900；b/d 同比例缩放应保持 1。

β=1/10、n=128、δ=1 时，M=20/21 预期通过，M=22/32 预期拒绝。β=101/1000 时 M=20 通过、M=21 拒绝。这些是预先给定数学参数，不是市场或训练样本；运行时浮点 0.1 也不等同于精确 1/10。

oracle 使用 Python 任意精度 Fraction，按式 (2) 先设 p=1/n，再算归一化方差与平方偏差，不复制 u64 清分母乘积路径。具名预期先与 oracle 核对，矛盾时在 native 调用前停止；随后逐项比较真实 ELF 返回值。

另有 **32 个 host 拒绝尝试**：六种非法 host 值分别放在五槽，加四项和六项错误 arity。它们必须抛 ValueError，native dispatched/completed 均不增加，不计入 9380。每次 ABI 前记 dispatch，返回后记 return；全成功为 18760 条日志，对应 9380 次函数调用，不是 18760 个不同实验。只有实际 return 计 completed，首次差异停止。

## 资源、失败和解释

单个本地 Linux CPU 组件：affinity=1、nice≥10、RLIMIT_AS 每进程 512 MiB、CPU soft/hard 60/70 秒、wall 180 秒、文件 16 MiB、CORE 0。linker 30 秒，ABI 上限 10000，原日志上限 12 MiB。没有新 Colab/Kaggle allocation、模型加载或重型 Runtime 构建。

批准后仅运行一次 driver，新 `qualification` 目录必须不存在；命令传最终 `--protocol-sha256`。先核全部源、case 流、compiler 源、linker，才编译。当前不派发该命令。准备状态只记录参数枚举，Fraction oracle 评价、HIA 编译和 ABI 调用均为 0。

任一编译、身份、资源、装载或数值失败，保留原 failure、部分输出和已完成日志，停止该协议。不得调 case/源码、删除结果后重试；超时、信号、无完整 JSON 都不算通过。ELF/object/结果 SHA 与实际资源等执行后才能填写。

有限资格通过也只表示此有界实现与精确参考在冻结语料中一致，不是全机器精化证明、模型域认证、真实 NDU 收益、可信外部回执、MCP 接入或生产恢复。新模型前向、solver、拟合、权重候选和生产写入均为 0。
