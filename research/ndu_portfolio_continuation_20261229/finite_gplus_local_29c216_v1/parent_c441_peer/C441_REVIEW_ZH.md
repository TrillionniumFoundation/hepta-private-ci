# G+ 有限控制 c441 完整源码审阅

## 结论和唯一版本

**ADMIT_CONDITIONAL_SOURCE_ONLY；must_fix=[]。** 本结论绑定八张固定小图的完整源码，不是实际运行通过。c441 只接 github_actions；新的 root_local_process 必须另审身份与来源差分，不能重命名旧观察。

MF：2,844 B / c441e97763319a5f62a80599ae31aefdbd5f7e961c33b0f2498ec8a250accb7e，Git c7c950b5d78e30f105298905f418642f23f9d12d。作者 HANDOFF：29c40fdf20719a24f9d36a62416b9ff58b21c31a。ZIP：194,409 B / 611d0bc3a1cce2e95c37539198b352c93b4684ff8f0d4b37e3fa3ed8a16a9b92，21成员、20payload，展开192,145B。

全文读过全部12活跃模块：四个 as2/asr 父核、gplus_kernel、verify_gplus、case_input、finite_control、verify_control、bounded_runtime、RUN_FINITE、READ_SAVED，共94,973B。另完整读最终INPUT、16项MUTATIONS、两证明、README、执行合同、source delta/readset/MF/HANDOFF。没有运行Python、AST、import、数学函数、本地命令、H、CI或模型。只有Git读取、字符串/JSON/字节/SHA/CRC核验及immutable保存。

ZIP独立核验包括完整base64/整档SHA、全部local/central关系、STORED、0或UTF8 2048 flags、成员CRC/SHA、每件与Git完整原文相同、MF全件、连续extent及唯一EOCD到EOF，共218项元数据关系。计数不是语义证明。

四父模块原文与8c433/4a345所列原member pin一致。本轮不重新准入历史20例actual，也没有把作者READSET的历史whole-archive声明当成本轮重取事实。父原实际、564节点、真实encoder和共享actor训练均不在结论内。

## 点核和独立区间核

完整原p/v/h/beta严格精确准入。p0坐标保留映射，正坐标按原次序压缩且不重归一；零概率坐标的q固定为零，不能q/p。beta0强制完整正支撑、直接均值、无tau/根。正beta下消去tau后的严格凸目标与完整最低值并列组前缀相符；活动严格、非活动弱等号保留。

P/m/C/r/M/H/Z公式一致，C是未除P的中心二阶和。M<=0前缀拒绝，不求负根。reader独立按pairwise C和完整原坐标核前缀，不导入as2。selected摘要必须等于已核前缀，不能用自报常数授权自己。

Q96 reader只核非负栅格、端点平方、精确塌缩或相邻严格夹逼；不isqrt、不二分。值区间m+h beta−sqrt(Z)按反序端点生成，每个点宽<=一tick。区间核的两端可有不同支持；G+全域单调保证夹逼，不要求signed支持在整盒合法。p/boxes/h/beta/row_id全部接回实际原动作和同表child。

## 有限图、own值和费用

共享case_input只做输入/schema/图秩/资源/clock，不计算风险或Bellman。每child严格降n/k秩；Flow减n并增clock，Reset减fuel且保持n/clock。零概率原子也核child合法性；重复child不同post_fee保留各原子。Stop有units门；terminal Reset保留。

producer每张表独立memo。OWN_POLICY中全部action deviation使用本表自己的children，不偷用optimal children。reader独立按秩从同表先验核过的children重建完整动作操作数、分解和区间。

Stop=quality−fee，不折扣；Reset=child−一次fee，也不折扣；Flow=−pre_fee+gamma G+(p,child−post_fee)，随机post_fee在风险内，pre在gamma外。每请求setup从根值扣一次后按固定外部mu加权，不在递归或两端重复扣。

OPTIMAL.chosen_action只是first-max-lower提示，不是精确argmax或该提示策略的own值。可实现lower来自81张完整策略之一的own初值；optimal递推提供upper。枚举/Bellman区间相交只是必要关系，充分性来自此前完整方程、风险区间和无遗漏策略全集。

有限DAG上真实逐状态argmax的同一表同时达到所有状态最优，所以固定mu目标也被这类完整表取得。max-own-lower选择的gap上界为optimal.upper−selected_own.lower；<=1/1000才记TOLERANCE_MET，否则BUDGET_HOLD。该结论不扩张为神经参数或压缩特征可表示性。

## 最终输入、精确关系与16负例

最终INPUT只有七个JSON叶变化，组成四项指定修订：own_vs_optimal中S.Stop fee=1/32、units=1；request0.setup=1/64，request1.setup=1/32。其它对象不变，41/60/81结构数不变。case_input只换输入pin；gplus_kernel只增budget精确类型门。旧输入与初读报告各保原身份。

