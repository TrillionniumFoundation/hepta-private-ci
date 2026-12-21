# B37 全源静态审阅：head、内容 forward 与实际消费链

## 结论

本批完成固定 main 9b849ab60cb26677831b3fcac409317093e9585e 的 50 个未读文件：378,993 字节、10,369 行、98 个完整可见分段。r020/r021 的工具显示实际被截断，原段零信用；新 r099/r100完整补读。原始错误、补读范围与最终快照均已保全，不重造未发生的旧回执。

源码确有新的 FullHX 内容 forward、实际 GRU/CTMC 与 MLP head、数值权重冷加载、任务决策和 checkpoint 消费链。也存在必须明确区分的 fixture encoder、固定公式权重、已保存观察重放和外部 backend dispatch。上述事实支持工程基础已经存在；它们不能推出全模态encoder→全局recursive NDU训练→同权重推理→生产部署已闭合。

确认一个最小普通功能修复 F37-01：旧 digital_read_before 的 model receipt 把 MLP 参数字节当 resident memory。已准备单文件完整 postimage，复用同批后继 joint 的整进程峰值观测 helper。代码未应用/编译/测试；原预算、阈值、模型和owner边界均保持。另对qualification中“私钥未进证据”的泛化表述给出范围约束，未访问任何实际密钥或推断真实归档泄露。

## 覆盖与正式接受

固定源树为 87bc796d1993c52fb13ebd1a45edd7b0cc446af2，共 12,636 个文件。B36候选覆盖1793个不同路径，本批精确新增50，候选1843，固定树仍有10793个不同路径未覆盖。

截至本包冻结使用的最后正式 ROOT 回执仍是 B33：fixed1643、DD25 1645，回执 Git d3bbb41017579a7dc47e2f28b9270c63ebb9e86c。B34/B35/B36/B37不能提前记作ROOT已接受。DD25只按已独立证明的四文件tree变动做同blob迁移候选：正式1645加200个未变候选路径得到1845；四个变化的prompt路径保留其DD25实际blob，旧blob不自动得新信用。

分类保留九个未决分配：B36两个QA路径，以及本批qualification/head_learning_contract的七个文件。缺失原classifier优先级合同，不能凭目录或文件后缀猜主分类。本批已知36 implementation、7 test/support，另7 pending；精确路径并集不受分类未决影响。逐类剩余计数明确是partial，不伪造精确合计。本批新增hepta目录文件0。

完整逐文件语义、精确原blob/bytes/SHA、读段与关键行见 SOURCE_READ_NOTES.json、SOURCE_IDENTITY_MANIFEST.json、SOURCE_REVIEW_MATRIX.md。原始50文件都是normal Git完整读取。元数据传输或postimage不增加源码信用。

## 真实执行关系

| 路径组 | 源码实际工作 | 不能据此宣称 |
|---|---|---|
| round9 Cell/content/owner | 五态再生CTMC、真实62维FullHX数字packet forward、原native owner提交 | 原始四模态encoder、全局NDU训练、连续diffusion精确解 |
| digital_read_before | 数值48→32→7 policy先选动作；到期READ才调用FullHX；配对checkpoint | 恢复时重新编码旧packet、每个计数都代表成功forward |
| digital_joint | 33维mass/9维bank，64维GRU或CTMC表，85→48→4 head，合法one-hot动作提交 | 已完成同一NDU训练export、并行生成六种输出 |
| head_learning qualification | pinned candidate冷加载、独立expected contract、真实CellHeadV1.evaluate | ProvidedFeatures是原始模态encoder；manifest字段自证训练 |
| RRSNN native_owner | 固定公式22→8 Q24 projection与真实owner组件测量 | 训练RR-SNN/生产Cell/真实未来utility |
| RRSNN bridge | 外部Python prepare→8feature→原runtime；recover零模型调用 | Rust内部已经加载训练模型；8feature就是81action |
| unknown_generator campaign | 离散统计fit、校准选择、冻结后confirmation | 全模态神经训练或bootstrap有限样本精确保证 |
| planner_r19 | 原Bellman forest分配优化、同fit工程replay | 新的NDU最优性定理或独立efficacy样本 |

关键消费链与每个接口的用途、限制在 TRAINING_CONSUMER_CHAIN_ZH.md 展开。各来源的任务标签和时间语义必须保持：read_before观察绑定发起source_tick；joint观察为到期当前slot；round10用公开likelihood的Bayes posterior。不能混用这三个目标写成统一质量提升。

## F37-01：资源回执的实际观测范围

tools/hcsn/digital_read_before_20261031/native/port.rs 原第90行的14,392字节仅是MLP参数量。该进程同时包含内容模型、有限表、runtime和其它状态。F37-01 postimage将这一字段改成系统ru_maxrss整进程峰值，完全复用joint_native_port.rs第120–132行既有helper。helper系统调用失败仍走原model拒绝，不返回零或伪造参数字节。

新postimage：f297eaa89c3a5ee0c2ed8a305e165ccb230ead0c，4824B，SHA256 f7345232ff623fb20cb3945b856136d309e3527e45dbc66731955a78913e78aa。所有diff前后身份在PATCH_IDENTITIES.json；原固定源不改。CPU/内存预算、deadline、合法mask、fence、ACK、UNKNOWN与校准阈值不变。

这是研究port的正确性修正，不能扩大为“生产云资源已测量”。整进程peak也不是瞬时RSS或单次模型增量。receipt/source digest可能正常变化，后续门要比较数值行为与新版本内部恢复，不把旧绑定强行迁移。

## F37-02：证据表述限定

独立final_use_test_issuer在RAM保管其测试密钥；native_owner_probe prepare同时会在自己的owner目录持久化另一个synthetic artifact-owner key。run_final_use_qualification把整个RESULT的private_keys_in_evidence恒写false。因此该字段不足以证明整个输出目录或未来归档无测试私钥；必须看实际归档allowlist。本批不读取密钥、不推断已经泄露，也不把这项范围澄清当密码学分析。任何修正先限定JSON消费者与归档合同，当前未给运行或部署结论。

## 已核的有限统计合同

已正常全文读取固定 protocol.json（Git aa26ee694508f5a50678a81bf810fda6e7aaaaa4）作为0额外信用上下文。2048校准及3×256×4确认均能被64整除，因此campaign只写满块不据此构成本菜单缺尾行。audit_statistics的硬编码对应这个固定菜单；它不显式核每个row键的唯一完备性，完整原始样本集合仍需原独立接收证据。protocol明确bootstrap为经验统计，不保证finite-sample coverage。

## 方法、权限与未完成项

本批只静态源码、普通文件完整性、metadata集合/范围核验和immutable Git对象。无H、模型、科学计算、项目import/AST、Rust编译、测试、运行恢复、漏洞复现、密码学分析或ref/tree/commit写入。作者一次过早添加policy note被EOF门拒绝，已保留真实错误，补读末段后才记录文件信用。

本地executor不可用，所有新增canonical正文按normal create→完整fetch相等保全到Git；Library目录仅是既有项目的计划落点，不声称已经写盘。ROOT独立接受、实际门、branch发布与任何部署分开处理。完整仓库仍未审完，NDU/encoder/权重消费者未证明的连接不以计数补齐。

后续固定B38为50个不同未读路径，共555814B：补StructuredValue consumer，继续Hepta资源quota/settlement/recovery、typed binding和final-use普通生命周期接线。只做功能正确性与安全维护，使用现成密码库接口，不开展密码基础或算法弱点研究，不运行攻击/拒绝案例。NEXT_SCOPE_PLAN.json冻结后才推进，已有正式/候选范围都不重复信用。
