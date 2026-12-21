# HIA 中点与 rank 聚合：根代理独立源码与数学审阅

用户日历：2026-12-20 America/New_York。来源保留设备 20261221 标签。

## 审阅范围

固定 runtime 提交 3d39414b7304f0cfe374245579efe25b45e3d4e9，目录 experiments/weight/hia_midpoint_rank_aggregate_source_20261221_v1。根代理完整读取了 SOURCE_READY、METHOD、ABI、生成器、独立参考、布局、有符号大整数辅助、原 shared147_inverse 与 planning_contracts、inverse helpers、safe_ops、asm_builder、generate_program 和 FUNCTIONAL_GATE_PLAN。仅源码与数学审阅；没有在本审阅中执行生成器、参考数值或新原生目标。

关键完整来源：
- generate_midpoint_cut.py：9167 B，SHA256 5fd250370e5dc69baef9eb575eda2a8d443e92a9ac3517fe1e4054a8de69063d。
- generate_rank_aggregate.py：15287 B，SHA256 14bb2c563e36d4e320429696ef38798e0e67997aacdd7606084cd3d27563bf6f。
- independent_reference.py：7773 B，SHA256 6d8da2f6d0004e1287102d2fb14b6c4b6d200c5b7e8648992a98f05bd4480b90。
- layout.py：1131 B，SHA256 016f17a690f8e8ae88b9a28c7a9c835e24cd5da4a01ccda9429c5aadd382881c。
- generate_limb_helpers.py：7882 B，SHA256 15510cdf112410ef625c510a930dcf6e8385a94a408a5cc8867231ec5c73a880。

所有上述身份均已对照固定提交中的 SOURCE_READY 原文。来源入口：https://github.com/TrillionniumFoundation/hepta-runtime/tree/3d39414b7304f0cfe374245579efe25b45e3d4e9/experiments/weight/hia_midpoint_rank_aggregate_source_20261221_v1 。

## 1. 精确中点构造

对有限 binary64 数 x，定义整数 I(x)=x×2^1074。正、负零的 predecessor 都是负最小 subnormal；正数 predecessor 的原始 word 减一，负数则加一。设阈值 t、前驱 l，则 M=I(l)+I(t) 是精确中点的双倍整数表示。t 的最低有效位为偶时边界闭合，否则开放，符合 ties-to-even；正负数使用同一奇偶规则。

乘积比较 H×x 的反像：
- H>0：N=M，D=2I(H)>0；
- H<0：N=−M，D=−2I(H)>0，方向改为 LE；
- H=±0：直接返回全域或空域，不能生成 D=0 的分式。

偏置逆加法直接使用 N=M−2I(prefix)、D=2^1075。先对实数差做 ceil64 会引入额外舍入，破坏 tie 边界；实现保留精确整数差。

在 |t|、|prefix|<2^508 与 |H|≤1 的已声明输入范围内，最坏 N 位宽不超过1584，D 位宽不超过1076。26个64位 limb 共1664位足够。负数 predecessor 在极端边界可等于−2^508，位宽估计已包括它。解码53位尾数的双 limb 写入，以及后续带符号差/比较的返回值约定，在源码中一致。

## 2. rank 区间的共同交集

每个局部 winning set 在给定单坐标域内为半线、全域或空域。补集因此仍可由该域内的一个区间表示；其开闭端点通过 rank 的 ±1 实现，而不是通过近似浮点 epsilon。

原生产者确实要求 allowed inner/outer 非空且属于 legal mask。新实现的 mask 检查与原合同一致。目标非法、唯一合法目标及有竞争者三类分支分别处理。

全局边界逐项取最大下界、最小上界。某局部条件已令交集为空，也仍处理之后的合法输入以保持完整 witness 和输出语义。相同边界只在严格收紧时更新 witness，因此保留先出现的见证。局部不合法区间和最终交叉的全局界具有不同的拒绝来源，不应混为同一种失败。

这只证明相同单坐标的多个局部条件可以相交。把不同坐标各自的区间相乘，不构成147维共同可行性证明。

## 3. 输入、输出与缓冲区声明

中点组件：input64、output544、work1040；N/D wire 占 output[64:544] 共480 B。聚合组件支持1..319行、坐标<147；最大 input=64+32×319=10272 B，output=192+32×319=10400 B，work=128 B。所有形状、范围、mask预检先于输出/工作区写入，DONE在最后设置。实际调用仍须独立保证三个缓冲区的所有权与大小。

后续源审发现 V1 FOREIGN_BUFFER_EXPORTS 错把聚合 work 的128 B作为共享foreign extent。固定编译器 a2bc7dd6 的wrapper逐个检查 input/output/work，因此共享extent必须至少覆盖最大输出10400 B。HIA代理正在准备 V2：聚合extent10400，中点extent1040；保留V1与修订来源。该缺陷在生成/编译/原生执行前发现，不能写作V1已经通过ABI集成。

## 4. 实际资格仍待结果

数学与生成逻辑审阅未发现需改变中点/聚合算法的差错；ABI extent修复是实际执行前必须完成的具体修改。24个中点case和16个聚合case的冻结计划覆盖零、subnormal、normal、tie、符号、极端limb、全域/空域、319行、见证并列及正常格式拒绝。

接下来须保存V2完整源码、生成后的HIA、编译器身份、独立参考输出、一次原生调用账、缓冲区前后原字与实际资源成本。SOURCE_ONLY、源审通过和生成成功均不能替代这些运行结果。完整模型、共同Q147、NDU质量和生产采用仍有独立的验收条件。
