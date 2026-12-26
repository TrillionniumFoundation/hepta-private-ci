# HCSNC001 实际动态推理与 HIA 预算关联结果

**40个原生请求全部成功，第一版独立比较全部通过。** 这批资格使用两份真实训练
checkpoint、各自三份原冻结ridge policy，以及四份明确未训练的constant-moment
fixture。每份policy只接受四张预先定义的合成可见图像，没有label/缺失像素答案，
不读取训练、validation或confirmation行，不重训练或重新选择policy。

## 1. 源码与实际执行身份

原生源码先发布于 `aa89e977b3d6d5a5bba407cf7b32e350c504aa16`。实际probe binary
SHA为 `76e31c6b881648fc0856408d2d429adf2196e382c6a60d5c948efa2e7e709a74`；
对应 `TESTED_SOURCE_MANIFEST.json` SHA为
`ed5f43eb59b6058ac3a32286a32ad2b29bfa2bb5831fe1e8b87b4c8c4abf88c3`。
输出handoff原包 `native_control_output_handoff.zip` 为329,250 bytes，SHA为
`f14091136158ae0035c07a3e24ead03f2bfa0a419c16669e412185c9fc125b60`。

scoped test为 **339/339通过、0跳过**，包括6项新行为测试；probe build exit0，
40次binary执行均exit0、stderr为空。首次新clone
遗漏了三个已跟踪initial-state文件导致编译失败；运行代理按固定Git blob恢复并核对
139个未改crate文件后成功。该环境补全失败日志保留，没有通过改变算法或删测试掩盖。
scoped fix/fmt之后的最终源码身份单独保留，不能冒称它就是以上binary的构建输入。

scoped fix和最终fmt均exit0；遵守AGENTS，fix/fmt后没有重测。独立逐SHA与token
diff复核确认，7个变化文件只有排版、导出排序、closure braces，以及测试中一次
不再需要的clone删除；数值和控制逻辑未改。2个继承的旧static test/probe文件逐字
不变，没有依赖/锁或架构规则变化。早期fmt因隔离worktree缺少5,203个基线文件误触
Python SDK路径而失败，已按实际物化范围设置正常sparse-checkout并验证原有物化字节
不变后完成；不是忽略受影响crate。失败与最终日志分别保留。

## 2. 独立数值与原字资格

| 模型 / policy | 请求数 | 比较F64量 | 最大scaled差 | 实际退出深度 |
|---|---:|---:|---:|---|
| trained fixed / ridge .1 | 4 | 7,360 | 4.562167897205071e-15 | 32,32,32,32 |
| trained fixed / ridge 1 | 4 | 7,360 | 1.0724251135174042e-15 | 32,32,32,32 |
| trained fixed / ridge 10 | 4 | 6,941 | 6.121835446440104e-16 | 32,16,32,32 |
| trained conditioned / ridge .1 | 4 | 4,008 | 2.3152075700382716e-15 | 0,0,0,0 |
| trained conditioned / ridge 1 | 4 | 4,008 | 2.3152075700382716e-15 | 0,0,0,0 |
| trained conditioned / ridge 10 | 4 | 4,008 | 2.3152075700382716e-15 | 0,0,0,0 |
| untrained constant fixture / force0 | 4 | 4,008 | 6.121835446440104e-16 | 0,0,0,0 |
| untrained constant fixture / force16 | 4 | 5,684 | 6.121835446440104e-16 | 16,16,16,16 |
| untrained constant fixture / force32 | 4 | 7,360 | 6.121835446440104e-16 | 32,32,32,32 |
| untrained constant fixture / force64 | 4 | 9,028 | 1.0550757294121722e-15 | 64,64,64,64 |

