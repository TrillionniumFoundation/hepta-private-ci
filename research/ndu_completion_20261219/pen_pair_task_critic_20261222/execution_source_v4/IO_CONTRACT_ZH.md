# 固定 PEN teacher / critic 薄 IO

本包只连接已冻结四科学核与原 point / portfolio 库，未执行候选。父实际 b39bae672901ccbba7d6d90ac995ca77436e88e1 的 3 测试/40 行计数对照不替代本次真实标签评价。

## 两个新阶段与已接受的数据阶段

根为 /home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1。32 个物化文件 create-only 放在 source_v3；新 build/science 分别创建 compile_run_v3、science_run_v3，使用 AUTH_build_v3.json / AUTH_science_v3.json。原 source_v1/source_v2、compile_run_v1/compile_run_v2 失败原件全部保留；data_run_v1 已被 Root 接受，后继只读复用，不发新的 data AUTH 或 request。已有新目标一律拒绝，不覆盖、不自动重试、不扩大预算。

data 原 H 1a2b13457a7-d253-2d53f 已实际完成，正常提交 4859a5202773a46abf2224fa6bfa193d5556d764。DATA_MANIFEST 为678 B / ea34edc31fd2bbbb89d48427603f379c896d0922f089dfd57ad50cab8f6ead75，DATA_RECEIPT 为208980 B / 8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85。新 science 还须等 Root 接受新 build H、全部 source/Owner/产物闭合；其 compile 输入必须属于本次新 freeze。模板空槽不是派发许可。build/science 使用 v4 新逻辑 key，原终态任务不重放。

### build

原 4 bundles、183 文件/1,987,197 B、24 locked archives、31 外部输入不改。原 pen_prepare 完整验证后只添真实 bin 和 pen_pair_support/mod.rs 两路径，变为 185 文件/2,008,492 B。原 Cargo 已有 serde/serde_json 正常依赖，辅助目录没有 main.rs，不构成新自动 bin。

两次原 Cargo --offline --locked、ci-test、x86_64-unknown-linux-gnu、-j1，分别产生真实 inference bin 与该 bin 的 test executable。另一次完整 list 和一次运行全部恰好8名：8 passed/0 filtered。合计4原 Owner；20原 argv/stdin/stdout/stderr/receipt 保存。不写旧 target/cache/source，不运行旧 portfolio 测试或模型。

RESULT schema=hepta.pen-pair.compile-result.v1；artifacts 与 artifacts_after 保留原 Cargo 路径、完整 pin 和 metadata。每件产物第一次完整读取时，原 create-only materialize 把原字节保全到 compile_run_v3/execution_artifacts/inference 或 wire_tests，mode0755、nlink1、不同 inode，完整读回及 file/parent fsync。两件合计≤16 MiB，原目标仍做末次完整核验；副本另做首末完整 pin/metadata 门。list 与8例直接执行 wire_tests 副本。

MANIFEST schema=hepta.pen-pair.compile-manifest.v1，新纳入 execution_artifacts/inference 与 execution_artifacts/wire_tests。execution_artifacts_after 给后续 science 的唯一 executable 路径；science 要求它逐字等于原 Cargo pin、保存记录、MANIFEST和实际 metadata，并绑定本次新freeze。必须 Root 接受完整 source/compiler/vendor/原产物/副本与全部 Owner closure，不能只看 Cargo exit0。

### data

完整原 ZIP：1668118 B / 1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64。原 inputs/pendigits.zip 的下载和 data_run_v1 已成功；本后继不下载、不重新解析、不重新写数据。下面是已完成数据合同，science 沿原五件读取及首末门复用真实输入/标签。

原 prepare_archive 读取 train7494/test3498。raw16去重，冲突标签拒绝；SHA(domain||raw16)后raw16排序，不按标签排序。train前1024+后256组成512 fit/128 calibration pairs。test先排除全部train复制，再固定512个组成256 pairs。不能补样本/换种子/按输出重选。

保留原 INFERENCE、LABELS、DATA_RECEIPT、DATA_RESULT、DATA_MANIFEST；另写 ENTRY_RESULT、ENTRY_MANIFEST 保留全source-after和首错。早期 DATA_RESULT 绝不覆盖；晚期门失败的 H1 不可凭其 passed=true 准入science。旧8行fixture末字段是预测，本包不把它当label。官方test早已被旧模型评分，因此非新鲜独立holdout，更不是USPS。

### science

沿 RUNTIME.json 的已核真实venv Python/NumPy路径，-I/-S/-B下显式source、固定site-packages、stdlib。所有helper先导入，原Epoch核14critical、当前libc/libm、两Torch定义源以及实际loaded modules/map-file完整SHA前后。Torch仅为保留原Epoch模块合同而import，0 Torch forward。父Python maps不冒称Rust子进程maps；原编译闭包、完整native artifact和共同系统对象另锁。新数值Epoch尚未实测，漂移即拒绝，不pip安装。

