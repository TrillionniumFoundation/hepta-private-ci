# English384 common-clock / joint-fit 后继独立源码审阅

## 结论与范围

对最终 INDEX f44d4f337d67d60df303bd69b281f68073bdac78 固定的新增/适配科学调用链、入口、材料化器和两大模板，本次限定独立静读未发现新的确定正常路径阻断。不要求改动冻结候选，不新增测试或采用门。这不是 Python 编译、拟合、数值 epoch、质量改善或生产准入通过；所有新 actual 仍为 null。

本 reviewer 未执行候选、Python import/compile、拟合、模型、旧资格、H、宿主命令或普通 ref 写入，未读取新 FIT/CAL/TEST 数据。四个 Root 授权只读窗口共取回 10 个 immutable 对象、3,958,638 B。之后只在缓存做哈希、字面差分和静态算式核对。未来材料化的 23 个 compile-only 不计作本 reviewer 已执行。

最终 53 payload / 4,985,501 B 全部原文通过 INDEX 与 bundle 接合，逐件 bytes/SHA256/Git blob 相同。native 是36文件 /692,230 B /23 Python；旧口头35/22/43已过期。作者 MF 身份来自已读 INDEX，本次未单独GET其全文；Root已独立接收。文件库存与完整语义阅读分开。

全文读全部12个新增/适配Python（164,533 B）及404行materializer（18,836 B）：graph、DP、jointfit、inputs、readout、policy、witness、pipeline、entry、start和两原字引入纯核。继承侧全文读 math、fit、head_export、critic_conditioned、critic_certificates、recursive_runtime、minilm_epoch、bootstrap；english_pair_reference 本次读1–169行，覆盖完整 critic_fit/typed 导出函数，不扩成其余旧CAL/TEST执行器全文已审。先前另全文读父refit及纯核证明/实现说明。其它继承运行库保持身份/调用接合范围。

已读父bundle：020ce5fdda6ce80ba0d90fb8d392dc1365eabe96（69,145 B）、8aa7ccbcad62305cca2b923a907fe2733ee5ff0c（669,753 B）。Root给定旧纯核actual55417ded8b189e75d6d2aab04dcf3182b26fad1b的129/889不作为新caller/fit实际资格；本 reviewer没有重跑或另取其结果。

## 1. 可见信息、状态与完整时钟

graph.py43–114、131–153：I0仅两prefix文本+side。ID/split/receipt、full/continuation、未返packet与标签留在离线潜在数据/审计域。相同公开文本必须有相同保存特征，相同特征必须有相同task score；根按L、R顺序记实际保存packet的返回。节点按完整公开事件、程序状态和当前query条件化，不按私有ID细分。

true_P逐样本核为同一个公开history函数且初始零；actor仍只取付费P服务后的P_hat。这是新注册的有限状态揭示profile，未执行旧P estimator。query_input限定t=3|history|、旧query数=|history|、paid/completed/held均0及P_hat一致，故800维输入只用于原可达查询边界。完整历史oracle可能更细；readout101–124保留相同800+mask桶的有限表示缺陷下界。

DP100–160显式将两次prefix各一单位、P0持有的backup接回postprefix9，完整Episode最长11。先在I0+L返回下接R，再在I0接L，最后混合初始I0；不把postprefix平均增益冒作Episode增益。11是截止上界，不给提前完成免费补时。

两prefix已计初始encoder used=2，terminal G只收一次。五维limit=(4,2,24,12,2)，query=(0,0,8,4,0)；沿原reserve/start/return/commit，head启动先paid，成功才completed。EmitPair两head之间无新控制，但部分输出保留。当前graph只注册nominal成功law，生产失败率/物理时间仍未知。

10个固定history×emit/abstain对照均输入前预承诺；主fixed_LR_emit没有免费逐样本选路。候选root action0始终保留已付query及一单位额外时长。廉价LR完整6单位、charged LR7、最深自适应11；policy100–130在postprefix及Episode分别比较完整值与两风险，未退还router成本。

## 2. 教师、缩放与同law

