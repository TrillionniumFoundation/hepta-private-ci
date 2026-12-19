# affine whole-NDU V3：独立静态工程门审阅
冻结包2c30c6d13d3ea1771e64e64c29d61b9a17cdef67；结论：本范围未发现静态阻断，可由ROOT正常发布新事件。未执行候选、Rust、AST、测试、H、CI或ref写入。

## 完整原件及增量
- 全文读helper7b871ba573ed9cfc1433c6eb7ec32f780ac34fad（420行/30,778 B）、WF0046e4204c177cea3f74b6eceeef0b3daebc4016（114行）、protocol6b8084db41be2c66a87f1c9979127ec9c4a7603c（54行）及RUNac79c17a0dc3ab897a7d9b04ebc67616fea04848。
- 以旧cdcf495/28bf1d/c8824a为完整前像，对delta2ca1976b6d83587737b6d45ab49714111fb178cf独立重放：19 helper替换、5组共12个WF替换、16个RUN字段均正反恢复全字。16个辅助函数逐正文原字相同，包括protected_lines、snapshot、JUnit保全/解析、run/cleanup。
- 此前新66行数值/类型审阅与7个准确/*raw*/注释范围继续适用；本次正常fetch已应用tests d46dbf15278330df6e77e51725106a6a51cc8109，归档副本全字同。没有新产品算法改动。

## 实际来源与目录
- 独立normal compare与完整canonical git-commit GET确认：source8dc51c187491cdb2c154389ac04361c04db5a2d4、treeed7ad570ecce057e78f918a2880f5d89c860c831、唯一直接父/BASE/HISTORY_BASE bc7ebc950fca2f5078a646975758d7dfb5c17eee；ahead1、16路径，未到API300项边界。
- 全部16路径与RUN相同，Rust恰1条live测试+1条同字归档。11树/456entries的规范Git tree hash独立重算，父子链连至实际root；74路径的blob/size/mode逐项匹配，58条NDU Rust均在表内。
- 74针总1,105,112 B，73针与旧RUN完整tuple相同，仅tests增2,750 B。本轮额外按固定source重新读取15个受控源及1个归档并逐全字SHA/Git核同，含三许可Rust、全部7个必需测试定义文件、Cargo/规则/just/formatter/nextest入口。其余继承已审旧tuple并重核当前tree映射，不冒称本轮重新读取全部58源语义。
- 原37个required按原顺序保持，追加affine_yz_saved_multimodal_tree_step_matches_fraction_reference，共38。38个指定末级fn在其实际源各唯一；运行时原JUnit门仍强制whole命令退出及每个required唯一、无failure/error/skipped。
- 原历史176结果不覆盖新增叶；本门actual总case、事件和结果均待正常新原件。旧V1保护行失败与旧V2结果原样保留。

## 写许可、formatter与失败语义
- 写许可及protected scope仍为core/tests/lib三路径。实际初始FORMAT仅新tests，singleton须属于原三路径；历史Rust集合严格等于该singleton加唯一archive。准入范围缩窄没有把archive变成写许可。
- five snapshots均要求archive不存在且不是symlink；完整dirty/untracked/tracked删除、源HEAD、74针和原保护行比较不变。fix后先核三路径许可，再调用正常just fmt --base bc7；真实formatter的is_file筛选排除未物化归档，也纳入scoped fix的本地变更。
- workflow以固定产品commit checkout工作区、另checkout实际engineering event；正常push/attempt1、指定branch/repo、action SHA、工具版本、单线程、短私有TMPDIR及执行覆盖拒绝门保持。
- 顺序是whole just test --locked -p codex-hepta-ndu → scoped just fix → fmt；无测试filter、无新增CLI预构建。固定新叶仅保存数据算术，不调用decoder、媒体评分或模型。
- 原保护函数没有因曾经fmt拆行失败而放松。postprocessed_content_tested=false仍明确：非空后处理patch须另审，不能用测试前结果担保后像。
- 命令超时/退出/cleanup未知保失败原件，后续owned group动作受原门控制；最终capture可能失败。成功JUnit解析上限8MiB不截断失败原JUnit保全。gate=true仍要求测试源未变、fix/fmt退出0、完整final及保护/身份门同时成立。

## 预算与结论边界
- 45min job/36min gate/5min工具链/1min平台记录、共享2040s、test1200/fix600/fmt120、short30/cleanup2/final90，以及fetch-depth64全部未扩大；真实parent距离1在范围内。
- 每snapshot160路径/8MiB单件/64MiB总量、成功XML8MiB、观察free disk≥8GiB保持；不声明CPU/RSS硬配额。source+五个未变snapshot基数6,630,672 B，日志/patch/receipt/manifest另计，不能当完整工件上界或套旧16MiB receiver。
- 296项独立文字/JSON/身份/目录检查通过，没有未解决项。自有reader的一个JS语法错误与fetch_commit字段包装误判保留；改用完整canonical git-commit GET核tree/parent，没有修改候选来使检查通过。
本结论仅准备用于新源的正常工程门；不预填其执行成功，不改变数值假设、DENY_ALL或产品权限。
