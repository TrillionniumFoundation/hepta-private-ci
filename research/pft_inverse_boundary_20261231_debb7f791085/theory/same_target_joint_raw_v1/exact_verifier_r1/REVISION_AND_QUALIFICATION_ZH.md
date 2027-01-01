# 同目标联合 raw 精确核验器 R1

日期：2027-01-01。状态：源码及编译检查完成；本文件冻结时资格调用、真实绑定和实际见证检查均为 0 次。旧 R0 的六检查点入口保持原件，新增单一复用乘子入口。原始 56 族及 Colab 终态未知任务不在本次执行路径中。

## 数学及输入合同

核心仍从原始 A、B 构造 S=Lambda A^T-Z B^T，精确计算 2q=2<Lambda,T>-2 epsilon ||Z||_1-||S||²。仅严格 2q>N 排除当前目标响应及预算下的联合 raw 保护。相等或更小下界不能排除可行；CLI 完成并不自动意味着通过严格门。

实际绑定由未修改的 bind_actual_f32.py 从固定 64865 B INPUT 独立解码原 F32。10496 字、六段和 83 行身份完整核对后，以整数 fixed149 形成当前新旧权重之差 Dc、T=Dc A、N=||Dc||²。原 f64_desired_rhs_reference、旧 Schur 的目标及生产者的 Gram/目标值均不作为 T/N。N 必须精确等于 655086278669748542289/1180591620717411303424。

## 二进制有理数优化

R1 唯一核心改动是 gcd 的二进制分母路径。当 b=2^k>0、a>0，写 a=2^v u，其中 u 为奇数，则 gcd(a,b)=2^min(v,k)=min(a & (-a),b)。a=0 时结果为 b。函数先取绝对值并检查临时位长；b 非二次幂时仍使用原 Euclid 路径。

二次幂判定预先记 3 次整数操作和 3·max(bitlen(a),bitlen(b),1) 单位 bit work；进入快速路径再预记 4 次整数操作和对应 4 倍 bit work。它是显式保守计费规则，不是硬件指令测量。快速路径不记 Euclid 除法，因为没有执行该除法。原有 rational/integer/gcd/bit-work 上限、8192 位已归约工作整数和 16385 位临时整数上限均未提高。

## 独立有限资格

qualify_exact_witness.py 仅提供 run_controls(core,binding,emit)。调用方必须先固定源码、设置资源限制和持久化事件；模块导入不运行检查，也不读取实际 INPUT。固定 41 组包括：

- 可行上界、超预算上界、坏 teacher、坏保护；正负联合下界、相等预算、弱下界、最优点的原始/对偶一致性。
- 秩亏 teacher、保护集合没有严格内点、驻点但互补失败、Farkas 精确零与近零区别、零 alpha、三输出行合并。
- 错 T/N/epsilon、非规范分数、负零、零分母、重复键、浮点及非有限 JSON、bool/超维数/超位长/错 SHA/错问题绑定；资源和字节上限。
- 5 对 Fraction 算术、11 个独立 gcd 对照，以及 12 个手算 F32 值与标准解码/Fraction 的双重核对和 6 个明确拒绝。

预期为 36 次 generic verify（16 次正常返回，20 次规定拒绝），12 个独立 Fraction 对偶计算，18 次 F32 单字调用。手算联合例给最优平方范数 6 epsilon²、原预算 5 epsilon²；三输出行例分别为 12 epsilon² 和 10 epsilon²。并未使用生产者的浮点残差检查自身。

资源拒绝检查显式预充对应计费计数；预充不是执行了等量计算，报告单独标记。资格逐组发出开始/完成事件，共 82 条；任何异常终止保留已完成前缀，不能补写成全部通过。whole-process CPU/wall、来源及终态须由独立 wrapper 提供。

## 单一已有乘子入口

run_one_reused_witness.py 从 R0 runner 派生，沿用路径/文件身份、SHA 前后核对、只创建一次的输出目录、fsync、单核、nice、CPU/AS/文件大小和 wall 限制。实际入口只接受 pft.same-target-one-reused-dual.v1、固定四组 ID 与一个 candidate_id=reused-joint76-v1 的 DUAL_LOWER。Lambda 为 3×12、Z 为 3×64；分母须整除 2^48、绝对值至多 2^40。

复用的原 Schur 数值来源和精确舍入账保存在生产者原件中。本核的下界对任何合法 Lambda/Z 都成立，因此不依赖原 Schur 的目标合同、最优性或求解器成功状态。这里没有重新做 2048 轮搜索；也没有把旧 wanted-D 当成当前 DcA。

实际流程是一次独立 bind_actual、一次 generic_witness 格点检查、一次 generic verify。完整原始问题、规范 witness、CASE、RESULT 和事件分别保留。原 R0 run_exact_witness.py 的六检查点路径没有被替换或重新执行。

CPU 90/100 秒、工作 alarm 120 秒、终态写出 alarm 10 秒和外层 hard wall 140 秒沿用 R0 actual 资源合同。AS≤256 MiB、FSIZE≤4 MiB、NOFILE≤64、CORE=0、单 CPU、nice≥15。现有更严限制不能提高。资格须使用更小的 generic 20/25 秒 CPU 和外层 60 秒合同。

## 已有证据

R0 五个文件按 Git blob 和完整 SHA-256 恢复。R1 三个基础源 compile-only 完成（工具 chunk d7e91e）；资格源和单候选入口 compile-only 完成（chunk d7b628）。Python 为 3.12.16，编译时没有导入这些目标模块或调用其函数。之后产生的资格或实际回执应另存，不能回填本文件的冻结状态。
