# 固定三接受端点的保存像素分解：独立源码审阅

## 结论与范围

在本报告实际完整读取的范围内，未发现新的确定执行或数学阻断。该结论是源码静审，不是18项资格或三端点诊断的实际通过，也不改变原科学选择、五门或固定 ε 的结论。作者 core_review_v1 与 execution_review_v1 均保持原字节，没有制作修订版。

审阅对象为 /home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-source-282018167c22-v1 下 core_review_v1 全9件与 execution_review_v1 全13件，共22件163,765 B；另全文读19件必要原依赖/来源。全部41件312,444 B的首末全文、长度、SHA256、原生文件版本相同。绝对路径及两次版本列在 READ_IDENTITIES.json。

核心清单1228 B / 758cc17ea8189917c8e499c3f7c1b7a66a398ce255e61edb87da2e34c7a91dc7；入口清单2369 B / 9ad991451ce00df33cf0d46bc516dfc7e74ae1b14a4b3087a63b634ccabacd42。两清单全部20个payload与所读全文相等。

DEPENDENCIES.json 的40项中，此次鲜读26项，另14项只核清单与接线字段、未重复全文审查；未鲜读名单亦保留。运行时 source_pass 声明53个不同路径426,865 B，本轮不把声明数量当成53件已独立鲜读。

本轮未读取或解压科学NPZ、未重读73个数据原件及原科学RESULT/MF/TRACE、未读取158个运行库正文或当前maps。0候选import/AST/parser、0资格/H、0模型/AD/LP/exp/log、0安装/Git；作者源未修改。候选的原件首末门不能由本静审代替。

## 启动合同与运行库

REQUESTS.json 两阶段argv均包含 -I、-S、-B、-X 及对应run/pycache，符合Runtime要求的 sys.pycache_prefix。此前“入口没赋值所以必为None”的疑点已由完整argv排除，Root已撤回；没有实际pixel失败或v2。执行必须保留全部flags。

qualification为H30s/work20s/final27s、256MiB、CPU100；actual为H900s/work840s/final880s、2GiB、CPU100。两阶段有固定key、create-only输出与独立AUTH；本审不生成未来H/资格结果。

已全文核Runtime及27507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e 的158文件profile，总30,395,828 B。json/types/argparse/ast/fractions/gzip/zipfile/pathlib/traceback/importlib.util等入口相关标准库来源均在表内。source_pass扁平路径字典传入Runtime.allowed，包含入口、bootstrap、IO及显式模块。

12个模块只从已核完整SHA的raw bytes编译/装载；模型、reference_graph、Torch和数值proposal源码只作字节依赖。实际modules仍逐__file__核闭合并拒绝NumPy/Torch等；maps两次要求明确EOF、无deleted映射、全部文件映射在固定profile。没有伪造sys.modules/maps，也未将历史profile当作当前已执行验证。

exact_cost导入构造一个Fraction常量，入口另记 import_time_legacy_Fraction_constants=1；新Work计数不吞掉该项。普通import、哈希、解压、JSON/GCD内部成本仍由实际CPU/wall与相应字节账覆盖。

## 原数据身份与选择

固定7103/k2、8207/k3、9301/k2各512个原ID，无新选择。原72项INPUT_PLAN只增加同一科学inner RESULT，合为73项117,746,304 B，最大单件3,863,797 B；正常首末两遍235,492,608 B。

源码核原八键H、outer/driver/inner/SEARCH、完整freeze/publication wrapper、child exit0/ECHILD、21-role/checkpoint及E96来源。所选proposal/summary/trial/decision和48数组卷均须匹配原MF的路径、长度、完整SHA。摘要不能代替原件。

SEARCH保留24槽k-major/first-feasible：10个已运行trial中3接受、7cheap拒绝，14个后续not_run。未评CE保持None/not_evaluated；三所选点仍须原五门全部为真。

实际96维s由最终proposed words减original words重建，核actual_steps、64+32顺序、radius/scale、模型角色hash；没有用inward前建议步代替，没有新rounding。

补读e96_fit/e96_arrays/reference_graph及driver MF确认NAMES与MOMENTS均为(moment,quality,pixel_error)，gradients[x,2,:]确为像素行。完整96个保存F64梯度与实际s做精确dyadic点积，未反转损失符号。

## 物理law与分解

law核六类完整节点表、掩码、Q=2^52、320叶顺序、四limb与D=Q^4。两端共同上游p0/pt/actor0/actor1等约束保留。

I-stop与全部I→T在同一保存图像上的质量相消为w_i=p0_i*a0_I/Q²；TI权重v_ij=p0_i*a0_T*pt_ij*a1_I/Q^4。代码从完整320叶逐项核消去，不猜均值或跨批形F64同字。

每输入保留10个I与100个TI图像。STOP/T分数及共同初态受原配对门约束，I与IT保存分数一致；全320叶期望差必须等于110项约简值。

