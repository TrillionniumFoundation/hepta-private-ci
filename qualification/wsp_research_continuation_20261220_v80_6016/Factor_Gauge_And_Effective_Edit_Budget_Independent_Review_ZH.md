# 有效编辑预算的独立推导审核

本次只独立检查恒等式、范数界和源码接口含义，没有模型调用、矩阵数值计算、HIA 执行或新实验。被审源文为同目录 `Factor_Gauge_And_Effective_Edit_Budget_ZH.md`；精确文件身份保存在对应 REVIEW_BINDING.json。

## 正确性结论

实际父中心 (C=P-W_0) 的定义正确。若实际父层不是当前因子表达的 (W_0+BA_{before})，仅验证 (B\Delta A) 会漏掉中心偏移。因子存储字的 before/after 比较即便完全正确，也不消除此偏移。

式 (1) 由 Frobenius 内积展开直接成立：

\[
\|BA-C\|_F^2=\operatorname{tr}(A^TB^TBA)-2\operatorname{tr}(A^TB^TC)+\|C\|_F^2.
\]

维数匹配：(G\in\mathbb R^{r\times r})，(H\in\mathbb R^{r\times n})。固定 B、C 后，它是 A 上的凸二次式；只有 B 满列秩时才在全部 A 自由度上严格凸。

正定情形的式 (2) 正确。奇异情形还可明确写出完整边界：由 \(\ker G=\ker B\) 得 \(\operatorname{range}H\subseteq\operatorname{range}G\)，故

\[
q(A)=\|G^{1/2}(A-G^\dagger H)\|_F^2
+c-\operatorname{tr}(H^TG^\dagger H).
\]

最后一项等于 \(\|(I-BB^\dagger)C\|_F^2\)。所有无约束极小点为 \(G^\dagger H+(I-G^\dagger G)Z\)，其中 Z 任意；因此不能把奇异 G 的问题交给依赖唯一正定解的接口。这里是精确实数推导，不断言用浮点形成的 G、H 必然精确满足这些关系。

可逆 R 下的 gauge 变换保持 BA，因此保持以同一 P 为中心的理想有效预算；原始因子范数通常改变。固定 B 时逐列应用最小增益和谱范数界，再对列求平方和，得到文中的 Frobenius 界。特征也改变时，(Eh+P\delta h+E\delta h\) 三项恒等分解正确，不能遗漏后两项。

## 建议明确的两个边界

第一，文中的 \(\sigma_{min}(B)\) 宜显式定义为 \(\inf_{\|x\|_2=1}\|Bx\|_2=\sqrt{\lambda_{min}(B^TB)}\)。当 m<r 时，即使数值 SVD 返回的 min(m,r) 个奇异值全部非零，该最小增益仍为零；不能误用“返回数组里的最小非零奇异值”作为 A 全空间的下界。原文已经说明不满列秩时退化为零，补定义可以消除实现歧义。

第二，G/H/c 的一次准备必须保留完整来源与计算误差模型。若将它们先舍入为 F64 再把这些 F64 当成精确系数，所得二次式可能不再等于原 F32 字的 \(\|BA-C\|_F^2\)。严格 gate 必须使用精确系数，或把系数误差、求值误差及 \(\rho^2\) 的比较误差一起向外包络；尤其不能把抵消产生的负小数静默截断后宣布接受。文中已要求对完整表达式给出区间，该建议仅将实现义务具体化。

## 对原生接口的落点

3072 新版本的 native gate 已按三个独立对象设计：`storage_factor_delta_squared` 是被替换 F32 字的精确整数平方和；`effective_parent_delta_squared` 没有 B/W0/P 导出与计算来源时是未评价；`behavior_quality` 没有同 owner 的完整任务评价时也是未评价。当前版本不接受任何自填哈希把后两者改为通过。

HIA 接入必须从真实完成请求的 retained owner 链读取其实际 measurements，而不是调用可能启动新 owner 的通用 execute 入口。随后仍需验证具体 worker/profile 的返回字格式、输入参数字和 G/H/c 来源，以及计算预算与数值包络。固定 Runtime 源码里尚无 WeightEditPlan 到 cohort 的现成 typed bridge；本审核不将该缺口写成已经实现或执行的证明。

## 修订版针对性复核

已复核最终源文 a921ddc06cf8be7b8532105e8f54642cb0e89a019cccaef3104f7ffd729a921d（6032 字节）。新增 range(H)⊆range(G)、奇异情形的完整解族、σmin 的最小增益定义以及 G/H/c 系数舍入纳入机器区间，均与本独立推导一致。上述初始意见完整保留；本次未增加模型、数值或 HIA 执行。
