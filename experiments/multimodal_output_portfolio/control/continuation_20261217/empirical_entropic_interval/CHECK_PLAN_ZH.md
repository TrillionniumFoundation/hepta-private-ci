# 严格经验 CE 包络：冻结解析检查计划与调用合同

状态：源码/证明/计划候选，未AST、import或执行。只有ROOT可启动实际一次检查。
本目录是独立参考阶段，不改当前Rust三源、既有point结果或accepted字段。

## 1. 数学入口与字节

empirical_entropic_interval.py 提供 enclose(raw_bytes)，不是生产predictor，也不从public prediction推导owner认证。
顶层仅eta_f64_bits、atoms、可选point_f64_bits；每atom仅count、reward_q32_raw、continuation_f64_bits。
位字是16个小写hex字符，reward/raw和count为JSON整数而非bool/float；重复JSON key拒绝。
输出所有数值上下界用精确十进制整数分子/分母；input_sha256绑定所给原字节。
相同数值但空白/键顺序/正负零不同的JSON可有不同输入hash，不伪称它们有相同来源。

η域[2^-10,16]、|raw|≤2^32、|x|≤2^20、η跨度≤32、K≤1024、N≤16384。
固定grid192、exp degree40、log96项；不设置可由调用者放大的精度参数。
8成功请求不代表所有域内请求性能已验；成功返回有效性的证明与已跑病例范围分开。

## 2. 八个固定成功请求

1. count3、r=3/4、c=1/4、eta为0.7的原F64位字：CE恰为1，提交point1的误差恰0。
2. count1/2、x=0/1、eta1：直接count/N目标，CE严格在(0,2/3)；提交point0只测试误差界，不称真实Rust输出。
3. 对第2例所有reward精确加1/8：partition相同、CE上下端点恰整体加1/8。
4. count1/3/5、x=−1/4,1/2,5/4、eta为0.7的F64位字：核负center和非理想7/10。
5. eta16、count16383/1、x=0/2：同时覆盖N上限和u=32。
6. eta2^-10、count1/1、x=0/32768：覆盖eta下限和u=32，continuation承担大值而reward仍在原域。
7. eta1、count1/1、x=0/最小正subnormal：只核精确输入/输出夹在[0,2^-1074]；不冒称Decimal200解析出该近零CE。
8. 第2例的count2拆成两个count1，并将第一个0 continuation换成负零位字：count/N law和两个结果区间相同。

第2、4、5、6例各做一次独立Decimal200参照，共4次，不额外调用核心。
第2例的Q32概率投影差另用解析式记录：S=2^32，largest-remainder的p(low)少1/(3S)，
所以count-law与投影law的partition差=(1−e^-1)/(3S)>1/(6S)；不是在本参考器偷偷使用Q32概率。

## 3. 独立有向参照

使用struct解码F64再as_integer_ratio，与核心整数拆指数的路径不同。
将每个精确Fraction exponent分别用Decimal ROUND_FLOOR/CEILING除法包住；
调用官方保证正确舍入的Decimal.exp，然后向next_minus/next_plus各扩一个邻点。
正count加权/求和/除N全部分侧有向；log也在两个partition端点分别用ln再扩邻点。
最后将Decimal端点精确转Fraction，用精确eta除法得到CE参照区间。
要求整个参照区间包含于核心返回区间，不能只比较一个中点或两精度相合。
本参照不使用Decimal.power的非整数幂，不依赖libm的exp/log。
依据Python3.12官方文档exp、ln与next_minus/next_plus条目：
https://docs.python.org/3.12/library/decimal.html 。

## 4. 二十六个固定拒绝

覆盖input类型/空/byte cap，JSON损坏/重复键/非有限常量/多键，
F64位字格式/非有限/eta零/过小/过大，空atoms/atom cap/atom键，
count bool/零/单项cap/总count cap，raw float/越界与13位整数token，
continuation NaN、payoff域、centered exponent域，以及point Inf。
每例必须到达规定Rejected类型且包含冻结原因字符串；不以任意异常代替通过。
原数据完全由源内常量构造，无RNG、模型、训练、自然样本或旧门调用。

## 5. 执行和结果

ROOT先保存并核对原字节，按需创建新鲜目录，再运行一次：
  python3 -I -B verify_empirical_interval.py --core /absolute/empirical_entropic_interval.py --output /absolute/new/verification.json
verifier核原core SHA，再对同次raw执行compile/exec；正常完成后再核原路径SHA。
普通Python异常写入失败report，保留已返回调用对象与拒绝前缀；OS强杀/写盘失败的原stderr/partial由父保留。
输出xb，最多256KiB；核心每请求最大64KiB；不可覆盖既有结果。
建议单核、wall10秒、CPU5/6秒、128MiB小算术profile；父实际执行与观测必须另有原件。
本库没有自己实施OS资源隔离；上述是首跑计划，不是假装已测的资源事实。
若失败，保存原件，不自动加精度、放宽域或重刷病例。

通过仅说明两个固定检查组：8次核心成功（其中4独立参照）与26个指定拒绝。
仍保留population_guarantee_established=false、production_adopted=false、candidate_accepted=false。
以后若将有理误差上界转成Rust f64字段，还须向上转换、绑定同一输入与实际point，不可直接最近舍入回填旧结果。
目前没有实际CPU/RSS、验证JSON、成功数量或生产误差字段更新。
