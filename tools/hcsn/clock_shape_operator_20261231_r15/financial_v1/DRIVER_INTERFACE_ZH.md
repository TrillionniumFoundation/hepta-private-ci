# 金融五矩资格驱动接口

本说明用于把已冻结五状态纯库、固定编辑器和独立代数控制接到完整资格驱动；当前0新五矩ODE、0字段。数学对象与目标仍按IMPLEMENTATION_PROTOCOL_ZH.md，不修改常漂移R15已提交的独立请求。

## 源和输入

需要精确绑定七件Python：原R14/error_kernels.py、R14/jet_core.py（89cebbd2）、原R15/clock_shape.py（08e8f5ae），以及financial_v1的five_moment_core.py、multi_target_edit.py、algebra_controls.py和新qualify.py。保留其真实包目录，不能把未替换的绝对包导入当成同目录导入。qualify.py若位于本目录，仓库源根为HERE.parents[3]。在导入前按冻结manifest逐字核源，运行后再核。

输入沿用R14的四件普通原JSON与固定SHA，总1,790,802B；它们是已有合格金融场/验证、R11和DOMAIN原件，不重新提取或求旧场。

## 预算对象与工厂

先创建新CORE.Budget(hook=journal.append)，其started回到资格入口，实现共享120s。另建原FIELD.Budget(hook=journal.append)并把started接同入口；FIELD对象只调用constant_field和compact_field，不能调用旧solve。应恰有compact_loads1、field_prepares2、prepared_cells221、field_transform_terms51051，其余FIELD计数0。

EDITOR.Budget(core_budget)用于三个闭式对照及实际编辑，整个过程不重置。三个常漂移控制各调用新CORE.solve(field,field_budget,c,core_budget)、CORE.moment_intervals各一次；再分别调用原CLOCK.five_moments(beta=-c,alpha=1,a=17/20,D=8/25,error_kernels=EK,budget=clock_budget)。共有15项闭式对照，闭式参考自身3次核求值按clock预算计入。

金融解用第四次CORE.solve；新表的m0/V00与已保存R11 query.ideal_intervals.r/w比较相容，同一c0/reset/field来源须成立。DOMAIN的原接受与模型前提须保留，不能拿其旧c逆域来替代新theta分支。金融CORE.moment_intervals仅调用一次，全程总4次表读取。

## 编辑与实际字段

EDITOR.compile_targets(solution,moments,clock_budget,output,editing,checkpoint)消费同一已登记表。编辑器先以五矩验证协方差严格正和[-1/2,1/2]上实际分支，再作8个固定拒绝、3次二次反演、6次theta编码、18次s编码/写入/读回/真实终点观察。字段目录18件共216B，记录为editing.cases[].formats[].fields[]，包含write.name/bytes/sha256、actual_bytes_hex、individual_pass和global_qualified。

原数学Clock预算的five_moment_constructions=3、kernel_calls=3、kernel_terms=150、kernel_roundings=1524属于闭式控制，0金融闭式假定。其它固定计数由EDITOR.EXPECTED提供。不得再次为每个目标构造五矩。编辑阶段accepted通过仍只是局部阶段；完整源/输入、日志、费用及资格门通过后才能把18件global_qualified置真，runtime_adopted仍为false。

## 代数和全账核对

新algebra_controls.qualify(core,core_budget,result,checkpoint)只用两个合成多项式，独立Fraction全卷积核对核心整数RHS、0..64残差及signed nearest-even。650项RHS、650项残差、320项归一化、6ties；额外乘积槽27,060，不能混入模型核心3,708,474。0真实ODE或五矩构造。

核心每步同时保留reward.exponential及error_bounds.kernels_by_time。Journal对tail_initial和每个panel_completed各计1个指数请求，共4+349=353；每项有1个非零小参数核与5次平方。error_bounds额外有各自核。故核心kernel_calls=353+误差传播核记录数；kernel_terms=50*(353+误差传播非零核记录数)；kernel_roundings=508*(353+非零核数)+5*349+2*实际读出面板数。指数平方舍入另记exp_square_roundings，不并到kernel_roundings。

核心四次完成步数必须[64,64,64,157]。不固定实际读出面板数为349；它是有正重叠的子集。readout_antiderivative_terms=330*p、readout_rounds=5*p、readout_error_rounds=2*p；核心固定计数与字段计数逐项检查。失败须保存当前progress、每次开始/完成状态与完整日志，不重派数值负载。

可复用已审R14的30MiB总量、每件3MiB-8192、9卷journal、1500事件保存架构。实际最终包装仍须独立冻结并审阅，不能直接把30字段/14状态/300s包装当作金融五矩资格。
