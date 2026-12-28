# 全94真实接线与有限保全范围

这是独立新 source-only 实现，含实际计算入口、绑定生成器与完整 saved-only 读回源码；尚无本profile的执行准入或实际结果。预定支持/步长不因旧B或三臂未来结果而变，旧包不改。

## 1. 已实现的计算接口

`ascii94_load.run(parent_root,source_sha,terminal_source_sha,binding,store,client_slot,emit_file,bank=...)` 复用原58-array读取、两份实际F saved-reader、原费用和已资格Rust worker。parent必须是B R1完整MF0610c433；公共输入/whole checkpoint/two F/worker/三旧export仍需独立outer先完整准入。Bank须在任何main capture前附到同一个Store。

`ascii94_experiment.run` 已接真实双N2：每端点两次原 `gc_forward.generate_row`；18真实node分别生成94族；全批封存后新target consumer释放原三export；94硬表进入原 `gc_objective.evaluate`；before同一live tape经原 `gc_reverse.consume` 一次消费；原 `bias_proposal.propose` 仅改94首槽bias、固定1/16/原盒；after完整重生。没有reset live tape、拼独立图冒充接通或伪造native handle。

实际before/after逐字核四模态state/raw/output、physical400/cache/budget/time、routing/event/ψ/fee、非训练词和窗口外文本。强制输出比较使用完整lane原字的SHA/字节数映射，原payload并未丢弃。末尾是同定义J严格改善和精确梯度词内积门；四H完整报告，没有新增floor。

## 2. 新返回与原返回分清

每node原whole-compose一次（ASCII33），其余93字符逐一运行原text serialize/decode/visible。numeric payload/decoded/visible来自同node原anchor。新bundle mapping保存自己的实际text返回与四payload pin，明确引用numeric原件，不将整个numeric graph重复94遍。

先生成十八node全部1692文本+54numeric payload再释放目标。每node原whole-reward一次，内部4个decode/visible/quality照算；其它93项来自新精确DP核。原Fraction硬返回、完整两DP表、94距离/质量和94joint都保留，不伪造93次旧reward。

原gc_cells/_ce没有2或64类上限，二维shape/finite/support门适用94。原Recorder却硬限制4096调用，不能直接建立端点5418调用实例。新 `ascii94_ledgers` 按节点生成292、评分9，分别max_calls512/16，未改原Recorder。

## 3. 节点lane与原单图门

Bank用1个main Store、36生成Store、36评分Store。一个node lane完成完整typed/word/alias读回后关闭，才开始下一个；仍采用原Store的2MiB nodes、32MiB pool、8parts、dense/alias和MAX_ENTRIES16384门。

生成lane硬限1024 captures；成功路径before687、after684，差3为支持只在before选择；包含原fixed64-page最终ACK。评分lane硬限128，成功路径25 captures。实际返回计数由原INDEX核，双端点节点lane成功路径共25578普通captures。每lane完整dense catalog≤256、stencil=0是运行时检查，不是从旧零alias样本推定。

生成lane最多1280 reports、20页，36个最多720页。main原entry门16384，加512 dense/16 stencil完整catalog门，readback至多16912 reports、265页；两端点最多530页。合计最多1250页；每页原R1形状门≤1MiB节点文本，descriptor/comparison各≤64KiB，故页文本≤1250MiB、两种文件≤156.25MiB，均计入真实总配额。

评分lane不制造pre-target标签；原Store.close完整返回和INDEX保留。生成lane复用R1发布器的历史label，但以自己的lane/run/index明确区分，不能冒充旧B主图回执。main最后pre-target ACK只在18生成lane和main前缀都完整后产生。独立图的原alias逐capture保留，跨lane另以明确来源引用连接；不声称保存了原合同从未定义的跨capture Python对象地址。

## 4. 配额、live对象与实际工作分账

原Store每次返回先完整编码、写入、fsync、原字读回，再给ACK；此稿没有批量弱化耐久语义。Bank额外在原写入之前作全局保守预留，失败预留不退还。main≤3GiB；36生成lane各≤512MiB；36评分lane各≤64MiB。因此这些Store的写入总上界为23.25GiB，而不是以预期压缩率推算。72个完整CLOSE返回各≤8MiB，合≤0.5625GiB；已实现的Bank总门为24GiB、原始唯一blob总门23GiB、文件数200000。

定长分页文件也走原Store写入及这些总门，不在配额外另加。每次完整readback仍可能失败：原tuple/alias/node/pool/parts/shape门全部保留，不能以局部上界反推任何输入一定通过。尤其最终汇总原图仍受2MiB限制；如它在真实数据下超限，须保留失败并另版处理，不允许执行时自动丢字段或增大门。

