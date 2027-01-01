# PoUW 随时混合检验的 HIA 有限精确核

仅实现已完成独立有限对照的固定profile：t=1..64，n=0..16，D∈{-1,+1}，g=0，δ=1/20，α_t=1/[20t(t+1)]，λ_b=b/4（b=0..4），权重各1/5。不是任意连续收益或无限时域实现。

P_b,0=1，P_b,k=∏(4+bD_i)，E_k=ΣP_b,k/(5·4^k)。接受当且仅当ΣP_b,k≥100t(t+1)4^k。计算无浮点、无舍入或参数拟合。λ1负反馈后的分量为0并保持；first_hit为首次通过时刻，未通过为17，ever与accepted_now分别保存，后续下降不会抹去先前通过。

每P≤8^16=2^48，ΣP≤5·2^48<2^51；阈值最大100·64·65·4^16=1,786,706,395,136,000<2^51。有效域中所有checked i64临时量均安全。16步展开的inactive分支选回旧状态，临时计算最多推进到第16步，不产生第17步乘积。trial/count/bit/padding全部先准入再做乘法。

纯核19个i64：version=1、trial、count、16个bit；活动bit0/1为D=-1/+1，未活动slot为0。9输出：status、trial、count、first_hit、numerator、denominator、threshold_scaled、ever_accepted、accepted_now。拒绝10/11/12/13/14分别schema、trial、count、bit域、padding。

borrowed wrapper精确输入152B/输出72B，长度错误40/41；只在纯核status0时写输出。foreign extent512，每输入/输出真实分配576B，payload偏移16。必须使用新编译/链接的hepta_pouw_anytime16，不能借EM旧库。

这是无状态前缀计算器。宿主须持久绑定候选、父版本、序号、任务epoch、反馈来源、去重与停止状态。调用者重新选择t或重放反馈不构成新工作；整数正确性不验证用户独立性、任务价值、采用权限或链终态。

原hia_source_builder.py字节不变，SHA256259af38ff744e3db853ed5884e2b103fe4f0df6459f1b8bed6c1e826714cecc2。一次机械作者已产生2函数18块1038操作的HIA/Core，0编译器/VM/native/oracle。语言schema为hepta.hia.program.v9，后端固定Hepta4959。

CASES固定37数值输入（25有效、12拒绝）及8ABI：空前缀、阈值附近、t26/27/64、全负、交替、先通过再下降、λ1零吸收及各guard。每数值案1VM+1native，原65536科学枚举不重跑；全部主结果封存后才进入独立Fraction逐步财富参考，保留全部参考前缀，不导入主程序/编译器。

8ABI为短/长输入、短/长输出、null输入/null输出、重叠真实分配、513超extent。所有拒绝保留整个可观察分配，不能使用越过实际分配的伪指针。VM cap4096。新构建和执行wrapper另冻、独审；source/335编译器/依赖前后核对，保存准确字节及终态。

当前只有源码作者和输入冻结，没有预记构建或VM/native通过。未来结果只属于此固定profile功能资格，不是自然任务收益或完整生产PoUW。
