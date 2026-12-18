# 消去已知终止叶层：同一有限事件 NDU 的解析降维

v1 的单次科学执行在5,000,000节点上限处终止，40/94检查已完成且通过；三事件 renewal 用例尚未完成，后续两步最优控制验收尚未执行。原失败的40项、完整fatal和执行回执保留在 ../results_v1 与 ../execution_v1。本版本解决该次执行实际暴露的递归积分复杂度，没有增加原上限、删减原用例或放宽误差要求。

## 1. 末层无需再积分一个未知续函数

只在 remaining=1 且 delta=0 时，hit 和 timeout 后都立即 emit。注册terminal由进展、预算、时间构成仿射值；其沿原子的收益必定可写为

    q_hit(u)=A_H-C*u,  q_timeout(T)=A_N-C*T,
    C=c_U+budget_credit*c_B+lateness,
    A_H=G(t,B-k_B,z+unit)-emit_U-k_U,
    A_N=G(t,B,z)-emit_U.

风险仍在当前前状态重新计算；没有把所有事件的风险冻结成同一个值。rho>0 时指数矩为

    M=exp(-rho*A_H)*I_(rho*C)(T)
      +exp(-rho*A_N+rho*C*T)*S_mu(T).

若 kappa=sqrt(mu^2-2*sigma^2*rho*C) 为实数，已验证的首达变换给出

    I_lambda(T)=exp[a*(mu-kappa)/sigma^2]*F_kappa(T).

实现使用 log-CDF、logaddexp 和指数矩的对数，不直接构造可能很大的未中心化指数和。critical kappa=0 保留。rho=0 使用 A_H*F+A_N*S-C*E[min(tau,T)]。有限T超临界模型仍然合法，但不使用这个实根公式，而回退v1原积分。

## 2. 原物理计量也可解析消去

令 d=E[min(tau,T)]、F=P(tau<=T)，则

    work=e_B+c_B*d+k_B*F,
    elapsed=d, hits=F,
    terminal_reward=G(s)+F*(G(t,B-k_B,z+unit)-G(s))
                    -(budget_credit*c_B+lateness)*d.

mu非零的截断首达一阶矩使用两个正CDF项之差；按mu的符号选择较大/较小对数，再以expm1计算差，避免直接相减。mu=0有独立的闭式极限。若非零|mu|<1e-4、差的符号无法解析、计算的一阶矩为负、d不在[0,T]，直接回退原积分；不把负数、概率、持续时间或预算裁剪成合法值。delta>0亦回退，因此随机时长折扣仍留在原joint-CE积分中。

该函数仅从控制器已校验的model/state/action/T/F/S调用；它不是任意参数的独立公共数值API。数值式在实数下等于原末层积分；浮点精度另以冻结对照检查，不据此宣称所有合法输入均达到某个统一误差。

## 3. 对控制器的改动

control_fast.py 保留v1的状态校验、cap、路径储备、风险、候选顺序、forced sequence、终止语义、原积分和5M节点门。只在 remaining=1 尝试上述闭式；不满足条件即使用原计算路径。其他层仍积分完整的随机hit时间和实际后时间/预算。

每个原子可能仍尝试多个cell；本方法既没有降低事件上限，也没有改为短视策略。已知末层消去减少一个嵌套积分维度，但不消除所有高维或长时域动态规划复杂度。

statistics新增closed_leaf_atoms和fallback_leaf_atoms。原raw mass误差统计只覆盖实际积分的原子；闭式叶层使用解析F/S而没有伪造一个“数值积分残差为0”的检查。不能把这两个覆盖集合混为一谈。

## 4. 两阶段冻结验收

先运行admit.py：十个单动作情形的5个value/physical指标与v1实际积分对照，另逐例检查是否进入闭式；覆盖零风险、正/负漂移、零漂移、正/负临界、预算cap、supercritical、delta>0、近零非零漂移。再对同一两个两步输入实际运行原积分版与闭式叶层版，分别交替先后顺序，核对5个指标并记录各自节点/积分数和CPU/wall。共70项，所有条件预先固定。

只有该admission完成通过后，才执行原94项完整验收。verify.py 的科学run函数相对v1只替换被测控制器import；原case、顺序、independent mp80 oracle、5e-6对照容差、5M节点门、480wall/300CPU/3GiB及BLAS1均不变。新输出在本目录自己的admission_v1/results_v1，绝不覆盖v1失败。

两个两步输入的实际时间是诊断测量：每种方法每输入只调用一次，不能推出全模型或所有硬件上的加速。若要报告改进，应同时注明完整调用范围、实际计数、原v1失败和v2结果。原oracle的末步闭式与本优化有数学重合，因此admission还直接对照保留的原时间密度积分；完整renewal计数oracle仍使用另一条跨事件合并关系。
