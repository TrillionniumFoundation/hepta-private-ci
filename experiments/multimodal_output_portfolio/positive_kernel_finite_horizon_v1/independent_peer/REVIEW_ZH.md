# 有限时域正核误差传播：独立理论与源码审查

## 结论

在原稿明确的固定正核、完整可达状态、同一动作表、可拼接可容许策略及外部真实误差证书条件下，逐点包络和统一策略损失界成立。Fraction源码逐步实现这些定义，未发现确定的数学或接线阻断。本次只读源码和原稿，没有导入传播器、调用任何Fraction接口、运行新资格或重跑旧候选。

审查绑定 error_bounds.py：9020 B / `1d965d15db96c24dd83726987305b9b2e0b78d440317fdc3bbb625aceeb92261`。完整阅读该包九件原件，以及已发布B2的 modal_finite_objective.py、visible_modal_critic.py、mm4_fees.py。原作者AST收据仅作为已保存准备证据，不被冒称本次新数值资格。

## 1. 局部与逐点误差

正归一核给单个积分的单调性。有限min/max以及固定温度的嵌套softmin/softmax均对同一payoff数组单调、sup范数1-Lipschitz。比较v、w时全部核、常项、温度和控制集固定，故当|v−w|≤e时，所有payoff差都由各自K·e控制，最终差可用所有内层控制的最大K·e包围。

因此 `D_a e = ell_a max_K K·e` 正确，且可以覆盖比较中变化的soft权重或active branch。它不等于只使用旧active branch或旧posterior的期望；若未来要缩紧到后一种形式，须另证整个比较范围内的权重条件。

非负rho、kappa给F'≥1+h*rho，故反解的Lipschitz常数为ell。积分、payoff、内层近似和对真实F的根残差均在反解前，系数ell；反解后的费用误差系数为1。action_error正是 `ell*(integral+payoff+game+residual)+post_fee`，没有把后置费用再次收缩。

Stop或不依赖未来值的直接输出，其D严格为0，但当前净值误差epsilon仍保留。源码要求Stop sensitivity=0且kernels为空；continue要求正sensitivity、完整非空核族、每个概率向量覆盖整个下一层并精确归一。这里的正核包含非负质量，允许零概率。

## 2. 两个包络和直接策略界

令同一表的最大值为Qhat_max。对最优值插入Qhat_max，再插入U_t，得到

\[
|V_t-U_t|\le d_t+\max_a(\epsilon_a+D_aE^*_{t+1}).
\]

对实际确定动作插入Qhat_pi，且 `|U_t−Qhat_pi|≤d_t+xi_t`，得到

\[
|W_t-U_t|\le d_t+\xi_t+\epsilon_\pi+D_\pi E^\pi_{t+1}.
\]

有限层逆向归纳成立。原稿已经把可达闭包、动作可行性、信息可见性和策略拼接列作前提；有限完整状态上的最优值由递推直接构造，不依赖未声明的经典HJB解。共享NN参数约束不自动实现该逐状态最优，现实物理核与参考核不同也必须另列模型误差。

更紧的策略比较直接在 `max_a T_a V_next − T_pi W_next` 中插入同一Qhat表，不经过U_t。上界为

\[
R_t=\xi_t+\max_a(\epsilon_a+D_aE^*_{t+1})+
\epsilon_\pi+D_\pi E^\pi_{t+1}
=E_t^*+E_t^\pi-2d_t.
\]

这一步确实去掉当前行的critic残差，而不是把上界随意减小。最优和实际策略相对同一张表各支付一次动作误差，所以统一局部项为2epsilon，不是4epsilon。若选动作使用另一张或过期表，必须另加两表差；当前证明不覆盖未绑定的跨表选择。

## 3. 初始r0与未来r、N=0

uniform_bounds先按每层祖先乘积累加 `2r+xi+2epsilon`，再加 `2*terminal_product*e`；N≥1时只减去首层加入的2r0。这等价于从直接式R0展开，未来r仍在下一层的E*、Epi中，并乘其各自祖先收缩率。它没有把所有局部误差错误乘上完整时域折扣，也没有删除未来critic/动作表不一致。

这个消除不要求r0=0或U0准确。若U0还影响额外门、动作集或费用，必须把该影响写入实际动作表和xi证书，不能借此忽略。

N=0时backward的terminal direct向量全为0，uniform_bounds的direct也为0，正确反映无决策时V=W=g。两函数的symmetric字段仍为2e，这是由两份值误差相加得到的松上界，不是真实regret。接口消费者须保留这种区分，不能把非零symmetric字段报告为终端实际策略损失。

## 4. Fraction接口逐项对照

| 入口 | 实际行为与范围 |
|---|---|
| action_error | 只接受显式非负Fraction；前置误差乘ell、后置费用不乘ell。kappa符号和真实根残差仍是外部前提。 |
| _validate_action / _transport | Stop零边；continue完整概率向量与精确归一；取所有固定核的最大传播误差。 |
| backward | 分别递推E*、Epi、其对称和及直接R；所选动作使用对应epsilon与kernel，不误用所有动作的平均值。 |
| same_table_defects | 从显式完整Fraction动作行计算d与xi；chosen必须是该行的整数索引。 |
| uniform_bounds | 按时间前缀乘积展开；只消去2r0；空时域direct=0。 |
| project_exact | Fraction明确投影为分子/分母字符串；tuple/list投影为JSON list但不声称原类型相同。 |

源码没有读取模型、目标、积分或求根；也没有认证外部状态覆盖和误差证书真实性。返回中的False身份/覆盖标记必须保留。把训练MSE、几个访问点或未经证明的数值区间填入这些结构，不能产生全域保证。

正文严格动作间隙式(H)应按“所有竞争动作b≠a”理解；包括b=a时严格不等式不可能成立。这是记号范围限定，不影响已有推导，也不涉及该源码尚未实现的部署门。

## 5. 后置费用和现实接口

`F(y)−F(y−c)=c+h*c*(rho+kappa*(3*(y−c/2)^2+c^2/4))` 的恒等式正确。c≥0、rho/kappa非负时，把费用搬到F反解里面会得到不小于正确后置费用的值；不能因祖先存在收缩而衰减当前层实际已付费用。已发生critic/可见特征开销也不能由事后Stop退还。

已发布B2源码实际调用 `modal.root_action_CE` 聚合Stop及四个C0动作，再扣critic费；外部路径CE与context CE另算。四个common root block、原9/18乘法F64费用词和新规范1/2000价格仍照旧。当前115词critic明确uniform_error_proved=false，只预测五个动作值；其22维特征也没有被证明是完整充分状态。

因此本片outer-max参考控制问题没有自动替换B2的动作CE。文稿随机CE段是一个需独立绑定policy误差/continuation包络的扩展；当前Fraction源码只接受chosen整数索引，并未实现随机CE策略算子。不能把B2的soft-policy概率数组直接塞入该确定动作接口，或把raw log词当精确归一概率。

把U定义为预测动作最大值虽可使同表d=0，仍必须证明每个预测动作与真实T_a U_next的epsilon，并覆盖所有相关后继。这个定义不能消除critic真实性问题或提供自然质量增益。

## 6. 结论边界

接受的是完整指定有限控制问题的条件误差定理及其源码实现，不是新数值资格、部署采样器、共享NN全局最优或未见participant泛化结论。有限h新正核、原B2二原子C0和现有外部CE继续分开。没有修改任何原稿、源、价格、输入或目标协议；本审查不建议为此重复已完成实验。