修订后R:Flow/A:Stop的R=-37/80，optimal R=-9/80；S.Stop=-9/32；扣各请求setup后，前者own初值-253/640、最优初值-141/640，gap=7/40。terminal_reset根值为-5/16且不乘gamma。支持阈值例M=16/9、H=1/4、tau=8/3，高值恰为非活动弱等号；G+=-7/12，其sqrt(Z)=2/3不是Q96格点，不应强求根区间塌缩。noop的正差来自负效用折扣，不是质量改善。以上是纸面有理关系，未调用程序。

静态结构：8图/41状态/60动作/81完整策略/89表/682表节点/1049表动作；225 interval、450 point（198 beta0）、252根。是源码计数，不是实测时间或训练次数。

16负例全部保完整原输入、登记路径、base pin和完整mutated对象。producer只创建并标CREATED_NOT_VERIFIED；reader另重建唯一变异，核非no-op、无隐藏编辑，且只捕获特定Rejected，不把普通异常当负例成功。

|项|独立核到的拒绝谓词|
|---|---|
|N01 p篡改|ORIGINAL_OPERANDS|
|N02 p0映射遗漏|ZERO_MAPPING|
|N03 前缀全集遗漏|PREFIX_INVENTORY|
|N04 选择索引越界|INTEGER|
|N05 selected C篡改|SELECTED_JOIN|
|N06 根upper改零|Q96_GRID|
|N07 inactive等号改严格|PREFIX_COMPLETE_RELATIONS|
|N08 点值篡改|OPTIMUM_VALUE|
|N09 原child box改写|INTERVAL_INPUT_JOIN|
|N10 同child不同post费合并|INTERVAL_INPUT_JOIN|
|N11 own child偷换optimal|INTERVAL_INPUT_JOIN|
|N12 Reset错误折扣|EXACT_JOIN|
|N13 Reset重复扣费|EXACT_JOIN|
|N14 policy全集遗漏|POLICY_INVENTORY|
|N15 固定mu初值改写|EXACT_JOIN|
|N16 假成功标签|EXACT_JOIN|

这些按原检查顺序静核；各件实际拒绝码/路径与正例状态仍待执行，不预填通过。

## 生命周期、完整来源和资源

Runtime独占创建输出目录，文件O_EXCL/NOFOLLOW、完整写入fsync后整读。source精确namespace、MF原字、每件源SHA/token前后相同，完整source_originals保留。关键数学比较type-aware，JSON拒float/非有限常量/重复key。没有借通过子集或删除错误文件冒作全目录成功。

reader逐件核producer完整namespace、全部正文pin、总字节、原REQUEST/root review、PROCESS/RESULT/manifest/receipt、原input与registry、source前后及当前准入源。只接受完整成功库存，不能混入失败prefix。末尾再次全读同一正文/EOF/SHA/token及目录token，输出PRODUCER_READBACK。stdout完整解析为receipt；stderr完整为空。源与数学对象不靠摘要替代。

外部执行的信任边界是root实际批准的review。c441只接受github_actions、对应operation_key、exit0、complete/durable及具名原件pins；代码不凭空访问CI服务来证明这些记录。未给任何模板填true。source/输入原文被保全，但历史actual不继承。

producer导入as2核；reader导入asr核，不导入producer、不重新构根。共享case_input与bounded_runtime属于输入/控制路径，另共同使用Fraction及Python标准库，因此不称零共享实现。

每进程work120s、close<=60s、absolute180s；CPU90/120s，AS256MiB、一CPU、nice>=15、FSIZE4MiB、NOFILE64。每完整artifact<=3MiB，累计检查80MiB/128件，外层合同210s/512MiB。完整JSON预计大小和中间内存只是静态估计，不是完成保证。8192-bit约分有理数/32768-bit根中间数上限可合法拒绝，不能因此截短图/前缀/负例。失败保已写原件和可能partial，外部应完整收回。

work信号先begin_close再raise；普通失败同样先close再保全。close状态取min(start+180,entry+60,已发布截止)，重复调用不延长。初始化失败有立即hard alarm保护错误报告。hard close可没有最终receipt；这种prefix不能作为成功。文件fsync/重读不构成任意掉电文件系统持久性定理，实际仍需root完整退出/日志/回收。

## 条件和下一步

本报告不证明资源设置已成功、两进程已exit0、所有负例已拒绝、serialization/内存足够或最终whole实际入账。源级结论不覆盖根新本机profile；须保存新身份/完整精确diff并另核。root实际执行必须先producer再据真实原件建立fresh reader review，完整收两阶段。没有把失败或HOLD改成训练下降/成功。

所有source-only flags/actual保持作者原值。must_fix=[]，后继本机身份待独立delta。此前旧输入初读报告保持原字，其费用范围由本报告明确补足。