服务算子是held P下F_E(E[V_child|公开cell])，而非E[F_E(V_child)]。F_E(y)=4Ey/[4+(1−E)y]在[-4,0]内单调且分母正；沿原48项Taylor+尾界与Q96向外舍入。全部child multiplicity来自同一uniform FIT64 law，不在节点换最坏分布。

oracle仅求合法有限目录scalar utility最大值包围，不求风险约束最优。固定策略风险另按普通条件概率递推，绝不乘效用secant。320行/896合法槽完整。

pipeline69–114传未缩放Q中点给原critic_fit；逐项核中点、另存Q/64，并逐F64位核原X/Y/M。原critic_fit138行只除64一次，唯一fit_kernel=joined_fit注入，不先跑另一fitter。teacher半宽与F64转换误差单列。inputs固定270件、64 FIT outcome、256 packet；标签不进actor。旧RESULT只whole hash不解析CAL/TEST，不抹去历史曝光或制造新IID结论。

## 3. 四列联合下降门与实际读出

κ=1/4、320行、ridge1/1024、bias不罚。合法B_i=I−(3/4)11ᵀ/k_i，常数方向特征值1/4，对比方向1。jointfit130–146从同一旧W/B算全部四列残差/梯度。单dyadic eta只由固定design的有效joint L选定；norm-sum/Gershgorin取小值仍有效，没有把Hessian trace误用为该界。

父product约束为两个384维L2球、32维L1球及bias盒，保留65535/65536内缩。当前继承L1是阈值/KKT欧氏投影后内向舍入，不应混同更早径向L1缩放。实际rounded projection未宣称理想实数投影或套理想PGD收敛率。

jointfit165–180先存本轮candidate，精确核全四列可行和同一个实际dyadic F_new≤F_old，再一次性提交。失败保留旧全四列和candidate，不回退步长、不重试、不只提交通过列。静态计数：200更新、400dense products、409600000逻辑乘项、201whole objectives、180096合法dots、144256896 exact affine products、643200 ridge squares、2400block/640000coordinates、800bias、200可行核。

原critic_fit的8MASTER/HEAD/EXPORT保持，typed value_q24与实际model系数相等。pipeline32–45在保存CRITIC_Q24前绑定新profile/root-child动作表和component0含义，129–131核保存pin等于实际model。历史emit文件名不会把root动作误称免费Emit。

read_scores真实调用原整数实现320行：2560head、3932160projection multiplies、40960control multiplies、1280score words；另1025280仿射诊断项。相同cell同分数/动作，唯一最大否则弃答不变。未clip仿射、clip差、量化差、teacher interval及误差分开；没有从正则方程或目标下降推科学收益。

64条nominal replay只消费上述实际Q32行并逐状态对齐graph，阶段内不再算critic，但每次名义query仍收费。actual encoder/task/P调用为0，缓存回放不冒新live MiniLM/Cell。新训练、导出、整数读出是实际离线计算，名义服务价格不替代这些工作计数。

## 4. 风险质量与regret witness

witness23–85、86–207只消费同一graph/teacher/candidate/policy，无额外teacher/fit/rollout。choice沿已固定动作传风险，service两integer error mass按支持相加。terminal明确是隐藏标签零时assessment的条件均值，不是每个隐藏world上的终端资本上界；不能附加一个未实现的路径级资本可行性主张。

choice局部regret使用teacher所选child的真实区间差，不用critic score gap替换。service在两个conditional mean间用Riccati正secant，负value的分母端点方向与正regret运输一致。递推包围和direct差取交，非空不冒exact value equality。相同dyadic导数上界用于forward/backward求和且exact Fraction核同。

EP11显式接回两prefix cell。root风险只比cheap总质量，不新增逐cell须优于cheap的门。最多960 reachable nodes、704额外exp/33792Taylor项单列；不扩200训练或64回放。此witness不声称风险约束最优、统计风险上界或总体泛化。

## 5. 入口、44输出与失败

start先完整source_snapshot36件再import新entry；entry接原H/MF、270件表、原binding和已接受Fraction三原件，再沿不变MiniLmEpoch做当前全preflight及modules/maps首末。只把旧源policy roots换成本次SOURCE，不能继承旧inode为新actual。

