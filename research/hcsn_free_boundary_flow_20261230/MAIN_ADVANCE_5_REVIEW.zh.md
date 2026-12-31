# 第五次 main 固定增量：整数准入与 Copy15 的真实边界

日期：2026-12-30。固定基点 `cbb73c85bbee1fc699976cb714ede78dcd5d0a9b`，树 `ca488911ba2b63e90f63235d729e9e20b5cf5ca6`；固定终点 `f5b7b54de08d62d6868f820bd35f1e54392d781a`，树 `41ce1ca9aab3e105fe555a47f6c212a1083e6b79`。本次不再刷新 main，不写远端，不运行归档科学任务。

## 1. 完整增量已经取得，250 条本轮路径没有交叉

根代理先前的 compare 报告为 62 个提交、恰好 300 个文件，因此不能用它证明文件清单完整。本审改用有界 Merkle 差量：9 份非递归树展开到变化的目录，再对三个足够小的新子树各取一次完整 recursive 树。12 份 API 树响应均为 `truncated=false`；标准库重建其中 152 个不同 Git tree 对象的字节并核对身份，全部相符。这是来源完整性核对，没有执行这些树内的代码。

完整变动为 **862 件新增、0 件修改、0 件删除**，全部为 blob，新增文件大小合计 **23,588,953 B**。三项分组如下：

| 相对 `research/ndu_portfolio_continuation_20261229/` 的目录 | 新文件 | 字节 |
|---|---:|---:|
| `hia_generation_admission_v1/` | 65 | 1,342,595 |
| `natural_inputs/shared_capture_copy_catalog_v1/` | 773 | 22,110,602 |
| `natural_inputs/shared_capture_copy_catalog_qualification_v1/` | 24 | 135,756 |

根目录 56 项中只有 research 的树身份变化；research 的 173 项中只有上述 ndu_portfolio 目录变化；该目录仅新增 HIA admission，并在 natural_inputs 下新增两个 copy 目录。`tools/`、`.github/`、根 `AGENTS.md` 和本轮 `research/hcsn_free_boundary_flow_20261230/` 均未改变。原 NDU 理论目录也保持原树身份，不能把这次归档数量解释成数百项新定理或新模型。

独立读取根代理两份发布 payload 的路径元数据：此前 237 条，当前 250 条，均无重复；分别与这 862 条路径取交集，结果都为空。当前 250 路径名单的规范排序 SHA-256 为 `c9ee78aceaba6b246e7174250b92e226eb81f10bda31878782b3f48b9c934d01`。新非自治模块与本轮研究/工作流均在该范围内。完整路径、mode/type/blob/size、来源树、内容审阅身份和两份 allowlist 绑定见 [MAIN_ADVANCE_5_MANIFEST.json](MAIN_ADVANCE_5_MANIFEST.json)。

这不是重做最新全仓内容审计。原全仓数量仍属于 `8de88fd39f823b7707b6906dbe7892b8855b20dd` 基线；这里的 862 是两个固定端点间的完整新增文件数，不是最新全仓文件数。内容审阅 18 件、共 317,018 B：17 件全文，1 件大 JSON 只读指定结构化字段；其余 844 件仅覆盖路径/类型/大小/blob。所有18份下载内容的长度与重新计算的 Git blob 均与固定树相符。没有声称逐行读取 862 件源码或独立重验归档中的全部逐根/逐状态证据。

## 2. HIA 的新实际进展是六个 u64 的准入谓词

全文读 [HIA README](../ndu_portfolio_continuation_20261229/hia_generation_admission_v1/README_ZH.md)、原方法稿、owner 补充稿、独审说明，以及实际 canonical Core、实际摘要、原 Core admission/native verification、费用和出版门。

canonical Core 是 18 个操作、一个 block 的无副作用直线程序。对合法六个 u64，返回 1 恰好要求：请求 mask 非零且两 mask 不超过 15；请求是可用 mask 的子集；cost 为正且不超过 remaining；expected/current revision 相等。实际函数没有减余额、访问模型权重或原子提交。Core 的比较与布尔合取确实实现这一命题，不能由函数名推断额外 owner 行为。

