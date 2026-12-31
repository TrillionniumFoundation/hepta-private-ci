# 同原始样本双Q24目标根复核

固定源91736e53b9dd0ab76beb75dac4644eb1a590120d。根全文审查4件新增实现/测试与10件原修改的精确diff；当前根对应10件基底与e463逐blob一致。8个Neuron新函数与1个Native新函数为源码清单，尚未执行Rust。

## 数学对象

令Q=2^24，a为原head，z为候选，原行动输出整数分别为s(a)、s(z)，目标整数为y，lambda_raw为固定source prior强度。实际正则化目标变化精确以
Q² Σ[(s(z)−y)²−(s(a)−y)²] + lambda_raw Q Σ(z−a)²
表示Q^4倍物理目标差。source处prior为0、候选prior非负，故该式严格负推出同批真实行动输出SSE严格下降。仍须同时通过原截断前二次目标门；不据此推断留出任务收益。

实际预测先保留原encoder/cell/generation检查，再调用共用crate-private完整行算术。训练从原TrajectoryHeadBatch的不可替代原行调用同一算术，不伪造或重标SharedFeatureBatch。整行累加后toward-zero除法、行动/价值/不确定性范围和负不确定性拒绝保持。batch按既有sample identity排序，私有Arc原行可共享，不追加到Debug输出。

## 关键回归

十行±1原整数target只是一般数值反例：原门变化−11Q²/32、真实正则变化+3Q²。另四行合法one-hot native轨迹的原head(w,b)=(3,Q)、lambda_raw=Q、x=±Q/4各两次，候选(2,Q)：原门−Q²/4，实际SSE旧/新均2个raw-square units，prior使真实变化+Q²，必须拒绝。两域明确分开。

相同一/二阶矩的[0,0,3,3]与[0,1,1,4]在原整数算术下损失不同；保存原行、原batch/projection身份是必要条件。明确检查正例严格下降、原payload兼容而新lineage不同、同request重放零新增solver/原门/运行时行计算、冲突拒绝、原门未降不运行第二门、输出越界保留已完成工作、原dataset替换及存储上限先拒绝。

## 成本与权限

每次attempt保留checks/started/completed/full-head evaluations/耗时及原行容量；拒绝和算术错误保留已完成工作。内存口径明确排除allocator/Arc控制、statistics/provenance、构造峰值及其他线程，不冒称总RSS。重放保留旧结果与仍存在的行容量，新计算计数/时间清零。legacy/strict路径未自动启用双门，公开cost结构增加可选runtime字段，真实调用方须与本源一起编译。

双门不授予推理、publication或采用权限。现有来源、current、semantic、可写owner、预算、最终重验仍位于原路径。原payload冷载本身不证明双门，必须绑定prepared update的完整lineage。当前新组合仍需接明确new_dual_q24并在同源真实资格里执行。