AUTH只允许approved/publication/freeze/expires四槽。600秒余量仅在启动check_authority；收尾是AUTH原字+metadata相等，不是再次600秒门。WORK/FINAL/H=540/580/600。Fraction/BLAS/syscall内层没有逐次硬实时保证；外H中断只承认此前落盘前缀。

39科学输出（含witness）+EPOCH_BEFORE/SCIENCE_STATE/EPOCH_OBSERVATIONS/RESULT/MF=44。entry254–264核43 MF members与44 CREATED，输出集合与contract/budget/INDEX一致。输出create-only、全写/fsync/读回/最终核；first与late错误保留。RESULT之后仍可能失败，须联核最终H0、完整stdout/双EOF、MF和原件。负质量不会因技术H0被置true。

## 6. 材料化与精确资源边界

新materializer全SHA接原746963B bundle，核36源与35member freeze，23Py在首次mkdir前compile-only，不exec。三旧Fraction sidecars共594228B首末全字节/metadata不变；36源+AUTH+三copy=40文件双读，receipt另双读。只新root/source/transport，run不预建，不覆盖/删除旧件。

两模板已全文核：CONFIG3cc2399666fe312783ac1df3110c97244606cbd6/842688B，REQUEST52527eee1a655aa5c0c1255b36aab54cfbeed0cf/1035554B。stdin等于CONFIG原字、bundle等于SOURCE_BUNDLE原字、args[4]等于materializer源码、AUTH对象等于冻结模板。实际Root填槽后须重算真实stdin SHA/大小；当前距1MiB余205888B，不拿外层JSON大小替代stdin计量。

独立核source+sidecars+AUTH cap16384+receipt cap65536的最大写为1368378B<2097152B。含最大stdin、旧sidecar首末、40文件两遍、receipt两遍的返回字节上界4973788B。请求字节独立受8MiB门，短读/EOF不免费；正常opens133、fsync45，低于256/128；读写各1024calls硬门，最多4自有FD。H120/WORK90/FINAL110、256MiB仅是未来限额，不是已证明足够。

材料化初/末free分别2418016256/2415919104B，只是观察非reservation。科学仍重核2GiB floor+256MiB初始headroom、3GiB memory及独立ReaderBook门。应用IO不覆盖第三方import/BLAS全部隐含系统活动，该边界保持。

## 7. 精确差分及未完成事项

按原父bundle独立重构20目标30hunk +3033/−1513，正反逐字同；20继承件不变。materializer纯新增一hunk +404/−0也正反精确。36map/35freeze、AUTH/BUDGET/PLAN、44输出集均接合。23Py仅做纯文本括号/字符串扫描，未做正式Python parser或编译，不能称语法资格。

当前无新H/epoch/teacher/fit/typed权重/比较结果。无需为本审阅改冻结源或扩测试；实际是否完成、质量正负、资源是否足够仍按原合同由Root判断。没有宣称生产采用、跨域表现、HIA性能或全模态完成。

## 关键文件定位

- graph 52d845141a22192ea9bff7076f713e59412db27e；DP4621a59ab02de766dc6db5f2990f86efb4a06fbf；jointfit47aa5d0f1b6996b22c28e0c1b0b132459c6ef6af。
- pipeline5f6331449bee1bcf6eef3c0b979050cd0347cbe5；readoute30217291ad8ce878938b6bb88a4bad6d235c979；policya469b42a5dfb7d1e4771ffd857f19177ece39f69；witness166c6b9d00df5a4be8fcca6cf3f3e6c31b213da7。
- entry60f25cda3cb71c64b544d5bb7ef6592d3e3a9271；start10f993d51ea388add1d54995d0fab39e9c004a2e；materializerfca81763ebb1b154a764309820b26c89f2d9cd22。
- SOURCE_DELTA9d33a0d6c02c4ee6b7c33441a2385f40588afd25；REVIEW_BUNDLE434146d277f608f560193d239c66c2b6f1ca2114。

完整bytes/SHA、范围与静态复算见本报告READS.json/AUDIT.json。