合计 **59,765个浮点量**，最大绝对差 `7.549516567451064e-15`，最大scaled差
`4.562167897205071e-15`。scaled定义为`abs(native-reference)/(1+abs(reference))`，
冻结容差为`2e-11`，没有放宽。参考模型是同一真实QVI的独立NumPy实现与原冻结lazy
policy，不是新拟合代理。每stage比较415特征、moment/value，最终比较完整law、
readout、encoder、42 logits、token law、连续图像和expected renewal counts。

精确检查全部通过：

- 6份原训练critic和4份未训练fixture的各6,232个F64字与其各自NPZ一致；原模型
  891字、ID字符串与完整child critic hash链也保持。未训练fixture没有冒充训练权重。
- 40个请求的动作、controller次数、账本与独立lazy执行一致，2,560个u8像素精确
  相同；token采样由相同外部variate重放，完整categorical law保持归一化。
- 40条最终carry/readout/双头/event结果与**此前已经实际执行**的同模型静态native
  前缀逐字一致，包含初态身份。这证明本次cursor重构没有改变这些有限输入上的
  原有静态数值行为；没有为了比较而重跑旧binary。

四张合成图上的退出分布是资格覆盖结果，不能据此宣称某个ridge更优或模型已改善。
有限误差小也不推出所有可能输入的near-tie行动稳定性或critic总体误差界。

## 3. 物理执行与费用

原生实际prefix合计816 ticks，87个已访问controller节点，40次最终paired输出。
独立NumPy参考的实际spy观察到816 tick rows、87次critic.choose、40个非空head
matmul和40个head rows。旧NumPy lazy函数另调用47次零行head matmul：总invocations
为87，这部分透明保留，不能写成“参考实现总共只调用40次matmul”。

原生只有消费cursor的finish计算42-logit投影；返回的`head_projection_calls=1`
是该结构约束的记录，没有冒充外部spy。native ticks、预算和动作还分别由独立物理
prefix与Python实际spy核对。费用严格为`3+exit_depth+controller_calls`，注册出口
相应总work为4/21/38/71。末端64的controller仍付1，moment已含完整费用，不二次扣除。

## 4. 与已执行 HIA native 预算函数的关联

读取固定原件`measurements.json`，SHA为
`f87238946d8a0c23d2c2d63eab4f16ee6c248c4147e02119f7d03dc56446f91a`，其480条
记录都有原始`candidate_native`返回。checker把每条HCSNC决策按实际整数
`(B=71,stage,remaining_before,action)`查到同tuple的执行记录，不引用Python规格值
替代机器返回，也不在这里重跑HIA程序。

**87条被选决策全部吻合**：Emit返回`128+remaining_after`，Continue返回
`remaining_after`；legal action menu也一致。被选tuple覆盖原HIA记录434..440的7种
转移，terminal Continue拒绝另外读取记录441。回执
`HIA_EXECUTION_ASSOCIATION_V1.json` 保留每条控制输出hash、实际HIA行号和返回码。

这是两组真实执行记录的有限关联。它不声称Rust内部已调用HIA machine function，
不构成整个Rust/HIA系统refinement，也不证明浮点critic或全语言/设备后端正确。
HIA单函数的独立scope proof、ELF及原480-case执行包由预算资格自己的回执负责。

## 5. 证据和仍然开放的范围

十个`INDEPENDENT_CONTROL_PARITY_V1.json`保留全部请求；
`INDEPENDENT_QUALIFICATION_SUMMARY.json`汇总原字、数值、spy和HIA关联；
`REFERENCE_SPY_CHECK.json`是native返回之前的参考资格；初始无spy比较器也作为
`verify_native_moment_control_pre_spy.py`保留，新增spy前后容差相同。

这完成了该固定profile的“真实训练权重与冻结moment critic → 原生当前状态观察 →
付费Continue/Emit → 实际双输出”的实现资格。它没有选择新的policy，没有给训练
负结果翻案，也不代表自然四模态大模型、普遍NDU/FBSDE最优性、实际硬件加速或
普通production host/grant/dispatch已经闭合。MP1/Q24合同和所有生产权限仍未改变。
