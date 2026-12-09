# 联合更新接纳：人口递归 NDU 改善并满足 proper-risk cap

本候选给出可执行的顺序接口、完整证明和零神经精确组件。只有两个条件都通过，才返回候选模型的不可变身份；未通过、失败或资源耗尽时返回旧模型。代码不改参数、不部署、不启动神经运行。

## 冻结的科学含义

全局inverse目标是 `W_global=E_X W(X)`，对应输入揭示前identity层的 `U_global=1/E_X W(X)`。它不声称改善 `E_X[1/W(X)]`，也不要求每个输入都改善。风险是 `E_X MMD²(P_model(.|X),Q(.|X))`，核比较完整四模态joint output。

每候选冻结old/new模型、输入律、kernel、完整Q、NDU目标、risk目标、RR profile和提出历史。候选提出之后才生成qualification entropy。正式DEV/TEST不能用来挑更新；以前观察过的训练或梯度qualification结果不能作为这个候选的新fresh gate人口。

## 两个检验

一block新抽一个公共输入，旧新模型各生成4个独立完整L4 RR roots。根值在 `[8/19,16/19]`；新旧4根均值之差 D 在 `[-8/19,8/19]`。针对

\[
H_N:E[D]+B_{new}+\tau\ge0,
\quad B_{new}=14889869210549701/345873152871063405088200,
\]

拒绝后可认证人口inverse目标改善超过τ。候选的截断偏差要加在保守方向，旧模型单侧bias无需再加。

新模型每根固定child-0链的首叶提供4条独立完整路径。其原native四粒子U-statistic必须包含QQ：

\[
\widehat R=\tfrac16\sum_{a<b}k(Y_a,Y_b)
-\tfrac12\sum_a E_Qk(Y_a,T)+E_{Q,Q}k(T,T').
\]

对注册PSD、非负、unit-diagonal kernel，样本范围是 `[-1/4,1+QQ]⊆[-1/4,2]`，而总体risk在 `[0,2]`。第二个null为 `H_R:R_new≥ρ`。

两个过程分别使用非负因子 `1−λZ`、固定正权bet mixture和Ville阈值。每个候选预算拆给两个测试；所有future candidates继续消费同一持久family预算。每次look不再另拆alpha。实现在每步使用增量上端与Q64向下资本，不会因舍入把证据放大。

## 文件与入口

| 文件 | 作用 |
|---|---|
| `joint_gate.py` | 冻结identity、fresh callback顺序流程、两过程资本、一次性alpha slot、最终stale检查 |
| `risk.py` | 含QQ的完整risk区间、已知有限law/确定输出baseline的人口风险 |
| `positive_rr.py` | 已封positive RR v1源码原字节复制 |
| `proper_kernel.py` | 已封native kernel interval adapter源码原字节复制 |
| `components.py` | 有理世界、null资本、绑定/预算、反例与成本规划 |
| `COMPONENT_RESULT.json` | 当前源的实际纯组件回执 |
| `PROOF.zh-CN.md` | 自包含范围、单侧bias、双null与family保证 |
| `EXAMPLE_PLAN.json` | 只用于纯组件/预算说明的参数例，不是神经实验登记 |

运行 `python -B components.py` 重生纯组件回执，不创建模型或更新参数。`run_joint_gate(plan,proposal,callback,kernel,output,family_directory)` 是真实接线入口，调用者需要另行实现并资格化真实callback；本包没有用纯finite atoms代替实际模型。

### callback合同

`Bindings`包含old/new两个完整模型hash与7个共同科学hash。generation contract另外绑定encoder/core/decoder/emission源码、数值执行profile、actor信息/支持、STOP/预算及失败语义；不能仅凭参数hash认为生成law已固定。family把共同科学上下文锁定，未来候选只改模型和提出历史。`Proposal`使用从1开始的一次性候选序号；失败或不确定均不退款。

`run_joint_gate`先写FREEZE，再生成每block的fresh input seed和4组独立auxiliary/core/emission streams。旧新对应root允许CRN耦合；每个模型的4个roots仍独立。callback必须返回绑定本case的 `Block`，内含每侧4份 `RootRecord`、实际首叶输出、完整目标与精确权重。

`RootRecord`同时绑定模型、公共输入、Q、NDU目标、generation contract、RR profile、实际shape、根值向外区间、固定首叶地址和真实交付/完整root回执。root值必须基于完整树与full Q，不能只评价首叶。kernel参数必须是冻结的原native完整输出kernel，而非smooth proxy或learned reward。

代码能验证声明一致性及shape计数；真实执行、总定义kernel、独立随机源和完整数据来源仍依赖诚实adapter及其现场证据。哈希不会自动证明这些外部事实。预先固定公开seed与循环mask也不等于fresh IID输入。

### 决定与实际模型应用

通过时返回 `admitted_both_conditions`；其他结果保留incumbent。`selected_model_if_current`再次核对old/new模型、目标、输入、核及profile，拒绝stale决定；它只返回身份，host应用时仍需原子compare-and-swap。只有一个检验通过不算联合接纳。

要保证全部保留模型始终满足cap，初始incumbent也需已有合法risk可行性证书。预算不足保留旧模型不等于其风险自动可行。

## 确定baseline和样本范围

`deterministic_baseline_risk(Y0,...)`给确实恒定输出合法完整Y0的真实人口risk区间；`known_finite_law_risk`对完整已知原子law积分。不能把未知神经law的一批观察频率当作完整law输入后声称得到人口真值。

纯组件包括达到−1/4的四正交atoms例，以及达到2、漏QQ变成1的例。identity kernel是数学组件，未被替换成真实native Gaussian核来宣称实际媒体能达到这些端点。

## 样本成本

一个完整block最多1000输出/1240core；RR理论均值约9.50输出/26.89core。全部真实媒体都必须计数，不能只报四条risk首叶。

在family alpha .05、最多32候选、两个检验平分alpha时，每测试阈值为1280。以下是假设每次观察都具有相同有利margin的资本算术，不是一般sample-complexity保证：

| 常数margin | NDU单最大bet | NDU默认13bet mixture | risk单最大bet | risk默认13bet mixture |
|---:|---:|---:|---:|---:|
| 0.1 | 34块 | 46块 | 140块 | 190块 |
| 0.01 | 305块 | 414块 | 1363块 | 1850块 |
| 0.001 | 3017块 | 4094块 | 13598块 | 18455块 |

risk列使用ρ=.1、uniform QQ upper=1。实际方差会改变乃至阻止越界；finite bet grid、向下舍入和硬预算也不保证总能接纳真正好的候选。没有通过不等于证明候选差。

## 当前进展与边界

纯组件已经直接枚举完整risk世界和有限停止null过程，核对所有路径的资本支配。NDU、risk两个统计量可以共用同block数据，不要求彼此独立；各自仍必须满足其条件均值合同。

这项工作封闭了“如何诚实地接纳已经提出的一步”这个接口。它没有证明全域v5数值核、寻找好更新的算法、未知配置泛化、一般动态STOP的RR接线或连续神经策略全局最优。
