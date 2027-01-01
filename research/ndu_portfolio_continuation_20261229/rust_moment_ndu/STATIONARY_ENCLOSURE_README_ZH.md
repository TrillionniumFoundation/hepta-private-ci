# 有限定常 NDU 的完整值与策略误差界

本阶段把逐动作外向区间组合成有限模型的值误差与策略损失上界。93个Rust测试通过；18模型×3种预声明anchor/policy配置共54条记录，以及576次100位Decimal固定策略根和48次精确Fraction线性方程对照全部通过。它独立重核了原定常点解的18条保留输出，**原SciPy阶段48次状态失败及其failed记录仍原样保存**。

## 界的形式与实现

对任意锚点v、任意合法策略π，逐动作区间给出Bellman残差上界D、所选策略残差上界Dπ及greedy gap上界g。使用保守收缩上界C，返回完整值误差上界D/(1−C)，策略损失上界取

min{(2CD+g)/(1−C), C(D+Dπ)/(1−C)+g}，

再按值域宽M作合法截断。所有数值传播都外向舍入；工作计数在一次enclosure调用内由全部动作与标量计算共享。模型、profile、law身份固定，调用者不能把另一模型的界混用。

STATIONARY_ENCLOSURE_THEORY_ZH.md 给出任意策略与锚点的证明，STATIONARY_ENCLOSURE_PROTOCOL_V1.md 预定全部案例。源freeze497db097dd2d9dfce12fcaafebeb8a933a9ec025ec7726dcb4df017fe4342c95；该版本只新增stationary child module与导出，不改原point源码的计算方程。

## 实际案例与独立参考

三种配置为：(0)点解返回值与策略；(1)同值锚点、翻转全部二元动作；(2)零锚点、原策略。18个正常配置要求值/策略两界都≤1e−8，避免只靠域宽给出空泛通过。另36个配置保留较大实际误差和较松的界。

| 配置 | 最大实际值误差（Decimal对照） | 最大值误差上界 | 最大实际策略损失 | 最大策略损失上界 |
|---|---:|---:|---:|---:|
| 正常返回值/策略 | 5.99750e−11 | 8.78198e−11 | 数值量级1e−144 | 1.56125e−10 |
| 翻转策略 | 5.99750e−11 | 8.78198e−11 | 0.4614063 | 1.0645848 |
| 零锚点/原策略 | 0.3060092 | 0.5520202 | 数值量级1e−144 | 0.8832323 |

表来自[实际小摘要](actual_stationary_enclosure_v1/gates_v1/QUALIFICATION_SUMMARY.json)，不是对零损失的精确断言。54条逐动作、Bellman、选定策略、最优值区间与误差上界检查全部通过，累计工作数合格。科学耗时9.123536秒，0训练。

参考算法从0和−M/2两个初值独立求解每个固定策略的四个耦合方程，使用100位Decimal、解析Jacobian、带回溯Newton；576次均满足1e−80残差门，双初值一致门1e−65。48个零风险线性策略还用精确Fraction交叉核对。标量参考根另用Decimal直接exp/ln/sqrt与300步二分。高精度参考是独立数值验证，并非Decimal运行时的形式化证明。

## 原失败与新结果的身份边界

[最终门禁](actual_stationary_enclosure_v1/gates_v1/FINAL_GATE_RECEIPT.json)记录四阶段全退出0，107源/依赖及3份旧原件前后不变；没有重跑旧probe或原77个测试。原INPUTS SHA2fd6a1f7…与原RUST_OUTPUT SHAe9d69a57…绑定在源freeze及实际报告中；新RUST_OUTPUT SHA838e9d2b…、新QUALIFICATION SHA1006af4a…与新DECIMAL_ROOTS SHAa75a3dac…是独立工件。旧QUALIFICATION ee9816f5…仍为failed。

本包按range→stationary point→scalar enclosure→本阶段顺序发布；manifest绑定前一阶段的lib和stationary模块blob。保留原始门禁、raw表、输入、旧输出与小摘要；较大独立根/完整报告留ROG并列完整身份，二进制只列身份。有限模型的计算误差界闭合了一个明确缺口，没有据此声称自然世界模型正确、全模态质量已提高或神经权重获得全局NDU最优。
