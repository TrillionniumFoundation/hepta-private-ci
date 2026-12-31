# 固定手算锚与测试分布

状态：这些数值是公式的纸面锚，不是运行结果。全部样本数、k、r、边界和预期拒绝类型在执行前固定。

## 1. 三个主要锚

| d | k | r | n | e | m | f | ell | A/B | z | a/Q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 56 | 8 | 1600 | 10 | 1024 | 132 | 8 | 16000/9 | 1778 | 43/256 |
| 16 | 56 | 8 | 2048 | 11 | 2048 | 156 | 8 | 8000/9 | 889 | 30/256 |
| 16 | 63 | 20 | 10^9 | 29 | 2^29 | 930 | 10 | 569600/9 | 63289 | 252/2^20 |

分别有42^2<1778<=43^2，29^2<889<=30^2，251^2<63289<=252^2。
同一 epoch 的 n=1024 与 n=2047 取相同 m=1024，故均为43/256；n=2048进入下一 epoch，变为30/256。结果中的 samples 仍分别是1024、2047、2048。

d2、k63、r20、n10^9 时 d+k+ell=75，A/B=480000/9；测试直接比较 a^2 B>=A>(a-1)^2 B，无需把该锚另求为浮点数。Q^2 B<2^76，测试 u128 足够。

## 2. 退化与小计数

d2、k1、r0 时 Q=1；n=1有e0/m1/f2/ell1，n=2和3有e1/m2/f6/ell3，均饱和为1/1且不搜索。一般 r=0 也因 z>=1=Q^2 而直接饱和。

d2、k1、r1、n4 给 e2、m4、f12、ell4，A=700、B=288，z=3<Q^2=4。一次搜索返回 a=2、半径2/2和 Kind::Statistical。这确认 kind 是搜索分支标签，不是半径严格小于1的断言；该调用加入现有 small_epochs 测试，没有新增第9个测试。

[0] 或 [10^9] 都是 singleton，返回0、epoch=None；[0,0] 返回1、NoSamples、epoch=None。以上不能绕过非法 k、r、宽度或样本上限。

## 3. 固定八组

| 测试 | 新半径调用 | 原预算调用 | 主要目的 |
| --- | ---: | ---: | --- |
| frozen_time_uniform_hand_anchors | 3 | 0 | 三手锚与完整 epoch 字段 |
| epoch_constant_then_power_of_two_boundary | 3 | 0 | 相同 epoch 与跨2次幂边界 |
| small_epochs_and_radius_bit_zero_are_explicit | 4 | 0 | e0/e1/r0 与 e2/r1 搜索后舍入到1 |
| singleton_and_zero_count_do_not_construct_an_epoch | 3 | 0 | singleton/零计数定义 |
| base_failure_budget_is_separate_from_epoch_factor | 1 | 2 | k63仍合法，ell10单独记录 |
| invalid_inputs_are_checked_before_degenerate_returns | 6 | 0 | 0/17宽、k0/k64、r21、大总和 |
| exact_sample_cap_and_independent_outward_square_test | 3 | 0 | n上限、上限+1、均匀计数、独立平方不等式 |
| late_invalid_failure_exponent_is_not_hidden_by_budget_failure | 0 | 2 | 全指数先验证，包括晚到非法值 |

总计8测试，23+4调用。若任何测试提前 panic 或执行被终止，实际到达次数只能依原日志和固定控制流报告，不能仍宣称正常全量通过。

## 4. 预算锚

[63]在target63下为true；[63,63]在target63下为false。
[1,64]在target63下须先拒绝非法指数64，不得提前false掩盖错误；target0也拒绝。
alpha=2^-k 已经覆盖该行所有 epoch，ell 不作为第二份实际失败预算再扣。

