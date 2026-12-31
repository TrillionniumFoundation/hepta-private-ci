# 冻结posterior新数据验证：根节点逐例统计复核

本复核消费原样POSTERIOR_VALIDATION_V1.zip，SHA256为72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c，1,566,730字节。科学源93a45fc0561cd4c958dfc37cf56e2a69123aa64d，数据提交c5623ed32d7597f9e06e07064596ab5c579cc114；完整解释见[RESULTS_ZH.md](../RESULTS_ZH.md)。

## 实际复核

标准库review_saved.py只读原保存分数，重算1536条记录、768个镜像对、150项方法准确数及零分数、168组比较及21,504个配对差值，再计算12个主族门。字段输入输出逐字节一致、F32 NPZ身份匹配。六组检查全部通过。

execution_id为618ae265-b82c-4040-8887-3e648c6a2ff4，UTC 2026-12-31T10:11:05.452972+00:00。脚本内部墙时0.270951秒、CPU0.270907秒；外层工具另报0.264987秒，两计时来自不同记录，均保留，不相减推算开销。0新核心、过滤、优化或样本。脚本/逐例原文SHA保存在ROOT_SAVED_STATISTICS_REVIEW.json。

## 原失败保持

每族256episode对应128独立seed对。高切换率HCSN有4修复/16回退，变化−3/64=−4.6875pp；EWMA为4修复/12回退，变化−1/32=−3.125pp。均越过原−2pp门。其他五族各自通过，静态收益和平均变化不能覆盖单族失败。

两个原候选继续拒绝，没有选择较好的消融替代，也没有改门或再优化。128独立对的同时Hoeffding界仍宽，有限门不是总体非劣性证明。原科学checker另含精确整数posterior与ideal-q决策验证，本脚本没有重跑这部分。

## 复现范围

将原ZIP放在review_saved.py旁并执行python review_saved.py，会产生ROOT_SAVED_STATISTICS_REVIEW.json。脚本按既定零分数归负类规则重算保存分数的计数和门，不重建输入生成器、特征、分数数值、posterior或bootstrap样本；不触发科学前向。
