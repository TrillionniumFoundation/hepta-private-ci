# 新 root-law 三候选：USPS 固定外部分布复测交付

## 状态与范围

本交付是源码和已保存记录的准入适配，没有调用 candidate、Torch、NumPy、转换器或模型，没有新的 USPS 解码/评分。
原 C 12 件与旧 USPS root 5 件的字节交付已完成；它们不作为新候选成功证据，不改原结果。
新父 source 为 8b38f606ac57d838c4e7658a47cf0aa11fe87aab，实际 H 为 1a2a4be86fb-d253-15e5c，request_digest 为 8f05c6f182a4f253aaabcbc1e1ebed9c4ed832819dfdf7adabbf4ebaf9a0ebe8。
原 start/request/terminal/read 从 ROOT_RECOVERY_ACTIVE_18.private.json 的四个指定 JSON 槽抽取并保留；父文件 257160B/SHA1f85ead73828545635906b3b881f011a36e1658b71a5d69b350f0274bb40f085。
这只是对保存工具回包的 JSON 投影，不冒称新的 H 状态观察。完整回包与 nonce 只存 evidence_v1 下的 *.private.json，不进入公开结果。

## 最小变更

只改五个 Python：usps_admission、usps_upstream、usps_summary、usps_driver、usps_saved_outputs。
前两件适配新父的 science plan、reference/endpoint summaries、实际 --phase science、原始 bias hex 和完整 MODEL_ROLES；不改变实际模型或端点函数。
后三件只添加复测范围与接受语义字段及其保存检查；旧均值条件 CE、质量、像素误差、负项和全文件检查不改。
36 件其余源/协议/计划逐字复用旧 evaluator，19 件机械模型/law/runtime/Owner 引用也与新父实际成员完全相同。
完整目录现有 47 件，实际 RUNTIME_EXTRA.json 与 SOURCE_FREEZE.json 尚待原 prepare_identity 正常入口生成；最终仍为 49 件，不能使用旧 runtime-extra 冒充新冻结。
源码目录：runtime_v1/frozen_v1；逐项身份与预备请求在 preparation_v1/SOURCE_PLAN.json、METADATA_REQUEST.json、SCIENCE_REQUEST.template.json。

## 数据与候选

所有三 seed 7103/8207/9301 一起评，不以训练接受结果过滤、不重新拟合、不替换候选、不用 USPS 调参。
同一官方2007输入已用于旧候选且结果公开，因此明确 evaluation_role=fixed_external_distribution_retest、official_test_domain_previously_exposed=true、real_holdout_qualified=false。
原 compressed bytes、转换器、顺序、标签映射、mask 与全部原模型输入保持固定。正式执行仍先准入三个候选，再作该进程唯一完整转换。
26 个外部角色已逐 SHA 核验；候选 NPZ 本交付只核字节，不解数组。未来正常 child 才核全部64值、角色和checkpoint，未通过即失败。
原三 surrogate 负候选与其旧 USPS 严格负 root CE 保留为历史；不改称新候选结果。

## 目标与预算

12042完整端点、3853440叶、4624128 Dense、7784334144注册MAC，189卷/192流/395科学文件/401总文件不变；实际所有反事实费用完整记录。
沿旧 USPS 实际合同：1200/1320/1490/1500秒，CPU200%、内存/输出各2GiB，3GiB初始空闲/1GiB保留，原单件与IO门不变。
旧 USPS 845.6635s科学/911.650443535s outer/1422364806B只作为资源依据，不预测新候选一定完成；触限保留partial，不自动缩范围/重跑。
原 summary 的三个 gate 仍是 mean conditional CE / quality / pixel；新增 acceptance_scope 明确此历史接口，不能把它当新 root 目标的联合接受。
所有2007逐context端点CE区间仍完整保存。新 root 目标须另对它们作均匀root聚合，联合原独立quality/pixel阈值，不用 pooled 或条件均值替代。

## 静态与交接

byte assembly H1a2a4dcc1ee-d253-160ae实际0，413B stdout/0 stderr双EOF、完整持久终态；33个Python AST通过，旧49/父55/26输入前后身份不变。
实际回读五个修改源码、SOURCE_PLAN、INPUT_BINDINGS 和两请求逐字相同；没有运行资格或科学。
assembly_review_v1 保留原config、构造源码、11份逐文件diff、原结果与manifest；delivery_v1 保存实际工具原件和本说明。
建议三个新增发布批次分别263/276/224源文本行；36机械引用可沿既有 Git blob 复用，最终 receipt 为运行时49相对路径提供真实回读映射。
根审阅后先派发已保存 METADATA_REQUEST；实际两新文件发布并回读后，只填 SCIENCE_REQUEST.template 的三处真实 publication/freeze/receipt 值，再由根唯一派发。
不调用旧 UNKNOWN HIA，不 allocate provider，不写 Git，不覆盖旧冻结或原实验。
