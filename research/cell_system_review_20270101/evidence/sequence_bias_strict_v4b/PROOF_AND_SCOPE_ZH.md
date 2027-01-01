# Bias 数值资格的分层范围

设 U=2^64、L=2^27。原两个 u64 输入分别解释为补码 i64 的 Q24 bias B 与 Q32 delta D。有效更新要求 |B|≤L、D≠0、256整除D、|B+D/256|≤L；有效输出为 B+D/256+L，范围[0,2L]。其他输入返回U−1。它是拒绝哨兵，不能计作有效更新。

## V2：保持双输入的 unsigned division 替换

补码取幅度得到m=|D|∈[0,2^63]，包括i64最小值。写m=256q+r，0≤r<256，则m>>8=floor(m/256)=q。除数256非零，商不超过2^55，不增加unsigned除零/溢出trap。非整除输入的商同样相等，仍被原residue检查拒绝。由于U是256的倍数，raw_delta低八位为零与256整除D等价；接受时负数回符号−q就是精确D/256。其余语义保持。

实际新Core通过admission，新ELF通过encoding_check；lowering_refinement仍为unsupported，明确原因是int.div.checked不在Safe Core。queries为空、solver=null。原strict evaluate实际拒绝E_HIA_CLAIM_REQUIRED，未运行workload。所有新原件和旧shift失败分别保留。

## 当前实际能力

读取的hia_safe_core.py SHA256为fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78，与实际证明的source_identity一致。

v1类型为u8/u32/u64/usize/bool。原集合包括const、add/sub.wrap、mul.wrap、add/sub.checked、bit.and/or/xor/not、bool.and/or/not、六种compare、int.cast、select，以及raw checker的buffer.len/load/store。cast只允许wrap，且Core输入/输出须整数，不能把bool直接转u64。mul.wrap仅返回低位积，没有Core high-mul/carry结果。checked算术失败是trap，不能捕获成商位。shift/div/rem/neg.checked/call均不在该集合。Agent标量入口不开放借用/foreign entries，不能以buffer查表改ABI。

源码_profile实际执行整个函数sum(len(block.ops))≤64，包含const；最多16块、单函数、无环。本文不更改这些限制，不跨函数绕限，也不把源码可解析当成该profile通过。

## V3：安全早拒与具体阶梯超限

令x=(raw_bias+L) mod U。x≤2L当且仅当B∈[−L,L]，通过时x=B+L。令s=(256x+raw_delta) mod U。baseline合法时，未取模T=256(B+L)+D满足−2^63≤T<2^63+2^36。T<0时其模U代表大于2^36；T≥0时T<U、取模不改值。因此s≤2^36当且仅当T∈[0,2^36]。结合D非零且可被256整除，这恰是原接受条件；有效编码为s/256。

V3从商位28到0固定比较阈值、条件减去阈值并累加商位。归纳不变量为s=256q_partial+r，已处理位正确、余数非负。最高位复用范围常量；最后一步的有效余数只可能为0或256。最终r=0，q=s/256。

实际生成源码为单块、216 ops，超过原64。独立整数阶梯模型对原421对输入与原oracle零差异，但没有为已知超限形状创建context、emit或申请refinement。FEASIBILITY.json保存精确计数、源码摘要和逐对结果。结论仅是这个构造超限，不是所有符合预算表达均不可能。

## V4b：不信任host商的新三输入ABI

新导出bias_q(bias:u64,delta:u64,quotient:u64)->u64保留原符号、非零、低八位、bias和结果范围检查。另要求q≤2L以及(q*256) mod U=m。前者保证q*256≤2^36<U，故后者是普通整数精确相等，唯一可能的q为m/256。

错误商、负数补码形式的商、q+2^56的模乘法别名都会被拒绝。范围和相等两项不可互相替代：仅检查低64位乘积，确实无法排除q+2^56。接受时按D符号构造精确D/256；合法B与q使中间值落在[−3L,3L]，因此补码加法不会产生伪接受。

host为原421对输入准备q=floor(abs(signed_i64(raw_delta))/256)，使用任意精度整数包含i64最小值；该值在HIA中仍是不可信输入。所有原参数及期望结果保留。另对16个有效输入各加入q−1、q+1、q+2^56、u64::MAX，共64个错误商负例。总计485个唯一三元组，预期16个有效更新、469个哨兵。独立oracle使用无界整数乘法，不复制待验证u64模乘法。

最初长导出名的完整workload有67159字符，超过原inline intake的65536上限，拒绝和原source artifact均保留。V4b只缩短专用导出名为bias_q，485组参数和期望值逐项未变，workload为58914字节；没有删例、删除expected、改数字编码或修改intake policy。

V4b为34 ops、一函数一块、三个u64参数，位于原六个ABI word上限内。context仍要求原core_admission、encoding_check、lowering_refinement三项。实际三项均proved，五项原solver义务依次为sat、unsat、unsat、unsat、unsat；实际Z3为4.15.4，绑定和库摘要在原proof中。该结论限于识别出的独立Core/x86/ELF模型、调用者/loader/stack假设，不是Python checker或完整硬件ISA的内核证明。

实际strict evaluate报告485例计划完整、终止确认，baseline/candidate同一ELF，outcome=unchanged、adopted=false。独立逐值读回结果另列。host准备的身份、批处理/文件I/O时间另存，不能当成纯商转换成本或性能收益。

旧双输入转换仍未取得严格机器资格。V4b是新受检ABI，不是旧接口闭合，也不证明whole-head norm、proposal真实性、CURRENT、publication、selection或final-use。真实materializer集成仍需原owner与consumer资格。

## 后续compiler需求

旧接口的最小候选路线是给现有unsigned checked right shift增加独立Core模型和实际x86模板的资格，先限定常量8，明确width、计数范围、trap和flags。应绑定真实object/ELF，增加错移一位等负对照，保留五项solver义务及原64/16限制。不能给项目源码写期望答案白名单，不能把常量8扩张成任意移位已证明。checker/worker/profile身份变化须单独发布和资格验证，旧unsupported回执保持原状。本目录没有修改已安装compiler或validator。
