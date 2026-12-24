# Hepta 细胞系统第二十三版：逐阶段实现与运行原件

本版接续新增10.54，研究基线70575e65；MEM产品0709c7d3（core102190b0 + caller），HIA修复1991b4a及诊断9c9603e。main再次核对仍c85ff8b8。10.1–10.53保留各自当时状态；旧失败及缺失原件不补写，不把不同作业的计数相加成一次全套成功。

## 十、本次实际关闭的缺口与发布

### 10.1 结构 canary 的累计回归统计

旧代码会把容忍范围内的回归观测仍算为成功，并允许累计回归数回退。修复要求 0<=R_(k-1)<=R_k<=k，正常成功数为 k-R_k；终止故障不给当前步成功信用，并保留保守下界。迟到的多项回归可以重新分类已有成功。

旧实现运行新增六项测试：6/6 FAIL。固定 Rust 1.96.0 下修复后 `just test -p codex-hepta-plasticity`：86/86 PASS。随后 `just fix`、`just fmt` 均 exit0；无关 generator clone lint 未发布。最终生产文件与测试时字节相同，测试文件仅删一个多余尾部空行。遵守仓库要求，未在 fix/fmt 后重复运行测试。

源码提交：[57a3fc0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/57a3fc058e7bee9c1f2fb4f20ead65072feb8dcf)。规范提交：[b0d63e3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b0d63e3f72579e2064818f3fd18fbc3a35720f7f)。主线 PR：[8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)。实际产品消费规范进一步提交为 [b6113f5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b6113f52681674272d70dad36bacda76f2aa50ab)。发布时 required CI 仍排队，未合入 main。

### 10.2 持久 MEM 完成帧语义

旧 transport 检查结构和计数，却未独立比较完整 WRITE/HOLD/READ/RESET 转移；错误值、present、读出或未清空状态可通过。修复验证全部命令字段和真实返回帧，保持原 native 输出，不生成替代状态。HIA 核、ABI、checkpoint schema 未改。

旧基线暴露 16 个故障子例；修复后 7 测试 PASS，43 边界／173 次真实 native 调用 PASS，34 次拒绝均不写输出。四进程 live/cold/pending-kill/pending-cold 退出 0/0/79/0，独立 owner checker 核对 15 已提交 intent、12 已提交调用和 1 次崩溃前无 receipt 的原生调用。真实 WRITE 后故意篡改返回值，owner 拒绝提交，保留 pending、原状态与预算预留，不重发。

