# V3：长有理记录的独立有限回归（尚未执行）

## 固定问题与来源

原 V2 H1a2a34f0ebf-d253-139dd 已完成7103全部512 inputs，在acceptance的exact_record(error)处超过CPython默认4300十进制位；原失败与模型恢复记录不变。
纯保存重建 H1a2a35d0612-d253-13ad4 实际0：只用512条已有deviation/q bounds和原LB重组error/qbound/transferred，无模型、NPZ、候选import或重新评分。
FAILED_FRACTIONS.json固定1513342B / SHA81e8727acb90989e198f13e17d0d1cdf14ee59b750aac57d59b0f8061167d965，含完整来源身份与精确base16整数。
error分子/分母为1511746/1511801bits；transferred为1511897/1511909bits。lower/qbound不足300bits。

## 最小修复与资源

旧exact_record、160-bit区间、exp/log、提案及改善门不改。新bounded_exact_record仍返回规范十进制n/d字符串，仅acceptance的error和transferred改用它。
每个可接受整数最多2097152bits，每段十进制最多699051字符，记录最多1398104 ASCII bytes。699051=ceil(2097152/3)，依据2^3<10；符号和斜线计入总上限。
写入器分治divmod 10^k，仅在不超过256十进制位的叶块调用str；read_bounded_exact_record分治组合，仅在不超过256十进制位的块调用int。width和块宽均为十进制字符数，不是bits。
读取器只要求各整数语法规范；Fraction会约分2/4、把0/2规范为0/1。保证decode(encode(value))精确等于原Fraction，不保证每个可读字符串逐字往返。
不调用set_int_max_str_digits。直接默认int(大串)或Fraction(大记录)仍会触发平台上限；外部数值读取大字段必须采用新有界读取接口。
现有内部读取方只把两个字段当JSON字符串；proposal LB仍是原小记录。逐input日志、NPZ、WORK及其它小记录不扩容。
两个字段各写入seed RESULT和聚合RESULT，3seed最多12份新增字符串，载荷上限12×1398104=16777248B，另加少量JSON语法字节。
这不是所有旧I/O的绝对上界；原1GiB预留、900s science/960s H及首错保留不变。未知seed超限即失败，不运行时扩限。

## 预固定6例 / 43项

1. 小有理数0、1/2、−7/3：旧字节、独立读取、新读取各1项，再核全局限制未变，共10。
2. 真实error：旧拒绝、已存整数形状、文本上限、独立读取、新读取、strict JSON roundtrip，共6。
3. 真实transferred：同上，共6。
4. 最大合法bits：((2^MAX)−1)/2^(MAX−1)，旧拒绝、文本上限、两路读取、全局限制未变，共5。
5. 超限：正/负/分母写入3项；分子/分母文本长度、字符数合法但integer bits超限、总字节超限4项，共7。
6. 九种非法读取：零/负分母、负零、前导零、加号、小数、重复斜线、非ASCII数字、bool，共9。

## 参照、输出与实际执行边界

独立参照按至多512十进制位块从左至右乘10^k累加，不调用候选分治解析器。原对象由固定base16整数构造，不从待验十进制文本自举。
输出CASES.json、RESULT.json、MANIFEST.json、两份候选源和两份实际decimal record.txt；原源、fixture及候选字节首末核验。
固定ROG Python3.14.4 -I -S -B，CPU100%、512MiB、nice10、H120s；单进程无子进程，不伪造Popen.wait。
保留真实H终态、双流、CPU/wall/MaxRSS及codec调用/输出字节账。0 Torch、0 NumPy、0 NPZ、0模型、0完整科学重跑。
mkdir/open/末次I/O可在结果写出前失败，由真实H/stderr/已有文件承接；不保证任意失败都有完整CASES/RESULT。
本组SOURCE ONLY，root审阅并发布绑定后唯一执行；有限回归通过也不把V2原失败改写为成功。
