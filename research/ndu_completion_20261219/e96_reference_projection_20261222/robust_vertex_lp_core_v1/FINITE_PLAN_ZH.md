# 有限资格计划（未执行）

本包不增加资格owner，不读取实际训练NPZ或USPS。
finite_case_inputs.py提供9个有理几何，嵌入同96列/1536硬行/512根行。
由现有受控入口分别调用construct和独立equations。
每例的uniform_root、strict_root_feasibility两模式各一次：18个构造和18个独立核。
运行前仍需Root冻结入口/期限/输出及完整回执；本包0调用。

## 独立期望

1. one_axis：P=M=1，有严格根正方向。
2. infinity_not_l1：P=M=2，两个坐标均为1，L1=2不得因此拒绝。
3. hard_wall：P=M=0，零方向不能标正。
4. zero_root_row：P=1而M=0，闭根正最优不满足全部严格根；K=0来自R0=0。
5. opposite_roots：P=M=0，相反根行不能同时严格正。
6. strict_open_supremum：P=3/4、M=1/2；严格根域均匀根上确界不取得。
7. do_not_add_mean_zero：P=M=1；误加均值零等式会人工只剩0，本源不应如此。
8. last_hard_row_matters：仅第1536个硬行限制e1，仍应得P=M=0。
9. nondyadic_optimum：P=M=1/3；禁止以F64近似取代精确同值。

预期来自正文中的独立盒/线性论证，不复制字典输出。
方向和对偶允许退化多解，只核数学值、严格分类和完整2048行。

## 同次资格中的必要边界

A. 改一项正对偶为负，独立checker拒绝。
B. 改claimed_value分子，精确同值拒绝。
C. epsilon改1/256、row_number换bool或漏末行，admit拒绝。
D. 固定第1次checkpoint抛TimeoutError，complete=false且保存已做费用，不得给P=0/M=0。
E. 登记乘法产生32769位Fraction，attempted增加、returned不增加，保留最大位与未完。
全局owner期限耗尽不得吞成预期负例；各case后仍核全局截止、费用和源码首末。

这些有限例不证明真实矩阵在位数/期限内必能求完，也不运行模型、AD、F64端点。
