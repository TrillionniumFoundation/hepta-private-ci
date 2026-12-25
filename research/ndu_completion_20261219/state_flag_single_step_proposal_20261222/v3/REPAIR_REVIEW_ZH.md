# V3 长有理记录修复：静态说明

## 已保存事实

V2在7103全部512 inputs之后，acceptance保存error时超过CPython默认4300十进制位；模型恢复，另外两seed没有body。原57文件及有符号指标保存不动。
六个proposal/proposal-input文件已实际与V1完整字节相同。V3之后还必须再比较，不能重选c。
独立保存重建仅重组512条既有deviation/q bounds与LB，未调用候选、模型、NPZ或exp/log；H1a2a35d0612-d253-13ad4实际0。
重建wall5.370150366s / CPU5.339379681s是诊断开销，不是模型forward。FAILED_FRACTIONS.json为1513342B，SHA81e8727acb90989e198f13e17d0d1cdf14ee59b750aac57d59b0f8061167d965。
error分子/分母1511746/1511801bits；transferred为1511897/1511909bits。巨大文本本身不代表巨大数值误差；这里只修保存/读取。

## 精确差异与界

interval_math.py原176行数值函数和旧exact_record不变，末尾增加65行有界decimal写/读函数。
law_validation.py只增加导入及两个调用：actor_rounding_CE_error_upper(error)、transferred_LB_q(transferred)改用新记录器。
error、qbound、LB、transferred和全部tests计算原样；qbound/LB继续旧记录器。原NumPy int修复保留。
新字符串仍为规范decimal n/d；短记录逐字兼容。每整数上限2097152bits，decimal段上限699051字符，整串上限1398104ASCII bytes。
699051=ceil(2097152/3)，由2^3<10给出保守界，符号/斜线计入整串。未知seed超限即失败，不动态扩大。
分治写入由n=q*10^k+r和固定宽度零填充归纳；读取按同一十进制值组合。独立回归另用至多512十进制位块左到右累加，不调用候选解析。
全局CPython限制不变，256十进制位叶块低于可配置最小640十进制位；这里width和块宽均为十进制字符数，不是bits。非法整数语法、整数bits和文本长度都显式拒绝。
编码器接收Fraction并输出其约分后的规范n/d；读取器要求各整数的规范十进制语法，但Fraction会约分2/4并把0/2规范为0/1。保证decode(encode(value))等于原Fraction，不声称任意可读字符串都逐字往返。

## 读取方与费用审计

已逐项检查25源闭包的exact_record、int与Fraction调用。
law_validation仅F(proposal['LB'])读原小LB；run_scalar仅保存/嵌入结果；driver/collector通过JSON和计数门读取，不将两个大字段转int/Fraction。
外部数值读取须用read_bounded_exact_record；直接Fraction(大串)仍会触发平台限制，此边界明确写入协议。
逐input journal、Interval.record、proposal、旧边界资格的记录器保持原样。
两个字段在每seed和总RESULT各保存一次，3seed新增字符串载荷≤12×1398104=16777248B，仅少量JSON语法另计。
这不是任意旧I/O的绝对硬上界。原1GiB预留、I/O失败传播和900/960s期限保持；codec成本包含原fixed_acceptance phase及真实wall/CPU。

## 末端读取与归档复核

cache_io.write_json与legacy_gate.save使用json.dump写流；run_scalar不把聚合大字段写入逐input journal或stdout。collect_once用read_text+json.loads读取完整科学RESULT，没有8MiB文件上限；它只检查完成计数，巨大n/d仍是字符串。run_once只保存driver元数据，legacy_gate.identity/inventory按1MiB字节块散列，无单文件/成员数上限。source/runtime gate与outer首末身份逻辑未改。
聚合RESULT中六个大字段的载荷上限已达8388624B，另有其它字段和JSON语法，不能用8MiB读取封顶。stdout仍只输出原driver/collector少量状态字段；无大整数打印。
H小文本读取工具的64KiB是传输单次上限，不是科学门。未来交付对大RESULT使用固定版本的分块字节读取或流式归档，不把截断文本当完整证据。
旧V2 archive_saved.py限定160成员/128MiB，仅适用于已结束V2，不直接复用。完整V3预期131个run原件，沿旧交付组成加25源码、6旧提案参照、2准备收据和4审计小件，共168成员；后继独立归档候选固定192成员/1GiB总输入边界并流式逐成员核验。它不属于25件科学闭包，本次未运行或声称已实现。未知超界保留原件并明确失败，不删减证据。

## 资格与版本

独立6例43项覆盖真实两个对象、最大合法bits、独立读取和拒绝边界；源码/协议已固定但未执行。
回归是单进程标准库，0模型、0NPZ、0完整科学；root发布绑定后实际运行。
正式V3为全新root/frozen_v3/run_v3/key，25文件闭包重新散列，所有未改源、reference、输入及runtime保持原字节。
V1/V2全部source/run、真实失败和发布身份保持，不复用失败key、不改旧c_accept或生产权重。
