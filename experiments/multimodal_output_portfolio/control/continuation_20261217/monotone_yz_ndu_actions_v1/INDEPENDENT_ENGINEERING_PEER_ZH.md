# Monotone whole-NDU 正常工程门独立静态审阅

结论：对 REVIEW_PACKAGE c8ff0d5c0e16aacbeacb9781bc4cc7d9213b0c0e 的固定工程范围，未发现剩余静态阻断；不要求修改 operative 源。实际编译、测试、fix/fmt、日志完整接收均未由本审阅执行或预填。

## 原字与审阅范围

- helper fee4634f5d353dbcc39705b66c9c895b77d3f47f：429 行、31,653 B；workflow 4076ed58ac694e370b3ab33c1e9fb87b1bd631a7：202 行、10,081 B，均完整逐段读。RUN 75359c0cc7953faa733a9dd5c6b91c061a45d0f9 的完整结构、76 pins、47 必需项和合同 9cf4d26e1504b63edbe0df735a7f245c42eeb186 已读核。
- 26 个 helper 单处替换、workflow 8 组共15处替换、RUN 17 个完整字段均独立正反恢复完整前后原字；原16辅助函数包括 protected_lines/snapshot/retain_junit/cleanup 全字相同。八个作者 payload 的 bytes/SHA256/Git 全核同。
- 固定 source f7d7d2317c8745c24d57e3c294e0e71ae20f0935，tree 59714cdba9199c303b104b8b0e6c3c04774e9b47；format/history base fe66932432d7967e2e50e3b19487f3f2a215a502。独立正常 Git compare 为 ahead1/behind0/1commit/9paths，仅3个 Rust。正常 commit/compare 与作者保存原件一致；11份完整目录原件的458 entries逐个重建 tree hash，并核父子连接和全部76源码映射。
- 76个 source 文件此次均从固定 ref 正常重新取完整原字并独算三身份，共1,127,821 B，其中60 Rust。相对旧74针，72保留、lib及已应用affine格式后像2针更新、monotone2针新加。此为完整字节及工程接线覆盖，不另声称全文语义审60 Rust或穷尽所有rustc输入。
- 新产品是本审阅人此前编写的 monotone 模块；其独立产品数学/类型审阅沿 ROOT 0282339957bc8317cc456ea801e641b9199a7bcf，不把本工程审阅称作作者对自己产品的独立审查。原 root AGENTS/just/formatter 约束沿既有全文范围，并以此次正常字节针复核。

## 工程语义

1. 整个 codex-hepta-ndu 执行 just test --locked -p codex-hepta-ndu；无测试过滤。原38必需项原顺序保留，新9项追加；47个leaf在固定源中的定义均独立确认唯一，实际JUnit仍须逐项恰一次且非failure/error/skipped，整命令exit0。源码定义数量不是实际执行数量。
2. test后必须源干净及pin不变，随后正常 scoped fix，再fmt --base真实直接父。仅lib/newcore/newtests三个明确写许可；无archive路径。正常formatter原--base接口、is_file筛选及skip_children约束维持，不添加假路径接口。cfg/DENY_ALL/grants_any逐行保护原字不变，过往格式保护失败不改判。
3. 源与工程checkout分离；正常push/attempt1、contents:read、固定action/toolchain、禁止继承执行override、私有短TMP、单build/test线程和owned进程组cleanup都保持。helper不赋owner权限或启动科学模型。
4. 原45min job/36min gate/2040s command，test1200/fix600/fmt120/short30/cleanup2/final90均保留。160路径/单8MiB/每snapshot64MiB、完整JUnit8MiB也未变。六份未变化source合6,766,926 B仅为投影，不是整个artifact上界；无冷构建必完成、物理内存或聚合CPU配额保证。
5. postprocessed_content_tested=false 恒保；fix/fmt后像须另审，不把test前通过当后像测试通过。失败时原stdout/stderr、JUnit及source快照仍按原保全逻辑收集；unsafe cleanup不继续命令。

## 新增88行原字日志出口

6. 精确五文件为receipt、manifest、final patch、JUnit、after_fmt patch。独立读取为O_NOFOLLOW/regular/nlink1，七stat字段前后同、完整长度受限；不执行内容。receipt2MiB、其余各1MiB合6MiB，日志专用JUnit界不冒充原gate8MiB界。
7. 8192B块带offset/bytes/SHA256/base64；每文件头尾另有整bytes/SHA256/Git，最多768块。独立JSON长度构造得到最大完整正常ASCII 8,541,789 B、index83,447 B；另保守增加13,000 B覆盖受限错误字段后为8,554,789 B/96,447 B，仍低于12MiB/256KiB硬界。该较松独立上界不依赖作者较紧的投影数值。
8. logger step1min、AS128MiB、CPU20/25、alarm45、FSIZE256KiB、CORE0，正常artifact另保留。日志超界、丢文件、身份不符保留prefix并失败；不截断业务原件、不放宽gate。平台日志若实际截断，接收方必须按块连续性和整文件SHA证明完整，不能只据footer。
9. 全五件后验证receipt固定source/tree/base、scientific_trial=false/production_authority=false/postprocessed_content_tested=false；四业务原件与原manifest身份一致。transport_verified与原gate_passed分列。all_complete只表示文件传输循环结束，随后身份失败仍可transport_verified=false并exit1；gate_passed=false从不变成通过。
10. index位于外层目录，不修改原gate manifest。always保存platform outcomes和正常artifact维持。新logger即使成功也不消除前面失败step。

## 独立记录与限制

附316条纯文本/JSON/身份检查全部通过，独立于作者301条。保留一条自有reader负记录：索引artifacts是对象而误用.map，发生于只读解析，改用Object.entries后完整核同；无候选影响。未调用AST、Python/Rust、H、模型、CI或ref修改。

本结论仅覆盖所列固定静态工程范围；真实事件SHA、case count、47实际通过、gate状态及所有原件接收仍待ROOT正常执行与逐字验收。不得借旧177条通过或103纯数据CI成功覆盖新monotone源码。