teacher子进程只收模型bytes和1280 raw16，无label/ID；每个输入独立付费跑k=4/6/8，真实common-four 96个F32字一致。16个teacher_NN.jsonl各80行。每行schema=hepta.pen-pair.native-row.v1，phase/index/input/receipt；receipt保留三个prefix的common_four、logits、predicted_class、final_view与工作。

Python据原字组合640×192 feature和640×3×2 classes。只前512pairs一次ridge，统计不读校准/test。critic.bin为PNPCR001/7776B。FIT.json字段fit、artifact、calibration_baseline、calibration_fixed_sums、calibration_critic_proposals、calibration_proposals_used_to_refit=false、test_model_calls_before_freeze=0。baseline只由128校准pairs冻结；目标F64字精确求和，first tie。fit预测值不是认证continuation。

test子进程每pair依固定0/1/2/learned顺序，共1024策略；菜单(8,4)/(6,6)/(4,8)，真实共同prefix(4,4)，共享12-point余额。learned只执行选择的一路，不能看别臂输出再选。8个test_NN.jsonl各128行，包含index/arm/raw input/完整PairReceipt。四臂common字相同；learned整个latest/output/work必须等于选中fixed臂。Rust choice与3个F64 score字逐字等顺序Python参考。

原Owner两次调用留下8份argv/stdin/stderr/receipt完整pins。成功stdout由24原字节shard+footer_raw_hex无损还原。失败Owner额外drain不一定送sink，delivered_stdout_pin与Owner observed hash范围分列。FAILED_STREAM有界保存已递送部分；时间/写帽耗尽不保证后续报告落盘，保留原prefix和H失败，不自动重放。

## 评分、费用与接口

正式评分仅调用原Account.exponential(-5,2)、(-5,1)各一次；各48项/10squares且原计数图验证。fit两次普通math.exp不作证书。joint正确数0/1/2决定真实moment，保持共同μ：256顶点、ε=1/512，合并同指数后作有符号区间。QUALITY保留全部joint counts、两输出错误差、顶点/ratio/零log界、256×4×15实际操作、逐操作同μ支持、learned choices与score reference。

quality_passed仅是严格moment改善和两个错误门。完整operation receipts另证原执行预算；物理价格、全局continuation误差、独立泛化仍null。质量负结果正常保留，completed不能替代收益。

固定正常工作：5888sessions、35328points、5888paid heads、2model loads、256native critic+384saved-state参考、1ridge solve、2fit exp+2认证exp；0generator update/backward。加载、SHA/JSON、控制、比较、critic/BLAS都不称免费或猜物理价格。

RESULT schema=hepta.pen-pair.science-result.v1；MANIFEST schema=hepta.pen-pair.science-manifest.v1。结果接source/runtime/inputs首末、Owner/sink/partial work、fit/exp账与QUALITY pin。MANIFEST逐文件完整bytes/SHA，含8Owner文件。正常30科学文件，最多32，科学写48MiB、含Owner52MiB；RESULT单件6MiB是ROG限制，不假称可直接进入云private600的4MiB单件门。

后继必须通过actual RESULT/MANIFEST和Root H接受记录绑定teacher shards、DATA_RECEIPT、FIT、critic、QUALITY；新 build/science 输出pins仍空；data 原实际pins已固定。不能用FIT预测代替真实测试输出，不能在此改变固定split/菜单/λ。
## 历史 v2：两个可执行产物保全（原文边界保留）

本 v2 只改 pen_pair_build.py 和 run_pen_pair.py 的 artifact 读写/消费链；四科学核、四薄 IO 核、原 Owner、模型、数据、菜单、case 数与 exp 调用不改。旧 8d0d7bea 整包保留。v2 是源码修订号；native source_v1/三个 run_v1 原提案名称保持，只允许 create-only，不能据本包推断宿主路径仍为空。Root 必须先核路径准入；已有目标停止，不覆盖旧包。请求使用明确 v2 的新逻辑 key，但全部模板 approved=false/actual=null。

两件合计16 MiB复制写入原1 GiB Python账及原2 GiB编译目录；每次复制前调用原完整 meter 核剩余空间。正常新增立即读回、末读、manifest共3遍，≤48 MiB/57次固定完整规则文件读；短读仍用原全局读调用帽。多2次full walk也消耗原96次上限，不称零时间。源/计划变长8977 B，全部32源首末多17954 B。原固定时限与8 GiB build内存未扩大，也没有实际够用证明。

