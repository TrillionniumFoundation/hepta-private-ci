# 下一参考的源码设计与准入接口

状态：设计已固定，尚未实现新的RUN入口；不可dispatch。没有生产代码变更。

## 1. 有限输入和来源

固定四例见HAND_TRUTH_ZH.md。每例有：
- 分层公开节点、完整legal menu、stop净值及每个continue的完整联合后继；
- 固定reward/cost/clock定义和旧/新共同θ；
- 同一actor/model函数从θ计算全部节点π/P/E/g，禁止以任意detached表冒称共享实现；
- 初始ρ和冻结critic；可选模拟器对照只用于声明的失败边界。

矩阵/表仅编码这四个有限例子，不接受外部模态模型、任意脚本或未知条件law。
公共信息/菜单绑定不匹配、概率不归一、值域越界或缺后态即拒绝。
E只取1、2、4。误差界中需要的e^S可直接用预声明整数E上界之积；
本协议不调用Math.exp/log/sqrt。

## 2. 推荐的五个小模块

RATIONAL.js：
有界BigInt约分、带符号比较、实际/预飞位宽和工作计数。
若沿用先前已审的纯算术源，须完整复制并核pin；不可复用consumed科学入口。
暂不借用尚未实际验收的新算术实现身份。

MODEL.js：
固定case builder与共同θ函数；构造前收费，返回不可变有界节点/动作/分支。
各函数明确哪一项属于actor、真实生成law、已知clock、固定reward或真实费用。
不提供把task probability自动提升为环境P的接口。

VALUE_AND_SECANT.js：
分别向后计算J/J′；对每动作保存完整条件均值、Q、χ及旧值新算子residual；
前向累加物理ν和非归一μ；终端单列r_N。
共享后继必须+=，禁止归一化L或μ。只有全部节点完成才发布完整恒等式结果。

CONSERVATIVE_UPDATE.js：
从C及已核ξ构造paired residual和变化加权B；
actor-only走(4)，联合变化走(9)，近似模型再扣(10)。
支持local逐点条件和有符号occupation下界；使用的ν必须是真值或有效区间。
本模块不读取真实J′来伪造critic准入，但独立harness可用J′检查其结论。

RUN_ONCE.js：
固定四例，一次性入口、失败snapshot、原异常重抛。
检查手算分数/恒等式/误拒边界，输出所有拒绝和真实gain，绝不调参重试。
成功/失败均consumed；一个wrapper捕获失败不授权第二次运行。

## 3. 可实现的返回语义

返回含模型/θ/公共空间身份、完成范围、所有计数、真实或已核界的来源：
- GuaranteedImprovement：全前件完成且全局可靠lower_gain>0；
- CertifiedNondecrease：lower_gain=0，只证明非下降；
- NotCertified：有效lower_gain<0或保守局部条件未满足，不推断真实gain符号；
- InvalidComparison：公共信息、菜单、合法性或任务/费用身份不一致；
- UnresolvedBudgetOrArithmetic：固定帽/精度不能完成；保留首错与有效前缀。

若已声明完全相同模型和θ，独立no-op差值为0。
不把“unknown law”或“未检查节点”默认成0误差、0费用或合法成功。
未完整检查前不能发布全局lower_gain；prefix中已完成的局部量不能冒成全局准入。

## 4. 固定工作与输出上限建议

四例、每例N≤2、每例节点≤8、总节点≤32、每例服务分支≤16、总≤64。
每例legal动作总数≤16。所有节点/分支实际访问、累加、比较分别计数。
有理构造≤200000、整数wrapper≤2000000、GCD≤1000000、
比较≤100000、结构≤200000、接纳/预飞bits≤2048。
协作式wall检查≤10000ms；报告UTF8≤131072B，每件源码/原件<524288B。

这些是提议后继的预声明帽，不是本次实测，也不证明任意输入都可完成。
最终算术源码必须明确计数和临时高位范围；超限保留失败，不能临时扩大。
任何更改须另封版本，而不覆盖此次固定真值或已consumed旧reference。

## 5. 来源审阅与执行分离

本次交付只有证明、独立手算和源码设计/协议；科学执行请求尚不可用。
Root数学审查后可授权作者实现固定入口，再全文冻结source/inputs/truth/manifest。
Root之后的唯一实际调用才产生actual；本包actual始终null。
数学结构费用不等于生产episode实费，不声称已接生产私有预算账户。
