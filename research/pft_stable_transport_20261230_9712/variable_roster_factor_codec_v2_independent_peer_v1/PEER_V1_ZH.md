# Variable-roster factor codec V2 独立静态审阅

结论：固定tree 71ee38ffb901cc6540fd22e46fc27dbcae4480d5的四核心及资格接线未见must-fix。3M累计major必须准确称为post-call admission；Root已接受外层补记，原源码/46case/freeze不改。所有资格仍未执行。

## 阅读和身份

全文读取codec_v2_contract.py、codec_v2_exact.py、codec_v2.py、codec_v2_gate.py、qualify_codec_v2.py、run_qualification.py、两协议、两freeze及PREPARATION_STATUS。legacy原件仅取完整UTF-8核11398B/SHA111cb64d…，不解析JSON/base64/参数值。4/4算法freeze、11/11完整freeze成员匹配。本轮0import/AST/fixture/数组/RNE/模型/HIA/云/ref。

## Contract与wire

公共二进制只接受immutable bytes。generation为规范u64字符串，结构int拒bool；context/roster严格ASCII、深度≤6、重复键/float/nonfinite拒绝，并要求canonical原字节。Cell ID受限ASCII且唯一有序。192B头绑定全部尺寸/版本/flags/generation/rows、reserved及四类摘要；逐record复核index/ID/SHA。四输入原SHA与域分离context/roster摘要不混用。N1..64、容器35008B和四输入134848B上界匹配，未按伪造header长度分配内存。

结构encode/append不解码数值、不证明geometry或授权。append新增1或2条，拒绝N超64、generation溢出和旧ID复用；旧payload/roster前缀逐字保持，不执行CAS。自填pins不是owner或来源证明，可信串行调用边界已明确。

## 精确公式与RNE

h=n·2^-149，delta=d·2^-1074，P=p·2^-149，T=sum(n²)>0；绝对权重为(p*T*2^776+d*n)/(T*2^925)，源码操作顺序对应正确。每Cell独立norm，不跨Cell合并，无浮点/Fraction/GCD。hidden有限且|h|≤256，parent有限但不施加hidden域，delta有限F64。

RNE以Ω=2^128−2^103先拒overflow中点及以上，正常/次正规商余ties-even、尾数carry和负微量到-0均正确。精确零式到+0，故delta0不保证含-0 parent逐位不变。最小非零subnormal可T=1、Q16中心0，与全零hidden拒绝不同。

|n|≤2^157、T≤2^321、|p|<2^277、|d|<2^2098给出≤2256bit保守临时界；8192是显式检查门，trace最大值只覆盖检查点。codec R0..2^57；legacy另限N12、R>0并运行新decoder，不等于执行旧V1或已比较旧实际patch。

## Body编码范围

body重新核四输入、parent有限性和record，不采信无绑定的decoder dict。32+520N布局、N64=33312B、biased Q16范围0..2^25及u32存储成立，R另限2^55并拒绝超限而不clip。没有candidate RNE；必须与相同pins的成功decoder配套。当前没有gate query/Core/VM/native、allocation或generation实际返回分支。新body ABI不等于旧fixed12 u64 ABI，二进制长度不等于完整inline字符预算。

## 46项独立预言

完整阅读46次invoke及目标门：12返回、34拒绝。patch expected是手写F32位词，header/body oracle由struct独立构造，未调用生产RNE生成答案。e0的1/−2、两处1附近ties、−2^-150→−0、精确零→+0、subnormal T1/中心0、两类半径闭边界均手算一致。N64重复record仅布局/容量，不是64分离Cell证明。

原legacy只base64/hash/结构wrap/append，不调用decode_records处理其实际参数，不重算旧4608词。TEST_ONLY context/ID不冒充生产授权。各负例仅更新必要raw pins，检查顺序可到达指定语义错误；未更新的其它摘要在目标门后才检查。harness要求精确CodecError，不把任意异常当通过。正常返回立即存完整result再核预言；finally保留输入前后身份/trace，异常停后续case。非空trace入口拒绝保持原对象。

## 预算与真正外层

单API Work.op在操作前登记attempted并核2M，返回后记returned，位门后validated；hash另计。机器指令、JSON/字符串/hash内部费用不在major内。

静态decoder≤781+5640N，body≤781+1159N，legacy12额外12读。当前固定46项保守界为：
361741 + 74957 + 2×68473 + 42×6421 = 843326。
其中两项N64、一项成功legacy12和一项早拒legacy12以完整上界计；其余42的结构/早拒最多N1 decoder界。仅适用于固定源码/字面case，不是任意未来请求或全机器成本。

aggregate_major_attempted在invoke finally累加，3M在API结束后核，故为post-call admission。不是跨API每个Work.op的3M硬执行限。当前843326静态界低于它；外层20/25s CPU、40s wall、AS512MiB另独立约束。若未来要硬跨API门需另改源freeze，不能声称当前已有。

run_qualification只负责受审目录入口，不是supervisor。真正source/input前后核、一次Popen、no-handle UNKNOWN、wait4、cleanup和完整stdout/exit仍由Root固定外层；当前包不自行提供。报告超1MiB明确failed_report_cap/full_result_retained=false，不能把fallback称完整成功。最后write/flush需外层终态和日志验证。

以上允许继续准备一次正常有界资格，不预写通过，不改变原V1/V2/活动field，也不证明实际第13目标、geometry、native margin/保持或owner CAS。
