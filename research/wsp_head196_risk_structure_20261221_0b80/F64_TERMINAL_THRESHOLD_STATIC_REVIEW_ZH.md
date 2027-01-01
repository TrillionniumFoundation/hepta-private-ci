# 纯整数F64终点风险阈值：舍入方向独立审查

本文件只审查数学合同，不运行HIA、Actor、真实图或云事件。选择器输入为p、lo、hi三个binary64原字，以六个u32 limbs传入；目标是在STOP、PUT、CALL三个合法终点动作间选择。

## 严格比较的正确舍入方向

对精确阈值tau，设lo为不小于tau的最小可表示binary64值。任意可表示p满足

    p < tau  当且仅当  p < lo。

正向由tau≤lo立即成立。反向若p<lo却p≥tau，则p本身是小于lo、同时不小于tau的可表示数，违反lo的最小性。因此下侧严格比较必须取ceil，而不是floor。

同理，hi是不大于tau的最大可表示值时，

    p > tau  当且仅当  p > hi。

上侧严格比较必须取floor。tau恰可表示时，lo或hi就是tau；相等的p不满足严格比较，保留STOP tie。tau不可表示时，不存在与之相等的binary64 p，等价仍成立。

应用于精确gamma=rho/A，取tau_minus=(1-gamma)/2、tau_plus=(1+gamma)/2，采用lo=ceil(tau_minus)、hi=floor(tau_plus)，即可精确实现p<tau_minus选PUT、p>tau_plus选CALL、其余STOP。

## 范围与费用条件

对共同累计费f、对称±1支付和有限lambda≥0，令a=(f-1-eta)+、b=(f+1-eta)+、c=(f-eta)+。A=1+lambda(b-a)/2、rho=lambda((a+b)/2-c)，且

    A-rho = 1+lambda(c-a) ≥ 1。

故0≤gamma<1，tau_minus∈(0,1/2]、tau_plus∈[1/2,1)。因为1/2本身可表示，定向舍入给0<lo≤1/2≤hi<1；lambda=0或rho=0时lo=hi=1/2。协议可接受更宽的[0,1]格式域，但其中任意lo/hi对不一定来自这个有限lambda风险公式。

这里要求三个动作共享已有f，且没有额外不对称终点费用。若提交另收费用、失败损失不对称、或优化posterior不确定集合，需要另推对应效用及阈值；不能直接套本证明。

## 原字比较与证明边界

- 在非负有限binary64的规范编码中，无符号高字、再低字的字典序与数值序相同。六个limb必须确为0…2^32-1整数，不允许通过截断更大输入制造别名。
- 若声称接受所有数值位于[0,1]的binary64 p，应将负零原字规范化为正零。否则直接无符号字序会把-0当作域外值。负非零、NaN和无穷须拒绝；lo/hi的负零也应按同一明示规则处理。
- 上下阈值经过不同方向舍入后，不必满足浮点lo+hi逐字等于1。不得添加这个未经证明的格式检查。
- 范围检查只证明阈值对well-formed。精确Fraction阈值、f/eta/lambda、支付合同、舍入生成程序及其原字输出仍须由独立工件身份绑定。仅有六个u32，内核无法知道阈值来源是否正确。
- 选择器实现的是精确Fraction目标在binary64 p格点上的动作。它不自动复现“逐步F64计算U，再argmax”的舍入行为；后者可能有额外的零间隔或舍入tie。
- 三个终点动作必须合法，且当前决策范围确实只含这些动作。deadline6满足原任务该条件；存在合法Continuation时，它只给出最佳终点，不能冒称完整policy或NDU最优。

当前结论支持root继续冻结纯整数选择器的源码与合成资格方案。没有核验任何尚未提供的HIA实现或执行结果。
