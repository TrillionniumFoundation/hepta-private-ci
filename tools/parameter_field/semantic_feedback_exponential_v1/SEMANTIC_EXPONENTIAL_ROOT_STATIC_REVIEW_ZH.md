# 指数语义反馈有限精度源码：根节点静态审阅

日期：2027-01-02。SOURCE_FREEZE.json的SHA256：
564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740。
根节点读完核心422行、存储281行、测试234行、fixture35行、证明282行与规格158行。
该记录是源码审阅；首次科学执行尚待独立once-runner冻结。

## 1. 数学接线

初始logit参数β对应log a=β−σ²T||HB||²/(2λ²)，所以时间项为
−σ²t||HB||²/(2λ²)。heat商规则、forward=−νHR、driver=0一致。
Z的成对covariance展开采用j<k，已含全双和的1/2，外部负号正确。
有界DR使闭环forward全域Lipschitz；零终端的线性误差BSDE给S²/H²唯一性。

共享B同时决定gate和semantic emission，梯度保留两条依赖；
raw counts、两个梯度块和曲率使用同一全局W。
零权重行仍校验输入与标签，W=0不定义平均梯度或训练收益。
full-Q联合凸与原NLL联合非凸作了区分。
曲率L*=0.5(1+mean||z||²)+δ^-2用于实际候选方向的上界，
逐坐标梯度区间半宽乘实际|Δ|收费，未把区间中点当精确梯度。

## 2. 全时域保留

Ω由实际Δβ、Δ(HB)、两端真实平方范数计算，
取声明盒域的支持函数与时间0/T端点，包含所有有序component对。
B′≥cB与gate比界共同给R′≥c exp(−Ω)R。
1−Ω仅为已知指数下界的加强，不扩展公共指数函数的合法输入范围。
该结论限声明空间盒域；初始状态位于盒内不保证Brownian路径永远留盒。

## 3. 保存与读回

writer/reader通过严格有界ASCII JSON交换精确值。
reader自行解析并验证schema、维度、既约n/d、B simplex/floor/grid，
以及B的binary64 hex与精确分数完全相同，不调用writer。
重复key、额外字段、JSON浮点、非规范bytes和预算违规有明确拒绝。
β=1/3按精确分数保存，不声称其binary64表示精确。

两者共享Field、Fraction与有限输入规则，属于独立解析路径而非完全独立数学实现。
64KiB/depth/token/string等门限制解析工作；预算计数不等于CPU指令。
stored_bytes_authenticated与disk_readback_performed仍为false，
首次runner必须实际写盘读回并另记原bytes身份，不能预先改真。

## 4. 冻结功能预期

七组固定测试涵盖解析R/Z、非零时间项、共享B梯度、
bytes→新Field→候选验收、收益/保留拒绝、零W与输入/数值/存储预算。
手算非零候选预期下降下界19223/5242880，Ω=1/64，
保留至少63/128，都是执行前预期，尚不是观察值。

核心仅提供解析场区间与实际候选验收，不包含通用候选优化器或encoder训练。
测试中的手写candidate不能替代学习算法或新的模型质量证据。
科学依赖仍是原Gaussian192公共指数函数原字节，不以替换库改变首次测试对象。
本轮未进行目标模块导入、科学API、fixture或测试执行。