对固定目标t、a=1+3t、Ω=Σa：
L=Σ_path weight * 2Σ_pixel a*(y0-t)*(y1-y0)/Ω；
Qout=Σ_path weight * Σ_pixel a*(y1-y0)^2/Ω；
Rscore=保存F64 score的精确期望差−L−Qout。
Qout非负；总差减参考a·s严格分为(L−a·s)+Qout+Rscore，不把第一项称AD错误，也不把Qout称完整参数曲率。

有限F32/F64按字解析，目标/图像核[0,1]，±0与subnormal合法。dyadic对齐与Ω只在每输入内形成，不跨512个不同Ω累积大分母。

## 聚合与工作界

每输入先求完整精确分量，再将11个含非dyadic分母的分量向外投影到160-bit网格；四个dyadic量精确累计。全部512原ID/顺序、逐行负项保留。

Wε=(511/512)u+(1/512)Δ。同一顶点用同一权重，网格分子511*Σrow+512*row_j，分母512²*2^160；均值为Σ/512。不把各分量的独立max相减当成顶点分解。

actual pixel support另走精确dyadic路线并须落在网格外包；参考顶点值须在原pixel段hard_bounds[512+j]内。hi≤0证非增加，lo>0证违反，跨零unresolved。diagnostic.passed只表示计算闭合，未重算其他三鲁棒门。

逐函数静态计数与预算一致：
- law每端4240整数操作。
- decompose每pair 89,257整数、16 Fraction返回、15,008 IEEE解码。
- Fold.add另55整数、4 Fraction；init每seed 4 Fraction；finish每seed 45,078整数、4,108 Fraction。
- 三seed core共137,318,466整数、43,056 Fraction、23,052,288 IEEE。
入口每seed保守另400 Fraction/1000整数/5000检查/192 IEEE；原160M/180M/100k/24M帽不变。这是源码结构计数，非实际费用。

Work先attempted，再核返回位数，成功才returned；16384位和4096输入帽、首错保留。GCD/比较/隐式整数工作没有被冒称逐指令计量，仍受实际CPU/wall与有限尺寸约束。

## NPY与总IO

48个端点卷各完整64-member库存、58个selected成员；另3个参考NPZ各2成员、目标NPZ分别取ID与F32图像。正常53次NPZ打开、2792个成员、571,269,120 B payload；含头/EOF预约577,023,432 B，低于640MiB解压帽。

使用baseline_io.Reads.selected消费前预约版本，真实返回先登记，再核extent、CRC、明确EOF与布局。F32适配要求<f4、(512,64)、非Fortran、唯一三header键与完整库存；未执行NumPy。

Reads普通数据232MiB，Book含源码/AUTH/资格/运行库两遍/最后输出全读为276MiB，maps预留2MiB+2B，bootstrap预留5779B。总534,779,541 B < 536,870,912 B，余2,091,371 B，并有实际全局累计门。

Runtime先从原Book512MiB/4000次预留maps，入口再收紧Book至276MiB，保留3998普通调用；已发生的启动读也须满足新分区。库隐式分页/import不计为Book显式read，文档对此有明确限定。

Output184MiB+Metadata8MiB=192MiB；每流raw32MiB、每行64KiB、单压缩文件64MiB，最后至多32普通文件。正常资格8件、实际13件，无数组输出或新科学子进程。

## 18项手算资格与失败边界

18项=11返回+7指定拒绝。核了六个图像/零变化算例、负数160-bit外包、最小F64 subnormal、I/IT质量消去、4096输入、F32 header正例。拒绝覆盖arity、unit范围、Inf、16385位返回、节点质量、4097输入、重复header键。

非均匀目标例Ω=67、L=-8/67、Qout=4/67；其他基本图像例L/Qout与手算一致。位帽例用两个合法8193-bit操作数相乘，确核attempted=1、returned=0、max=16385，未将输入预拒冒充运算拒绝。

资格固定36个Work，另核全实例总帽；案例边界和每4096调用有checkpoint。只有指定ValueError/精确消息可计预期拒绝，TimeoutError/RuntimeError/IO等不能吞成通过。本轮没有运行任何案例。

actual必须消费同一执行清单的真实资格H0与RESULT完整pin、18/11/7、源/运行库首末相等；AUTH与资格RESULT也末次重读。旧资格不能替代新入口资格。

普通工作错误、required close错、source/runtime/input末次差异均锁存；后续close不替换主错。失败输入的实际返回/关闭事件、已消费/未读列表和Work进度保留，收尾受原final deadline。

RESULT写失败有失败stdout；后置库存、manifest全文、原写入SHA、字节或stdout后deadline失败返回非零并尽力保存TERMINAL_ERROR。较早RESULT.passed不能替代最终H整数0与完整EOF。

## 实际边界

新资格、73数据可用性、当前158运行库/maps、三组数组数值和真实成本均待Root唯一执行及读取。本审没有诊断值或新性能结论，没有把其他候选的结果转移到这三个固定端点。

独审人：repository_audit_v3。独立create-only目录；不修改作者冻结源。41件首末完整身份及14项未鲜读依赖见 READ_IDENTITIES.json。
