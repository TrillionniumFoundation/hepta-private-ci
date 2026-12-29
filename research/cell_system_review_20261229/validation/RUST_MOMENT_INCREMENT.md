# 并发主线 Rust 矩风险 NDU 增量审阅

固定提交：`0cf0e50c5e23de71cc0afc6edaeb5d83e33ec47d`，含c0657202、3a047e1c、0cf0e50c三个提交。它们在root发布CI证据之后进入main；图像源码以此为父代重新建树，没有覆盖并发改动。本记录审阅源码和已有实际产物，root没有重跑该Rust、Brent或训练实验。

## 1. 实际新增了什么

`hepta-bellman-operator` 增加263行 `moment_ndu.rs`，184行sibling tests、65行研究probe及7行lib导出。公开入口 `evaluate_moment_ndu_controlled_v1` 对声明的有限计数law计算完整条件均值／方差及隐式NDU标量根；输出profile/law摘要、数值、观测残差、工作量，权限保持DENY_ALL，`numerical_error_bound=None`。这使非线性矩风险备份进入Rust crate；尚未把普通Cell的activation argmax替换成该目标，也未包含stationary MDP迭代器。

law最多1024原子，总count在1…10^9；零count允许，但所有value都必须在[−M,0]。正质量最小为10^-9，不是任意小概率已可表达。参数Δ、M在[10^-8,10^6]，ρ>λ≥0，ρ和奖励上界R不超过10^6，β≥0；采用βM≤1及 `(ρ−λ)M>R+βM²/(8Δ)` 的充分域。超范围返回错误，不静默裁剪。

## 2. 理论与算法复核

方差上界M²/4、平滑风险不超过βVar/2、log cosh(M)≤M，使[-M,0]在上述条件下保持。H′≥1+Δ(ρ−λ)>1，根唯一。坐标导数非负，导数和至多C=1/[1+Δ(ρ−λ)]<1，给出共同域的sup收缩。有限固定law MDP的max保留该收缩；文稿没有以max保凹作论据。残差δ_B与精确贪心策略的界2Cδ_B/(1−C)，及统一备份误差ε下的2(Cδ_hat+ε)/(1−C)，可由两个不动点误差和greedy关系导出。

生产实现使用两遍补偿和、中心方差、风险的有理化表达式及小值expm1/ln1p log-cosh；根在[-M,0]最多128次二分。输入数目／整数总量与有限参数盒限制中间量，WorkControl覆盖单次核的时间、取消和操作。内部累加计数接口可供后续MDP使用；研究probe在每行完成后校验累计工作量，不能据此称已实现完整MDP的逐操作累计调用。

数学域是实数合同，构造函数比较是F64观测。当前没有全部舍入误差界，尤其不能将C乘观测根残差作为全部均值、方差、风险、根和选择误差。root的800位V3参考覆盖另一组极值反例；其测试资格不能直接转给本Rust实现。当前832行资格使用8个固定profile，Δ在0.1…2，M为2或10^-4，不是整个准入盒逐点验证。

## 3. 保存的实际执行与root核对

已逐项核对38个publication entries及10个V2冻结源码／依赖的字节数和SHA256，全部匹配。`SOURCE_FREEZE_V2.json`摘要为 `bd6452dbe8b3b3494951b54d0e4c9f04dc09bbc7359ffdd39fbdf13d7c76696b`。保存的原始INPUTS、QUALIFICATION、832行RUST_OUTPUT均读取；root重新聚合保存行的统计量，未调用新求根或Rust进程。详细结果见 [RUST_MOMENT_INCREMENT_IDENTITY.json](RUST_MOMENT_INCREMENT_IDENTITY.json)。

|项目|保存的真实结果与边界|
|---|---|
|目标crate测试|71/71，0跳过，包含6项新moment回归；日志已读。随后just fix成功、10个冻结源码／依赖不变；无fix后重复测试。|
|首次失败|稀疏checkout缺 `scripts/run-nextest.py`，Cargo和测试尚未启动即exit2。按同HEAD原blob物化入口后才第一次真正执行71项。原失败和恢复回执保留。|
|独立科学资格|256个基础law、832行Rust输出、192个导数方向；零训练。Brent、NumPy矩和有限差分对照与Rust小值公式／二分不同。|
|最大根差|1.1957218526946478e-14；原门2e-12。|
|最大隐式残差|2.220446049250313e-16。|
|最大导数差|1.6325732432598272e-11；原门2e-7。|
|单调／收缩违反量|0与1.8626593323300966e-16，保留非零舍入观察。|
|环境与用量|原ROG Python3.14.4、NumPy2.3.5、SciPy1.16.3；1 CPU affinity、512MiB地址空间、30秒科学期限；主体0.073566375秒，含解释器0.465737170秒。不是云端或端到端Agent成本。|
|原生工件|probe ELF 23,241,744字节，SHA256 `a81bc77c1f72c05ac01591b032dd6b6ea0601515b05d78b74f9626d2285365e6`，私有ROG保留。Rust生成，不是HIA原生资格。|

root此次没有重生成固定随机输入，没有读写模型权重，也没有将上游71项或832行改记为root新执行。`QUALIFICATION.passed=true`只覆盖原协议，`stationary_candidate_included=false`、`all_roundoff_error_bound=null`、`natural_media_quality_claim=false`保留。

## 4. 下一项实际集成

CTRL已有可复用Rust标量备份，下一步是限定law／动作和累计工作量的完整求解器，再接真实owner与误差预算。PRED的统计law精度、MEM状态充分性、真实成本和独立未来任务仍未由标量资格提供。新的TV→NDU条件界允许分开记这些误差，但统一统计误差与完整数值误差须先成立。
