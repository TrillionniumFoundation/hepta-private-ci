# 标量仿射 NDU：独审与固定20例oracle源码

review/ 的静态审查通过原R2定理、5561B规划器和9505B精确解码依赖；reviewed_originals/ 保留其全部原字。原算法在固定、真实已识别的完整仿射收益law及固定非负F32词区间上有条件地给出精确离散最优；它没有认证实际payoff或保护区间。

新增20例oracle是纯手写预期与未执行组件源码，包含14个规划返回、3个合同拒绝和3个根式比较。关键4/3峰的最优词通过明确有理多项式正号证明，另覆盖LOWEST_WORD与nearest-even奇偶不同的同值情形。全部实际结果留空。

本包不提供已批准的科学请求或进程owner；未来≤10秒/CPU5,6/256MiB资源与真实模块/环境/失败收集仍由Root另行绑定。没有H/SDK/native/model/forward/gradient/RNG或refs变动。
