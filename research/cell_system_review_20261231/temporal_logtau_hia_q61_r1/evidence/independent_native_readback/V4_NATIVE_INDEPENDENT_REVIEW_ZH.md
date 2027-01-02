# Temporal log-τ Q61 version4：独立源码与已保存 native 证据复核

## 结论与身份

未发现阻断当前“独立研究切片的有限 native ABI 资格”结论的缺陷，无须为验绿重复 native 执行。本次新增工作只有静态审查、文件校验与已保存输出的精确算术读回；0 新 native、0 新编译、0 Rust 测试、0 新任务样本。

审查执行身份 cell-rsi-d053-logtau-q61-r1-local-002，目录 /tmp/hepta-cell-rsi-d053-logtau-r1/execution-local-002。独立读回实际 exit0，187723094ns。不能把本次读回再计为4707次 native 执行。

关键字节：
- kernel/temporal_logtau_q61.hepta：20168 B，SHA256 a91fc1dbac9e1494430e27bb4350d1cf1402af201cc717bf0a2a38858e64b814。
- image：15181 B，SHA256 a6be9c260c9c8613faea3a48d98b2d6ace55418286d50b8b0011b12f7f66b1ae。
- NATIVE_CALLS.bin：1347505 B，SHA256 69bbf8ef4cff5df36b1f85d2790cce1048f51f64146953beb1de4ac367fb983f。
- 独立 readback checker：15821 B，SHA256 2bf240efff86583fdc982b584907ef24f7a93b8d0f6a0cf26a5858af844e3030。
- READBACK_RESULT_R1.json：55226 B，SHA256 7a1be53dd34f70fc8ec56fa7080bf5a99d44c04ca05a7e4af37cbdc155253b83，含317个读取对象的长度与摘要。

## 算法与整数边界

代码实现的是已独立证明的 version4：
S'=trunc0[(τS+hD)/(τ+h)]；
H=S+G；
H'=trunc0[(τH+hS')/(τ+h)]；
G'=H'−S'。

valid_source 先验证 version=4、previous∈{0,1}、τ范围、h与previous的一致性、|S|≤2^64、|G|≤2·2^64、Q24输入/预测范围，以及genesis的S=G=0。只有这些验证通过后，才调用 pair_add 计算H并检查|H|≤2^64。这排除了在未验证的任意signed128字段上构造joint状态。

正数高字、负数高字与端点检查覆盖完整 two's-complement 合法区间：S的±2^64端点、G的±2·2^64端点均正确。合法S/G之和至多3·2^64，不会出现signed128溢出或wrap伪装。

genesis直接发出S'=D、G'=0、rounds=0。transition先调用integrate_q61，再以完整Q61的S'为integrate_state的目标；没有二次Q24缩放。integrate_state保留原signed-difference乘法、102位长除法及完整值向零修正。每次分子上界2τ·2^64<2^102；分母τ+h<2^65；长除法余数翻倍<2^66。两次逻辑循环总204。

G投影按完整signed128幅值向零投影到Q24，合法幅度≤2^28，未错误复用输入/预测的±2^27限制。prediction误差与active仍由S的只读Q24投影计算，G不会反向写回S。

## ABI 与拒绝顺序

请求精确80字节，全部little-endian：

|偏移|内容|
|---:|---|
|0|version u64，固定4|
|8|previous u64，0或1|
|16|τ u64|
|24|h u64|
|32|原S signed128，两个u64字|
|48|drive signed64，Q24字|
|56|prediction signed64，Q24字|
|64|原G signed128，两个u64字|

回复写入152字节：0–79完整请求echo；80–95新S；96–111新G；112新S的Q24投影；120新G的Q24投影；128绝对预测误差；136 active；144逻辑division rounds。后五项均以u64编码，其中投影字段保存signed64的two's-complement位模式。

入口先检查长度，再检查全部值域与joint，再检查output capacity；因此invalid优先于short。invalid返回0xffffffff，合法输入但容量不足返回0xfffffffe，两者不写output。成功返回152并保留未用output suffix。workspace未被kernel读取或写入。

本次逐条核对完整152B回复和所有实际保存的output容量。原运行driver还检查source、workspace全字节和三组guard；guard字节没有写入NATIVE_CALLS.bin，因此不把它们称为本次重新观测的guard证据，而依赖原driver字节、原exit0及其完整检查路径。

## 实际执行与独立读回计数

