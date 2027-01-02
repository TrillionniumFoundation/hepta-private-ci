# HIA 固定辅助参数 MM 整数接受核

状态：源码与冻结数值输入已准备，HIA import / build / native evaluation 尚未执行。

## 数学合同

固定 b=1/4、delta=1、eta=-1/4、lambda=1，令 M_i=E[-Y_i]、Q_i=E[Y_i^2]。由已审两参数嵌入，
Delta G=15/16(M_0-M_1)+1/8(Q_0-Q_1)。
旧实际锚定误差上界为
Abar_0=1/8[(M_0-1/4)^2+(r_hi-1)^2]，
其中 1<=r_hi 且 r_hi^2>=1+Var(Y_0)。
这里 eta 与既有 MM actual 的 eta=mu_0 不同；本包是明确的新固定 profile。

取 S=2^40。五个 u64 参数依次是：
floor(S M_0)、floor(S Q_0)、ceil(S M_1)、ceil(S Q_1)、
ceil(16 S (Abar_0+e_0+e_1+threshold))。
两侧 surrogate 误差 e_i、阈值和锚定上界均非负。
核只在
15 a+2 b > 15 c+2 d+e
时返回 true；相等返回 false。任一步无符号溢出以 trap/abort 拒绝。

将左减右记为 N，向外舍入给
N/(16S)<=Delta G-Abar_0-e_0-e_1-threshold<=Delta J-threshold。
故 N>0 是在完整输入合同成立时的充分接受条件。
对五个精确舍入输入，量化损失位于[0,35/(16S))。
不把无法验证的 law、费用、覆盖或版本条件变成默认通过。

## Core 与后端

当前已逐页读取并核 SHA 的 HIA catalog 为 e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9。
Safe Core 独立机器验证 profile 不支持 checked multiply，故15x采用六次正整数 checked add：
2x、4x、8x、12x、14x、15x；2q采用q+q。
共18 operations，1 function，1 block，5个u64输入，bool返回，显式trap effect。
全部中间量非负且不超过对应最终分数；最终分数在u64内时不会提前溢出。
Core JSON 是 HIA 的原生版本化输入；未借用外部 C/LLVM 编译器。

绑定器只对已有固定34窗质量law作精确 BigInt 有理数运算。
它重新累加两侧均值、二阶矩和方差，检查保存根区间的平方夹逼。
原字段为十六进制整数串，未把大整数经 Number 浮点重写。
16项绑定检查已返回。没有新模型、优化器、sqrt或policy选择。

## 冻结案例与执行范围

12项workload在任何HIA import前冻结：真实视频质量law；增加假设扣减后拒绝；严格相等/相差一整数单位；二阶矩系数；相同矩；全零；旧均值/旧二阶矩/新均值/扣减的溢出。
假设扣减是数值边界案例，未宣称真实收费。
原视频policy及原模型均不重跑或重选。

期望路径：保留四个数据artifact；上下文指定该Core作为baseline；导入同一Core；显式验证Core admission；直接生成shared ELF；对确切object/final ELF验证encoding与独立lowering refinement；最后执行冻结workload。
baseline/candidate相同，allow_unchanged=true，目的为功能和机器语义接合，未提出性能提升或净收益优化主张。
只要求当前工具自身的正式准入；任何unknown仅观察原身份。
context预算上限：1 candidate，0额外model tokens，total wall120000ms，native wall30000ms，memory536870912B。
外部发现/推导成本未知，cost-policy保留null和complete=false；expected_invocations为0，不编造未来摊销次数。
不执行adopt/rollback或修改生产slot；数学通过与owner的当前版本/授权/预算检查分别成立。

## 当前数值

固定视频参数为[278338585508,70463048343,278160791486,70372774090,21784759]。
整数余量N=2825674077，保守增益下界为2825674077/17592186044416。
完整精确Delta G、Abar_0、量化损失、34窗原件与绑定源均保留。
该下界是已有经验质量目标；真实全费用多模态净NDU、总体泛化、共享权重类最优与生产激活仍由各自证据决定。