在 ROG 使用固定 B3 与源码重新编译，真实 exit0；新 `.so` 为 33,576 bytes，SHA-256 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`，与历史库逐字节相同。修复的是宿主校验，原 HIA 程序不变，因此该一致符合预期。

源码已推原研究分支，提交：[bddd9d8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bddd9d85a454f11894f0993520ab036b4c86fdea)。历史固定源、原失败结果和 archive 保留。

### 10.3 实际云端复核

通过 ROG 的 HeptaRuntime router 实际分配本任务 Colab CPU，运行 3 组故障测试及 22 次真实 native 调用，结果 PASS。四个声明产物及两个日志已按原始大小／哈希取回，router `COLLECTED`、`compute_succeeded=true`，本任务 runtime 已释放。

该运行使用 Python 3.13.18／Linux x86-64，payload 无第三方依赖。它复核 transport 功能，没有执行云端编译、完整 SQLite owner 或模型训练。本轮没有以持续占用云资源代替研究；也不把短功能任务写成已完成 20 小时持续优化。

### 10.4 Journal 提交与恢复一致性

旧 journal 对八类不一致提案返回提交成功：六类随后冷恢复报 `JournalCorrupt`；替换 proposal checkpoint 会让 live 与冷恢复状态不同；错误 receipt scope 则在重启时被原 spec 静默替换。原版新增测试分两次实际执行，5/5 与 3/3 全部失败。首次测试文件导入错误的编译日志单独保留，不计入故障复现。

修复把旧冷重放的完整转移校验抽为共享纯函数，在 settlement 后、append 前执行，并比较完整 checkpoint。旧 `HPTACJ03` 编码、精确历史 receipt 提前返回、未知原请求保留的语义不变。新增拒绝路径不写 journal，不推进 witness/snapshot，也不丢弃 pending。

固定 Rust 1.96.0 下 `just test -p codex-hepta-neuron` 实际 330/330 PASS、0 skipped；随后 fix/fmt 与 diff 检查全部 exit0。五个最终文件与测试时及独立审查时逐字节一致，没有格式化后重复测试。新提交多做一次有界 Sparse 转移及完整 checkpoint 比较；未测延迟，不能宣称零成本。

实现已推送：[4ff2b138](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4ff2b13822bfeeb76068e0aafe6472462f2bdfe7)，追加到 PR #8792。独立源码审查未发现阻断问题。

### 10.5 发布所需的格式与拼写检查修复

CI 中的格式选择器曾把研究输出 `BUILD.json` 按 Starlark 构建文件处理。修复使用明确的 BUILD、BUILD.bazel、WORKSPACE、WORKSPACE.bazel、MODULE.bazel 文件名和原有后缀规则。新回归在旧实现暴露五个断言失败；修复后 34 个范围检查及 5 个真实 rustfmt 检查通过。实际 `just fmt` 成功，最终两源与测试字节一致。提交：[f0a6bed](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f0a6bed3a22f72d8d12ca9b5ccf98bed40cf116f)。

另逐条审阅了固定基线已有的 169 条 Codespell 命中、共 40 个文件，包括二进制 ZIP、编码串、数学/API 名称、多语言和应保留的文献字面内容。发布的处理固定整文件 blob、逐行内容哈希和清单身份，只对已审阅行生成文本投影；三份 ZIP 采用精确路径排除。没有全局忽略单词或通用正则。源文件变动即失去该豁免，新增行仍正常扫描。

九个真实 Codespell 2.4.3 单测全部通过；完整 40 文件原始语料实际重现 169 条、退出 65，经审阅投影后零命中、退出 0，原文件字节均未修改。官方固定 action 的实际容器挂载路径另有原始核对。最后 `just fmt` 成功，四个提交文件逐字节不变，未在 fix/fmt 后重跑测试。提交：[4a61877](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4a618773bd78323eda27fa4fd128e576c8c09522)。这些局部验证不能替代 GitHub 上尚待完成的 required gates。

### 10.6 已推送真实 owner 到提交后评分的适配

新增 `AgentdCellPopulationStageV1` 使用真实 `CellPopulationRunV1`，读取已见证的当前 checkpoint 后才调用宿主 scorer；普通 runner 消费其返回的实际 request/policy。提交身份绑定 canonical context、source、原完整模板及 state 已核实的固定 scope。重复和过期请求只走原请求读回/恢复，不用新 identity 重发。普通配置的 ObjectiveStart 调用者须提供 Cell stage，缺失时明确失败，不能用旧摘要路径替代这项条件。

该片经历三版审阅。V3 定向 **10/10 PASS**；第一次完整构建被系统 oomd 终止，原 runtime 没有确定终止状态，未虚构退出码。单并发重试两包共执行 **661 项，658 PASS、3 FAIL、6 个默认跳过**：其中 Agentd 执行 331 项（328 PASS、3 FAIL），neuron 执行 330 项且全部通过。658 是两包通过数之和；三项失败都是缺少真实 `codex` 二进制。随后从同一源码构建 CLI 成功（978.251 秒），只复测这三项 native-capture 集成测试，**3/3 PASS**，其含构建耗时 682.569 秒、实际 nextest 1.517 秒。原 658/661 的失败结果没有改写成全绿；CLI 初次不明来源取消也单独保留。

之后 scoped `just fix`、`just fmt`、diff 检查均 exit0。Clippy 自动修改了一个非约定文件的两处旧闭包，范围检查拒绝收档；该补丁和失败回执已保留，仅在专用工作树恢复该无关文件，再格式化并收档最终十个路径。没有格式化后重跑 Rust。十源中七个因格式变化而字节不同；静态差异及词法核对确认 literal/import 不变，剩余为排版、尾逗号和等价表达式 block，未发现新的实现变更。该核对不冒充 Rust AST 证明。

最终十源以三项小提交推送，最终为 [c560a21](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c560a21b87a55ca109e3434bca9becc8941dca8c)，保持此前格式、拼写和 journal 修复。原始证据归档 256,620 bytes，SHA-256 `7cc1ccd881b1e94b274f89703f6c392469a84d2b7099e9a08d120e16146f008c`，72 个归档成员及十源身份已核对。

实际回归使用文件 journal、独立 witness IO、Sparse 转移及普通消费者，但 inference/scorer 的测试材料仍是 fixture。它关闭了可配置 owner 输出被丢弃、真实评分消费及上下文绑定这一片；默认宿主、合格生产 scorer、最终 V3 产品准入、异构 native 状态及多细胞事务仍未因此完成。后选择评估材料和时间转换修复另有独立代码与测试阶段。

### 10.7 Matrix SDK依赖与接口升级

在SDK wrapper/daemon的实际Rust验证过程中，本轮把Matrix SDK从0.19.1升级到0.20.1，并适配新版默认开启的event cache可用性API。三个session activation路径均保留cache存在性要求。实际Cargo解析得到统一SQLite底层依赖；保留SQLx兼容补丁及历史vendor文件，移除已不再被解析选择的旧MatrixSQLite/imbl/anymap2补丁入口。Cargo.lock与MODULE.bazel.lock来自实际解析及 `just bazel-lock-update`，没有手工伪造锁文件。

两包实际 `just test` 为 **134/134 PASS、0 skipped**；同CI版本的cargo-deny检查、既有guard、定向 `just fix`、`just fmt` 和diff检查均通过。最初两次编译因隔离检出缺少MODULES.json与共享UI源而失败，补入同一baseline的准确Git blobs后完成第三次测试，原失败均保留。Clippy触及的一处无关baseline改动已保留补丁后恢复；最终SDK只有两处额外换行变化，按仓库要求未在fix/fmt后重跑测试。

root实际从发布父版本c560a21取得四个旧blob，逐项核对等于已测基线，然后发布四个最终blob至 [0dda316](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0dda3165e9521e8198e5d3eb90fd42ddca2c6359)。既有P1、journal、格式和拼写修复保留。完整原始证据1,971,496 bytes，SHA-256 `9e3ff5eea7bafdd3bdab0374722de4ad6e5ff561dfd4101945e52979825e26fd`，70个归档成员已核对。

当前证据覆盖源码依赖、SDK wrapper与daemon功能；没有运行真实Synapse E2E、Bazel编译或生产数据库迁移。SDK升级可能重新填充其event cache；这不能直接推出生产数据迁移或无损回滚已经验证。P2随后以这个已发布版本及最终锁文件作为组合验证基线。

### 10.8 公开HIA三缓冲消费已实际通过，默认部署仍需独立完成

早期默认hia_describe(manifest)不可用的exit127保留；10:55–11:02 UTC的后续只读观察已成功读取普通manifest/target/backend/nativeguide/self-hosting说明。默认catalog仍是标量v1–v8、self_hosted=false，另一个profile描述B0→B3固定点。读取说明不等于执行自举，后续公开字节ABI资格也未改变默认安装。

本片新增明确的H0消费者，通过普通公开候选、artifact、lease和slot API读取真实结果，使用120-byte输入、64-byte输出、零workspace和128-byte wrapper上限。它核对schema、成功状态、完整输出和拒绝时零写，显式区分valid-zero与形式零质量。五次实际adopt、十次emit和十次reemission使用同一artifact字节；这是复用行为验证，不是代码优化收益。

完整成功轮覆盖2,549个冻结case的双batch，共5,098次实际f0；另十次真实lease调用，合计**5,108次本片成功轮原生调用**。八项host/API拒绝和六个保留响应故障不增加native。五个slot结束时inflight均为0；候选blob、三buffer和租约返回全部留存。原root已有的2,549次直接核资格是另一个执行，不能在本片内部重复计数。

第一次外层任务将wall timeout误设为30秒而终止，保留exit124和至少1,024次已确认调用；下一请求有发出记录但没有返回，追加调用数未知。确认原任务结束后，未改科学V2源码，修正外层timeout完成成功轮。两轮已确认下限为6,132，不能把未知追加量写成零，也不能称两轮总计正好6,132。成功轮墙钟105.972374175秒；没有同工作量性能对照。

主代理对成功原包的1,775个文件、180条artifact引用、459项源前后guard、5,098个batch完整观测及十次lease三buffer进行独立核对；原失败包和最后未完成请求同时保留。最终8,558,473字节交付包SHA-256为04f86f2c4f292cb71635bfff1833fb10fbea537716da9c5075330772e84d1f20。[原始公开API资格及独立检查器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/18ef1e6044cc7fa5b50085a4cdf899fb8488f25f/research/cell_system_audit_20261223/moment_h0_hia_consumer_v1)。

实际just fmt初因Pocket4缺少uv而失败，所有候选字节保持；在任务专用virtual environment安装固定uv0.14.0、沿用仓库锁定ruff0.15.13后通过。49个输入文件中48个不变，只有消费者脚本格式改变，完整AST除位置外相同。原执行V2脚本SHA 38c3cf4d…及源码包保持；发布格式版为f50422a5…，差分与两次格式记录明确关联，未在fmt后补跑实验。[格式与源身份记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/86d327c9875653bf84f0ab7bbf9e88f1ec39f3f3/research/cell_system_audit_20261223/format_round5_v1)。

这一片关闭“显式三缓冲H0 artifact无法通过公开宿主API消费”的功能缺口。它没有执行D/E、训练、MEM owner调用或自举资格，也没有安装成默认Agentd provider；这些仍由相应真实组合出口验收。

### 10.9 后选择评估与截止时间已通过并推送

实际ContextCompiled之后，宿主端口接收当前选中candidate及run/objective/snapshot/context/candidate-set完整绑定，再返回该候选已有独立资格的本次使用材料。结果继续由既有activated trust、当前owner和资格规则验证。端口失败不回退；没有安装端口的预制A路径只能在实际仍选A时成立。当前owner与verifier配置在宿主回调前冻结；既有签发payload及验证语义保持。

截止时间转换先取monotonic anchor，再取wall sample，wall纳秒向上取微秒，保留原毫秒截止边界。采样暂停与亚微秒余量不会扩大原窗口；到时拒绝返回结果。这不等于强制抢占任意阻塞回调，也不撤销此前owner已完成的提交。

V2首次定向编译因测试模块引用未声明的pretty_assertions而exit101，尚无测试执行；V3仅删除该导入与无用测试别名。随后 **16/16定向PASS，Agentd全crate337/337 PASS、6默认跳过**。16项属于337项子集，不计成353。全crate命令25.606395秒、nextest23.187秒；scoped fix325.157154秒、fmt0.294598秒及diff检查均exit0。非约定compaction旧闭包的自动变化已保留并恢复；格式后仅静态差异/词法复核，没有Rust重跑。

三项native-terminal互操作使用前一片真实构建的P1 CLI（二进制SHA e5fef817…、原Matrix0.19.1锁）；当前Agentd测试使用Matrix0.20.1锁。没有声称重建了Matrix0.20 CLI或验证生产Matrix服务。最终十二文件、677行差分已推送 [81f3876](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/81f3876a1720ca84ba42bc2e25d46923963f7607)，两项未变源码没有覆盖。330,755-byte原始包含82成员、81项manifest及十四最终源码，全部逐字节核对。

### 10.10 规范更新与真实文档门禁

共同stem/四内核家族、P1/P2消费合同、局部依赖前提、在线eligibility/有限编辑复放与七矩闭包条件，已并入原canonical `NEURAL_BIOMIMICRY_SPEC.md`，提交 [cc6a67b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cc6a67b8004a748c3451dfa04a5dd16304ab5676)。没有新增平行全局计划。

development和algorithm文档门禁均真实PASS，随后实际 `just fmt` 与 `git diff --check` exit0，候选字节及既有改动保持。稀疏树最初缺少docs/qualification/apps等原仓库依赖；本轮按固定HEAD恢复准确baseline文件，逐项保留原失败，未写占位证据或降低规则。最后development记录40modules、24organs、91workPackages，同时仍有54项文档readiness gap；PASS表示文档结构约束通过，不是产品就绪。

完整门禁原始包86,704字节、105成员/104项manifest，SHA-256 `a833e4cebefb9af5118e783d97d3431f08faf50691fe4ada5578e5ab521785f8`。验证基线为隔离e5514004树，检查脚本来源与当前修复线相同；没有把恢复的历史evidence登记为本次重做实验。

### 10.11 共同owner已实际承载Sparse与HIA持久MEM

新增显式CJ04入口，固定有序typed partition表；Sparse与first/latest MEM共用文件锁、全局frame序号、witness及pending容量预留。旧CJ03/open/readback含义保持。完整scope＋operation ID是请求命名空间；不同scope可有相同裸operation名称，同一scope不能重复归属两种状态。MEM定义绑定ABI、原生库身份和两个register generation。

MEM先完整预检宏操作，再写入并见证admission，返回一次性native dispatch token。每个微步实际读68-byte源/命令、完整验证88-byte返回；提交保存真实返回帧，cold恢复重验全部语义。HOLD=2次、WRITE=4次加首次写1次、RESET=4次，合法零值与空槽分开。中途失败留下pending，不能从intent重建派发许可。历史Sparse查询重放全部MEM后缀，并与cold恢复共用混合容量规则。

V1编译失败来自新函数与旧测试helper导入同名，保留原件后改为明确限定生产调用。V2完整执行349项，348 PASS、1 FAIL；失败因空journal先触发既有“无已确认历史”，未抵达测试要求的CJ04版本拒绝。V3只修fixture，先写实际见证MEM HOLD，再单独复核该项 **1/1 PASS**，其他348不重复。正好容量与越界历史、第2/3/4原生微步失败、返回帧错误、过期prepared、冷pending及丢失commit确认等边界均保留。

真实四进程全部exit0：正常进程完成2次Sparse commit及6次MEM宏，共 **22次真实HIA调用**；冷进程核对所有8个receipt且0native；故障进程先保存1次真实HIA原帧，再在宿主边界显式改单字节，结果0commit/原pending保留；第二冷进程仍0native。两个冷进程传入不存在的桥/库路径，未构造原生port。Sparse模型明确为fixture，MEM使用固定库 `22eb4b16…`。

独立核对22帧与literal ABI、journal的6个MEM commit返回一致；正常journal16帧，拒绝journal只有1条admission。正常22次f0区间合计270001ns，六个已提交host dispatch合计486322412ns，后者含Python启动与传输但不含全部owner持久I/O，两者均非性能比较。拒绝阶段另1次f0为9799ns。scoped fix、fmt及diff检查通过；未采用未执行的Box候选，保留非阻断1072/216-byte enum warning。最终只有3处测试借用清理及格式变化，没有fix/fmt后重测。

19个最终源逐SHA和Git blob核对，以6个小提交推送，组合终点为 [8e2af71](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e2af71d0399ab66a8505cb26529a4353899bae7)。各小提交不是6次独立资格。原始包375,860字节/61成员，扩充852,002字节/75成员，保存36份MCP原回执与全部失败。它关闭共同owner的第二状态种类；完整native返回尚未持久交回前的丢失仍停留pending，默认Agentd组合、七谱系事务与真实学习收益未据此完成。

### 10.12 真实SequenceReader已进入Agentd共同消费链

新增`AgentdSequenceCellStageV1`，持有原population、冻结Reader材料、host、ordinary control、原Cell clock和scorer。实际调用进入`prepare_deferred_step → dispatch_prepared_cell → recover_cell_step`。完成阶段要求原请求的精确committed replay，再要求当前witnessed checkpoint，最后进入既有提交后评分；任意调用者传来的checkpoint不能构造完成结果。真实Q24 Reader输出`[10485760,0,0,0,0]`已被该链路消费，并在明确fixture下改变评分confidence。

公开`AgentdPreparedCellRunV1`为不可外部构造的只读准备对象，绑定原record、scope、objective、epoch、generation、profile、principal和deadline；它不产生认证、V3准入或效果授权。原线程绑定token在持permit的worker内部生成，外层timeout不能释放仍在执行的原owner future的permit。真正阻塞backend的资格验证了该行为；迟到结果在owner返回后拒绝。

Reader定向 **4/4 PASS**、消费定向 **17/17 PASS**，随后Agentd与worker-host完整 **529/529 PASS**（338＋191，另6项默认跳过）。V2 Reader的clock字面量类型编译错误、V3 Agentd的旧类型导入编译错误均保留；对应失败阶段没有运行测试。V4仅修测试导入后完成上述资格。scoped fix移除五个fixture的unused import；两处越界自动修改保留前后材料并恢复。随后fmt和diff检查通过，未在fix/fmt后重测。

最终冻结28文件，其中一个Bazel lock未改变，实际发布27路径；八个小提交组合终点 [17d4b6a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/17d4b6a3626680597c9a4161ef5f53a132971a5f)。原CLI fixture仍为先前Matrix0.19.1构建。3,072,458字节原始包保留155成员、全部失败、锁文件和日志，主代理独立核对154个清单文件、28个最终文件及529条PASS记录。冷重开属于同一测试进程内重新打开原文件，丢失结果保持pending；默认provider、合格真实scorer和HIA MEM stage继续另验。[完整消费证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3c3892b38633fb3a19a094c59a57806acf40f670/research/cell_system_audit_20261223/validation/sequence_agentd)。

### 10.13 完整MEM原生结果可持久保存并由冷进程提交

新增有界`HPTAMR01`材料，绑定CJ04原header、完整输入、原请求digest、原CommitV1 payload及全部返回帧/elapsed，逻辑单槽上限16KiB。解码不产生派发权；当前owner核对原pending或已提交receipt后进入原commit路径。重复已完成结果，即使目标已有新的pending，也返回原receipt，保持当前状态、pending、witness和journal逐字节不变。

完整neuron资格 **358/358 PASS、0 skipped**。八个独立宿主进程均exit0，f0增量依次 **5/0/0/0/0/0/5/0，共10次**。两个producer各执行首次WRITE的五个微步；冷提交、重复、拒绝和缺失材料冷读均未再次构造原生port。材料实际2,233字节，原commit payload为1,230字节；冷提交追加1,266字节，完整原返回帧和receipt保持。

外层native job实际 **exit1**：八阶段及检查器完成后，命令回执与检查器结果同名，create-only写入碰撞。原失败、V2 runner和原PASS保留。V3仅修回执文件名，完整V3未执行；只对既有产物运行未改动检查器，新job明确exit0，101个原文件字节不变，输出与原PASS相同，增加Rust/native调用均为0。

scoped fix未改变九源，fmt及diff检查通过，未在其后重测。四个小提交组合head为 [c2ca640](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c2ca640cd7ddf63952439b3b9cbf8c80852a3ec7)，同时包含Sequence片。实际MEM资格基于8e2af71加独立冻结九源，不能写成组合head的全仓重测。主代理独立核验4,895,138字节原包的197成员、九最终源、358条PASS、两条原生链10帧，以及材料/原commit/receipt和冷阶段字节不变性。快照JSONL是累计五帧，不能将八份快照计为40次调用；第一次只读核对因此拒绝错误计数假设，随后在同一原包上修正核对。

已成功保存并同步的完整原结果可以冷提交。原生完成到材料同步之间仍有丢失窗口；本轮以空侧文件模拟，冷进程保持pending，不自动abort/redispatch。16KiB不是物理磁盘预留，掉电与默认产品部署尚未据此完成。[完整MEM回读证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/05441829124f62b1f35ff52c794cc40d9b95902c/research/cell_system_audit_20261223/validation/mem_result_readback)。

### 10.14 启动前runner/provider配对检查已完成并推送

Agentd的实际run入口现先检查intelligence runner与InvocationProvider是否同时存在。只有一侧配置时，在创建owner、启动子任务或打开socket前拒绝；两侧都缺省或都配置保持原有行为，独立policy host仍可单独配置。五个定向测试覆盖真实Config入口、保持Fleet Starting状态、原文件字节不变、无socket以及writer锁释放；合法组合继续抵达既有AuthBus trust检查，而不是声称整台daemon已启动成功。

首个定向任务以cancelled/−15终止，原回执没有识别取消者或原因，不能改写成OOM或断言失败。确认该任务终止后，使用同一冻结源完成**5/5定向PASS**；随后完整Agentd **343/343 PASS、6默认跳过**，五项属于343项子集。原CLI仍为先前P1/Matrix0.19.1构建的1,456,851,760字节文件，本片没有重建它。

scoped fix命令本身exit0，但初次外层范围guard发现两处既有非目标文件被自动改写，故外层exit1。保留准确diff和前后hash后，只恢复这两处已知baseline；三项候选源码没有借此改变语义。最终just fmt、diff与范围检查exit0，没有之后重跑测试。

三源299行差分已发布到[34d1d92](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/34d1d920b9f34a1f9f912f4bc323b19be99e0ef1)。191,780字节原始包的75个清单文件和全部PASS日志经主代理独立核对。此片关闭“不完整intelligence组合已经打开runtime资源”的入口缺口，并未安装默认provider或合格scorer。[完整原失败、原始回执和最终源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d4d4952fda0b98e249ec13db2a621bffe637342c/research/cell_system_audit_20261223/provider_preflight_v1)。

### 10.15 真实HIA MEM已进入Agentd选择与后选择评估

MEM消费现在经过canonical输入、原完整完成材料、共同CJ04 owner和真实Agentd v4选择链。目标有pending、receipt.after不等于完整当前snapshot、witness不一致、旧候选/旧context或provider失败均拒绝；消费端没有native dispatch端口。私有monotonic expiry在owner工作前映射，后续宿主缓存不能重新延长期限。该片不把测试签发者或评分fixture称为已安装的生产scorer。

目标资格为Neuron 5项、Agentd 10项；随后两crate分别 **363/363、353/353通过**，Agentd另7项默认跳过。目标项属于完整测试的子集，不能相加。另显式执行原生集成测试1项通过，共 **18次真实HIA f0**，两组各9次；A组读出(8,388,608，16,777,216)后选择action.read，B组读出(0，8,388,608)后选择action.read.alternate。两组使用同一template/context/profile，当前所选候选进入独立后选择评估，旧候选或错误context不回退。

消费者、重复读取和错误评估路径均没有新增native。重复消费保持同一checkpoint与owner状态，但测试每次重新生成带时间的评估fixture，evaluation_digest因此不同；不能把它报告为完整评估receipt的逐字节幂等性。18个68/68/88字节帧、实际所选动作、完整journal/witness和成本记录都已只读复核。A/B内核时间分别110,692ns和105,232ns，不能由此推断整个agent更快。

执行记录完整保留两类外围失败：原生测试本身通过后，封装误把单数“test run”当复数而退出1；scoped fix本身成功后，范围检查发现两个旧文件改动而退出1。前者通过读取原日志纠正统计，后者保留原改动并只恢复两处基线差异；没有重跑已通过测试或18次原生调用。最后just fmt成功，25个最终源中16个有格式/等价清理、9个不变；原资格源与最终差分同时保存，没有宣称测试运行于之后的字节。

25源按八个小提交推到 **b7bc7b01**，实际资格基线是34d1d920；期间290969e4只改两个独立QA文件。2,030,110字节原始归档含256个文件，最终源码、失败历史、测试及18帧都可复核。该片关闭“第二种真实持久状态到Agentd消费”的功能缺口；默认产品provider、独立合格scorer和更广的跨cell读集仍继续推进。[原始资格与发布记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/validation/mem_agentd)。

### 10.16 规模矩阵的数值域校验已修复，真实规模实验尚未执行

旧校验器会接受bool/浮点size以及NaN、Infinity等错误指标，非对象行还会产生未受控类型错误。新增明确数值域：size必须为受支持的精确整数；状态字节/计数为非负精确整数，时间和吞吐非负有限，效用允许有限负值；大整数不经浮点转换而误溢出。六个size、六个实验arm、生命周期字段和资格语义保持原合同。

11个定向测试在旧实现产生68个失败子例和5个类型错误；修复后11/11通过，实际just fmt保持源码字节不变。两源已推290969e4。这里修复的是结果准入，并未执行1/8/64/256/1024/4096规模实验；六个arm也不等于七个功能谱系。[校验源码及资格记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/validation/scale_matrix_v1)。

### 10.17 开发合同CI已修复，精确合并资格仍有独立阻塞

旧development检查把GitHub合成merge的GITHUB_SHA用于源码合同，实际冻结PR源和base变化后会混淆两种资格。92cb1daf只改该工作流一条路径：development检出冻结事件中的source head，其他profile继续用GITHUB_SHA；architecture的source-head/base-merge双检查及精确base条件保持不变。六项原分支规则检查和六个实际本地Git图案例均通过，随后实际just fmt保持字节不变。

GitHub真实任务158641461380在92cb1daf上完成development合同检查，原日志确认确实检出这一源码。与此同时，architecture base-merge任务158641255976在2026-12-23 13:57:04 UTC明确拒绝：冻结事件base=17568f40，实时合成merge的base=8ff72549。旧事件不能作为新base的合并资格，未通过放宽检查来消除失败。Linux V8构建任务158644039958则在依赖获取阶段遭遇BuildBuddy UNAVAILABLE、exit37；该任务尚未到源码编译阶段。这些错误不等价，其他尚在排队/执行的CI也不计为通过。

本轮已经自动推送源码和证据，但尚未把PR写成可合并或全绿。后续需要对实际新base重新形成可审查的合并版本及完整资格，并解决外部构建资源可用性。[开发合同修复](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/92cb1daf7ab49e40872bb2eb76177f1be78c073b)，[冻结输入与原检查证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/772fbfa482ee1fc7dbeb4c7e2f3ea78095357a45/research/cell_system_audit_20261223/validation/ci_development_checkout_v1)。

### 10.18 组合消费、公开 H12 与 CJ05 分化安装

Sparse/MEM 组合消费已经实际执行。两 producer 保留各自 operation、scope 和真实原提交，捕获、评分前后核对完整 snapshot/receipt、共同 header/head 与 witness；读取时不补发原生计算。实际跨进程资格含四组各5次 MEM native，其余冷读进程为0，选定动作受原状态影响。各源码、原失败及最终格式差分见 `composite_readset_v1` 与 `composite_currentness_v1`；不能把 fixture scorer 当成默认产品 scorer。

公开 H12 消费已独立复核并发布：53次实际 f0，包括40个模型求值和13个lease边界资格，40个VM；实际release完成，迟到交付拒绝。release前后都检查截止时间，拒绝保留原成本与缓冲。它解决公开服务的有界消费，默认scalar安装和生产授权有独立出口。

CJ05 已实际实现 parent 退役与两个 children 安装，首个合法分化为父 cell 的状态宽度10拆成两个宽度5的 child；top-2与两个top-1投影有明确合同。13项定向与Neuron386全套通过，定向项属于全套，不能相加。原V2编译失败保留。安装记录、dormant/pending边界与冷重开已有资格；默认Agentd采用和结构收益尚未完成。

同一CJ04 owner跨连续macro-step仍是当前切片。V3/V4准备失败、V5/V6取消、V7与V9 full取消均保留。原Neuron5、V7 Worker2和Agentd5组成12项已完成定向链。V7取消时旧PRIOR.junit是Agentd原件；V9取消占632888ms，实际未产生Nextest run/test，配置JUnit也不存在。初次诊断误要求一行stderr而FAIL，R2将该行改为观察，原取消终态、零测试、源守卫和无残留要求不变。V11最后一次combined full仍在同原SESSION内取消，原job1a2a5cf24ef-d253-175ae的权威终态exit−15、非timeout，851473ms；0新Nextest run/test。原features、95guards和36候选未改，缓存不算full通过。一次限定系统日志查询exit1、空输出，归因仍UNKNOWN；不再续期或发起V12。完整增量原件见 `cj04_cancelled_full_final_v11`。

### 10.19 当前参数、局部更新与实际 owner 调用

R1 已把学习发布物与实际 SequenceReader/Agentd 消费接起：在当前发布锁下读取 CURRENT、三个manifest和完整head，严格核payload/语义/QK身份，再核原owner与原绝对截止。后置ACK成功但材料过期时保留实际提交和成本，拒绝评分；未知结果不换身份重发。真实Neuron/worker两crate386与Agentd310分别通过，源码及原失败见 `r1_parameter_reader_v5`。

A1 在555b源码构建的实际Reader上完成106次native确认返回，38接受、68拒绝零写；52次Reader包含22条eligibility材料与30条更新消费，另有6项宿主前置拒绝，未知数0。1,285成员原始包和24份源码见 `learn_a1_reader555b_v1`。示例bias从Q/2升至3Q/4，分数随真实Reader变化；同一更改改善label1而恶化label0，因此它只证明更新语义和实际读取，没有证明任务学习收益。

A2 的V6真实编译失败9条诊断，V7编译成功后实际资格失败。前两批32次Reader已完成核对，首个owned窗口被canonical原10秒neural预算拒绝；原partial为0完成、1未知、63未尝试。不能把输入上限64写成64次已执行，也不能静态推定未知调用为0。

V8固定同一窗口子截止：以实际单调时钟m、墙钟w和父上界M/W取正整数毫秒跨度 s=min(10000,floor((M−m)/1000),W−w)，再设 Dm=m+1000s、Dw=w+s。请求、context、Reservation、proposal/grant与终态记录使用相同截止；checker从原采样独立重算。原父600秒资格门和1200秒科学单元门均不变，旧未知请求不改期限重试。此处解决调用合同，不是硬实时系统保证。V8实际构建通过，但首个owned调用随后暴露current-thread Tokio与原managed-worker MultiThread要求不符；32确认/1未知上界原件保留。V9仅改研究driver的运行时构造，构建392.507515240秒、CPU390.15618秒；原固定资格45.850388337秒、CPU44.127177秒，30案例完成并核对133次Reader。资格二进制73,264,664B，SHA256 f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e；原source manifest460ca447…。旧失败与V9数值资格不是同一次运行。

### 10.20 官方数据、强基线与两代学习的实际状态

官方 UCI HAR 原 ZIP 已固定，原 curator 一次实际执行通过，元数据和原失败已推至 [2c6c4172](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2c6c41727fdaf1b0bfb68df12a2af1be2b5ea3d1/research/cell_system_audit_20261223/learn_har_official_preparation_v2)。T1/T2/G2/V1/V2/E分别为256/256/256/135/151/445，G2重用T1/T2的一部分；1,243是去重窗口数，受试者相关性仍在，不能据此声称1,243个独立统计样本。归一化仅从T1拟合，V/E受试者与训练组分开。E由curator物理准备并封存，尚未被学习器用于模型评价；同UID目录划分本身不构成操作系统隔离。

第一项真实任务使用既有HAR处理窗口、两类活动和六个传感器通道，固定为16×12 Q24输入。它检验真实参数更新、owner消费、采用和成本，不代表文字/图像/视频通用编码器或完整七谱系感知能力。原数据未重新切窗制造额外样本；预处理保留原行索引选择规则和受试者分组。

七臂为冻结参数、HIA局部更新、反向自动微分、box约束最小二乘、双侧零阶、last-row消融与shuffled-credit消融；八seed固定为20261223101至20261223108。各臂使用同一49参数head，其中24个Q/K固定、25个VL/bias可塑。训练顺序、步长、正则、box和单候选规则先冻结，实际数值资格分别已有34项基线、31项成本、38项采用链等人工检查。

两代各只允许一个候选；每代用独立V评价，Brier改善严格大于1/512且balanced accuracy下降不超过1/50才采用，否则保留原parent。第二代必须从实际采用的完整head开始。56个单元共112个代际闭合记录完成后，才唯一释放E，并真实评价初始/第一代/第二代采用物，即使它们字节相同也不跳过声明评价。缺失seed保留INCOMPLETE；八seed和同一批九个E受试者不能伪装成72个独立受试者。

每单元原1200秒覆盖两代训练、V、next-use与E的完整活动工作，含输入装配、checker、日志和结果写出；共享科学成本按固定1/56分摊，工程准备另列，所有未知调用保留上下界。上限是终止条件，不是必须运行到上限的计时任务。

A4静态源码已连接原metrics、chain、cost、完整T1/G2有序来源、实际Reader/native返回和逐步不可变head链；完整轨迹完成后才形成候选。实际原20项边界资格通过，另两项总成本/失败尾部资格通过，均为人工输入、0正式模型/Reader/native调用。它们覆盖原reservation保留、热/冷拒绝、共享费用计入56个单元、失败前缀不重复和非静止尾部持续拒绝。

历史科学准备的部分外层步骤缺少完整单调起止计量，旧未知未补成零。已显式选择B1：固定已资格资产条件下的新前瞻运行；新controller实际核验/装载、共享准备、训练/采用/终评和科学留存全计，历史开发及未知独立保留。原56/1200/算法/种子/阈值/E规则不变；原raw-to-result成本条件仍未闭合。完整时钟来源及决定见 `learn_a4_cost_scope_v1`。B1已冻结73成员源，8个新/改生产文件经root与独立全文审阅；实际起点早于参数/源/GO准入，双PID绑定同一book，独立curator的父等待/验证/留存计shared，历史aggregate保持null。完整bootstrap/selections/release_and_e函数区域逐字未变。原V3 69文件远端核对0缺失，B1差分及可重建工具在 `learn_a4_accounting_b1`；新增两组准入已按唯一原job1a2a5e5f78d-d253-177e0完成，三门PASS且权威exit0：initial_shared10次、assets3次，2正常及11预期拒绝，0模型/官方payload/旧资格复跑。root全文读13个原返回/异常。ROG实际资产、73源、依赖、原72h租期与56顺序均已固定；final input只替换独立curator GO，递归值比较0其他变化。正式原job1a2a5ead068-d253-17847已于2026-12-24 03:02:34.683 UTC权威exit1、非timeout/cancel。第一个hia_local seed的g2.step.048完成17次native后，留存134,903,561 B超过原134,217,728 B门；envelope收尾134,961,820 B，研究RETURNED_INCOMPLETE。原358成本行=357 COMPLETE+1 FAILED，实际1,921 native、4,517 Reader，计数UNKNOWN=0；root读取两份完整原成本账本并独立重计。已触及九单元的时间不等式均within，失败单元gross533,651,085,122 ns、shared2,739,326,130 ns；其余未开始单元不能记零成本成功。E_RELEASE_EVENT不存在，0 E模型调用。完整失败与成本见 `learn_a4_b1_failure_v1`（5ce7eb6b）；原job未重试或改门。原全历史等预算条件保持未闭合。执行源/准入原结果见 `learn_a4_b1_admission_v1`，正式冻结输入与GO见 `learn_a4_b1_formal_v1`。

### 10.21 当前产品 CI 的两个真实修复

Windows writer-handle测试原47项出现OS33文件锁失败；10个test-only文件调整快照读取时点；必须在持锁期间观察时，使用原owner已持有的句柄读取并恢复游标，生产锁语义不变。47定向通过后，另一次相关全套792通过、3默认跳过，原外围观察器失败和范围恢复均保留。最终测试字节与发布格式关系见 `windows_writer_handle_v7`，不把47与792相加。

b862的native shard2真实跑5,280项，5,279通过、一项V8 sandbox feature不匹配失败。该库和Bazel已经启用sandbox，而Cargo包装crate没有默认feature。产品提交[d4ea41d2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d4ea41d2a699c53ae3bae08c78a309ea083b944b)补默认sandbox，保持严格运行时相等断言。初次本地测试因upstream archive404而未运行，原件保留；改用现有CI指向的官方同款库及bindings后，六项原测试全部通过，随后scoped fix和fmt成功，源字节未变。新head远端CI另行核对；八项Linux Bazel构建曾在BuildBuddy获取阶段失败，与此断言错误分开记录。

### 10.22 V8 workflow 的 release/sandbox 两种实际消费

默认sandbox修复后，release smoke的Cargo调用也须显式关闭默认feature。产品ae3eabde只给原workflow的cargo_args加入 `--no-default-features`，原SANDBOX=true条件继续追加 `--features sandbox`。两组运行从修改后workflow提取的实际Bash块，使用各自SHA固定的官方archive/bindings和独立Cargo target，原测试各6项通过。两次Cargo编译实际发生；原字段new_source_builds=0仅指没有新构建原生V8/Bazel源码，不能解释为没有编译。

release原命令34.969259308秒、sandbox34.870161997秒；随后原scoped fix 10.435667093秒、fmt 0.464670241秒通过，fix/fmt后没有重测。完整40份文本、原6终态和固定源码已发布 `v8_smoke_feature_v1`。d4的八个远端源构建均在BuildBuddy capability fetch出现gRPC UNAVAILABLE/exit37，未到编译或smoke；完整八日志与source snapshots发布 `ci_v8_d4_originals_v1`。ae新head的八个Linux任务也逐项取得本次完整原日志，实际checkout为2c859b801c7dd70e68b675c2a9ed811db267c2bd，父为8ff与ae、tree14e6cd；八项均在同类远程能力查询/仓映射阶段exit37，尚未到Cargo smoke，见 `ci_v8_ae_originals_v1`（f1574a02）。ae工作流51470288196已终态failure：8 Linux failure、6其他OS cancelled、metadata成功；最终API原件在同目录（1c58014b）。通用错误不指明凭据、租户或服务的具体原因，未重跑CI或改变远程策略。

### 10.23 固定 Q/K 目标、量化误差与差距上界

完整推导已发布 `learn_r1_design_v1/theory_addendum_v1/`（108a8e3c）。对实际保留权重构造的精确有理特征，固定Q/K的25维目标为：

\[F_p(\theta)=\frac{\|\Phi\theta-y\|_2^2}{2N}+\frac{\lambda}{2}\|\theta-p\|_2^2,\qquad\lambda=1/1024,\quad K=[-1,1]^{24}\times[1/4,3/4].\]

实际特征范数平方不超过33/32，故强凸参数为λ、光滑上界1057/1024，无须特征满秩；281×25 BVLS增广系统对应同一目标。浮点求解容差及投影梯度阈值不能直接当成精确目标差距。设Q=2^24、Δ=1/Q，实际定点Reader与精确预测之差至多κ=7Δ/4，half-MSE目标误差至多κ，两点目标差至多2κ。连续box最优点的最近合法网格舍入仅在非活动坐标产生二阶项，证明保留活动边界恰在网格的条件。

对合法返回u及精确有理梯度g，令 \(z=\operatorname{clip}_K(u-g/\lambda)\)，有 \(C_\lambda=g^\top(u-z)-\lambda\|u-z\|^2/2\ge0\)，且 \(F_p(u)-\min_KF_p\le C_\lambda\)。若u在合法Q24网格，再加2κ可界定其定点目标差距。z只用于下界，不是额外候选或训练步骤；这些是数学界，尚未虚报为正式HAR运行中的已测数值。

局部量化更新的下降条件还须覆盖梯度误差、实际步长和Reader两点误差；连续MSE下降不自动推出阈值准确率改善。固定小头结果不能外推为表示、时序核训练或改进器递归增强。

### 10.24 运行原件、未完成前缀和完整计量

CJ04 V7 Worker作业1a2a586257e-d253-1702b的原2项通过；Agentd作业1a2a593764d-d253-17153的原5项通过，分别耗时697.561456456秒与102.232837903秒。加原Neuron5形成12定向链，不与后来full相加冒充独立测试数。V7 full作业1a2a5996396-d253-171c8被取消−15，外层365.202秒、0新Nextest运行/测试，未产生full RESULT；原编译输出和退出回执完整保留。

V5/V6占用569610ms+464404ms计入7200000ms；V7以后沿原monotonic/boot/namespace连续计时，阶段等待及V7/V9取消均在同SESSION内，不重复加账。V11唯一作业1a2a5cf24ef-d253-175ae保留截止1606249480746203，request ce8844c6、root GO610b6ab9、runtime digest c8afb877均实际读回。原18 helpers和261静态前缀逐字保持，最后一次语义写入request和GO，不能续期或自动重试。第五次完整回归最终取消，原16f0/4Reader native、fix/fmt均未执行；绑定V9成功的旧V10也未执行。V9首次诊断FAIL/R2、V11取证和两次完整stderr已封存：增量包562888B、140成员，268个逻辑原件逐项读核；67项明确复用已发布旧包相同字节，不复用执行归属。完整ordinary未通过，归档通过不能替代它。

A4实际20项边界作业1a2a5a0a460-d253-17252与2项gross作业1a2a5a4cf31-d253-172bd均权威exit0，原件分别发布 `learn_a4_boundary20_v4`、`learn_a4_gross2_v1`。人工20/2不能冒充真实双进程认证或官方数据实验。新h任务仍按原metadata、boot:start ticks、PPID及当前cgroup核对supervisor/controller两进程，计整个cgroup CPU/peak，未知物理IO维持未知。

12月23日20:21（America/New_York；原件为次日01:21 UTC）的hepta-runtime只读观察仍是2个Colab CPU ready、Kaggle候选HTTP_ERROR；现有私有profile的4MiB单文件/8MiB输入和无aggregate cgroup能力，不能容纳73,264,664B的A2执行件及当前监督合同。没有分割payload规避profile或修改限额；0云分配。实际观察与source规则见 `learn_a4_cost_scope_v1/cloud_0121`。

### 10.25 参数版本信用与持续可塑性的合同

新增 `credit_version_v1`（9ed2cb45、aec548ba）：对固定实际版本日程、输入/路由和可微声明参考映射，独立版本信用满足 \(E_{t+1}^v=J_tE_t^v+B_t\mathbf1_{v=v_t}\)。保留旧状态而采用新参数时，新版本条件信用不能直接继承旧版本trace；共同祖先信用还须乘实际参数采用映射的Jacobian。若初态也依赖祖先，额外项为 \(\Phi_{t,0}D_as_0\)，必须传播到当前时刻。

统一诱导2范数下，0≤q<1、\(\|J_t\|\le q,\|B_t\|\le b,\|\nabla_s\ell\|\le g\)，连续活动L步后退役的独立版本信用有界于 \(gbq^{t-\tau}(1-q^L)/(1-q)\)。共同祖先的遗漏上界还须乘各 \(\|D_a\Theta_v\|\) 再求和；状态收缩本身不约束采用映射放大。状态迁移、显式读取退役参数和不可微量化边界各有单独语义，不能静默截断。

独立展开多项式与版本递推的原一次Fraction资格覆盖256轨迹、2048转移、8192状态梯度与8192损失梯度核对；1024项退役界检查含580个取等案例，q=1保留不衰减反例。该数学检查0.494322799秒，0正式数据、Reader/native/训练；不证明产品已实现此信用库，也不证明更新收益。独立静态审阅只审理论，不冒充第二次数值实验。

新增 `credit_memory_v1`（10ad824b）推导有限版本库：0<q<1、每版本最多L次注入、退役至少间隔A步，记R=gb(1−q^L)/(1−q)。保留最新K个退役版本及活跃版本后，独立参数块的拼接梯度遗漏界为 Rq^(KA)/sqrt(1−q^(2A))；共同祖先采用映射范数至多M时，界为 MRq^(KA)/(1−q^A)。由容许误差可反推充分K，不能把它称为实际最小保留数。q=0、q=1、零误差和初态/迁移额外项分别处理；0新增数值执行。 随后的 `credit_memory_v1/numeric_capacity/v2`（868a3f87）显式合并保留迹、信用点积、祖先乘积与最终求和误差；有限N的独立块界为sqrt((K+1)e²+R²Σ[j=K..N−1]ρ^(2j))，祖先界按同坐标求和。精确相邻差c−az^K给出固定容量下的整数保留量，容量连active都放不下则无可行解。q=0/1、并列、严格精度floor+1及异步恒等方向均单列，原V1与两级审阅完整保留；结论只针对固定轨迹的单次信用读出，不是完整学习损失最优。

信用坐标、版本、祖先映射、反馈read set和时间尺度因此应进入stem合同。逻辑存储w*d*p*(K+1)仅计稠密信用张量；局部cell收缩不保证整个异步状态收缩，MEM持久态和ACT环境反馈另需依据。当前固定Q/K、独立窗口、25参数HAR算法保持不变，此信用库仍是未来HIA实现要求。 另有 `CREDIT_INFORMATION_AND_FACTORIZATION_ZH.md`（280f4dd6）与独立审阅（4d8cfa32）：完整梯度符号恢复的计数/熵下界不等同任何正收益下界；标量误差在已知低秩结构及真实局部灵敏度下可够用。E_i必须在当前反馈g到来前可实际取得并计费，不能将未知梯度藏进该因子。以上新增均为解析工作，0数值/native/模型执行。

### 10.26 B2容量、格式化与原正式失败

B1原128MiB失败、1,921次native/4,517次Reader保持原样。独立B2把所有方法聚合留存统一为512MiB，固定56单元、112代际终端、1,200秒/单元、2GiB、种子/算法/阈值及原72小时lease。Rust唯一容量常量128→512，其余17个A2源和58个产品guard不变；一次构建得到73,264,664 B ELF，SHA616fe5a9…。构建观测444,445,763,470 ns，Cargo子区间不再累加。

实际容量资格6次CLI、17 Reader（train16/owned1）、0新增native，2正向/4预期拒绝；旧/新容量边界和原owner材料分别核对。9个稀疏padding只stat，不读/哈希内容。原W/R/T与root89项原件检查通过；检查不重跑模型。完整216成员非padding包及排除清单已发布。另7项portable metadata（1正6拒）通过，0新Reader/native；83源和原资格/control/h记录封为136成员包。[容量原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b3b5b6150c2c88539dfdfda245329d6e1423c804/research/cell_system_audit_20261223/learn_a2_capacity_b2_v1)，[portable完整包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8da129d55257640a5d1c1d4e82967cf6e1bffd02/research/cell_system_audit_20261223/learn_a4_storage_b2_v2/portable_complete_archive)。

scoped just fix内部0、外层范围检查1，两份已有产品文件被工具改动。完整FAIL/stderr保留，精确恢复两文件后just fmt及diff检查0。最终18源中17份与V9最终版相同，一份仅容量常量差异；tested→final完整diff也保留。词法token结果不能当一般语义等价证明。格式后0构建/测试；正式协议消费已经资格化的pre-format ELF。[最终源码及原命令](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fad55eeac4fd33c4d8e3471f12a63d03435a5ae0/research/cell_system_audit_20261223/learn_a2_capacity_b2_v1/finalization)。

B2首个正式控制器h1a2a65d7544-d253-183b0实际exit1、非取消/超时：profile初始化仍要求旧V9源460ca447…，未进入首个科学unit。56单元缺失、learner E未释放。共享设置/curator准备/失败留存1,483,332,405 ns，另测量与末端投影4,647,705 ns，已观测合计1,487,980,110 ns；最终末写/退出尾部与历史总计未知。独立curator按原授权已读包括E的标签导出ID/hash，不能把learner未开E说成整个任务未读E。[实际失败及费用](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/549ddb45796092da8362d5d3e5fda347944b5d04/research/cell_system_audit_20261223/learn_a4_storage_b2_v2/formal_b2/failed_original_v1)。

全消费链静审再定位raw_projection把旧30/133父资格字段当成当前6/17容量报告；原失败尚未抵达此门。V3仅六模块变更：profile精确绑定当前源，四个直接消费者和两层wrapper强制传同一capacity_config并复用原完整storage准入。83原成员77相同，另5件解释/父清单；三门、Rust/ELF、数值规则/预算不改。人工容量profile继续拒绝完整HAR投影，元数据不能冒充HAR正向成功。top storage_contract_sha256指protocol/STORAGE_B2.json，和Python实现SHA分列，字段正确。[V3源码与独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ac27ae2ab13d1c16cc227d7195a112490a858c1/research/cell_system_audit_20261223/learn_a4_storage_b2_v3)。

固定八项metadata已实际完成。预执行独审发现Python -B仍先读缓存，旧hook用ValueError会阻止源回退；V3R2只对已pin `.py` 的精确缓存路径抛FileNotFoundError，写缓存仍拒绝，原未执行V3及阻断保留。根级共同GO逐字相同，先ROG三项profile h1a2a684ce2c-d253-1881f、再Pocket五项capacity h1a2a6852cd9-d253-18828，两个原h均完整持久exit0，R/T/O全PASS，late-fail标记明确不存在。12次顶层生产函数为5返回、7精确ValueError；读取原train16/owned1回执，0新Reader/native/官方payload，人工profile继续拒绝。88源及两host原metadata10/54项前后相同，profile原两个lease整数不变。两个观测区间59,725,890及74,098,763 ns，启动前与末写费用仍单列未计，不能称全生命周期费用。原12 OUTCOME和8 CASE_RESULT已根级读回并核pin。[冻结与实际八项原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a172430aa08b3563ac9bc7f630d127a68247036b/research/cell_system_audit_20261223/learn_a4_storage_b2_v3/metadata_v3r2)。新正式study使用新身份并保留B1/B2两次失败费用，尚无成功模型结果。

最新compute私有输入总界64MiB仍小于73,264,664 B ELF；CPU600也不覆盖67260秒控制器和原cgroup监督合同。ROG是本协议实际后端；未切分ELF、提高profile、轮换账号或延长lease。旧4/8MiB观察只表示原时点事实。

### 10.27 参数版本迹真实构建与固定资格

17个冻结科学源生成Q24版本迹核：状态576 B、输入/输出832 B、workspace0，支持birth/advance/read、八版本槽、旧版本传播及满库拒绝。新版本条件信用从0开始，旧版本沿实际历史传播；八槽不代表八种细胞。

HeptaRuntime Colab唯一构建实际1次编译器f0、0应用f0；17科学源/254编译器源前后相同。object79,656 B、lib90,984 B，两者79,073 B的.text逐字相同。15,498条指令、28直接调用组成无递归图，七frame64/15456/12720/9072/4576/2480/928 B。root和独立peer核得最大生成库增量栈29,232 B，调用对齐、callee-saved及完整参数/返回区间符合有限ABI审查；不包括Python/ctypes和宿主原栈，有效不重叠指针仍为宿主前提。323成员原包和58成员命令/审阅增量均发布，13产物收齐且release确认。[真实构建原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7355a23ec886382b4eb2965dee023b65766e16ae/research/cell_system_audit_20261223/version_trace_q24_v1/actual_build)。

包装至archive3,636,187,281 ns；编译器178,445,160 ns与构建子区间为嵌套成本，不能相加。独立RSS峰值不拼成同时树峰值。首次plan保留名失败、inspect BUSY原样保留，没有重编补结果。

应用资格固定220 native（152真实输出前驱链、8人工算术、4长输出、56原生拒绝）和6宿主拒绝，直接用原库，无探针/重建/复跑。科学子120秒、父150秒、包装post-result样本300秒、provider600秒分别记录；科学目录16MiB不变。失败保留确认下界和220/未知上界，不据缺文件记0。实际plan、两输入121,792 B、scope及精确execute GO在启动前推送；唯一execute h1a2a671de60-d253-185e1、collect h1a2a677d5e6-d253-18680与收件checker h1a2a678bcc7-d253-1869a均权威exit0、无cancel/timeout、输出完整。实际220次f0为164成功与56原生拒绝，另6项host拒绝；未知0。17源前后逐字相同，完整分数误差经根级整数交叉乘满足≤2/2^24。[冻结包装与实际计划](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/86738ee4c4b2cd3048c6919c7c352fe3ab7fb144/research/cell_system_audit_20261223/version_trace_q24_v1/application_cloud_v1)。


13产物全部收齐，COLLECTED和release/released原回执完整。2,416成员归档458,640 B、解压逻辑2,716,905 B，其中科学2,366文件1,639,247 B；五个控制job的25原件另在59成员增量包。科学child10.813134909秒包含两个参考和留存，已经包含于qualification命令10.964881153秒；该命令和云内原件checker0.579139651秒又包含于wrapper至归档13.612934236秒，不能重复相加或宣称纯native速度。收件checker只复用原保留字节一致性，0新原生/编译。实际8槽独立标量版本资格没有声称真实owner/learner接入、祖先映射、无限容量、任务收益或RSI。[完整原资格与控制原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f5b605cafe7b69821a1caa463f0279529e510b1a/research/cell_system_audit_20261223/version_trace_q24_v1/application_actual)。

### 10.28 异步退役信用的完整推导

固定更新k→k+1读取[k−D,k]，任意连续H步覆盖每个动态块，加权块行增益≤q<1，比较轨迹共享外生输入、路由、调度和版本，混合快照处于增益有效域。令B=H+D、V为最近D步加权块sup，则V(a+m)≤q^floor(m/B)V(a)，当前态E(a+m)≤q^floor((m+D)/B)V(a)。首次当前态收缩在H步、历史窗在H+D步；单步异步全局Jacobian含未更新恒等方向，不是每一步都严格收缩。

退役要求完整历史和所有未来in-flight直接注入归零，active flag单独不足。损失梯度按块范数对偶量Σw_i‖∇_iℓ‖₂计。有限版本尾按ν_j=floor((a+jA+D)/(H+D))累计，独立坐标平方和、祖先共享坐标乘采用映射范数后求和。q=0/1、零误差、初态依赖、迁移、参数相关路由/调度、直接loss项及定点残差地板均单列。MEM永久HOLD恒等方向不满足全图q<1，需条件化或另一种论证。

这是解析推导与独立审阅，0新增数值/model/native。八槽HIA仅在advance逻辑时钟对应H=1、D=0，birth/read不隐含衰减。朴素历史张量w*d*p*(K+1)*(D+1)是逻辑存储，不是RSS或一般下界。[完整推导及root审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/80cc648b4e90c9538cccf71d0b626340495655f8/research/cell_system_audit_20261223/asynchronous_stability)。



### 10.29 B1与metadata完整原件、V3主动停止和V4最小修复

B1完整73,493,203 B归档的154片全部发布于644ff869，17批实际Git返回OID已逐项对应；原上传UNKNOWN与读取失败保留。B2 V3R2的8项metadata完整252成员包541,689 B发布于7bbd4739，含全部12组INPUT/BEGIN/OUTCOME、四原job控制及原source88包；原件收档不产生新案例或科学调用。

B2 V3的新配方、实际curator/study GO和原binder已先发布f7dc12ad。唯一job1a2a696bd16-d253-18a5b随后由root因确定的T2/验证ID域矛盾主动取消，权威exit−15、非timeout，stdio0；创建至终态82.284秒是控制面跨度，不是完整科学成本。原运行保留，不能将工程错配推成负学习效果。V4仅改变一行next-use固定窗口选择，87个其他源成员不变；全89成员源码包和独立静审见3168c342。新正式完成和效果仍未确认。

### 10.30 ae原blocking-ci的实际Windows测试失败

独立于V8 run51470288196，blocking-ci run51470288349也为failure。head为ae3eabde，实际checkout2c859b80（8ff+ae）。root取得完整41 job API：23success、11cancelled、4failure、3skipped；四failure包括两个Windows测试分片和两个汇总门。

原Windows shard2/job159058371074有Worker五个feature_control_v2测试Os33锁错误；shard3/job159058371102有Neuron composite bounds一个同类错误。exec_fork的wiremock原attempt期望2个请求实得1，但target最终为FLAKY；Bazel的“1 out of 9”不等于九次重试。失败日志重复打印不增加测试数。两完整原日志9,203,325/8,851,462 B已保留；本次发布六个完整原字节切片、offset/hash、完整API和root复核，未重跑CI。[原证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7331e12ccf56125091defc61ef5e743b11ba4700/research/cell_system_audit_20261223/ci_ae_windows_originals_v1)。后续按具体持句柄路径修复，不把这些测试失败统一归为BuildBuddy连接问题。


### 10.31 V3完整取消原件与V4实际固定派发

V3原件20,282,170 B归档，SHA256 063c1a4ba93b78549f555150158576c5ab18fd084e09c710eeb61792b65bf194，1,890成员/展开89,087,556 B，43连续片已逐项核Git返回并发布1ccbf03f。89源码pin及34旧正式原件逐字对应。236个Reader COMPLETE/237 BEGIN，最后一个保持未知；0代际闭合、0 E。3 bootstrap科学prefix为64,977,555,632 ns，嵌套于原科学已观测66,443,805,861 ns，不求和。完整历史/末端科学成本仍unknown。原root取消exit−15/非timeout及part39首次读取失败保留。[V3全原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ccbf03f3cc87fc38376e33d63248e43e2dfe840/research/cell_system_audit_20261223/learn_a4_storage_b2_v3/formal_v3)。

V4只修next-use从T2换为当代V集合，另87源成员不变。固定56单元、112代、7方法×8seed、1200s/单元含E和共享成本、512MiB留存/单元、原72小时lease均不变；原方法、训练、阈值、验证白名单不变。全部实际输入/GO和唯一派发先后发布6fc17a0、d96c46bc、f896c960。唯一h为1a2a6aec3fa-d253-18d85，request digest 741d2daa1d233407d490c8eaa80365bb2d5ba808b4722611a4bdbd295f10984d。2026-12-24 06:59 UTC权威running；systemd内部Result=success不等于终态成功。

原SCIENTIFIC_RESULT的RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL还须配原CONTROLLER_TERMINAL及外h0。112闭合不等于112接受，七方法不等于七谱系。完整记录预期包括唯一E释放、168独立slot评价、281事件、120 envelope；等值head也各有原独立slot。终态前不读取运行中E或通过子集推断效果。[V4正式冻结与实际GO](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f896c960823e25ecd2614fb326a4092f523dc83b/research/cell_system_audit_20261223/learn_a4_storage_b2_v4/formal_v4)。

### 10.32 持久信用证明与MEM–LEARN具体接线

持久HOLD反例、条件写入链式项、动态状态对持久差异的非零地板、历史/在途依赖退休和固定锚点权重尾界已推送1e6fa19e。独立审阅补明输入对参数的间接项与参数相关权重的导数项。纯来源ID、年龄、八槽容量和局部引用计数均不足以替代完整数值信用/因果依赖。该片0新模型/native，详见AUDIT第8.2节及persistent_memory_credit_v1。

首片实际参数→HIA quarter writer→MEM→READ→迟到条件信用→候选的完整规格已发布f626c261。独立审阅全文核18项源pin中的相关8项生产源及trace ABI，结论GO_STATIC_WITH_LIMITS，0执行。实际候选包括原head bias读取、原receipt只读访问、严格decoder下的bias-only候选、signed checked RNE、真实owner适配器与新core参数材料。新HIA forward/trace安全端口和伴随owner尚未组合构建或取得测试结果。原CJ03/CJ04/tag5/HPTAMR01不升级；无原RETURN保pending，候选不自动采用。[实施规格与独立原审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f626c2611d418cd0a5d3cdb2f6986571d4fa73b6/research/cell_system_audit_20261223/mem_conditional_credit_v1/specification)。

### 10.33 Windows六项文件锁修复已推与545完整Linux library suite

四个test-only文件实际修复已推产品0344d651；生产锁、数值断言、恢复断言保留。原duplicated handle与共享cursor按实际文件锁生命周期处理；路径snapshot在owner关闭后读取或调用原witness snapshot接口。

定向六项真实6/6通过，原just命令0；外observer因误找共享target下JUnit而exit1。随后只续两crate完整library suite（原命令带--lib），545/545、0skip/0retry，h1a2a6c49d7a-d253-19049权威0、UUID764cf293-b18c-4513-be95-72078c790822。完整命令158.058673123 s；定向409.624710409 s。原JUnit和observer错误全部保留，没有为了找报告重跑六项。

scoped fix216.099774555 s、fmt0.195514231 s、diff检查0.007592648 s，三个原命令均0；h1a2a6c82370-d253-190c7权威0。11,124源码guards只容许四候选路径变化。最终三文件与tested逐字相同，第四仅两处方法链换行；fix/fmt后0新测试。完整JUnit113662 B，SHA256 688f1d28681095623ffc88ac4c40f6b4a8e656bbbcf6f31c51b83e4e188142b1。

403成员完整原件2,860,293 B、SHA256 4a0ac810edade87f9c4a74472ee7d238966a65fb83dd37981649e2311c17c57c，经六片逐块核Git返回发布adf00a59。原prepare exit1、target observer exit1、两完整Windows旧日志及13原job均保留。收集h1a2a6cf0e1e-d253-191b8权威0，collector终态后12运行原件另一次封存为12801 B/13成员增量，无重包，无新测试/编译/native。

0344的三工作流在06:53 UTC queued，尚无本轮实际Windows成功结果；不把Linux545 library suite通过登记为跨平台CI或旧CJ04 full闭合。[产品0344](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0344d651807de6ec41f0d91bec474e8bea93b807)，[完整证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/adf00a591e65c7415c2ce5d6814af7b1d9eff311/research/cell_system_audit_20261223/windows_file_lock_repair_v1)。

### 10.34 持久快态与累计信用的数学补充

[persistent_fast_state_analysis_v1，c2d471d8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c2d471d8/research/cell_system_audit_20261223/persistent_fast_state_analysis_v1)区分快态幅值、同参数序列的增量界和完整反馈稳定性。原点增长常数L₀不能替代记忆增量常数ℓₘ；共同更新规则不能替代共同实际参数序列。HOLD的联合Jacobian含恒等块，记忆有界仍可持续驱动祖先信用。精确参考m=φ/4、xₜ₊₁=3xₜ/4+m/4给Dφxₜ→1/4；clip记忆反馈反例在有界域内有局部特征值(3+√41)/8>1。非负比较矩阵的a<1、bℓₘ<(1−a)(1−q)是所列闭环收缩的充分条件，不是现有七谱系已经满足的事实。这份推导0新数值、Reader、HIA或数据执行。

[aggregation_analysis_v1，aa9dfb61](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aa9dfb61ad97138ca96f9ebdba32c5ba0d1ed4a6/research/cell_system_audit_20261223/mem_conditional_credit_v1/aggregation_analysis_v1)把同parent的N个unique use条件总和损失曲率明确为N/8。精确连续投影的0<η≤16/N保证不增；固定总和信用和均值信用不能混用。累计信用与两次RNE使实际候选相对连续投影误差至多(ηN+5)/(2Q)，任务收益仍需独立评价。

原四个BigInt算例已实际完成：64次同目标、η=1使损失1/64→49/64；η=1/8使其为0；η=1/4使损失相等；8次合法格点例在η=1时由11/Q²→13/Q²。它们是精确人工代数检查，0模型/Reader/HIA/Rust/正式数据，不是新增正式实验。原程序、整数结果和推导一并保留；本版仅审阅，未复跑。由unique use/outcome重放的N、目标和可用于后续checked整数代理差值检查，尚未被当作当前V1自动采用规则。

### 10.35 Direct-quarter新HIA实际构建与33+6完整应用

新profile为mem.direct-bias-quarter.q24.v1，输入/输出128/128 B、workspace0；只接受|θ|≤Q、θ∈4Z，实际输出θ/4。23科学源与原B3/254编译器源固定；实际唯一构建得到object8,016 B、library17,256 B。库SHA256为aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571。B3完整u64返回与object逐字一致，应用调用0。324成员构建原件及13产物收齐并释放，已发布[3b09f89](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3b09f89/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/build_actual_v1)。

只读实际机器检查覆盖1,449条指令/.text7,438 B，object和linked library全文一致。入口78 B、frame64 B，Core frame4,400 B；唯一entry→f0，无helper/递归，最大生成库增量栈4,496 B，DT_NEEDED为空。这个静态边界不等于整个Python/ctypes栈，也不代替数值与零写拒绝资格。

首次应用V1的h外壳exit0不能覆盖provider failed。固定wrapper在发现继承PYTHONPATH后、科学child启动前失败；原两raw成员、13产物、控制与释放全部保留于[d4eaa069](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d4eaa069/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_failed_v1)。实际CPU600 provider初始Python并未使用-I。V2因此另行冻结同PID受控-I-S-B exec及单键child环境交接：父环境不修改、原key观测保留、仅固定child省略PYTHONPATH；23科学源、原ELF、33+6名册和限额不变。新输入与唯一执行前GO见[196b54df预注册](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/196b54df/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_preregister_v2)。

V2原execute h1a2a735ae5f-d253-19fe4与collect h1a2a737b09b-d253-1a030均权威exit0；SDK compute_succeeded=true、submit1、stopped=true。实际33 BEGIN/33完整RETURN中10正常、23原生拒绝，另6 host拒绝，未知0；每次完整六缓冲和guard均留存，原独立checker核343文件。13产物按execute清单收齐，release于2026-12-24 08:43:16.284672 UTC确认。该轮0旧trace/旧MEM/Reader/官方数据/训练，不能据此声称三核纵向链通过。

完整应用gzip140,788 B，SHA256 49a4823e0c488746bb7cf625def93da32366be6e36c01ee1e951facc29caffb0；398成员、展开465,483 B，八连续片及完整成员索引均已发布[a61c81d6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a61c81d6bc2ce2eb91b03377bb5c74a743ec0776/research/cell_system_audit_20261223/mem_conditional_credit_v1/hia/application_actual_v2)。唯一收档器只核原件和隔离交接metadata，未重跑33+6或原checker。原父环境不变由固定producer前后比较支持，未留环境值，不能凭收件摘要追溯SDK入口前环境或重算未留值。

33个f0完整观测区间合计820,503 ns，所记process CPU合计0不是零CPU成本。原runner 2,665,977,961 ns嵌套于child命令2,989,116,465 ns，再嵌套于wrapper含封包4,112,508,953 ns，不能相加。各进程峰值不等于同时进程树RSS；首次wrapper采样之前的provider bootstrap没有被回溯计时。末端写入/退出由独立原h/provider终态闭合，收档费用另计。

### 10.36 Rust Stage A通过与尚未执行的组合门

Stage A首次完整门h1a2a7035060-d253-198f4因cell_mem_credit_parameters.rs:67的E0631退出101：迭代器提供&Digest32，而方法取值。Nextest未启动，实际测试0；原stdout0、完整stderr42,620 B、12源码/工具/依赖和两份18,479路径frontier均保留。4,476,006 B/240成员失败包及单行闭包修正见[57b55ce4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/57b55ce4/research/cell_system_audit_20261223/mem_conditional_credit_v1/rust_stage_a_failed_v1)，不把后续通过替换进旧包。

新门h1a2a7195a3f-d253-19c80权威0，未带--lib的受影响Neuron/Worker完整583/583、0skip/0retry：Worker为184 library+13其他=197，Neuron为367 library+19其他=386。旧Windows545门实际带--lib；新6项library测试与额外32项integration/bin使本次计数为545+6+32=583。两次原argv各自正确，不是重跑同一分母或原证据矛盾。

随后scoped fix/fmt完成；两处范围外baseline先保留变化再精确恢复。最终12文件已发布[39d15a87b7b075578e1f837be9cbe26edb4d3055](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39d15a87b7b075578e1f837be9cbe26edb4d3055)，tree52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6，位于基于0344/PR8792的[draft PR8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)。最终格式和一处等价整除表达式经静审；0格式后测试/重建。完整门包含既有数值回归，不能因collector为0模型就把完整suite描述为无数值执行，也不代表Agentd全套已重跑。

Stage A成功完整原件已推[5a89d7c1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a89d7c10eedceda95b28b781d2366b245890a8c/research/cell_system_audit_20261223/mem_conditional_credit_v1/rust_stage_a_actual_v2)：715成员、13,925,358 B、27片、SHA256 297361fc77ccdf855a42feac14434470519b5501c4154be294429ad07c1da4f1；8个原作业、失败收集与范围恢复、tested/final完整源和JUnit均保留。打包仅元数据，未重跑测试。Stage B的5项已实际5/5通过，0skip/0retry；原Nextest UUID66ba98ea-8586-486d-bb53-7519a5d9941b，原JUnit1340 B、SHA256 74ffb776283967f2671fcead0a17fb133b16a478c37610e31620f22cda164ace。原test h1a2a74cfa5f-d253-1a336退出0，collector h1a2a7572515-d253-1a4a2退出0；两份18,487条frontier同b7bdb8c166e09491f3102f2e8b0140e8096913016ace094e4e5d71c2921f3505，30个guard不变。原主管实时时间跨度412,022 ms嵌含编译/Nextest，Nextest3.040 s不另加；单位已回收，缺失CPU/峰值保持null。scoped fix实际0，但原观察器记录两个范围外baseline变化；精确恢复h1a2a7653485-d253-1a6a6实际0，原两个候选/28guards均未变；随后fmt h1a2a765b75b-d253-1a6bf及final观察h1a2a7699b6e-d253-1a74e实际0。最终manifest SHA256 de5d747a9173aee6bc872c9914c626df6046fef315e7b9a246bc958aa265e715；两个文件只做格式化，已推c96eb633，fmt后未重测。五项不加到Stage A583或当整套Agentd。伴随owner原full h1a2a7680bc7-d253-1a71b实际exit101，测试support引用未声明tempfile导致E0433，完整stderr3307 B、stdout0；Nextest未启动，17项未运行。原front两份18,485+24源码清单一致、40guards通过，不能用编译前检查代替测试。修复单列，计划21 f0纵向链仍未执行。拟有两真实parent、first/latest实际READ、原loss/outcome、一次信用消费和候选编码，计划quarter2+trace6+MEM13；冷恢复/精确duplicate要求0重发。旧CJ03/CJ04/HPTAMR01语义保持，迟到结算不能续期原READ或自动覆盖已推进CURRENT。

### 10.37 V17指定时点的正式研究与平台状态

2026-12-24 09:40:06 UTC仅查询原正式V4 job1a2a6aec3fa-d253-18d85的权威status，仍running。没有读取未解封E，也没有新增study/资格；原56单元、112代、预算和唯一E门不变。不能从运行时长推断完成、接受数或净收益。原V3取消236 COMPLETE/237 BEGIN和未知尾保持原义，原B1/B2失败不被新状态覆盖。

同一观测点，0344的[blocking-ci run51529838132](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132)以jobs?per_page=100取得全部33项：4success、27queued、2skipped。[Windows WAL159275637588](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132/job/159275637588)为completed/success，原完整日志确认checkout0344、scope_lane_wal目标7/7通过、189 filtered、0retry，UUID3ee880f5-c971-4dfa-ab0e-d20cb854ae89、Nextest0.123 s。另7个显式Windows门仍queued，native-main skipped；WAL目标没有执行六项Worker/Neuron文件锁回归，不能将其视为后者的成功。[完整原WAL日志和API](windows_wal_0344_v1/)已推2045ef31，本版保留新的完整33项快照。此前仅第一页30项的投影不作为全33当前统计。本段是指定时点快照，不替代后续原CI终态，也不把Linux583/545登记为跨平台或完整MEM–LEARN闭环通过。


第十七版09:40:06 UTC当时原状态与CI全33项保留于[v17固定快照](v17_snapshot_20261224_094006/)；本版更新见[v18固定快照](v18_snapshot_20261224_104557/)。Stage B原测试、最终差分和恢复回执见[Stage B原件](mem_conditional_credit_v1/rust_stage_b_actual_v1/)。各计数只对应各自原始作业。

### 10.38 持久信用owner的完整403门与最终发布

最初E0433发生于测试support使用未声明tempfile，未运行Nextest。一次source-apply因实际0600与旧预期0644不符，在写入前拒绝；原失败保留。修复使用std独占临时目录，不新增依赖。V5原h作业1a2a783a002-d253-1ab04实际0，Nextest UUID1d0ead7b-fa73-402b-a2b2-195f81cf0099：403通过、0跳过、0重试，17项新owner测试各一次包含在403内。7个binary、6个非空JUnit suite；完整JUnit82,239B和stderr162,914B已保存。原compile8.46s、Nextest11.483s嵌在supervisor20,277ms中，不相加为CPU。

随后非Unix cfg(test)临时目录辅助代码做同类std修正，生产前缀不变；Linux403未执行该cfg，不能声称Windows通过。原scoped fix0只另删unused Decoder import，postfix观察0；fmt0后final观察0。最终26候选、11继承A文件、40范围外守卫和全部已选frontier核对完成，无范围外变更。root逐项读72个词法残差及2个macro逗号上下文；第二审阅读全部213尾逗号上下文。3个字符串顺序差异仅完整path/mod配对排序，没有识别出fmt引入的语义变化，未扩大normalizer消去残差。

最终26源发布[daf747f8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/daf747f89c32a3937db88c599522ef5842b191f0)，parent c96eb633。已测manifest a111684c…与最终manifest2a7916e1…分别保留，没有fmt后重测。原协议测试不执行真实HIA端口；21 native双parent链、候选采用、独立未来任务和RSI仍是独立出口。[原测试](mem_conditional_credit_v1/rust_owner_v5_test_actual_v1/)与[最终复核](mem_conditional_credit_v1/rust_owner_final_actual_v1/)已推，完整证据归档另收档。

### 10.39 当前HIA增量、生产者指纹漂移及实际九项回归

PR8667当前head8c1456ba相对旧2855028为179提交、964路径（812新增、151修改、1删除）。以固定8ff main比较，其中703路径一致，261是专项重点；这些清单不是逐行审完964项。V1阅读覆盖102不同路径，其中93重点路径，余168继续审阅。manifest116条为111opt-in生产及5oracle，不代表111个不同数值算子或默认产品采用。

静态审计发现generation tokenizer Rust的独立PRODUCER_SHA256仍为c9d493…，当前Python完整源码为05f3b47…，因此在子进程前拒绝。历史原producer在23c415fe确认，完整22982B差分和独立AST忽略位置比较显示此次原producer变动为格式；实际产物的owner身份仍随producer SHA变化，不能假定产物身份相同。

最小修复只更新Rust该常量，并新增一项源码SHA漂移回归。当前helper和25项runtime pins保持原样。实际从官方PyPI文件取得一次0.22.1 ABI3 wheel，3,250,221B，SHA e2ef6063…；25个固定成员10,578,023B全部逐字核对，未导入引擎。隔离准备仅物化10,970源路径（114,207,118B），所有撤下的研究/资格/私有档案根排除；共同refs不变、仅两候选文件修改、diff-check0。

九项独立before/after原作业1a2a7a9b9c4-d253-1b0ec实际0且完整留存：before五文件副本与after共享相同producer/helper/pins及新9-test源码，仅Rust为原旧常量；原before实际8ok+新增指纹断言FAIL/exit1，after实际9ok/exit0，0跳过/重试。失败日志保留两个完整SHA；SOURCE_BEFORE/AFTER相同。RESULT3965B SHA4aedb404…，末尾OBSERVED346B SHA5ba1eda7…在原60s内。两子进程65,698,374ns与48,354,442ns嵌在整体134,138,284ns报告前跨度中。18次test invocation只有9个不同用例，不能称18项独立测试。

这一步没有运行Rust、tokenizer引擎、生产模型或Memory消费者。接着须完整Context Compiler just test、从该源新建example、原5case互操作、scoped fix/fmt及范围核对；旧ELF不得继承本次修复资格。原材料见[HIA当前专项](hia_candidate_8c1456_delta/)与本版保存的精确回归原件。

### 10.40 main隐私更新与37-job平台快照

10:45:57 UTC完整CI API返回37项：11success/15in_progress/8queued/3skipped。与旧33项相比，rust-ci前置成功后增加4项下游job；旧33是当时快照，不是固定总数。Windows paths159275637117实际运行codex-hepta-paths9/9、0skip，UUIDb674bbad-0417-4dfe-aa4c-41b4dae3296d，另有Bazel launcher Python72项通过；原WAL7项为另一target。两者均不覆盖六项Neuron/Worker锁回归；六个Windows Bazel门仍in_progress，native-main skipped。

main从6e2a66至fd736034新增一项隐私路径修订。Git比较API只返前300paths，未将其当全量；两次全递归树请求Transport closed后改查完整56项顶层树，确认仅evidence/qualification/research/tools变动。tools完整6项比较仅hcsn变化，再核两份完整1216项hcsn树，85个leaf变化均为JSON记录，Rust/HIA/Python源码未变。撤回私有payload未读取或恢复，也不将原比较patch公开。构建所需tools/argument-comment-lint子树原样。

正式V4最近仅检查原h作业state，仍running，同一PID/InvocationID；未查看运行中科学输出或E，没有新任务、续期或重派。这些状态各有自己的观测时点，不能从经过时间推断112代际闭合或独立E结果。

### 10.41 owner 全原件与当前 HIA 246 路径审阅完成

owner 归档已完整发布于 [8bbc013](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8bbc013fb8919c7b34b84d7bfc95e4793c7c080f)：28,606,653 B，SHA-256 c65dfc…，60 个有序片、1259 成员（1255 原件及4控制文件），原件总字节 156,320,665。13 个原 h 作业与 26 源的 TESTED/POSTFIX/FINAL 独立身份保留，首次失败、mode 拒绝、403 测试与格式化后差异均在内；归档不增加测试成功数。

HIA 重点全集 261 路径由 133+86+27 个已审路径和15个已撤回排除项完整划分；根核对无交叉、无漏项。246 已审分为117完整新正文与129完整差分；146完整差分的另一统计与正文阅读有交集，不累加为新路径。179提交和964路径来自完整比较，不使用浅层120提交或API前300路径代替。全部阅读索引、身份侧表、结论和神经科学跟进已推 [db03df0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db03df057900e3ce0c2758714b31a0c46926179c)。

此次没有确认第二个确定的产品阻断；源码中真实 Memory/provider 路径受当前 owner 与已安装 host 材料约束。111 opt-in 声明、七 Engram 分组、注入的 native 边界与计划资格案例仍各按本义记录，未变成新原生执行、七谱系训练或正式生产资格。

### 10.42 HIA producer 修复完整 Rust 与真实引擎门

同一候选源的原完整命令 `just test -p codex-hepta-context-compiler --locked --retries 0 --test-threads 1 --success-output immediate --failure-output immediate` 实际成功。h 作业 `1a2a7cb5d22-d253-1b722`、UUID `0cf24241-eb51-42ce-a788-cb889154f1d3`：86/86，0跳过、0重试、1 binary。完整 stderr 35,198 B，JUnit 18,235 B / SHA-256 `9e95ae454c108379d7b33291122a841be3c1d892eaed08e0533f1d5d8a8ac854`。compile 21.97 秒、Nextest 2.914 秒嵌于 h 创建至终态 25,666 ms，不能相加为总 CPU。

随后一次原显式 example build `1a2a7cd3ee1-d253-1b77d` 成功。76 行 Cargo JSON 中精确 package/target/src_path/profile 匹配，fresh:false；实际被测 ELF 1,917,912 B / SHA-256 `2ce16e9469535448e4607cbcc7b6b6f67c0dce6258bf619971323fe8e76ea018`。原源 inode 的正常 Cargo 硬链接和精确纳秒时间单独记录，不能用较早存在的 example 顶替。

原五案例互操作 h `1a2a7ce681e-d253-1b7b5` 成功，完整 stdout 5,785 B、stderr0。固定 tokenizers0.22.1 真引擎执行：七种输入的两 trait 共14次计数，得到 [1,1,1,3,6,602,47]；四种 asset/manifest/producer/runtime 篡改均拒绝，三个非法 payload 拒绝，wrong-attempt 和 close 后读取拒绝。五个原子进程组均完成回收。准备阶段 481,649,469 ns 不算入 Memory 窗口；计数 burst 2,992,941,902 ns，within_one_second=false。production_model_binding_qualified 与 actual_memory_consumer_qualified 仍 false；新 HIA f0 为0。累计 burst<1秒是诊断字段，Rust与Python均未将其作为功能断言。count_complete每次另设一秒硬期限，并受原30秒session绝对期限约束；14次成功只证明各自硬门通过，不证明共享一秒Memory窗口。原 harness 自动清理临时输入，完整结果可留存，不能声称已留存其已删除的每份输入文件。

原被测 ELF 随后只复制封存，未再次执行。scoped fix h `1a2a7d0990f-d253-1b817` exit0，保留9条已有测试lint提示；fmt h `1a2a7d18f14-d253-1b847` exit0。前后观察器完整核对10970源、8工具、25 runtime pins与受控配置；最终源码 frontier `60c5783ff6c1e360245f326fa8664d4820f55f7de9602b15839f093f4f4406f5` 与已测源码相同，两候选文件无后测变化。没有fix/fmt后重测、重建或改用旧ELF。整树 CPU/RSS 无完整观测，保持 null。

最终两文件提交 [1991b4a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1991b4a27bbe99abb0cf9c2e0ec925537dcc28fb)，tree `86812a517d3c4746b4db1f4cce8bf3562b4c5880`，parent `8c1456bad6b6169c68591fece26f2da111d82b06`，draft [PR8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)。功能身份漂移已闭合；14次累计小于1秒诊断为false，但每次独立的一秒硬期限均通过。真实模型和Memory消费仍未闭合。

### 10.43 21 次 native 组合前的实际依赖门

仅物化产品投影11575源，排除6947个研究/资格/其他非构建路径，不读取其blob。原父 c96eb633、tree678488c0，overlay 为26 owner源+11 integration Rust源+Worker Cargo.toml。首次V2离线metadata h `1a2a7bcd6b2-d253-1b411` child101，缺少js-sys0.3.107；其Cargo.lock已实际新增唯一Worker→learning-artifacts依赖边，失败和35B差分均保留。

一次固定 `cargo fetch --locked` h `1a2a7c57387-d253-1b5f7` 成功取得原锁指定依赖，没有版本覆盖或自动重试。V3原 `cargo metadata --offline --format-version 1` h `1a2a7ca50f8-d253-1b6ef` 成功，真实metadata stdout8,480,762 B / SHA-256 `846cfba7682f586f4e17fa5c59a8f381aa3b63087af0c5890541540fc9952e56`。之后全部源码、Cargo与MODULE锁保持不变；真实依赖package身份用于后续ELF绑定。

按仓库已固定版本取得官方Bazel9.0.0原Linux资产65,821,854 B / SHA-256 `c44a93f25398c68f904fa1d19b61d321de6c0d2f09dca375d7bc0dc9b9428403`。一次获取h `1a2a7c9d9af-d253-1b6d5` 成功；无全局安装/配置改写。原两门h `1a2a7d39583-d253-1b8ab` 完成：`just bazel-lock-update` 和 `just bazel-lock-check` 各exit0。原check经现有BuildBuddy wrapper运行；key不可用时走仓库原local配置，不改认证或命令。已有platforms/rules_cc版本提示与libgit2/libssh2建议保留。

MODULE前/后/live均1,755,145 B / `9f1c1cdb21c7961e290c63ef17a4297eb17925583f824878a86b38cc46a1947a`，完整差分0字节；Cargo421,666 B / `502d69b930c9625a7ef2b08874cb2cfe95d266f7fd3b70869b5c033b7603b240`。11575源frontier3,998,751 B / `85d2d6be3575165abd9c990c8086d41889ca4ef4cfc7659b63394137c2172657` 相同。root完整读两流、结果和空差分并复核三份锁身份，形成 `ACCEPTED_UNCHANGED_LOCK` 原件；此为零变化准入，不声称逐项手工审完1.7MB既有锁。

两个命令观察墙钟11.881977265与1.338521093秒嵌于runner18.124001092秒；已等待child CPU分列，未把常驻Bazel服务或缺失整树CPU/RSS估成完整。普通Worker请求仍保持完整包、默认features/profile、jobs1/threads1/retries0/7200秒；只加原Nextest支持的JSON产物与SKIP报告选项。先从同次原stdout精确绑定mem_credit_native ELF，完整ordinary成功和source不变后，才独立授权原21次native链。此记录时新组合native仍0，未自动采用参数。

### 10.44 CI 原取消与固定观测边界

2026-12-24 11:33:35 UTC，run51529838132完整37项为14success/3cancelled/10in_progress/7queued/3skipped。新增成功包括 scoped shard0、shard2，以及Windows MSVC Bazel shard2/4。后者target日志获取发生Transport closed，未用job级success推定六项锁测试覆盖；macOS Intel取消job日志返回404，保留原不可得结果。

两个取消Linux shard原完整decoded日志均保存，分别3,797,933与3,006,657 UTF-8字节，按不增删任何分隔符的有序Git blob分片留存。shard3从10:40:08至11:20:27，11:14:40启动5334测试/413 binaries，11:20:21报告操作取消；shard1从10:41:41至11:22:00，11:21:54取消时仍在Rust编译。没有完整测试summary，不登记其为全套通过，也不能从取消推断断言失败。

固定head0344d651的workflow完整blob `a37c11e515baeaf8f10ca149d7244e471c8a23ea` 设置shard0为120分钟，其余40分钟，fail-fast=false；两项终止时间均贴合40分钟job预算。这支持预算相关的解释，原日志没有取消actor或直接timeout归因，因此保留因果不确定性。没有重跑、取消其他job、修改原测试预算或触发同分支push去替换尚在运行的原workflow。平台wrapper的run汇总仍显示queued且updated_at早于部分job，当前统计以完整jobs列表为准。正式研究V4在11:39UTC仅查权威state仍running，不读取科学或E文件。


### 10.45 Worker 编译缺陷修正与真实 21 次组合

首次完整 Worker 构建 exit101：MutexGuard 类型推断与外部调用私有 decoder 失败，另有两项未使用 import。新候选只改四个文件的 12 加/9 删：显式 MutexGuard、通过已有公开 LoadedSequenceHeadV1::load 读取已 fsync 候选，以及删除两个 import。生产接口、数值条件、依赖和两份锁不变。

固定 Rust 1.96.0、单测试线程、0 retries 下，完整 Worker 门实际通过 197 项。JUnit 197 用例；专用 native integration 正常 ignored。原构建消息记录同次新 ELF，保留副本 64,539,320 字节；执行前后完整源码守卫相同。编译失败、最小修正、普通门、native 门分别留存。

随后原 21 次调用为 quarter 2、trace 6、MEM 13，全部原 RETURN 留存，UNKNOWN 0。两个真实父版本分别写入持久 MEM，原 READ 值进入迟到信用；两候选 bias 分别为 15Q/32 与 −29Q/64。六个 duplicate 与两次同进程 drop/reopen 均新增 native 0，参数发布前沿未改变。没有跨独立进程冷启动或默认采用声明。

首次 checker 误把内层 HPTAMR01 的摘要用作外层持久材料文件名而 exit1。实际材料为 HPTAMCE1、semantic、origin、长度与完整内层。修订后的独立 artifact-only checker 逐字核对四份封装/alias、原父/候选完整 head、CJ04 request/commit、全部六缓冲与原始返回、重复请求和恢复观察，618 文件、1,223,985 字节前后不变，实际 exit0。原 native 未重跑，原 checker 失败仍保留。该有限组合资格已通过；未来任务收益、CURRENT 采用、一般向量参数信用不在此结论内。

native 墙钟合计 413,298 ns；宿主传输合计 4,545,817,537 ns；episode 10,320,283,085 ns；driver 10,509,541,952 ns；wrapper 12,874,059,019 ns。各区间嵌套，不累加。子进程 CPU 约 9.733 秒，native CPU 有 13 次缺测，总量未知；whole-tree RSS/cgroup CPU 不伪造为已测。

### 10.46 正式 V4 失败终态及完整原集合

原运行约 5 小时 30 分后 exit1。88/112 代闭合中有 55 REJECT、16 NO_UPDATE、17 FAILED_NO_CANDIDATE、0 ACCEPT；44 个有三状态记录的单元不等于 44 个已完成未来评估的科学单元。8052 phase 为 8043 COMPLETE、9 FAILED；保留执行前缀 Reader 76,161、native 42,045。E release/event/slot 均为 0。

17 个失败闭合包含八个 box_lsq 第一代接口异常、八个保留此前失败的第二代 NOT_STARTED，以及一个 last_row 第二代有训练前缀后的截止拒绝。八次异常发生在 256 行特征尚未收齐、BVLS 求解器尚未开始时，不能作为 BVLS 的有效学习结果。last_row 最后阶段在第一个 native 派发前拒绝，actual 0、reserved 17；其约 0.765 秒区间不是整个单元的约 1,200.114 秒累计 phase 时间。

完整原集合含 880,316 文件、3,847,646,654 字节；受控归档 880,331 成员、845,613,332 字节，其中 15 个为另列收集文件。打包与回读前后原集合相同，收集约 529.170 秒单列工程成本。原科学约 19,778.065 秒只表示已观察连续前缀，末端写出后成本仍有未知，不称完整 56 单元总成本。原件不重新作为公开资产上传。

### 10.47 确定的接口修正与宿主成本机制

feature producer 写入 training_Reader_calls_for_this_row，consumer 却读取 training_Reader_calls_for_this_training_row；单键候选将后者改为前者，保持严格索引及 ==0。完整静态源码已审阅，但此版尚未应用到新实验或执行 BVLS。公开差分与派生报告见 [修正目录](learn_a4_b2_failure_repair_v1/)。

两个原 last_row 同序号阶段的区间为 2.664254644 秒与 5.279193422 秒；各含 17 个真实调用。原 f0_wall 合计为 0.007859460 秒与 0.009483588 秒，且包含少量返回转换/序列化前缀。它们不能称为隔离纯 ELF 时间，也不能与阶段时间相加。增长最大的是首次进程 BEGIN 前的宿主区间，0.573019670 秒增至 2.259039098 秒；现存计时不足以进一步给每次扫描、哈希或 OS 等待分配精确秒数。

源码每 phase 结算审核整个全局前缀，并在 A2 准入再次审核；仅 8052 次结算的第一层访问量为 32,421,378 条。每 phase 还遍历单元目录，每个 native 创建新 Python 子进程并核对全部来源。增量审核与有界进程复用需要保持完整冷恢复审计、BEGIN/RETURN/UNKNOWN、固定期限和全成本分母；不通过删除检查或延长预算宣称提速。

### 10.48 分化实例数与精确接受集合损失

六组固定算例已在单次整数/约分有理数执行中核对，模型、训练、native 调用均为 0。三份条件独立的 3/4 准确判断，多数准确率为 27/32；完全复制仍为 3/4。复制弱判断还可能压过更强判断。XOR 的两个能力各自扣费后为负、共同部署却为正；其余三例覆盖服务 deadline、相关平均的边际成本及新增坐标特征的价值。

这些是指定有限模型中的精确结果，不是生产组织搜索或 NDU 性能测量。七个功能职责、内核家族、连续 profile 和实例数是不同变量；资源价格未知时保留 Pareto 比较，不能报告一个普适最优细胞数。

MEM 新核针对同一已接受集合计算 Δ=(m′−m)[N(m′+m)−2Σy]，以 Q² 为分母保留精确整数，避免再次 Q24 舍入掩盖小幅增损。HIA 固定 14 案例为 8 合法、6 拒绝；Rust 静态候选连接 owner 的真实接受前缀与完整父/候选 decoder。数值 N≤256 不等于当前 owner 可接受 256 次：至少一次 WRITE 与每次 READ 占用全局 completed，原 Credit 门使连续已接受 use 上限为 254，额外 WRITE/RESET 进一步减少。此版只完成静态实现与审阅，实际 HIA 构建/资格和原前缀消费尚待独立执行。

### 10.49 MEM 集成最终源与产品发布

原Worker197、三核21、独立artifact-only检查之后，按仓库规则完成scoped fix与fmt，再完整静审最终11份Rust源和30个差分块。13份源/锁变化经四次CAS提交推入541a00a2，draft PR8795。原测试仍绑定原已测源码；最终源与变更映射另列，fix/fmt后没有复测或执行旧ELF。最终源投影11575文件、124996997字节，frontier9766a1…；完成归档23478838字节包含1060原文件与另列控制成员，不包含后来fix/fmt原件。完整派生映射见mem_conditional_credit_v1/native_vertical_public_v1。CURRENT、未来收益及跨独立进程冷启动不在此资格内。

### 10.50 HIA tokenizer 新分段诊断与93.578%宿主校验

新完整Rust86通过，JUnit SHA a95d17c5469dc58cfc6de3d41b0553f5a5b29f9f656cae809d5c9baaaad23890；同源普通example ELF1994584 B、SHA13279fe031f0397bdef405eff3507cec9dfa2d2124d17401c53e23da358e7a6c。原五案例互操作全部通过，14次正向调用完整四段观察，无诊断deadline拒绝。burst3258258953 ns，<1秒false；逐次原1秒期限通过。host-before1573753537、worker208386305、host-after1475264185、response652155 ns；前后host总量占burst93.5781%。

源码独立审查区分Rust三项Python executable/producer/manifest与worker内部25个runtime文件检查。当前没有不可变对象能力，不允许由mtime缓存替代原完整哈希。scoped fix与fmt均exit0；两格式文件加helper等价to_vec()修正经静审，三源推9c9603e、PR8797叠放PR8796。范围外源变化0，之后没有重测/重建。真实生产模型与Memory消费资格仍false。派生报告见hia_tokenizer_diagnostic_public_v1。

### 10.51 Exact-loss 实际B3构建、机器码审查与numerical14

第一次普通Colab计划因账户忙而exit2，运行分配、B3、application均0。随后一次本地构建h1a2a83d5e7c-d253-1cbd2真实调用B3一次，原254编译器源与bootstrap身份完整核对。object12424 B、ELF21288 B，后者SHAb8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83。独立静审逐字比较11841 B text，核对2336指令/251分支，native最大栈6800 B，正常拒绝零写。

随后唯一numerical14 h1a2a84c2e87-d253-1ce03 exit0/complete/durable。14BEGIN/14RETURN、8合法6数值拒绝、unknown0；资格目录154文件81334 B，源守卫不变。原qualification SHAbdd6a1b7f059bc20b8d37b8744910171debbd5a3fc6603d556ca930c6acea9aa，checker6a7333f5acbc34ac687317c78febb8c014869bccba129b20f2f8a94208d94fad。+2/−12与±18014398509481984整数差值均精确。

14次f0周围区间合计453273 ns；innerwrapper495270094 ns、localwrapper907236652 ns、外h1261 ms，嵌套不相加。旧核/Reader/训练/正式数据/真实owner前缀新调用0。数值N≤256与当前owner实际use上限254分别记录。该核不证明未来收益；真实prefix消费者另行接线。公开派生报告见mem_conditional_credit_v1/exact_loss_public_v1。

### 10.52 S1首次回放的原件缺失与当前CI范围

S1十三源、完整前缀十九字段及五处消费者接线经根和独立审查。首次metadata-only回放h1a2a83a8ff8-d253-1cb5a exit1：七元数据模块导入、空prefix比较通过；首个既存COST_PROJECTION路径当前缺失，原文件读取0。原phase结果保存的PHASE_BEGIN位置与派生路径一致，不能归因为已经证实的路径计算bug。原归档/collection旧路径也不可得，此为当前指定路径观察，不是全局永久丢失证明。

既存COST_RECORDS.json完整7575598 B /8392a0241d19d6b36bf0e891e95445fff9d3d7d6f1e119ae8c9e442b51ddffe3，以及SCIENTIFIC_RESULT.json83739 B /dc251bf648b60be08308b2dbef9dfee757ac2f92fb6d08dd414c59f2b69387c4仍当前可读且摘要相同。下一V2只允许由这份原聚合建立replay-only行见证，不能创建缺失逐phase原件或放宽live的fsync见证。此时V2仍静态准备，没有8052行差分通过声明。

原CI run51529838132完整41项为25success/12cancelled/3skipped/1queued，CI required159476824124仍queued。取消不是断言通过，也不凭其推断断言失败。四个Windows Bazel shard的job成功保留，六个特定持锁target日志仍不可得。没有为本快照重跑、取消或覆盖原CI。


### 10.53 S1原聚合V2实际等价性与CI原终态

S1唯一V2聚合回放job1a2a85dcbed-d253-1d0ac实际exit0、输出完整持久、无取消/超时/重试。原8052条记录全部顺序提交，94个预定边界与未改full auditor逐字段一致，12组独立人工异常条件通过。两次原聚合读取完成，零逐phase原文件读取；九个原失败phase及原SCIENTIFIC_RESULT=INCOMPLETE全部保持。原结果23332B/SHA8a0162502cca3a1a15cc0cd8e4cff8a3463555756a8da310af2f9119690a1680；最终参考报告77840B/SHA10aab48c1b49e103afc47c1c314c6df7d0f078eb6778165567dd53f8679ef7f6。原stdlib后观测16.633583939秒，外层started至terminal16.974秒，嵌套不相加。

资格仅AGGREGATE_METADATA_EQUIVALENT_ONLY。原V1导入7模块、仅prefix0比较完成后在首逐phase文件打开失败，exit1记录保留；缺失文件未重建。5处live接线尚未执行，冷owner恢复、逐phase原件可用性及实际提速仍开放。13源原字节与派生结果已推[2494f545](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2494f5450fedfa4b972a0b6c62e1c06963089322)，见[公开入口](learn_cost_prefix_s1_public_v2/)。原私有控制与执行资料不重公开。

原0344d651的CI run51529838132全部41项已终结：25 success、12 cancelled、3 skipped、1 failure。CI required job159476824124于原UTC2026-12-24T14:02:17Z结束，Require successful applicable dependencies步骤失败。完整日志给出bazel=abandoned、repo-checks=abandoned、sdk/hepta-scoped=cancelled，原门对bazel缺少有效成功状态返回exit1。没有将取消/abandoned重标为测试断言失败或通过；没有重跑/取消该原作业。详细六个Windows持锁target日志此前不可得，继续保留该限制。来源：[原CI运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51529838132)。


### 10.54 真实 accepted-prefix 的 Core A、Caller B 与独立原件复核

本节关闭一个有限功能缺口：已保留且来源正确的历史接受前缀，经完整父/候选参数解码后，实际调用已构建的 HIA 精确损失核，并由独立检查器重算。Core A 九源推 [102190b01115d828a8b075a479f8a5fe4fd77313](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/102190b01115d828a8b075a479f8a5fe4fd77313)，Caller B 四源推 [0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089)，均在 draft PR8795。

#### A：真实 owner 前缀、完整 head 与精确损失 ABI

人工功能改动669增/0删：5新源、4既有源，完整投影11580源。新增opaque accepted-prefix只能由保留owner的真实接受状态构造；完整父/候选head、原target/credit与去重集合进入192B帧，不以摘要或fixture替换实际值。i128 checked算术和有界i64结果沿原数值合同，DENY_ALL及无自动采用保持。

原普通job **1a2a86a5146-d253-1d28f**实际exit0，600通过（Neuron403、Worker197）、1ignored、0retry，UUID c9256841-17a5-489c-9321-c1f9e61facb6；原JUnit126469B/SHA5d6821a77ffc7d14cd4f0c5fa3d1e353f13b15c76d5af44e70cb49b5e3fd0c10。测试后全投影源码无变化。该普通门没有重跑旧21次或14项原生资格。

scoped fix job1a2a874c5e5-d253-1d416实际exit0、零源码改动；fmt job1a2a8784da3-d253-1d494实际exit0，六文件格式调整、20hunk完整静审。最终RESULT16709B/SHA896d87876d1ca3e86ec36011706ca91c580dd9f6e41d6a1eb5afd61447e665ba；完整差分17754B/SHA6d2735ce57a733567b3c194b3b903b5ab1fc19e0ac9d3de6308d7098d8a6c782。没有fix/fmt后重测。收集器首次误寻不存在的child_started原件失败，修正为实际exit.witness后完成；原失败保留，没有由收集器重跑科学程序。

#### B：新增消费者的完整普通门与同次实际 ELF

B为4新源728增/0删，两辅助源保持，未改Cargo/锁。V2准备job1a2a87ac086-d253-1d4fd因重建父commit未保留实际时区及末尾换行表达失败，W尚未建立、科学调用0；改读原commit字节后，V3 job1a2a87cc54d-d253-1d560实际成功，实际父为102190b0，零fetch。原失败与新准备各自留存。

原普通job **1a2a87d17a5-d253-1d56e**实际exit0，197通过、2ignored、9binaries、0retry；UUID4b277378-73e8-410e-ab13-455b01bc18be，编译7m03s，测试132.233s。197为184lib+1finalprocess+4crash+4agentd+4bin；两个ignored分别是旧21链与新prefix，不能计为已自动执行。JUnit44463B/SHA7312505e90c931f6bbc269d752d66266b9d17a39de2d41f135f3d6196ac9e943，完整11584源码测试后无变化。

从该次Cargo实际报告捕获mem_exact_loss_prefix测试ELF：**61952424B/SHA d01cd70a71fb9e3f3f729761f8290c2c3e15109386dca3e86d3843fde626b077**。真实config7514B/SHAb04d33939954a88d21d779a9e3185a431dd34426791c71db72b08760c16c0f64，root GO1309B/SHA0dfa55e121a3233271e8cc2e941420ec5cb345f8fd389c787b45d2c114f606b5；二者绑定实际前置门、ELF和源码，完整写回核对后才执行指定ignored单项。

#### 唯一实际历史前缀调用

原job **1a2a8878262-d253-1d6d9**实际exit0，输出完整持久，无取消/超时/重试。指定mem_exact_loss_one_retained_accepted_prefix仅产生一个BEGIN与一个RETURN，调用区间[1,1]；原21链和14项数值资格均0重跑。

本次读取原read-first-a接受前缀，N=1，明确人工outcome为0，完整parent和candidate其余14字段不变：

| 量 | parent | candidate |
|---|---:|---:|
| bias Q24 | 8388608 | 7864320 |
| m Q24 | 2097152 | 1966080 |
| 固定前缀损失F | 1/64 | 225/16384 |
| Q²F | 4398046511104 | 3865470566400 |

实际Q²ΔF=**−532575944704**，ΔF=−31/16384。两个RNE阶段按原候选来源独立检查，未改成一次舍入或把累计和改平均。数值核N≤256；当前owner至少WRITE一次后的use结构上限254，其他容量/预算仍可能更早拒绝，本次只N=1。

RESULT4546B/SHAca1a2c822d86abfb97320f92f0c0bcabf5943d99f4d83011c6ee489c1c6c22c2。原owner前后用量21/21、pending=false、unresolved0；接受前缀前后相同，accepted1/expired0/abandoned0/open0；原Credit anchor65/MEM anchor8及参数当前性检查保持。新进程冷开的是已完成旧owner的字节副本，提供有限历史读取资格；原路径中断后续WRITE/READ、pending恢复及连续macro-step未由本项覆盖。

f0周围wall13185ns、CPU观测0；0表示分辨率边界，不表示免费CPU。child到结果56826832ns、child process209891765ns、parent到终态3174448132ns；外层h started→exit实时3212ms。区间嵌套不相加，parent CPU仍null，最终落盘/退出尾部依外层终态，实时差不冒充完整单调时钟成本。原120s parent/≤30s child绝对期限保持，UNKNOWN只可置真不可清除，旧READ/结算窗口不续期。

fix之前实际完成create-only原件保全：attempt49文件116285B、原owner17文件67496B、原parameter37文件23612B、原h六记录。前后原树字节相同；RETENTION24255B/SHA018422db3cb84f0b536bd2060df5c0bce9bc637facbe02448f35538a0b5861f8。

#### B 最终源码、独立审查和原件检查

scoped fix job1a2a889254a-d253-1d70f exit0：两个文件四处替换，三处ToString方法指针与一处ExitStatus::code。Clippy仍有warning，包含新测试两个固定ID/generation辅助expect及既有库/测试警告。fmt job1a2a88c7853-d253-1d79e exit0，三份Rust变化、Python全文不变，11584源无范围外改动。未在fix/fmt后执行测试或native。

最终RESULT10667B/SHAccd8b0679d25a16770a60f6095cfa51b30497f6e7a6cf4a8438be6ff61d7917b；tested→final完整差分56599B/SHA70db62afd21d24b43a5e853fcf304ef17434826f7e938150a423e20e02c8947c。根及独立审阅均从原tested严格重建12hunk，与final全文相等；39处尾逗号逐上下文复核，16个json!完整词项相同，模块路径/use/闭包及类型邻接均单列。独立报告9236B/SHA8dddab2344d27cf69585c2d937bd2be8a1301063844d611731641ed7f1717f48，结论GO_STATIC_WITH_LIMITS_FINAL_SOURCE_B。测试仍归属原tested/ELF，静审不新增执行资格。

独立检查器源码32105B/SHA756478880ebd31e74b84b389f8713ec30ff5f27eb721346e2c6606a64ff42544，根完整审阅后唯一执行job **1a2a88faa53-d253-1d7fd**实际exit0。完整150输入文件、658059B原件被读取/保全；重算两个RNE、父/候选及目标、192B帧/六缓冲、原BEGIN/RETURN、h终态、owner/parameter不变及原期限。结果 **PASS_ARTIFACT_ONLY**，RESULT1616B/SHA2425d8b7aa174eb3d96fb54b6d2b7b94f7f98060d55131178e567ffcc888efbc；TERM288B/SHA02248bfe6d2212e5af6e19cac94fdbffe3878c358874b2a7dc9b1db12efb8f5c。检查器新增native/Cargo/科学模块导入均0，没有重写journal恢复器。

公开派生结果、13源tested/final映射和两份原源码差分见 [accepted_prefix_public_v1](mem_conditional_credit_v1/accepted_prefix_public_v1/)。这次完成固定人工outcome前缀的功能评价；candidate_adoptions=0、fresh CURRENT=false、独立未来收益=false、NDU=false、RSI=false，完整跨平台CI未通过。旧失败、未完成V4及24未闭合代保持。

具体七谱系方案见 [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)：PRED定点尺度/一次宽累加舍入已明确，HIA核需实际.hepta/B3 object/ELF/ABI/真实消费者；原固定表示25参数两代研究可在BVLS与live成本修复后独立推进，不等待全部新谱系。完整框架HIA重写、默认部署、真实后续采用和自主多代RSI分别验收。
