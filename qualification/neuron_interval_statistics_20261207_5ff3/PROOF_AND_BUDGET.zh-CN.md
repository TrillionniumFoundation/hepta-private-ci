# 原生 interval profile 的证明对象与预算

## 可信数值前提从哪里来

本入口只位于 CellHeadRidgeStatisticsV1 的私有统计量类型上。
构造接受实际 SharedEncoderOwner 产生且由原 validate_samples_for_targets
验证的 batch；无任意 Gram/RHS 导入、无 Deserialize、无加权目标入口。
merge 只接受同父本同 objective 的不重叠事件；subtract 要求完整原行身份
匹配已承诺子集，全移除返回 None。不是以用户填写的 PSD 标志作为前提。

令 p=d+1<=65，k=a+1<=17，非空行数 n<=256；
特征、标签、prior 参数幅度均受原 Q24 约束。
包含常数偏置的整数 Gram 为 Gq=Σ zq zqᵀ，故 Gq 为 PSD，
每项幅度 <=256(8*2^24)^2=2^62。该域内 i128→binary64 再转回 i128
不发生饱和，可按比较结果选相邻浮点包住精确整数；
除以精确 2^48 没有 subnormal 取整问题。

原 native 输入形成与归一化顺序保留。s 是实际正的最大已舍入对角元，
lambda 是用户合法的 binary64 数值，0<lambda<=1e6。
令精确实数矩阵

    B = (Gq / 2^48 + lambda I) / s,   A = B + E.

B 的最小特征值至少 lambda/s，故
||B^-1||inf <= sqrt(p)*s/lambda <= p*s/lambda。
代码向上构造 K>=p*s/lambda，逐项包围 B-A，
再向上累加行范数得到 e>=||E||inf。alpha=up(K*e)。
只在 down(1-alpha)>0 时继续，因而

    ||A^-1||inf <= up(K/down(1-alpha)).

对 A 的行绝对和同时构造下界和上界。
条件数上界为 up(norm_upper*inverse_upper)，必须 <=1e6。
非有限、溢出或任何不能证明的结果均进入原求解器回退。

## RHS 残差

对实际浮点系数 w、实际已归一化 h，以向外舍入区间计算 A*w-h。
用真实 ||A||inf 的下界与精确可表示的 max-abs w/h 形成
denom_lower<=||A||inf*||w||inf+||h||inf。
只有严格正的有限下界可用于相除；最后向上舍入残差比并验证
up(relative_upper*1e10)<=1。
w 与 h 全零是唯一单独允许的 0/0 情况，此时精确残差为零。
乘数恰为零可返回精确零；非零乘积下溢仍按相邻浮点扩大，
不会因为计算结果是零就把真实非零量抹掉。

这些步骤证明的是所给 A/h 的数值条件与残差。
Q24 最终冻结继续走原 round/范围/delta/generation/artifact 检查，
不声称所有可接受输入与原无限精度目标具有相同冻结系数。
新 profile 也不声称实际运行了原 inverse-residual gate；
只有回退分支实际运行该 gate。

## 预算如何覆盖失败回退

记原统计量 fit 的 dot/prior 预算

    T = k*p + (p^3-p)/6 + (p+k)*p*(2*p-1).

新入口在任何新 FP64 matrix/vector 分配之前检查：

    P = 8*(4*p^2 + 4*k*p + 8*p + 8*k + 16) bytes
    W = 2*T + 16*p^2*(k+1) + 8*p*(k+1) + 32.

proposal 最大同时存活的动态 FP64 payload 不超过
3*p^2+3*k*p+p 个 f64（原输入、拷贝、factor、输出和单列暂存）。
证书为逐行流式计算，没有新浮点矩阵；其 a/h/coefficients 在失败分支
结束时析构，随后原 fallback 的最大 payload 仍受
2*p^2+2*k*p+4*p 约束。P 对两个阶段都有保守余量。

2*T 保守覆盖首次 proposal 的 Cholesky/RHS 点积和完整原 fallback；
额外项覆盖 Gram 区间比较、norm 及 k 个 RHS 区间残差的乘法/加法工作。
这是显式保守的数值工作单位上界，不是每个处理器指令、总 FLOPs、
哈希/编码/先前整数累积、allocator 元数据、RSS 或墙钟时间的保证。

在最大 p=65、k=17 上，P=175936，W=2695062。
预算不足在分配/求解前返回原 Budget 错误，统计量不被修改；
即使该次恰能证明，也要预先容纳最坏回退。原 API 保留原预算。
因此用旧 API 的最小预算调用新 profile 可以被拒绝，属于显式合同差异。

## 权限边界

数值类型只保留原 DENY_ALL。plan digest 显式加入新的 profile 域，
原 fit 的 digest 和所有旧调用者不变。
原训练 journal/source-set learner 仍选择原 fit。
没有以数值证书构造 Current source、ModelUpdate、Artifact CURRENT、
独立评测、FinalUse 或奖励权利。
