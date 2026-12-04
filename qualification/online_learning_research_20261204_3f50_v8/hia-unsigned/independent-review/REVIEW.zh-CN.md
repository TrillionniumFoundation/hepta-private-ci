# HIA unsigned Q24 行证明：独立数学与源码审查

## 结论

在作者显式限定的 d=64、Q=2²⁴、输入/权重/偏置绝对值≤8Q、完整且调用期间不变的输入域内，模2⁶⁴的无符号运算确实能精确给出原固定 `CellHeadV1::evaluate` 单行的向零截断结果。没有发现剩余数学或所读源码语义阻断。V1对 runtime 状态字的泛称已由 V2 精确分为 seed / successor；原V1、差异、ABI草案原版都保留。

这仅是 **有限域代数证明与既有一次有限 emulation 的独立静审**。本审没有执行作者脚本、HIA、Rust、模型或项目测试，也没有证明实际 HIA parser/lowering/runtime、当前 worker 全文件替换、执行权限、成本优势或生产接线。

## 1. 本次实际阅读与身份

完整读原稿12,564 B、V2正文12,747 B、两版ABI、7,061 B脚本、计划和原39,057 B结果。结果第一次工具展示被截断，随后另读所有16条完整紧凑记录（没有删去weights/features）及6条拒绝记录；未把截断展示算完整读。

固定 `cell_head.rs` 全366行重新读，SHA 2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd。其evaluate147–216、参数验证305–344、canonical编码257–302/347–362是本证明的原语义。另读保留shared_encoder的实际private batch、owner publication与validate_output范围；SHA ebefa03fcce093d371896445935a280ffe403d0ed0ed492fd42046f88508cc04。此保留版本与固定113391 head来自各自明确身份，未拼称当前worker或一个新的完整编译包。

SELF_HOSTING_SUPPORT.json SHA69202c3ecc52b0783cd3a73335c91d13adb50f1880390193e5278322c0e472ea 中实际abi/limits/support/claims/profile/target对象重新完整读。路径和文件摘要目录不能等价于取得或阅读其指向的编译器实现。全部12原件/副本SHA、size及正文Gitblob另列 READBACK.json。

## 2. 原Rust合同保留得当

- 参数构造先验证所有权重/bias的±8Q范围、形状和digest；批次字段私有，owner.encode_for_cells先validate_output再构造batch。特征幅度门真实位于validate_output，不能只依据类型名假定。
- 原evaluate先核encoder、generation、cell membership、width，然后每行计算bias·Q及全部乘积，用i128 checked加法累计，只对完整分子除Q一次。
- 每行转i64并立即做±8Q门，失败不会进入下一行。action各行之后还有value、uncertainty；最终uncertainty必须非负，再计算abstain和原摘要。
- 原head/action canonical编码是big-endian。本提案little-endian内核字是独立调用编码，不重命名原digest，不把head artifact原字节直接cast成新wire。

本提案不改变原1..4096宽度合同；未来只能显式选择64维新profile，其他宽度仍由原实现处理或明确拒绝该新profile。

## 3. 全域代数核验

对j≤64，单项|wᵢxᵢ|≤64Q²，bias项≤8Q²，故每个前缀

\[
|N_j|\le(8+64j)Q^2\le4104Q^2=2^{60}+2^{51}<2^{61}<2^{63}.
\]

这界也覆盖先累积最大同号项再抵消的顺序。原i128 checked乘加与i64最终转换在该域不会产生ArithmeticOverflow；超出±8Q输出界仍然可以发生，不能因此忽略原OutputRangeViolation。

设E是整数到模2⁶⁴的映射，wrap乘加是环同态。由A₀=E(b)·wrapQ，归纳Aⱼ=E(Nⱼ)，而不是近似浮点关系。编码负数的字本来接近2⁶⁴，故unsigned checked multiply/subtract会引入原i128不存在的错误，必须使用明确wrap操作。

|N|<2⁶³使模字唯一可按符号位恢复原整数。对高位为1的字，0−wrapA就是|N|；低位分支直接取A。对m=|N|执行非零常数Q的unsigned除法，再按原符号作0−wrapq，得到的i64解释恰是trunc₀(N/Q)。当N<0但|N|<Q，q=0仍编码零，不产生独立的负零。不能把unsigned neg.checked替代wrap subtraction，也不能直接对负数的模字除Q。