001没有隐藏：EXECUTION_R1.json和BUILD_RESULT.json均为failed，唯一stage是build且exit1；在导入compiler模块前读取compiler_source/hepta/__init__.py发生FileNotFoundError，loaded_source_files为空。该身份0 native调用，没有生成可继承的成功资格。

002三个stage均exit0。外层build stage为13796303356ns；native panel stage为1177851715ns；original observer stage为1275999509ns。保存的kernel调用为：

|类别|数量|
|---|---:|
|main ledger全部调用|4697|
|main成功回复|4671|
|main invalid拒绝|24|
|main short拒绝|2|
|其中genesis成功|60|
|其中transition成功|4611|
|main逻辑division rounds|940644=4611×204|
|独立fresh-child observer调用|10|
|observer成功/short/invalid|8/1/1|

主ledger全部headers/payload恰好消耗到文件末尾，无残缺tail；逐条wall与CPU求和分别为71724882ns与74941483ns，与RESULT_NATIVE.json一致。这是原调用计时读回，不是Cell费用收据，不是已扣NDU。

十份原observer receipt与aggregate完整对象相等；每份input/output字节摘要、状态、image、output capacity、workspace header及未加载compiler模块声明均已核对。十个(request,capacity)组合不同；不把它们称为十个独立任务样本。

B1/B2/B3及编译目标kernel另有4次native compiler调用，属于构建阶段，未混入4697+10的kernel调用数。B0 seed生成与外部linker仍遵守原构建收据自己的证据范围。

## 独立 oracle 与完整历史

原native driver使用任意精度的直接加权分子作为整数oracle，与机器的signed-difference乘法、limb长除法、whole-value correction路径不同。本次readback用直接精确整数计算核对所有4671条成功reply，包括输入echo、S/G128、Q24投影、误差、active、rounds和suffix；所有26条拒绝也按独立值域检查重新判断状态及output不变。

原panel的shadow是历史乘积权重及log-τ导数闭式，不是online响应递推。本次反向选用独立online shadow递推，读取ledger中28条24-event完整历史，核对672个前缀的输入模式、固定τ、原S/G到下一请求的因果连续性、合法累计时钟、误差半径、最大误差与最终报告字段。全部一致。

B/C使用Q24字单位：
B'=aB+1/F；
C'=aC+a(1−a)B+(a+1)/F；
B≤(τ+1)/F，C≤(3τ+1)/F，F=2^37。
读回未把对shadow的解析证明替代为有限采样，也未将量化程序当可微函数。v3/v4的实际舍入区分样本(S'=1,G4'=-1,G3'=0)保留。

这些完整历史来自冻结研究协议的合成输入。边界/随机单步虽满足数值ABI，不因此成为原Cell owner见证的完整历史。原observer报告real_owner_input_prefixes=0是准确边界。

## 编译与剩余范围

逐文件核对固定dc7c2d68440cc030426054e19665b6f20a85290a导出清单257个唯一compiler源：长度、SHA256和Git blob均匹配。42个实际loaded compiler模块与固定源码一致。checked Core、仅替换selfhost_elf header的prepared source、目标ELF object与截取text image的摘要关系均匹配；目标无undefined symbols或external relocations。B1/B2/B3产物均复现toolchain锁定bootstrap字节。

这支持固定14函数研究kernel在上述有限执行上的资格，不能推出整个HIA语言/编译器已形式化验证，也不是全项目构建或Cargo native链接资格。

仍需原系统接线的边界：
1. ABI只带previous标志、相对h和数值状态，不含原Cell身份、绝对clock、τ历史或checkpoint来源；原owner必须绑定这些信息并保证whole-prefix解释。
2. G对应固定输入/时钟/初始化下的shadow log-τ响应；切换候选τ应重算对应前缀，不能把旧τ的S/G直接当新τ响应。
3. native拒绝v2/v3请求不等于已测试旧checkpoint文件拒绝；此切片没有checkpoint codec。
4. 204是源码可推导并随reply核对的逻辑轮数，不是硬件指令计数、NDU结算或收益证明。
5. 原Cell成本收据、原owner预算扣账、真实任务消费、retained selection、credit admission和生产部署仍未由本切片建立。

审查材料保存在 /tmp/hepta-logtau-native-review-d053-r1，报告、checker和完整readback结果均另有functions.store副本。本次未改任何kernel、runner、compiler或原执行记录。
