# 原V3候选与Q12格点的衔接边界（静态推导，0执行）

固定源2448f2b538120938a0441955357dc4666dc6ae40：
- generator_v3.rs：Git blob dd301003fe18a0ccc7df2e946193eb47d5f50879。
- plasticity_owner_evidence.rs：Git blob e3553dbec205daa6499ffe3c9744547cc24a5dcb。
- memory_model.rs：Git blob c56f0e472acdc7568bbb7776a7c528cddbc29997。
- materializer候选002：review blob c7d77238d7aee77d48fe1ef405890516e98c0234。

原V3依次计算 eligibility*modulator*learning_rate*scale 的Q32 checked乘法，再clamp到明确delta bounds；只去除零delta、越trust-region候选和内容重复候选。它没有HMCELL3的Q12格点条件。候选身份与generator摘要都绑定实际delta。现有测试profile本身使用scale=1与1/2，因此不能把所有原V3正向数值提案都称可无损写入Q12。

一个完全精确的类型层反例：eligibility原Q24 raw=2^23，现有owner转换乘256得到Q32 raw=2^31；modulator和scale均Q32 ONE=2^32；learning-rate raw=2^20；取不触发clamp的±2^24边界，则原乘法产生delta.raw=2^19。这个结果不涉及任何中间舍入误差；在baseline layer squared norm=2^64时，它的相对范数为2^-13，小于原5000ppm层门及2500ppm全局门，因而可以通过原纯数值生成器，却不是2^20的整数倍。这里只证明类型/算术可能性，不宣称这个值已来自真实用户的认证frame。

正确接口行为：
1. materializer继续拒绝NonRepresentableDelta，不在提交后静默round、clip或更改候选ID。
2. 原V3 completeness、签名、独立evaluation覆盖均不得因编码失败而暗删一个候选，亦不能把失败改报NoAdmissibleUpdate。
3. 下一最小正向同链fixture可预先固定ONE eligibility、ONE modulator、单scale=ONE、learning-rate raw=2^20，使生成delta恰一个Q12 LSB；仍须由原frame和owner验证这些输入，而不是在materializer内伪造数值。
4. 对一般在线信号，应在独立评价/发布前验证整个冻结候选集合可编码；若合同不兼容则明确拒绝该请求。更一般的格点感知生成器属于另一个需版本化、重新验证完整性/签名/评价的设计，不能伪称现有V3已经包含。

这个边界不改变候选002的纯数值正确性，也不扩大positive002唯一native gate。当前没有新增test、solve、模型forward、编译或采用。