已保存 V2 资格为固定16案，每臂16次 native、每臂16个 VM参考，共32次 native及32个VM案例，四路返回一致。两臂使用同一份13,720 B ELF，SHA-256 `b5dbe652ea44175aff4410415b74e4a70439df4825022726ddbda1f83471e5e1`；目标 artifact_bytes，结果 `unchanged`，没有 adopt。实际 canonical Core SHA-256 为 `b921f9f40ca8e26561e0d1857b1c6d9f2acd1a526246cc8e544d5c39a16c92d6`。这些是原件报告的已有执行，本审没有再执行任何案例。

官方证明的三种 claim 应分别保留：

| Claim | 对当前确切产物的结论 |
|---|---|
| core_admission | 已识别全程序检查器接受 exact Core；不是语言完备正确性定理。 |
| encoding_check | 同一实现重新发射/链接的字节与产物及 ABI inventory 一致；不能排除共同实现错误。 |
| lowering_refinement | 对单函数、unsigned scalar、无环、无借用/foreign入口的 exact final ELF，在独立 Core/x86/ELF 模型及列明 caller/loader/checker/Z3 假设下，记录了全输入 return/abort、模型内存界、SysV 保存状态和模型终止的精化结果。 |

第三项是有意义的新增、限定的原生精化证据，不应降格成仅16案例测试。但该 Agent profile 明确不接受借用或 foreign 入口，所以不能直接覆盖本轮16字节 mutable-buffer编辑原语；不能把新标量函数的 proved 标签移到另一个程序、旧第五项 SMT UNKNOWN 或任何浮点网络上。历史 UNKNOWN 与后来不同路线/不同产物的有效证明各自保留身份。真实硬件完整 ISA、检查器机器核验、调用者/栈存活、loader映射、信号/并发、资源耗尽与部署授权仍不在此结论内；`execution_authority_granted=false`、`global_safety_proved=false` 未被覆盖。

后补的完整 Core admission 原件与早期 typed projection 对应，补取本身是只读，没有重跑证明。早期独审缺第六份原件的历史说明仍在。这种身份闭环不能改写为早期审阅已经看到后来材料。

## 3. HIA 与 owner/NDU 的接点仍需完整事务

[OWNER_INTEGRATION_ADDENDUM_V2_ZH.md](../ndu_portfolio_continuation_20261229/hia_generation_admission_v1/OWNER_INTEGRATION_ADDENDUM_V2_ZH.md) 把 cost/remaining 限为 neural_calls 这一轴；dense_macs、events、output_bytes 另外三轴可以为零，仍需 checked 聚合和同一个 owner 事务的准入/扣账。该纯谓词不能代替四轴 owner。

补充稿给出的 epoch 反例有效：restore 可以递增 epoch 而保留 revision；两个 revision 都为7仍可通过本函数，但旧 epoch 的 worker 必须由完整 owner 拒绝。因此 run/task/request/capture、Binding、epoch、revision、state、phase、deadline等身份与真实事务重检仍不可省略。若每个成功生成批次在同一事务内扣正整数 c_i 且不退款，才有成功批次数不超过初始整数预算；该条件命题不约束无限WAIT、失败前宿主工作或墙钟。

新文件没有实现 F64 的特殊函数、NDU的非线性数值或HCSN前后向。当前 registry 缺浮点 primitive 的观察限定于其公开接口，不能据此否认仓库另外已有的定点/整数或混合数值后端。

旧300秒 context 的预算失败保留，未观测旧native次数为 null。V2是独立授权的新900秒固定任务，不能说旧任务免费重试成功。两臂native调用合计时间99,663 ns，单次且无warmup、含FFI，不能据此宣称加速；原worker/进程/evaluation/controller费用有嵌套，不能相加冒充总成本。外部/discovery/model未完整测量，完整净优化收益未证明。

## 4. Copy15 有真实功能进展，也保留了完整负收益

全文读 [Copy15 README](../ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_v1/README_ZH.md)、源码协议与资格预声明、两个ROOT门；从188,867 B结果摘要中核对实际计数、16门、四个比较、恢复、环境、来源和限制字段。没有重验1,725条全部状态/动作区间或2,538个原始根残差；那些数量是上游只读审阅的已有工作，不计成本次新增验证。

