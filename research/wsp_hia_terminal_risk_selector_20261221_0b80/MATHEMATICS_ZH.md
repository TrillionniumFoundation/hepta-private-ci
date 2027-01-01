# HIA 纯整数终点风险选择器

本轮实现一个已知解析公式的原生终点决策。它保留 belief 概率 p，新增风险弃权控制；不属于只改原 196 个 head 参数，也不声称完整 NDU 策略已解。

## 支付与效用合同

只有 STOP、负向提交（动作4）、正向提交（动作5）参与选择，三个动作均合法。共同已付费 f，正确回报 1-f、错误回报 -1-f、STOP 回报 -f，没有不对称追加提交费。固定有限 lambda≥0 与 eta，效用为 u(R)=R-lambda(-R-eta)+。

令 a=(f-1-eta)+、b=(f+1-eta)+、c=(f-eta)+，A=1+lambda(b-a)/2、rho=lambda((a+b)/2-c)。直接对两个实际支付结果求期望后，相对 STOP 效用分别为 -A(2p-1)-rho 与 A(2p-1)-rho。hinge 的单调性、凸性给 A≥1、rho≥0，且 A-rho=1+lambda(c-a)≥1。

因此 gamma=rho/A 满足 0≤gamma<1。精确阈值 tau_minus=(1-gamma)/2、tau_plus=(1+gamma)/2。严格低于下阈值选负向，严格高于上阈值选正向，否则选 STOP；相等时 STOP 在 first-legal 顺序中优先。

## binary64 格点与原字

调用者将精确有理 tau_minus 向上取到最近 binary64 下侧阈值 lower，将 tau_plus 向下取到最近 binary64 上侧阈值 upper。对任意 binary64 p，p<tau_minus 当且仅当 p<lower；p>tau_plus 当且仅当 p>upper。这来自相邻浮点数之间不存在其他可表示 p，不依赖误差容忍。

生成器用 Fraction 计算公式，并检查取整后的阈值与其相邻 binary64 数构成正确的最小/最大包络。测试期望直接从三个实际回报的 Fraction 效用计算 argmax，没有复用 HIA 整数比较实现。

HIA 接收 p、lower、upper 各两个 u32 limb，负零规范化为正零。其输入范围是 p∈[0,1]、lower∈[0,1/2]、upper∈[1/2,1]。域内非负有限 binary64 的无符号高字/低字字典序等于数值序。负非零、无穷、NaN、越界阈值拒绝。拒绝返回 0x80000000 加 p/lower/upper 位1/2/4；成功仅返回 0、4、5。

格式域有意略宽于有限 lambda 公式的像，例如 lower=0、upper=1 可作为显式阈值策略，不能被称为该有限风险公式的输出。代码不检查 lower+upper 的浮点和是否等于1，因为定向取整没有这个必要条件。原字 ABI 的参数必须是真正 u32；外层不得将任意大整数偷偷截断后视为原输入被接受。

## 范围

该函数不接收 f/eta/lambda，故不能单凭六个 limb 证明阈值来源；调用者需要绑定支付合同、生成器及阈值文件的身份。本轮给出这条静态生成绑定及合成期望记录。它实现的是精确有理效用在 binary64 p 格点上的比较，不承诺复现逐步浮点计算效用后再 argmax 的舍入 tie。

存在合法且可能更优的 Continuation 时，此函数只给最佳终点动作。相容的继续分数必须来自同一个固定 eta/lambda Bellman 合同。完整 CVaR 约束还需 eta 选择、约束预算、必要的根混合与可行性验证。本轮没有新增实际305图、Actor、模型拟合、真实收益或生产激活。

基线与候选使用相同 canonical Core/native artifact，目的是资格核验；不进行性能优越或质量提升比较。全输入 Core 到最终 ELF 的结论仅在独立 checker 实际证明后成立，并保留其 ISA 模型、Python/Z3、ABI/加载和资源边界。
