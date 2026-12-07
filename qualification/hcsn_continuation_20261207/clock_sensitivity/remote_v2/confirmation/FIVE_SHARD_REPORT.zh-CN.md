# v2 原确认：5/6 已观测，原六 seed 门槛未完成

状态是 `INCOMPLETE_FROZEN_SIX_SEED_CONFIRMATION`。`all_gates_pass`、原六
seed 成本置信区间与 sign-flip 检验均为 null。以下是五份原始确认的描述性
结果，不是降成五 seed 后的资格通过。

## 原件与复核

860201、860203、860209、860213、860221 的原 Kaggle CPU 请求均实际完成。
它们没有因为传输错误而重新计算。五个原 tar 经同一 provider 身份、源码、
kernel/version、原 manifest、严格 range 分区与最终完整 SHA256 核验取回。
每份 714 个 encoder calls、1,512 条 head rows，总计 3,570 次实际编码。
7,560 个记录 MSE 全部从原预测数组重算，最大误差为零；原冻结头在原
feature 上重放，最大误差也为零。五份数据共享原 protocol、全局 head seal
及两个相同的确认人口。未再拟合或再选择头。

源码协议 SHA256：
`0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720`

确认数据生成前的全局封存 SHA256：
`69dd656ae70f44e40f7d5835e717176839098a23c26c3c45a6379aa028569487`

`original_five_metadata.tar.gz` 保存五份完整原 JSON 元数据，包括全部 task
rows、encoder/cost rows、原 source/version/manifest/range receipts、复核
与九 arm 聚合。原 NPZ 仍在各 manifest 绑定的 rog 目录；没有声称它们全部
复制到了 workspace。该元数据包 559,184 bytes、SHA256
`4d63b234ff82ba1486534e66abd38f5f4b6845926c41426fd2893c53bd958e9e`；
固定文件版本的九个传输 chunk 与完整文件均独立核验，见
`METADATA_TRANSFER.json`。每 seed 的小型关键回执也直接保留在对应目录。

## HCSN 内部方法对比

以下均聚合已观察的五个 hidden seeds、两个确认人口、七个条件。它们仍
共享同一任务与候选选择流程，不能把七个相关 view 当作七份独立证据。

|指标|描述值|
|---|---:|
|candidate / legacy32 平均 NMSE|0.25969798|
|ID MSE 比率|0.09932889|
|amplitude MSE 比率|0.17914806|
|timing MSE 比率|0.41127285|
|distractor MSE 比率|0.62644561|
|half/quarter/eighth MSE 比率|0.09288011 / 0.09308493 / 0.08242464|
|ID / 原 archived ridge MSE|0.09730586|
|最末内部 mesh 输出差比率|0.09170914|
|内部 feature 两级细化比率|0.27732527 / 0.26822933|
|预测方差 / target 方差|0.97223737|
|编码时间 / 原 double-step 控制|0.54655683|
|配对时间 / 同编译优化 ordinary native x2|0.82738636|

五个 seed 的配对时间比依次为 0.80613466、0.81824141、0.85323910、
0.86567857、0.79823392。配对顺序按原协议交替，重复 feature 逐 bit 一致。
所有记录有限，概率域/质量门槛满足。原编译器、编译选项与真实 build
成本保存在每份 START/backend receipt 中，未将编译成本当成零。

聚合改善不等于每个 seed、每个 view 都改善。例如 860201 的 amplitude
MSE 比为 1.0380、timing 比为 1.0031；这些负向变化没有删除。

## 同信息、同候选预算的九 arm 比较

只修复 HCSN 自身较弱的旧实现，不证明 HCSN kernel 最优。下表是相同
candidate profile、stable head 的平均 NMSE；越低越好。

|arm|平均 NMSE|
|---|---:|
|generic_financial|0.0050319343|
|generic_polynomial|0.0059472432|
|affine_polynomial|0.0073501307|
|affine_financial|0.0092669511|
|quadratic_polynomial|0.0209740854|
|quadratic_financial|0.0224007276|
|financial_polynomial|0.0224972850|
|hcsn|0.0280706129|
|tanh|0.2037759636|

HCSN 在该比较中排第八。generic_financial 的误差约为 HCSN 的 1/5.6，
而平均记录编码时间相近：1.4267 与 1.4351 秒。不同 Kaggle host 的绝对时间
不能直接当跨机器速度排名；原同 seed 配对时间才是成本约束主要证据。
完整五 profile、九 arm、两个 head 的逐条件表都保留，没有只展示 HCSN
与最弱普通 arm。此研究不声称 HCSN 超越其他 kernel。

## 第六份为何仍缺失

860239 的原提交在 13:49:56 UTC 记录意图，收到 HTTP 499 后没有 kernel/
version ACK。之后只读恢复原身份遇到 GetKernel 的 HTTP 403、kernels.get
权限拒绝。该 GET 的 `remote_effect_unknown=false` 不能消除早先提交的
`MAY_HAVE_BEEN_SENT`。没有证据证明原提交未执行，因此没有清 ledger、
新建替代请求或在其他 host 复制它来补六 seed。原失败与只读恢复记录保留。

860209 首次 artifact 身份读取遇到 TRANSPORT_ERROR；860221 首次 range
传输在约 480 秒失败。两者仅对同一原件重做读取，最终原 SHA256 均通过。
这些是传输失败，不是实验失败，也未隐去所耗时间。

## 与新的记忆研究严格分开

本轮证明了所测短任务中的数值/时钟方法进步，但原 six-seed qualification
尚未完成。额外空白间隔上的固定读出失败、普通 Hold 强控制、可恢复信息
与高敏感度等结论单列在 `state_development/MEMORY_FINDINGS.zh-CN.md`。
不能用这里的短时域结果覆盖状态保持阻塞，更不能从固定储层和读出拟合
推导 agent 级自主学习或 RSI。
