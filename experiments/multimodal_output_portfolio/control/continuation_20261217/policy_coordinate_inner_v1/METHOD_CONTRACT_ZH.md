# 固定生成器 policy-only 坐标内层 V1（准备态）
1. 独立新方法/新任务；不重放 V2 四臂训练，不修改旧九源、旧 B、旧结果。H 放置/启动仍由 ROOT 完成。
2. 唯一生成器：V2 job 1a28e81903b-774e-8b86 已提交 joint_gated proposal_01；完整 checkpoint 3,308,492 B/SHA dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e。layout/首轮 decision/manifest/verification 用真实原字 pin。
3. 模型9c47234440eebd7d399b041f74fb47a5571bd6a1，树a7a224d1490d709f61f760cd1213bbcb05403793，区间e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40。旧五源完整读/hash；只装入区间定义，旧模型/tree/codec/worker 不导入或执行。
4. 新 source 1aa2b4939347819ecc38388c1aa908db726eac60，789行/44980B，SHA 0516c49a0599ae53d33442fb491e193bf96480d8f2a61e26bc3328eb80f7fbf8。INPUT 9c0c46dbc6056d72dbe0e757432e3fc2bafcf2da，6784B/SHA 8f44240d689babf911bb7cd942dfbfc22b73a43211b2aa9f82c35cf332765fa9。正常 argv 同时绑定两SHA与stdin原字。
5. 训练固定8个原 train context，evaluation固定原8个eval；无重划分/新采样/ID特征。checkpoint及完整stage命名详INPUT，所有实际结果尚null。
6. 读取 round_01/actual 八树的72个 state_f32_hex；它们是原 policy 的公开h，actor输入严格 h16＋remaining两项＋mask4。ID/sign/path仅用于规范树索引，不送NN。
7. 新 Policy只持115个policy_w/b词。原 TF.linear→1.5*tanh→softmax、tensor_words、legal_actions、integer_policy、strict_batch、improvement定义逐字复用。无initial/head/advance/encoder/emit/decode/optimizer/RNG调用。
8. 扫描前每个训练baseline节点必须重放原CPU/F32 policy_f32_hex、normalized rational probabilities和integer_counts全同；同保存history摘要还须绑定相同h/menu/p/counts。摘要不是完整public-history原文/oracle证明。
9. 原完整827123 F32词须finite且abs≤4，layout全同。唯一可改字节[57088,57548)，115词；当前W110及bias5均非零。
10. 固定顺序：115原词→steps 1/64,1/16,1/4,1→minus/plus，共920；每项相对同baseline独立生成，不坐标爬山。Torch F32加法的实际old/new words都保存，不把要求步长冒称精确实数差。
11. 每候选恰一policy词变，其余114词不变；越[-4,4]拒绝，不clamp。最终全checkpoint再证全部非policy字节同原，保115词完整diff。
12. 40个仅bias更新来自同一扫描子集，无新搜索。它保留非零W，仍状态相关；不能称constant/static/no-feedback。旧static_gated同时改变generator，不能作本消融。
13. 两incumbent初始baseline。仅L_new−U_inc>2^-32更新；相等/重叠/未达严格余量保留原序。best_all_policy/best_bias_update是该声明规则结果，不声称真实值全候选最优、共享类全局最优或重叠等价。
14. 全920完成后，两最终选择都直接对baseline再过原严格门。没认证改善则保baseline。all若是bias，仅说明本扫描未找到输入权重修改超过该bias更新，不能说状态依赖无益。
15. 菜单从requested、保存payload完成状态、remaining重建；STOP仅请求全完成。F32 p转exact Fraction，原合法菜单Hamilton16法则不变；每legal≥1、illegal0、总16。
16. 完整9node/73leaf/76payload保留：rootSTOP=64k4；first(a,s)STOP=2ka·l4；depth2=ka·lb；每树1024、八树8192。未选/失败/zero-count叶不删；原区间本身只省零质量原子。
17. 原payload质量、叶joint quality、fee、FAIL=-1、Q32 round的有理数据一致性被核；不重评分未全存媒体payload。payloads_fully_saved=false保留。
18. 固定generator保证逐叶内容/四质量/fee/reward与均匀584路径μ不变。policy加权四质量/fee/net reward/failure mass可能改变，train/eval分列，不能称所有部署质量不变。
19. 这是独立finite NDU内层，不是原CE∧strict-positive-B通过；μ四增量均0，strict_positive_B_passed=false。无部署或自然总体保证。
20. legal count全正使本次规范support固定。缓存只含同η=1、同center、原各叶Q32的e51指数端点；新exact整数counts加权，再原log包络，宽度仍≤2^-100。
21. 同规范law排序/atoms顺序，完整584counts相同可复用interval；每候选实际p words仍保存。train/eval baseline与原interval_input/interval.json必须全字/全字段同。
22. train baseline及all/bias、eval baseline及all/bias共6次原strict_batch/core.enclose核全部7个缓存字段（identity/center/max/partition/CE）与原reference相等，非原report所有metadata/work字段；不以静态估计代实际通过。
23. 每记录含index/词/步/符号/box、72个完整概率words、360node counts、完整584leaf-count SHA、interval、incumbent判据/cache、候选cpu/wall F64原词（截至该记录序列化前；序列化/flush另计总成本）。584counts由原完整树及72×5 counts精确重建，不把索引称原payload。
24. 每候选另存计数模式频数、distinct数量、相对baseline改变节点位置。模式编码为Σ count[a]·17^a（a=0..4），频数按编码升序；不同模式只说明实际分配不同，不自动归因反馈或泛化。
25. 920记录40个/文件，共23 JSONL；每record≤8192。独立联合shape含70位有理数、72种模式及72改位为8088B，余104B；有意把互斥/不可能同时最大字段也纳上界。
26. all最终另重放72train nodes；bias用其扫描时完整p/counts并做原interval复核。最多66600 actor calls=72baseline+920×72+72all复核+3×72eval，未增加候选。
27. selection.json完整写/fsync/readback后才打开verification正文及eval_final树/interval。先核final joint checkpoint仍恰同首轮proposal_01，不能用其它generator eval数据。
28. eval至多baseline/bias/all三法则，报告8context逐项policy加权质量/fee与完整finite CE。eval不返回选择；汇总改善不等于逐项改善，无额外树或媒体生成。
29. 固定Python3.12.3、实际恢复解释器SHA、2971B lock SHA、完整installed version map、Torch2.14.1+cpu；版本图本身不证明包二进制完整性，每节点原F32回放仍是硬门。
30. 正常H180s/1GiB/CPU100/nice15。程序核实际memory.max≤1GiB、cpu.max≤1CPU，affinity只收紧当前allowed至1CPU，nice只变得不更优。无GPU/网络/子进程/新依赖。
31. 模块起点共享150s工作截止、175s最终alarm；reference/eval均在工作窗。CPU软/硬最多165/166、FSIZE最多4MiB，继承RLIMIT只收紧，不用RLIMIT_AS冒充组内存。
32. 检查是协作性质；920完成与native峰值没有静态保证。180s外层兜底，失败保prefix且不准入partial best；不延窗、不自动重启/续扫。
33. OUT mkdir(exist_ok=false)独立新目录，不写旧run/bank。原source/root/输出不嵌套；不宣称旧root无extra文件或全集合原子snapshot。
34. 原路径openat/O_NOFOLLOW、普通文件/nlink1、完整SHA/Git（若声明）、fd/path七元stat前后同，完成后整已读集合再核。unique readset 12929765B，stdin另6784B，合12936549B；16MiB cap指unique文件原字，不等于重复I/O/RSS。
35. 新文件x+b create-only、flush/fsync、全字readback/stat核。最多64、单≤4MiB、总≤16MiB，预留131072B出版；这不是OS磁盘quota，失败出版自身仍可失败。
36. 成功固定60文件。完整原metadata保留1446610B；23JSONL最多7536640B；仅一个全checkpoint3308492B；baseline/all/bias各460B。全部输出上界13009108B＝其余新件caps11501872＋24份原metadata1446610＋另存source44980＋input6784＋core8862；比16MiB少3768108B。三copy的60626B原总式已含，此处仅显列，不再加余量。
37. selection≤128KiB、eval≤256KiB，diff/observations/result/manifest各≤64KiB。五旧源仅core全字另存，其余保实际完整读记录及Git pin，不能把pin说成已复制正文。
38. result列已完成文件（不含自身/manifest）并计总60；manifest含result、排自身。exit2可能为publication失败；磁盘complete字段不能取代正常terminal和完整原件验收。
39. 新checkpoint只是新目录的候选原件，不替换旧模型/数据或自动部署。原旧B及九源完全不改。
40. ROOT已全收V2 490；作者对既有原JSON/F32词/manifest做1807独立纯数据核全部通过，不跑actor/区间候选、不重评分。此数据核不证明新扫描时限或科学收益。
41. actual job/terminal/输出/收益/RSS仍null，须ROOT普通实际执行。无新增外部权限/路由/配额，本包未H/AST/import/候选运行/ref。
