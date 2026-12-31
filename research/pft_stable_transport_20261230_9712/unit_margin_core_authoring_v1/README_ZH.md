# F32 单位 margin：整数 Core 与 72 对独立参考向量

本次交付闭合 Core 作者实现和固定参考向量生成。Core 的两函数共 60 个源码操作，展开 100 个操作；两个块、两次标量调用。它在有限 binary32 输入上精确判断 a−b≥1，非有限输入返回 0。对应有界整数归约与独立证明见同研究分支 unit_margin_and_population_math_v2。

实现采用 unsigned u64 中的有号偏置编码、有限格点的 floor/ceil 和格点外单调扩展。最大中间值低于 2^56，移位不超过 24；bias 的原 JSON 整数为 36028797018963968。文件原 UTF-8 字节直接保留，未通过 JavaScript Number 重新序列化。

独立 oracle 直接将 F32 sign/exponent/fraction 解码为 2^-149 整数单位，比较精确差与 2^149。唯一一次作者子进程生成固定 72 对 expected：41 个返回 0，31 个返回 1；覆盖正负零、恰好单位、微小数、半单位边界、2^23 剪裁边界、极大有限数、次正规数、非有限数和饱和移位边界。oracle 不解释或执行 Core。

## 实际执行

唯一作者子进程已完成并由 wait4 回收：CPU user 0.073125 秒、system 0.037699 秒，总 0.110824 秒；子进程 wall 0.117654777 秒；峰值 RSS 11,520 KiB。CPU affinity 为 1，CPU 10 秒、AS 256 MiB、每文件 1 MiB 的限制实际读回一致。子进程未超时，未发送终止信号，源码、Core、请求、operator 前后身份一致，stderr 为空。

作者 stdout 的内部计时包含于子进程，不能重复相加。operator 自身 CPU 0.00729 秒，计量截至最终 receipt 序列化前；外层启动、监督和持久复制合计 wall 0.348768723 秒。完整原始回执保存在 Library 完整包，RESULTS_PUBLIC.json 保留本次终态、边界和成本。

## 当前技术状态

已完成：严格数学归约；Core 源码；独立 oracle；72 对固定 workload；单次有界作者执行与源身份回读。

待完成：正式 Core admission、机器码 emission、所交付 ELF 与 Core 的 refinement、该 ELF 的 72 对 native 执行及完整成本。此次 Core/HIA/native 执行数均为 0，参考向量生成不能代替这些步骤。旧 source-artifact UNKNOWN 保持原身份与未确证状态，没有通过本次工作改写或重新提交。

## 文件用途

UNIT_MARGIN_F32.core.json 为原始 Core；UNIT_MARGIN_WORKLOAD_72_V1.json 为固定输入与 oracle 预期值；VECTOR_AUTHORING_MANIFEST_V1.json 绑定案例顺序和输入身份；source/ 包含原作者及有界 operator。AUTHORING_OPERATOR_PROTOCOL_V1_ZH.md 和 SOURCE_FREEZE_OPERATOR_V1.json 保留执行前冻结版本，其“尚未执行”描述属于当时快照；实际状态以本文件和 RESULTS_PUBLIC.json 为准。
