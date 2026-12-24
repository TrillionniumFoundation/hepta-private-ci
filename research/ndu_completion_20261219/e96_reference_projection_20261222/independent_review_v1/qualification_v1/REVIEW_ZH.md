# E96 60例有限资格：独立静态审阅

## 结论与实际范围

已逐字读取 qualification_review_v1 的11 payload及SOURCE_MANIFEST，共12件49,849B，末次完整回读均相等；manifest为 f87b8a700fe241cc2c00c698d6409f8418a05b5797eda32a60616ef1963ce971。6个实际core/driver依赖也与已完整读过的原文及当前完整SHA一致。源码、fixture和入口之间未见确定阻断。本次0 import、0 AST、0资格、0模型/AD/LP、0真实数据读取或解码；只是源码与符号核对。
本组是 execute(output,checkpoint) 薄函数包，尚不等于完整外层owner。以下明确区分内层已实现的门与外层仍须按原合同消费的项目；不增加新资格、不修改60项或原冻结字节。

## 固定用例及参照

顺序逐项对应已固定PLAN：A20、C7、P6、R9、I18，共60个不同名字。15项预期正常返回，45项预期特定异常；Harness.case按当前位置强制名字/异常类型和消息，实际异常与traceback、各项费用差和辅助读记录全部落JSONL，整体通过须60项皆true。
A01–A20 的小Fraction/二进制参照有独立可手核值；2^16383与3构造的相加分母确越16384位，乘积/位移/指数、非规范hex、NaN/Inf、bool、预置计数均命中指定不同门。A16仅赋合成counter并从已观察工作中扣除offset，不把赋值报成两百万次真实操作。
C01/C02 用单有效prefix、y=1/2、已正规化pi给old[0]=pi(1-pi)/4；hidden的±1使相应cross为0，另一个0坐标的cross仍等于该值。第三分支概率为0，保存F64的2/3与1/3之精确比正规化为1/3；oracle以独立Fraction计算。没有将一行例声称完整512行成本扩展。
P01 的旧问题为a0=e0、cost=e0、三乘子(0,0,1)、原始方向0，所以旧primal/dual都0。512个literal moment=1，旧dm0=-5、新dm64=-10，根聚合给旧a0=1、新a0=2；新增MAC行=-1，投影恰为1。该参照核根重权与成本负号；all_old_optimal_duals_tested及positive_reference_gain_proved仍false。其他五P例分别拒绝负dual、旧行/bias/证书值错配和未完成聚合。
R01及8拒绝例覆盖moment一字、gradient正负零、leaf、hidden、bool/int tag、forward SHA、complete及ID。比较器实际调用raw字节及严格类型递归比较，不能以数值相等代替位相同。15个forward条目明确是合成记录，只证明Replay比较分支，完全不证明真实模型图或导数正确。

## 源码导出费用与资源

P01的核心Fraction计数可从函数逐段独立得出：2125（admit_old）+297984（512×3×(2+2×96)）+163（cost proof/means）+513（根/质量/pixel行及32个new-cost负号）+384（32投影坐标）=301169。审阅时仅有一版手工分项转写漏掉新cost负号，已按源码纠正；没有运行或修改候选/结果。
每成本prefix的dyadic操作为3+32×2+64×(4+32×2)=4419，十prefix=44190；输入为10×(1+32+64)=970。两个正常成本例共88380操作，额外故障例仍受累计100000 cap。所有实例按真实增加量累计；每case保存wall/CPU，普通Python/Fraction fixture构造、NumPy、hash、ZIP/gzip工作没有被算成免费或冒称包含在核心计数里。
Harness累计核心cap、150s工作期限、4MiB Output计数、2MiB fixture累计写预留在case前后及算术checkpoint检查。每fixture≤1MiB且最多17个；只有I02可覆盖自己新建的文件一次，成本同时计入两次写入。用例对象和数组都是新合成数据，依赖表real_data_inputs为空；入口前后均拒绝已加载Torch/model/reference_graph。

## IO反例、故障注入和恢复

I01–I17各创建一个新fixture，I18只用内存，因此固定17文件/一次I02变更；NPZ admission恰I08–I12与I16六次。I08逐字核含负零的f64数组；shape、header长度、object、重复ZIP成员和inventory错误均在源码指定消费阶段拒绝。六次指准入尝试，不误称六次成功解码。
I05两行各8B恰耗16B数据cap，随后EOF探针返回1B必须单独记账并拒绝；I14 cap=1时next只返回1B并拒绝、没有EOF探针。I18在首次异常后两次调用必须直接拒绝且报告完全不变，从而反证重读或覆盖首错。
I17在原fixture写成后才替换input_source.os.close；该os对象是共享模块，所以注入窗口内必须保持原有简单deadline/checkpoint调用范围。固定函数先实际关闭自己的fd再抛合成OSError，ReadSet须保留原坏SHA ValueError、独立close_failure、一次关闭尝试、非complete和计时。finally无条件恢复原os.close，后续记录写入在恢复之后。测试不声称模拟任意真实close失败均已释放fd。
gzip流均在finally关闭并保存读报告；CRC失败可发生在读行或EOF消费阶段，预期只约束BadGzipFile/CRC首因，不误规定内部缓冲时点。各异常及费用越界会令case或整体passed=false；输出写入/关闭错误锁存在Output.errors，不因完成数值检查而通过。

## 外层实际入口的必要衔接范围

本资格入口显式要求Output.report.caps.total_bytes=4MiB；e96_io.py原常量仍是科学profile的184MiB，正常隔离资格入口必须按已声明资格profile设为4MiB后构造Output，不能直接用未配置的科学Output。这里只有execute函数，没有自动运行CLI；只执行这个文件顶层不会运行60例。
qualify_e96.close关闭trace，结果返回前再检查外层checkpoint和Harness.checkpoint；结果中的io/wall/CPU是最终RESULT写入前快照。12文件没有实现外层最终RESULT/MANIFEST写入及全目录总量扫描、源码/runtime首末核、170s收尾与真实H0/EOF/持久终态。这些仍由Root正在准备的正常外围入口完成，不能将内层passed替代它们。
最终完整库存须包含17新fixture、完整JSONL、资格PLAN/RESULT及外围日志/manifest，在原16MiB总输出与180s H/512MiB/CPU100%合同内如实封存；本审阅没有凭空替未来owner背书。无新增质量、LP、候选、endpoint或全局NDU验收结论。
