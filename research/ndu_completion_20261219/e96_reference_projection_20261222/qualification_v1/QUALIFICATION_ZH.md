# E96 有限资格：60个固定合成例（SOURCE ONLY）

本包只准备有限资格，不运行它，也不读取真实数据/梯度/NPZ/保存gzip。根需在完整源码发表、owner/runtime接线完成后单独授权。科学任务不可由资格结果自动串联。

## 固定例集与作用域

顺序固定为20个精确算术例、7个成本锚定例、6个保存旧dual/根聚合例、9个字值重放例、18个输入与展开例，共60项。机器计划 E96_QUALIFICATION_PLAN.json SHAb20c9265c750a21bb07b8aab6c7d8aeade9b1c4028c09fd58206fc0ea805a778，每项预先规定返回或特定异常类型/消息。不得看实际结果后删例、改期望或重放失败运行。

算术例包括次正规、正负零的有理意义、规范hex、约分、16384位输入/返回门，以及 F(1,2^16383)+F(1,3) 的派生分母越界。dyadic乘积/位移/指数边界另列。正负零的有理合并不适用于模型重放，后者必须比较字节。

两个正成本例都仅有合成的一行/10前缀：一个含h=±1常值端点，一个保存非精确和的两动作概率再正规化为1/3，核原锚点RN-even及精确dyadic交叉和。其余例故意改变anchor/prefix/range/scale或提前finish。它们不称完成真实512行成本扩展。

根聚合正例固定512个合成moment/96列，不执行AD。旧a0=e0、c=e0、旧MAC dual=1，弱LP值为0；新root列2、new c列1，投影正好1。该例核根聚合符号、MAC负号、旧64切片和“一个保存dual残差非零不证明增益”字段。合成旧文件不是声称可通过真实SHA输入准入，也不是实际三个seed的结果。负例改旧dual、三行、bias、对偶值或未完成状态。

字值例用合成元数据和数组只核Replay比较器：一个通过例，八个改moment一个字、旧gradient的+0/-0、leaf、hidden、bool/int tag、forward SHA、完整性和ID的拒绝例。合成调用记录不证明物理模型图有效；真实执行另强制原文件SHA、真实ReferenceLedger和15节点逐字复现。

IO例只写新资格根下17个fixture。故意修改I02这个新fixture一次，以反证首末文件身份门；不修改任何原始数据或科学产物。六次合成NPZ准入涵盖正常f64字、巨型shape分配前拒绝、header长度读前拒绝、object、重复成员、错误inventory。gzip覆盖完整EOF、多/少行、行与总raw cap、CRC和重复JSON键。I05在数据恰好16 B cap之后返回1 B额外EOF探针，必须独立记账并拒绝；I14确认cap=1失败也只返回1 B数据。I17先制造坏SHA主错，再让合成close函数实际关闭fd后抛错，确认原主错、关闭错、一次关闭与wall/CPU同时保留；结束即恢复原os.close。I18用内存流核首次失败后next/finish均禁止重读且不替换首错。

## 资源与费用

候选外层为180s、512MiB、CPU100%，资格工作150s；owner绝对收尾另限170s，完整新输出≤16MiB。Qualification的e96_io写cap必须明确缩小到4MiB；新fixture累计保留写预算2MiB，单fixture1MiB，只有I02允许一次计划内覆盖。物理文件留存，不删除失败fixture。

全实例累计核心方法调用上限：Fraction checks500000、dyadic operations100000、dyadic inputs5000、count_products32、anchor roundings attempted/returned各32。每个Arithmetic实例仍执行原16384位门。A16仅把一个计数器预置到cap来测试拒绝，Harness显式扣除该合成offset，不能把它报成两百万次实际输入。

失败位长例可在拒绝路径观察到16385位待检查对象；它不表示允许16385位结果进入科学计算。所有实例、计数差和预置offset完整保存。上述方法计数不覆盖fixture构造中的普通Fraction、Python、NumPy、ZIP/gzip或文件工作；整体wall/CPU和IO费用另记。

正常根聚合例声明301169次核心Fraction检查；两个完整一行成本例各44190次dyadic操作、970次dyadic输入。这些都是源码预期值，尚未实测。

## 接口与不被证明的事项

入口 `qualify_e96.execute(output, checkpoint)`。它要求隔离、未优化、little-endian、固定NumPy2.3.5，且Torch/model/reference_graph未被import。使用的核心/driver均按DEPENDENCIES.json引用冻结字节；输入模块明确来自driver_review_v2，原driver_review_v1不改。v2尚待Root发表的事实不伪造为已发表；实际owner准入必须另绑定完整正常ref回读。

输出逐项JSONL包含预期、实际返回/异常、注册工作差、耗时与辅助读取状态；RESULT明确未运行的后继case。只有60项全过、6次合成NPZ准入、17fixture/一次允许变更、费用与收尾全部满足才passed。真实H退出0、双EOF与持久终态仍须根读取。

通过这些有限例不会证明Torch导数正确、旧64一定能逐字复现、新32有改进方向、实际q+五门成立、泛化或全局NDU改善。真实E96仍只执行已有的“新增列+旧lambda投影”，不暗加Gamma/rank/LP/rho/Hessian任务。
