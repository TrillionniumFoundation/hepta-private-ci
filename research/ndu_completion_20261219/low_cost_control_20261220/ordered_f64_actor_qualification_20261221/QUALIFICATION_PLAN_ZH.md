# Ordered F64 actor 有限资格：A 组静态候选

状态：本组只写源码、检查 AST 和输入文件字节身份。没有 import 参考/fixture/codegen、生成实例、解析权重数组或旧记录载荷、构造 Core、编译、emit、native、模型、抽样或训练。全部执行须待完整绑定、外层和各组静态审阅、正式冻结/预发布后单次授权。旧194行 kernel 候选不改。

## 固定科学范围

1个显式顺序 F64 96×3 kernel，使用已恢复52源快照及其原1 MiB ABI规则；本出口收紧extent4096，不能修改编译器MAX_EXTENT。成功从+0依i=0..95分别RNE乘加、最后bias，返回3个raw logits和诊断raw-logit首argmax。它是新的确定数值合同，未证明与NumPy/BLAS归约顺序逐字相同。无exp/softmax，没有生成器或policy指针切换。

ieee_reference.py 不导入HIA、Builder、NumPy或原oracle，用原始u64→精确有理数、独立整数除余/奇偶RNE，覆盖normal、subnormal、溢出、零符号；加法精确相消为+0，只有-0+-0为-0。argmax直接比较有理数，独立于kernel的IEEE整数排序。其trace是参考计算的中间字，不能称为native中间trace被逐字核验；本kernel只导出最终32B。

## 有限微例：58个唯一fixture×4环境=232 native调用

micro_cases.py显式声明18正常、6有限输入溢出、8非有限、9shape（含3个zero-length/null）、2mask、3错误优先级、8ABI拒绝、4布局成功，共58。正常含消去/分离mul-add、渐进下溢、RNE中点奇偶、±0输入、第一合法平局、mask、负数和末尾bias；overflow分别乘法/部分和/bias和正负两号。所有字直接写成整数IEEE bits，sNaN不先做hostfloat运算。

每环境完整返回分布固定：0有22，Core1有10，Core2有3，Core3有9，Core4有6；ABI1<<32有3，ABI2<<32有3，ABI4<<32有2。4环境分别是RNE/清flags、向下/flags0x25、向上/flags0x38、向零/flags0x3d。这是232调用、58唯一输入/布局fixture，不能称232独立统计样本。没有使用不可分配的伪高地址测试ADDRESS拒绝；该分支不能写成本次已覆盖。

每个调用只使用自有且存活的mmap。即使请求长度4097，也实际保有足够连续分配；null只传真null。两readbuf在调用窗口由mprotect设只读，out保持可写，全部映射的before/after字节和输出外guard都记录；失败必须全字节不变，成功只容许out32B改变。read-only overlap属于合法只读别名；两个adjacent布局必须按页边界安排，一页只读一页可写，不能把同页input设只读同时在其中写out。只读参数绝不被本候选改写。实例布局与所有maps必须由后续owned-buffer源码准确实现后再审。

完整浮点环境以指定Linux x86-64/glibc LP64 fenv_t的32B形式保存/复原，MXCSR位于offset28；正式运行前绑定实际平台/header/libm等字节与布局，不凭函数名猜ABI。通过fegetenv/fesetenv/fesetround/feclearexcept/feraiseexcept设置上述环境，操作前要求异常屏蔽，原环境始终finally恢复。每次native前后比较完整fenv字节及完整32位MXCSR；不只检查rounding-mode。测到的FTZ/DAZ位也逐位比较，但四环境不穷举全部FTZ/DAZ组合；不得据此宣称所有可能fenv配置已覆盖。不执行任意构造机器码来读写fenv。

## 既有三个真实profile与输入复用：300调用候选

只绑定pre_1103_confidence、pre_2207_confidence、pre_3301_confidence。三个旧profile已经保存raw_weight_hex[96,3]/raw_bias_hex[3]；拟在正式资格内按精确hex位值转换为2328B参数，不使用quantized integer_weight替代，不重新拟合或选择尺度。当前仅计算3个完整JSON的字节SHA，未解码参数值。

复用旧wholepath qualification关闭原件records.jsonl.gz（98918B，SHA aaf18cc7f71c52a9952d8117ebcce17439b1c02708bfc4984df575771e771dee）的全部240 vector_attempt、30强制路线的54决策、6 remaining_attempt/return，共300既有profile案例。实际解包/筛选尚未执行；完整行数/配对/身份应在正式preflight中严格验证，任何缺件停止，不换输入补足。vectors用固定mask7作组件诊断；54路线和6fallback使用保存的实际legal。forced route的真正旧actor action在qualification_route_override.original_action，不能把强制动作当旧贪心选择。

旧240向量含旧量化域拒绝，当前F64 kernel的拒绝范围不同；所有旧status与新oracle/native status均保留，不把域外有限值的F64可计算性当新policy已准入。54路径决策保留旧features、raw logits、softmax probabilities、原action、原强制action、预算/费用字段。6个已保存finite-r fallback完整保留。这里只在保存状态上对新kernel求值；没有沿新动作推进路径，也没有真实执行新fallback。

每个300案例按同一固定RNE/清flags环境调用一次。将新native输出对独立ordered oracle逐字检查，再与已保存旧NumPy logits/首argmax/旧softmax动作逐项报告。非零数值差、动作差与旧fallback不得触发改源/改容差/挑case；它们是新旧数值合同的观测结果，不是隐式训练目标或新质量结论。无新增旧NumPy模型/生成器调用；新logits接回旧softmax及完整部署仍需另行协议。

总计划：232微例+300旧profile=532 native调用；3原profile；1个新kernel；0输入抽样、0生成器、0优化器、0目标/标签、0新路径。正常返回/预声明拒绝均算调用。真实参数案例的各新status数量由冻结独立oracle在获准执行时确定，当前不虚构结果。计划不包括性能benchmark。

## 费用与退出

成功kernel逻辑288MAC、579FP op；oracle的逐操作计数与参考trace仅代表参考，不把native失败点的实际已执行指令数推测成已测费用。保存CPU/wall、编译/FFI/参考/字节封存分项；不修改旧576责任与budget/STOP规则。首次非预期失败保留全部before_call、streams、返回状态或崩溃、实际wait和收尾证据，不自动补跑。

完整执行入口/解释器/linker/52-source snapshot/旧manifest终态/owned buffer/fenv/worker/collector源码仍待后续组交付和冻结；A组不是可直接运行的正式资格。
