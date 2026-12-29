# 已保存区间的驻点残差读回器：源码独审

全文读取固定 analyze_saved.py，9259 B / ad4dfd372da901a1d26e6f7d44f8e9a35c7b6cb2a97a0d61343b753aa8c60ea8；仅 AST 和文件身份核对，未导入或运行。

未发现所审端点/符号的确定阻断。严格正有理 p 使 kl_term/p_i 正确恢复已验收的 log(p_i/prior_i) 区间；正 a 与正 S 区间给 w=[a_lo/S_hi,a_hi/S_lo]。两个负系数分别翻转 w/log 端点，因此代码中的 g_lo/g_hi 正确。epsilon=(max g_hi-min g_lo)/2 保守覆盖真实梯度的振幅半宽。

以 m=min(a_lo)、upper=max(a_hi) 构造 gamma 下界方向正确：[(upper/m)-1]^2/[4 eta (upper/m)] 对 upper/m>=1 单调增加。gamma>0 时 epsilon/gamma、epsilon^2/(2 gamma) 正确；与原全局 gap 取较小值仍有效；L1 及 risk-map 的2截断保守。gamma<=0 分支保留 None，没有把无保证误写成零误差。

源码先核完整 actual ZIP、已通过14768项 reader 的固定RESULT及原FULL_RETURN身份。它依赖该已验收 reader 对 kl_terms 来源和原全局gap的证明，不在此重复exp/log或optimizer。输出明确不声称近似 policy Jacobian 误差界。源码只用标准库 Fraction 算术，无候选导入/超越函数/FD/native/H/Git。

边界：本次是固定五份已验收成功原件的后验只读计算，不是对任意外来JSON的一般安全解析器；正常作业终态仍由root独立验收。save提供file fsync与原字readback，未宣称目录fsync持久协议；finalization I/O异常不能被当作本读回成功。此范围不要求改数学源码，也不扩原科学矩阵。
