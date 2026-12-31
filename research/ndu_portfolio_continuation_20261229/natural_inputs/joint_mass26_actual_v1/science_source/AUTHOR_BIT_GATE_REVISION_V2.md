# 作者源级位宽预检修订 V2

状态：SOURCE_ONLY，独立实现审阅待完成。此前完整 V1 的 10 个payload和3个元数据 blob 已逐字核验并保留，没有 ref、执行或实际资格。当前工作区离线，不声明本地目录可用。

作者在最终交审前收紧一处预检：work.py 两处、独立 reference 一处，将 abs(integer).bit_length() 改为 integer.bit_length()。整数 bit_length 对负整数按幅值给出位宽；直接检查可避免在拒绝超长负分子之前先构造其 abs 副本。输入 Fraction 已经由调用者构造的费用仍不属于核心准入已解决的范围。

只有这三行发生变化：
- work.py 输入64-bit检查；
- work.py 已约分中间值524288-bit检查；
- polynomial_reference.py 独立算术位宽检查。

gcd仍仅在输入位宽门之后执行。所有公式、输入域、异常code、operation tick、截止路径、8正18拒计划、2321/2569纸面计数和1500预算案例保持不变。没有调用任何候选、Fraction fixture、AST、oracle、数值根或模型。

本修订不伪称独立审阅，也不把V1写成已执行失败；它是源码作者在首次交ROOT完整实现审阅前的明确版本化收紧。SOURCE_FREEZE_V2引用全部活动文件；原V1 freeze/locations/candidate及每个payload的immutable blob继续保留。REVISION_V2.patch为精确三行文本差分。
