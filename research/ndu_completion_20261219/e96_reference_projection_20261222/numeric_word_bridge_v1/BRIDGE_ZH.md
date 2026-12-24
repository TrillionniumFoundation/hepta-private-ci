# 有条件的鲁棒参考方向到原96字值八槽

## 准入范围
本包只提供源码。前提是Root对新的实际数值提案、独立有理包含核、完整CHECK_PRODUCTS和H终态完成准入，且该seed状态是positive_strict_reference_witness_with_gap_bound或exact_closed_optimum_and_strict_witness。当前不声称已找到新见证。
原512 IDs、三seed、96坐标序、均匀根g、1536 H、512 R、epsilon=1/512、eta=5、∞盒不变；不加Bz=0、L1、均值等式。r=1/16，t=2^-k(k0..7)，理想位移v=trz。无见证seed不形成零候选。
新数值分支z是binary64点或2^-20网格混合，分母至多2^1094。核明确检查dyadic界；旧失败exact LP的一般有理点不自动兼容，不能悄悄浮点化。

## 实际字值
非零坐标从同一原字x形成精确目标x+v，一次RN-even；越实际半径时仅向原x一次nextafter，再严格核半径。目标在闭区间内而RN字在外时，向内紧邻字已在区间内或边界；保留实际门防止错误实现。
独立verify不执行float(target)，复用strict_slots.nearest的相邻距离、偶尾位、±0、subnormal及有限溢出门。零方向直接复制原bits（含-0）。所有槽从同一baseline形成，不累积。
s=stored-original。s全零或精确g·s<=0不算严格改善；参考拒绝是完成的分类，异常/预算失败是incomplete。

## 全行门和Armijo
全部1536 H与512 R均以原Fraction系数乘实际dyadic s，再逐项精确整数floor/ceil到2^-160并按原序相加。没有float容差准入。充分门为全部hi(Hs)<=0、全部lo(Rs)>0、实际∞半径及精确p=g·s>0。
确证真违反记word_reference_rejected；不能证符号的跨零包围记word_reference_bounds_unresolved。两者不启动模型。p用Fraction精确求和，p/4供原Armijo；输出root_reference_prediction，不伪造旧4项梯度字段。
form和保存后verify各全2048行。双方独立prepare_matrix完整读每seed2049行，复用各自不可变矩阵八槽。MappingProxyType不是安全票据，调用方必须绑定真正prepare及完整来源。
prepare要求每个g分子/分母<=4096bits，共同LCM<=16384bits；这是精确p的资源准入，不改LP可行域，超限incomplete而非零界。

## 位数与费用
有限binary64字差分母整除2^1074，通过半径后|s_j|<=1/16。原H/R系数16384bit加该dyadic和160外包移位，显式检查的Fraction/整数保守<18000bits，保留32768硬帽。
令D为g共同分母，则各精确部分和分母整除D·2^1074，位数<=17458，绝对值<96·2^4096/16<2^4099；分子和p/4保守<22000bits。逐LCM中间整数<=20480bits。这不是所有内部GCD临时量的上界。
每槽H/R固定196608个product、983040个注册scalar；精确p另288、阈值1，字值/nearest/解析保守<10000，因此每form/verify保守1m scalar。原每API700m硬帽不增。
最多6 prepare+24 form+24 verify=54API；每prepare196704原Fraction解析及96LCM，48槽scalar保守48m。round/nearest/nextafter attempted/returned、partial words、Fraction/移位/LCM与wall/CPU分列。所有比较、pack/SHA及GCD不冒充registered scalar。

## 最小运行接线
e96_bias_edit保留两块copy、21角色、其余19不变、partial-copy poison与baseline恢复，只换受核schema；本核提供原old/new original/proposed words和candidate SHA。
e96_staged_decision与e96_saved_reference同时改读root_reference_prediction，核p>0及同一p/4，两端解析费用相同。原cheap quality/pixel/MAC、root CE、Armijo五门定义不变。
旧Search构造器要求24旧mixed槽全qualified，不能原样调用。薄适配保留k-major与每seed首个五门可行规则，分清无见证、参考拒绝、参考包围未决、真实失败、首过后未运行；incomplete停止后继。
cache只为真实started seed建origin；完成门应等于真实started集合，不为无见证seed补模型来填3origin。
固定epsilon真实robust诊断单独保存。cheap失败且CE未算时root robust为not_evaluated；只有完整两端512moment/signed向量才能用已发表公式，0新增模型/exp/log。若首五门接受但robust失败，明确robust未通过，不事后换槽或改停止规则。
一阶H·s=0可被正二阶项破坏；即使线性严格也需真实bridge/余项/端点五门。八槽可全部拒绝或未决。有限污染支持不能外推全动态NDU/未暴露数据。
当前未接可执行外层request，未授权新执行；本小核先供审阅。后继沿原owner/输入/输出/截止合同绑定完整实际witness，不能用当前源码代替实际准入。