正常23个manifest成员、加manifest为24文件；把34 MiB stdout、34 MiB stderr、4 MiB已准入receipt、32768 B argv、6 MiB RESULT、16 MiB副本及65536 B manifest全部合计98,664,448 B，低于96 MiB帽1,998,848 B。该式使用已准入receipt≤1 MiB；失败Owner可能先写更大receipt再拒绝，因此不将这个正常上界冒称所有失败前缀的事前硬界。失败保留既有partial和首错；末次manifest或deadline失败可以没有完整manifest，原H失败具有最终否决权。

后续science只依赖受保全的inference副本、原固定model和成功build原件，不需继续存在Cargo target中的binary。compile内仍要求原产物从选择到最后核查不变；本修复不允许故意删除target、改任何旧证据或跳过原门。

## 历史 v3：两个 E0282 与独立新目录

原 build H 1a2b13405b6-d253-2d539 仅执行第一 Cargo，返回101，两个 E0282 位于 policy 的54/190行；0 wire test、0 model。原件正常提交 e193f18d8da0b858c665580c44e91712baa233ce，保留为失败。仅这两处闭包声明增加 Result<(), String>，共40 B；闭包体、错误保留、操作顺序、三菜单、固定fit和两个认证exp原字不改。entry 路径变更73 B，transport仅 science 根替换；build helper、Owner和原24锁包不改。

新运行源32件合计2480344 B，较cd87 v2多7822 B；全部首末完整读增15644 B。新185文件源码多40 B，保守Python写上界261105068 B，仍在1 GiB原帽。二产物保全16 MiB、正常96 MiB证据、48/52 MiB科学写、所有case/调用/时间/内存帽不变。15.911532480秒是原失败Cargo的实际耗时，不保证后继成功时限。没有新的执行结果或收益声明。

## 本次 v4：原 Cargo 产物的有界 exact2 准入

正常发布 cd92ece2f1fa83d928751f674a9d30569bcdae9a 保存 v3 原失败。H 1a2b14d6f3c-d253-2d85f 第一 Cargo 实际成功并由原 Owner 完全关闭，耗时13.531520471秒；其后 ordinary_file_link_contract 拒绝，0 wire/0 model。失败 attempt 的 source_pin/source_metadata 为 null；另一次 post-run file_info 才记录 nlink2 / inode51567594 /1620192 B / d7cd2999ab3d34891c0f98376724d5895afaccf9733be8f13535ddd221c0d949。原 Cargo JSON 只列主 executable，不能将第二名称或后测 metadata 倒填到失败瞬间。

本次仅在新的 compile_run_v3/target 中，对原 Cargo JSON 精确选中的两个可执行文件调用局部门。nlink1 仍走原 bio.read_file(single=True)。nlink2 必须在固定 ci-test 主名称和其直接 deps 子目录中实际找到两个不同、canonical、regular、同 dev/inode 且完整 stamp 相等的名称；两者 nlink 都必须2。完整扫描不递归，不读其他 deps payload。只有该门成立才局部使用原已有 single=False。全读后两名称与两个目录 stamp 再核同；artifact_after 重新执行同门，要求首次保存的 exact names/stamp，再核原 bytes/SHA 不变。>2、缺第二名、symlink、超目录帽、身份或内容改变均拒绝。原 bio 模块不改。

最多4个 retain/after 槽、4次 scandir，每次最多4096合法目录项；最多16388次 next（含EOF或被拒绝的第4097项）、16432次显式lstat、16次显式canonical调用，逐请求检查deadline与计数。正常显式lstat上界为4×(4096+8)=16416。Path.resolve内部系统调用、原Reader内部fstat/lstat及原size预读仍属原调用路径，不能把这些上界称全系统调用数。每项只保存匹配名称、完整metadata、计数及首错，额外JSON进入原6 MiB RESULT，不保存整个目录inventory。

新helper共增加5865 B，plan增加7758 B，32源合计2493967 B；源首末完整读比v3多27246 B。原4遍产物payload读被复用，无额外alias内容读、无额外full disk walk、无额外科学/exp/测试调用。16 MiB副本/96 MiB证据/2 GiB目录/8 GiB读/200000读调用/1 GiB写以及48/52 MiB science与全部时限、内存帽不变。原6 MiB RESULT预留已覆盖新增计数；实际JSON和资源消耗仍记录，不把metadata或scan成本写为0。

副本沿原 materialize create-only，固定 inference/wire_tests，独立inode、nlink1、mode0755、完整SHA/读回/file及parent fsync。science只使用已被Root接受的新build副本；原target首末单名或双名契约也必须通过。统计检查并非atomic rename/CAS，不证明排除了所有外部writer。原新target由同一闭合Cargo工作流拥有是运行前提，若观察到变化就保留失败，不重试、不松门。

source_v3、compile_run_v3、science_run_v3与两个v4逻辑key属于新运行；data_run_v1/H/manifest保持只读复用。旧E0282、旧保全F1和本次Cargo成功但qualification失败均保留。Root另行负责固定32文件材料化；本包没有新installer，也未执行Python、Cargo、模型或H。