该目录把 image 的 absent/learned/copy 三类与 video0..4 组合为15个固定计划。image目标是已经观察到的第3帧灰度视图；video才预测未来4帧。copy通过同一owner的真实输入准入、Tensor outbox和费用流程实现，0 dense MAC/0神经调用不等于0 CPU、0 I/O或0内存。这个基线是任务定义允许的合法动作，不是未来图像生成能力。

实际记录支持11条完整正常/强制/恢复路径、91次神经前向、25,169,408 dense MAC、5,212事件和572,032逻辑输出字节。16次native尝试中15次成功、1次预声明收费失败；失败的work和utility继续未知。实际数字没有被101次神经调用等预算上限替代。训练更新为0。2538个post-seal Decimal根属于独立后验审计，不是在线setup求解次数。

四个开发请求均选择 `copy_video4`，与直接copy+video的对应输出逐对相同；完整setup及末槽费用后的ex-post净值差仍全负：

| 请求 | NDU减direct的完整净值差（显示有限位数） |
|---|---:|
| train / bear | −0.00004433440652945752 |
| validation / blackswan | −0.00004437860570989461 |
| test / bmx-trees | −0.00004393336041889813 |
| test / scooter-black | −0.00004420145420966452 |

完整Decimal字符串和负号保存在原ROOT门。四个estimated净值差同样为负。已付共同setup下的generation支配，与跨执行器比较的完整净收益，是两个不同命题；目录纳入copy不自动覆盖规划本身增加的费用。源码协议引用的既有known-target-copy支配条件仍要求相同信息/未来耦合、video状态、时序、后续可行性和已付setup。这里的实际反例说明，目录内观测regret为0仍可输给直接执行基线。

这四个请求都是已暴露开发观察，不能因split名为test就改为全新独立泛化证据。100位Decimal审阅不是严格浮点全域证书，`strict_full_setup_float_interval=false`、`true_conditional_bound=null`均保留。完整Binding不同，只比较协议声明的共同payoff/资源投影。forced learned/absent两个接口分支不能加入正常四请求的策略胜出统计。

## 5. 恢复、源码代际与本轮结论

Copy15保存真实exit77/78边界、三个进程、四成员epoch2 fencing、pending copy outbox双读，以及最后仅close的恢复。没有重新规划、native调用或raw重读，但第一次恢复会继续尚未完成的6次video前向；不能把“无重算已提交动作”写成整个恢复0前向。最后close阶段为0神经/0native。local outbox acknowledge不证明外部收件人已收到。

两项已知限制未闭合成通用保证：最终recovery RESULT wall只覆盖close片段，不是全流程耗时；simple-finally不能保证任意第二异常都完整保留。请求cgroup2GiB及读回当前进程membership，也不等于证明整个科学树不可逃逸。收费post-stem失败已经计入实际物理费用。

实际资格绑定133个文件的完整冻结依赖集合 `57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe`，其快照位于新归档的 `evidence_v1/frozen_repo/`。公开说明记录与cbb基点的133路径比对为17件同名同字节、116件当时未在正式位置存在；本次仅将新copy核心/资格放到canonical位置，其余留在冻结快照。这不意味着未来随意组合主仓依赖都已完成同一资格，也没有回退B01正式修复。

第五次增量增加了整数准入的有条件原生验证，以及同capture copy目录的实际owner/恢复/计量证据；它没有改写本轮首达、resolvent、时间序传播、Torch或WSP任何源和结果。本轮WSP训练改善但弱于零输出的已有比较仍成立，16件缓存仍是同批已暴露数据，旧SMT/metric UNKNOWN不因新目录而变PASS。这里没有新的SNN/Transformer优势实验，也没有闭合全模态泛化、端到端无BP训练或HIA F64算子实现。

根代理可在正常门禁下保留固定f5主树并整合本轮250路径；本审不合并、不部署。新增公开交付仅本报告和配套manifest，均小于512,000 B；下载的源/原件只在本任务私有审阅缓存，未复制进本轮研究目录。