每个节点结束后删除Store实例的包装闭包，解除绑定方法引用环；未来节点的Recorder不再持有旧Store。主GC图、当前endpoint全部原family/score返回以及before的比较投影仍在内存，不伪称只需一个payload的内存。AS=3GiB是本outer的硬拒绝界，当前没有从Python容器上界证明必然低于此值，也没有实测RSS。

本outer实际实施的保守归档门是25GiB：最多200768个固定相对路径文件、每路径UTF8≤1024bytes、STORED ZIP、单成员头/中央目录/ZIP64附加合并留256bytes，再计两份路径文字，总额外开销<442MiB；在Bank≤24GiB和run metadata≤128MiB之上仍低于25GiB。最终文件全集/路径/尺寸门由 run_ascii94_once 实施；源码实现不等于已经产生归档。

草拟独立normal资源为work14400s、close3600s、absolute18000s、outer18300s，CPU soft/hard7200/7800s、AS3GiB、可用磁盘≥64GiB。它们不是已选host的准入，root尚未批准或实测；不能搬入public600 profile。关闭期限应为 `min(entry+18000, work_end+3600)`，超时handler先武装不可捕获硬截止再异常展开，最后flush之后直接退出，不能重新获得完整close额度。

CPU、墙时、记录I/O必须分别报告。新增精确DP每node内格≤3906、94候选对角项≤5922，不能用这些算术数预测数千次完整保全的墙时。原GC/native/全11块反向仍按原次数执行，未因只更新94bias就声称其余计算不存在。原固定路径tariff与实际离线枚举资源账分开，law selector规范增量价预声明为0，不代表硬件成本0或部署采样已经实现。

## 5. 固定有限接线资格的实际范围

本函数层只有一个预定两端点实验，0 FD、0额外搜索、1个1/16 bias提案，即使proposal精确词内积非正也完整保留after。它不复跑A的六组有理资格，也不复跑GC/active/native旧大矩阵。

另一个可独立执行的后验数学计算由 `ascii94_tail_bounds.py` 提供：同owner的18节点1692logit词、90张完整94payoff表、8个固定C0记录，固定192bit/16阶/10次平方；完整词与所有中间整数随返回。该计算不属于原模型实验的“免费metadata”，未来若运行须自己的声明、实际次数和保全。它既不调用libm，也不证明旧F64 CE的舍入误差；统一误差传播只对明确的word-real定义成立。

## 6. 完整执行与保存读回出口

`run_ascii94_once.py` 是唯一科学入口：完整源/父源/实际F与worker/current环境准入，创建main+Bank，再执行两端点；超时先武装唯一绝对关闭deadline，完整失败active-lane记录与main原INDEX各自保存，最后STORED全档逐成员SHA/CRC/EOF。到硬截止不可捕获退出，只保证既有durable前缀，不能承诺失败后仍有完整ZIP或receipt。root仍须自己审核来源与现场资源。

`executor/make_request.py` 只做 prepare/finalize。prepare从真实58b6输入绑定和独立当前环境生成全false/null root-review模板；finalize必须消费根真实审阅及完整证据，才生成一次NORMAL_REQUEST，永不启动H。`executor/install_source.py` 只接小包，逐字验证外置607-member B R1依赖前后不变，创建全新源码目录，做AST/compile；不导入候选。包内不重复复制607文件。

`ascii94_proposal.py` 完整保留原 bias_proposal 返回，再建立本full94族明确描述。原two-output/144字面量保留为历史原返回事实，不作为新1692-bundle/6768-reference端点准入；新生成与接受使用本族seal与定义。

为避免把所有full94比较对象塞进一个2MiB图，invariance按36个完整实际节点分别保全，四行索引只保存九个原ACK。原数组/94payload映射/94质量没有丢弃；比较函数仍逐项比较真实完整值。跨capture仅声明原ACK关系，不伪称存在一个未经保全的全局Python别名图。

`verify_ascii94_saved.py` 是独立有界saved-only入口。它先核producer实际成功normal、原完整archive/磁盘全集，逐一审main与72个Store的全部CAS/typed/alias/页文件和原完整CLOSE，再连接94文本返回→真实anchor→新完整整数DP表→同一GC/native→唯一提案→after→接受。每个Store保持原2MiB/32MiB单图门；不重跑codec、CE、模型或VJP。该reader不接纳failed producer；故失败前缀必须如实保留，不能用success-only门给其伪造完整通过。

节点原Recorder严格有完整请求/返回和原work ledger；主图沿B R1已定义16LINEARIZE/8VJP/26命令和94CE接线。文件编号按实际descriptor核，不从排序后的INDEX键猜stencil插入顺序。保存字读回会核新精确DP的每个整数关系，这是明示的新saved-arithmetic工作，不是旧评分器重放或纯无成本metadata。

当前状态以HANDOFF/最终MF为准：本包只能取得source-only同行与根审，所有future normal/结果仍空。旧B R1、三共享W臂、58b6、十R和理论snapshot原字不变。
