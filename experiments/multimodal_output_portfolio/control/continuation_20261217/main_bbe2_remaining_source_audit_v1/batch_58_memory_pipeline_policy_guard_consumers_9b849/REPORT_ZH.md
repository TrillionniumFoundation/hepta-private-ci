# B58：文本记忆流水线与有限 policy / roundoff guard 全文审阅

## 结论与范围

固定 50 个源码文件全部完成语义阅读，共 428,072 字节、12,399 行。来源仍为 main 固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`、树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本批包括 25 个实际产品实现/测试文件和 25 个 qualification 文件。50 个路径与既有并集不重叠；同 blob 的不同目录路径分别完整读取，不称为独立数值实现。

两条具体结论：文本记忆产品链已有真实调用代码，持久 root session 启动后，stage1 调用模型抽取文本，stage2 启动整合子线程，将文件产物与数据库租约和水位协调。这是一条文本记忆消费链，不能据 memory/phase1/phase2 命名认定其训练数值模型或执行递归 NDU。有限 DAG 的残差 guard、精确 policy improvement 和 word-roundoff 资格机制也已有细致接口；但其线性递推、逐节点自由动作和给定输入前提，必须与共享 θ、多模态生成和非线性 NDU 单独对齐。

确认一个窄普通工程缺口 F58-01：sparse replay CLI 在完整 `fs::read` 后才检查 16 MiB，该字节门没有限制入口读取。已给保持原阈值/菜单的最小设计，未修改或执行项目。B57 memory import 部分发布责任缺口在本批 service 消费者处获得补证；没有声称已经修复。

## 正式与候选覆盖

ROOT 最新已正式接受 B56，固定树正式覆盖 **2,793 / 12,636**。正常不可变回执：

- acceptance：`1fa00f696440efd9fd3213f2895e30412d746ba2`
- delta：`5196c2bee89957f94be1433f52efc0c7135c702e`
- range receipt：`973a079f23653f80c9a8902557d38f81cfe3269d`

三件正文已在本批正常完整 fetch，核普通 Git/bytes/SHA 身份。B57 的 50 路径仍为冻结待 ROOT 接收候选，DEL `c4c7363a6b57d260e8a5e884d7872f869d11adb4`。加本批后候选唯一并集 **2,893**，固定目录仍余 **9,743** 路径。本件不颁发 ROOT 接收，不迁移 DD25/current main，不宣称全仓完成。

初始 scope 曾记录当时正式 2,743；其原件和恢复快照保留。新 ROOT_FORMAL_PREDECESSOR.final.json 附加后来正常到达的 2,793 接收，不改写旧观察。分类独立保留：ROOT 正式待原分类器核对166，B57候选新增26，本批qualification新增25，候选分类未决共217。该未决不抹去路径阅读，也不伪造原分类统计。

## 阅读证据

原固定计划131段。实际ledger共137条，134条完整有效、3条截断零信用、0 pending。被截断 b58r045–047 为 startup_tests 的1–360行；原记录保留，分别由 b58r132–137 六个60行完整显示段替代。没有以旧段号重造回执。

| 文件 | Git blob | 内容 |
|---|---|---|
| SOURCE_IDENTITIES.json | bfebdc4b2a47a442ec95899b0cb38af7ea484254 | 50源路径、bytes/SHA/Git/完整行数 |
| SEMANTIC_NOTES.json | 741604a1bacb18879651a25bfd6d9175e75951f1 | 逐文件语义、真实消费者、限制和有效段 |
| READ_LEDGER.actual.json | b92726908d7f5e5f7cf1b6ffda9e667e5daf9644 | 全部实际完整/拒绝显示事件 |
| RANGE_PLAN.final.json | 3e09eb037f286be5164775c422832eaa0f4ae693 | 原计划及新身份替代段 |
| COVERAGE_DELTA.json | 07bf57b956e241189c0f446a5c073b15b97642c6 | 可由旧ROOT并集+B57候选+本50重建的差分 |

本批交付正常 create_blob→全文fetch字节核对；只写不可变对象，未写tree/commit/ref。当前Git-only交付，local_exact=false，不声称已在Library磁盘落地。

## 真实产品链：文本 rollout → memory

### 启动与 stage1

start.rs（Git `307684c7e6847a979cd24d730a54ac75e7a29520`，21–88行）限定MemoryTool、非ephemeral、root source，缺state DB则跳过。后台任务依次准备布局、扩展instructions、无token pruning、已有rate guard，再调用phase1和phase2。

phase1.rs（Git `272e9870e5f1d499df6b4f651939a09f09a537d1`，50–570行）按source/idle/age/scan取得ownership token，最多八并发。读取真实rollout、保留模型相关消息，沿既有redaction处理输入和响应，要求strict JSON schema，再按同token标成功、无输出或失败。保存raw_memory/rollout_summary/slug和指标，不是数值θ。

runtime.rs（Git `b5bcef3aa7a25607da4ad3f4e3762dd6c0aded8d`，113–330行）实际消费 ModelClient.stream_memory_with_policy 的文本delta/完整message与token usage，传入当前线程的provider policy。本批不改资格或权限边界。

### stage2 的产物与责任

phase2.rs（Git `b3c0fbb2450f75c792a73ec34a9e9c0fedabadd0`，47–556行）先claim全局token lease，再准备工作区/读Stage1Output/同步raw和summary/计算diff。需要时启动真实MemoryConsolidation子线程。完成监视与90秒heartbeat分开保留；PendingInit、Running、Interrupted不随意当终态。shutdown未完成时不移除责任、不把baseline当成功；有效产物提交前再次确认租约所有权。

workspace.rs（Git `1b51b052908c5b1e288686668ba5613d32015f18`）用Git baseline跟踪文本记忆差分，验证MEMORY.md与以v1开头的memory_summary.md，去除生成diff后reset。该baseline是文件整合版本边界，不是数值checkpoint；格式正确不等于记忆语义质量已评估。

storage.rs（Git `7e39057d5026d00af6b97bc8ddc7dbc1d910c44c`）把调用者提供的Stage1Output前缀写summary/raw并清理旧summary；不声明整个目录原子发布。extensions/guard/prompts/control及相关测试均完整读；清空memory根不是权重reset。

startup_tests.rs（Git `2c67b4ba7fca1d894f5b5a122780d17fbdf7ae8e`）含13个现有Tokio回归，真实ThreadManager/state接口配合mock SSE，覆盖资格、文件产物、provider default/override、live metadata、子线程成功关闭后移除等。本批只读，未将测试预期当通过。

### 取消边界

runtime显式initial-submit Err会尝试10秒shutdown，成功后才从manager移除。NewThread至submit await的任意future丢弃没有在此文件由Drop owner覆盖；但当前启动API是detached task，本批没有建立新的公开正常取消触发fixture。仅记有限证据边界，不制造已复现缺陷，不宣称所有退出都已清理。

## 有限数值资格机制

### 残差与共享动作

robust和coupled目录中的guard/input/checked_ratio三个原件同blob。基本误差包括保存值Bellman residual、reward error、transition error×保存值幅度、transition upper×后继误差。负lower只Inconclusive；不估计真实模型误差或发生产授权。

coupled.rs（Git `58df74c99f1ae80b478f549f40af2b8616baad73`）先调用旧guard，再以私有VerifiedPair固定输入/旧包围。同动作只有在调用者声明共同reward/fee/transition/物理坐标时才消去reward，使用共有transition交集和后继差值区间；不同动作保留旧界。新pass失败不抹旧完成，最终budget未过不标新证书returned。声明不是事实验证，三个verified/authorization标志仍false。

### 精确 policy improvement

policy_guard.rs（Git `0b31711d00cf4f9443a77a84c1d846058d917a43`）采用 terminal+Σweight·(continuation−fee)。guard用baseline continuation，不能拿最优continuation冒充实际baseline。它重评guarded/improved policy，核weighted occupancy性能差恒等式。

oracle逐节点独立选动作。共享网络θ、预算、联动输出未必允许该策略；不能把其最优值当可部署output portfolio。线性Bellman递推也不是风险敏感NDU。wide dyadic使给定有限字输入在成功算术域内精确，不提供无限模型规模或所有floating kernel一致性。

### pointwise roundoff

lowering.rs（Git `e1c1f05293502931baacb76dee1815219e91fdb5`）实际消费既有homogeneous belief circuit IR，保留节点/term顺序并逐系数记录word与ideal差；拒绝非dyadic，只支持原三input、linear/ReLU和有限图。

circuit.rs（Git `e0cbe59294907e80a7511b4a14abd08ea5067105`）维护ideal、observed word、error；max展开三次操作。machine.rs（Git `b688b2450fe62f93c6fa793700049165b17fdad7`）有基本F32/F64 native函数，先留返回word再核finite/残差；circuit前后只读MXCSR。dag.rs（Git `904531e01a503e8c2d2f7a7bb605fc75a7ab1b81`）要求全动作ideal绑定同DAG正scale·Qstar后才作动作/loss声明。

这是一条具体资格IR→word circuit→point证书→DAG binding连接；不是tanh/softmax/autograd/媒体encoder或当前完整参数模型的lowering。本批未执行这些模块。

### terminal permutation

terminal_permutation.rs（Git `59c7b4a2aa14fce67ff955c33cf4ae74f7d0719c`）仅旧4/5赢家且score不等时lazy调用同State endpoint；严格方向允许交换原两个word，保留其余score/first-index合同。非负Delta仅从terminal决定建立，不变continuation不能当即时零。外层须拥有同checkpoint、合法mask、normalized law。二分类terminal后处理不是四模态组合生成或共享θ优化。

## 普通跟进与下一步

F58-01只针对sparse_guard.rs的读取上限顺序，设计见F58_01_MINIMAL_DESIGN_ZH.md；最小改为先限定reader至cap+1，保持parser/半径/四arm/输出/资源门，无source应用或压力运行。

F57-01补证：external-agent-migration/src/service.rs（Git `129ee8f01d90711110d40ab68caf8c104a7e5fd6`，394–432行）只汇报memory_import成功/失败，不重判workspace_changed或补排consolidation。原局部发布责任仍须原位置修复。

sparse outward算术依赖兼容浮点环境；本文件未观察MXCSR，外层合同本批未建立。记作条件来源待核，不宣称已执行结果错误。

NEXT_SCOPE_PLAN已固定新50未读路径、566,184字节，沿text-memory read/citation、rollout持久化、MCP turn lifecycle和native thread spawn继续查消费者，尚无阅读信用。

本批0 H、0项目/测试/模型/科学/native/AST/import执行，0权限/阈值修改，0 tree/commit/ref。自行JS只核文件身份、显示范围与集合，结果单列，不算项目测试、训练或研究质量提升。
