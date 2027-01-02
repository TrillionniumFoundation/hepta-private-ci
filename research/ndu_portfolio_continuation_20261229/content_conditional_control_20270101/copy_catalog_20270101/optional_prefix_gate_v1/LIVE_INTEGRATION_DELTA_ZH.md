# 从离线 prefix cover 到真实 owner：精确增量

本说明独立于 fba0ce7f 冻结资格源；不改旧实际，不授予新执行权限。所有旧路径以下均相对固定3513db35a4f91abf17fc1883e82f6083d9768e73的 actual_originals/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/。

## 已能直接复用与必须共同改变的边界

| 位置 | 已有真实合同 | 新采用所需增量 |
|---|---|---|
| shared_capture_copy_catalog_v1/copy_catalog.py | 15物理计划，单一ImageChoiceAdapter，4 durable process，原fees/cleanup | 原字节复用；不加入独立image_copy成员，不增加100000末槽fee |
| shared_capture_copy_pruned_v1/pruned_contract.py:172–189 | full-capacity、rho/lambda/beta/盒、原tariff、固定δ | 数学门复用；不得把本轮门扩写为任意预算fallback |
| shared_capture_copy_pruned_v1/pruned_cover.py:52–134 | 原15→5覆盖、完整原scope/存储表、10条严格边 | 先重建该原cover；新prefix14边单独保存，旧cover不改字节 |
| shared_capture_copy_catalog_v1/copy_graph.py:26–82 | 编码器本来接受1至5计划，8槽原native ABI | 本轮prefix_graph已编码1/5及新第四BIND；仅离线图资格 |
| shared_capture_copy_pruned_v1/pruned_selector.py:17–37,54–115 | 新source绑定execution/objective；固定five evaluated；一组native | 派生新objective/execution generation，调用新门，按其准确1/5 key集送native并选择，保留0原始future访问和once-only语义 |
| shared_capture_copy_pruned_v1/pruned_native.py:6–39 | 原pinned runner的一次性包装，没有额外hardcoded-five gate | 其无重试/验证回执链可保持；不能说此包装本身要求五条，key约束主要在graph、selector、adapter |
| shared_capture_copy_pruned_v1/pruned_decision.py:22–38,124–208 | 固定value字段、旧value/payload schema、len(evaluated)==5；恢复重建同graph及interval keys | 新schema/字段集合、prefix记录+摘要、1/5 key集、原/新cover来源链、同输入图digest、旧量化/regret/费用重建，必须一起改变 |
| shared_capture_copy_retained_v1/typed_wire.py:32–80 | 只接受两个既有decision schema；其他schema拒绝 | 新payload schema需明确资格，不以旧schema名称隐瞒新含义；相应retained source、bindings和storage估计一起派生 |
| shared_capture_copy_pruned_v1/pruned_storage.py:28–99,120–192 | 真实producer exact nominal class/方法source检查；真实pending batch前后重读；原typed bridge与4成员 | 新producer classes/完整source pins与当前pending owner重新捕获；旧历史scope重建不能代替它 |
| shared_capture_copy_pruned_v1/pruned_session.py:28–113 | 全部binding、模型族、objective/source、wire资源包络共同建立 | 新会话新绑定，不将旧DB换名为新任务；4process/原物理cost不变 |
| shared_capture_copy_pruned_v1/pruned_admission.py:48–107 | 每步全成员frontier、quote、reserved balance与owner ops核验 | 复用逻辑但绑定新value/adapter类型；任何默认fallback不得绕过actual selected-plan授权 |

## native 输出与账本不能偷换

原 copy_native.py 的 BINARY_PIN 是23,738,064 B，SHA256=16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2。当前本轮恢复的165源和原committed decision输入不是该binary的可用性证明；真实采用前必须通过正常已授权通道重新得到匹配的binary或独立新backend资格。未确认可用不能直接替换Decimal point后端。

原 _validate_intervals 在pruned_decision.py:54–82按实际传入plans核精确interval key集，按下端点选择，保留1/S和1e−8门，并由真实native work重算setup费用。函数的报错字符串说five，但核心公式可用于合法1-plan集合；调用者目前169–175行硬锁五条。新版本应明确接受新cover认证的1或5，保留这套区间/regret逻辑，不能把单计划称为native已给严格全实数最优证书。

旧setup=1,300,000+实际native work ticks。55,810是原5-plan真实值，不是本轮1-plan预测值；不得按8/40比例、9×283或图节点数报价。原full_setup_ndu_value为null，本轮也保持null。host证明/验证工作必须真实记录；没有新增价目时不能写成零成本或已知净收益。

## 恢复与失败的最小义务

新记录必须持久保存两份cover及完整原law witness、原scope/proof字符串和源身份。恢复依据同一历史proof重新构造1/5图、核stored native input/output/work与interval key集；概率law历史不靠重新读bank或未来target补全。真正execute freshness仍查恢复后全成员epoch/frontier与当前owner，而非只比较旧query anchor。

原Copy5三阶段已有slot1完成后的正常退出/新进程恢复，不能改称DB提交后、local状态尚滞后的注入崩溃。若后续目标是检验该更窄窗口，须另建明确故障点和新资格；不能借本轮纯有理成功自动关闭。

任何新增proof判不出时只保留原五条，原full-capacity准入失败仍拒绝。若进一步扩大预算域，必须另证所有真正可行原15候选的覆盖；新gate没有这个资格。

## 验收用途

本轮新增的是同一有限经验任务的严格目录归约与可恢复证明表示。copy_video4原来已被实际native选中，因此成功归约并不展示新动作改变、新内容生成或自然质量提高。下一实际比较应先测单计划native原工作和host证明真实成本，再判断总成本是否下降；模型质量/未来生成仍需另一个合法未来目标任务。
