# 参考独立性与结果范围
## 1. 互不冒充的三个层次
候选整数桥、独立 F64/Fraction 行参考、独立 Decimal 点参考分别记录自己的工作。
候选的位宽和区间依据来自已审父 core；参考通过只检查本固定集合的实现关系，不能代替全域证明。
真实 producer 误差、源字来自哪个 head、自然条件律、真实资源收费均不由本资格认证。

## 2. 行参考
固定 8 个正输入只从封存 INPUT 解码。reference/exact_row_reference_v1.py 按父原件逐字复制。
候选是共同整数单位、divmod、稳定 merge；参考是 binary64 as_integer_ratio、Fraction、标准 sorted。
两者无需共享 candidate helper 或 private Meter。
检查完整轴、原 word、精确源和、common-unit sum、counts 总和 2^24、计数 floor2340、概率一一对应及精确余量。
对误差检查直接计算精确归一化源与输出的逐坐标差，L∞≤2^-24、L1≤K·2^-24。
源 gate≥1/7168 和输出≥2340/2^24 共同支持混合 log Lipschitz 界1/2340；检查器不另调用 log。
原 P02 精确边界、P06 两类、P07 三类、P08 稳定 tie、P04/P05 subnormal 有独立冻结手锚。
P03 不增新手选数值锚，只完整对比既有独立参考。
68 个批次完成行可共享 P01 参考的充要执行前提是其实际 source_words 与 P01 完全相同，并核本批次原输入索引。
不把复用值当 68 次 oracle 运行，也不将这些重复行当独立统计样本。
R15 只验证失败时已出现的 counts_partial，不把未通过最终 callback 的行视作完成。

## 3. 多模态点
原独立 Decimal110 实现保留 FloatOperation trap 与280步二分；profile由固定F64字精确解码。
它使用成对方差及成对方向协方差，候选使用自己的 P256 路径。
完整比较 P25 的一叶与 P26 的两叶加父节点、所有模型梯度、零概率分支以及实际付费支持。
signed supporting-plane gap 独立重算，正负方向按区间两端分别取最大贡献；不把梯度中心当精确梯度。
P25 的 exact gradient=(1,(1-floor)/floor)，floor=585/2^22。
检查梯度超过旧4096域且落在新8192盒，拒绝门仍是585/2^22，绝不是1/8192。
两点参考的1e-40 slack是诊断容差；不会把该 slack 输出为 numerical_error_bound。
正式同点值/梯度界仍须满足原区间输出的闭盒、同一 w、已付费 face 和输入身份。

## 4. 禁止的覆盖升级
本包没有训练、没有大模型、没有 head logits→F64 producer 的误差估计。
没有从模态边缘分布构造配对联合 law，没有使用 test 数据选择 bridge 参数。
没有运行 Frank–Wolfe 搜索、规划新收费策略、执行旧 dyadic quantizer 或 directional_moments。
原28计划保留，新增4案作为本次32版本预声明；没有执行过的旧结果不补造。
第一次真实执行前 ROOT 审本全包，Runtime 冻结具体输入路径/解释器/限额及收取白名单。