最大raw score为4104Q=68,853,694,464，远小于i64边界、却远大于原M。原结果中最大正负例及±(M+1)例都按caller gate拒绝，未把“算对”改成“准许使用”。

d511与d512界的比较也成立：511时(8+64·511)Q²<2⁶³，512时界超过2⁶³；作者仅据此限定单字唯一有符号代表的充分域，没有把更宽多字方法宣布不可能，也没有扩展本profile到511。

## 4. 编码、输入拒绝和未知执行

129个字的布局精确为bias1+weight64+feature64，共1,032 B；最后feature字的结尾为1,031。单个output8 B。对所有合法u64字，符号位/0−wrapword给出幅度，M+1、−M−1及i64最小值都不能通过。等于2⁶⁴的Python伪word只是pre-wire emulator门，不是实际8字节编码可以表示的输入；作者已明确。

脚本在唯一output赋值前检查extent和全部word幅度，所以六个已定义拒绝例的sentinel保持有源码依据。该一次有限记录没有额外证明错误output extent、真实alias、native partial store、崩溃或loader故障；本文不补运行，也不把其加入已执行case数量。

V2明确整个调用期间input不得并发修改，避免先检查合法幅度再读取不同数据的TOCTOU。该前提与原support.abi caller obligations一致。有效内存、私有不重叠allocation、生命周期和别名仍须实际HIA checker/runtime与caller保障，数值证明本身没有这些能力。

固定Rust head为纯进程内计算；新加载/机器调用会增加新的Unknown/fence。必须实际对账成功才发布head output；不明停止/丢ACK不能伪成ArithmeticOverflow或普通重试。输出门与可对账成功是两个独立要求，不能借row算术证明释放未停执行的租约。

## 5. 已关闭的V1文档精度项

V1表写“runtime高32位ABI status”，容易跨profile理解。实际support.abi分明写seed_return是u64高32位ABI状态/低32位Core值，successor_return是zero-extended Core u32。V2正文和ABI_V2已按实际对象区分，并保留新kernel实际decoding未验证。

本次独立重生V1→V2正文差异逐字相同；两处只有状态字限定与input全调用不变前提。ABI深层对象比较仅schema版本、新input immutability字段和runtime_abi_status文字不同，其余合同不变。PLAN/script/RESULT原hash保持。

## 6. HIA实际可复用与未证范围

support确实声明u64、borrowed readbuf/mutbuf、wrap加减乘、checked div/rem、unsigned comparison、select、loops；因此所需原语并非凭名称猜测。但其claims明确compiler correctness未形式证明、声明不等于execution evidence。本文没有实际Core source、grammar acceptance、generated image、loader或验证结果，不能把代数伪代码记成已编译程序。

f0三buffer形状是已观察支持范围；编译器自身“正数image byte count”和1MiBworkspace合同不是任意新数值kernel的return/内存合同。新kernel拟议0/1/2状态仍是提案，workspace最小extent尚未确定。它不需要把129个字冒充129个scalar参数，亦未宣称3buffer就自动满足所有资源/别名/机器ABI门。

数学单行工作为64乘积、64加法、bias缩放和一次除法，另有129字校验、打包、调用、边界检查等。r≤18时逐行1,032r与融合512+520r的字节比较正确，r18为18,576/9,872 B；不含头、绑定、alignment或任何机器测时。融合必须在进入下一行前保留本行门；参数字节更少不保证机器调用或总训练更快。

## 7. 原有限记录及本审限制

原PLAN冻结16合法行、6拒绝输入；RESULT名序逐项匹配，引用PLAN/script摘要相同。原结果记录0.0015068559951032512秒；本审不重跑它，不借记录时间证明HIA速度、编译时间、训练收益或强制外层timeout。读到的结果覆盖16条具体记录；覆盖整个数值域的依据是上面的整数证明，不是有限case枚举。

旧81db/ad69 UNKNOWN原样保留，没有新工具执行取代。最终结论为数学和有限源码范围可接受、V1精度修正已关闭；实际编译、refinement、caller权限/生命周期及完整成本仍OPEN。
