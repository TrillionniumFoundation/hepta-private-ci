# V35 发布与中央账本的独立事实差异审阅

## 结论与范围

**V35 原发布说明与本次读取的实际原件一致；中央 v57 账本缺少这一轮后续观察，应追加事实范围，不改历史原文。** 这不是新的科学资格，也不构成环境、F/R 或完整 shared-W 更新成功。

本次读取固定研究提交 `9e1055bc19abcd3d02fc07f2468e20a12e2be590` 上的中央文件，以及本机保存的 V35 发布、Desktop V2 失败和云状态原件。标准库元数据读回实际 exit 0：111 项身份、发布连接、正常状态及完整日志关系检查；0 候选导入、下载、模型、native、H 调用或科学求值。46 个发布文件仅作完整字节/长度/SHA/Git blob 身份核对；本轮没有重新展开其科学或输入大档，不把此前作者或根的归档验收冒充本轮独立全档审计。

固定账本：256765 B，SHA256 `1355a0e1d3e184c2cd090a09c5ee0e9998bcdf6bac35053fab96da7b87c41e03`，Git blob `f1d295b6aced5cdbe05e60b5a32c1d403af10f20`。44 个 ID、原验收要求与原顺序完整保留在原文件及 `LEDGER_ID_EXIT_STATUS.original_projection.json`。本包没有写共享账本。

## 1. 发布事实闭合

V35 的 `FILES.original.json` 与 `PLAN.original.json` 的三组文件逐项同序；46 个实际文件共 2707204 B，各自长度、SHA256 和 Git blob SHA 全相同。固定提交链为：

| 阶段 | 提交 | 父提交 |
|---|---|---|
| 1 | `9852b334417582b6d1bff873e7bb24f198c2bf05` | `f8da486fc9211681991f420a495a47383fb181c8` |
| 2 | `299b1738c6461f741d22a6b00815679364934ba7` | `9852b334417582b6d1bff873e7bb24f198c2bf05` |
| 3 | `9e1055bc19abcd3d02fc07f2468e20a12e2be590` | `299b1738c6461f741d22a6b00815679364934ba7` |

保存的最终 ref 回应绑定第三个提交，tree 为 `d0a5e862ef85189aaac50a2b9eb8c22e1bd23706`。V35 的 46 路径没有中央账本路径。因此当前中央文件仍含历史 v57 `root_scope` 和 `root_followup_actual_v22`，并不表明 V35 发布漏掉了它所声明的 46 件。新增观察应以新的 scope 追加；历史 header 中较旧的 head、main、CI 观察不应直接覆写成当前实测。

依据：`originals/source/root_publication_v35/` 下保存的清单、计划、正常 Git 响应及 `PUBLICATION_ALL46_IDENTITIES.json`。本轮不做任何 Git 写入。

## 2. 对原 44 项验收目标的实质增量

| 原 ID 或范围 | 本轮可增加的事实 | 仍不能关闭的目标 |
|---|---|---|
| `native_finite_population_law` | 新 desktop binary 590392 B / `9f2eaa5454f73f8e833703f341d7b01151bfbf0e801f8f9594c3562e76e9b291` 的 V1R2 两组解析 law/seed、6 命令、24 保存字段均精确吻合；原法域与容差未放宽 | 统一数值误差、全部 law、完整新 NDU 图和训练成功 |
| `population_law_full_control_derivative` | 同点 V1R1 源独审允许进入其声明条件下的未来执行；当前 hard terminal words 固定时的伴随范围明确 | 真实两次 F、同点图、十个 R、shared-W 合并的实际链及新输出后质量验收；不能称硬 codec 的光滑梯度 |
| `input_initialization_and_readout` / `ordinary_product_integration_and_ci` | 原 checkpoint 与三个终端导出按字节恢复；环境准备来源完整 | Desktop V2 实际失败，未得到可用环境；本批无新 F/R，产品集成和新 CI 均不由 metadata PASS 闭合 |
| `retained_failure_evidence` | native V1 硬链接部署拒绝、V1R1 wire 域失败，以及 Desktop V1/V2 网络失败均保留；新成功不重标旧失败 | 原 ID 的历史矩阵要求和所有其它失败契约不被这几个恢复原件替代 |
| `finite_parameter_step_improvement` / `full_state_dynamics_and_credit` | 只可追加同点源码与真实执行依赖已定位 | 尚无此条共享 W 更新、真实候选前后改进或全网训练结果；此前阴性结果保持 |
| `true_four_modality_control_hamiltonian_and_allocation` / `natural_four_modalities` / `unseen_quality_and_foundation_scale` | 原两开发样本资料已恢复，仍是既有曝光数据 | N7 阴性结果、真实语义、untouched cohort、匹配成本与 foundation 规模缺口不变 |
| `hardware_cost_and_scaling` | 两组 native 功能验证及准备阶段实际墙钟/CPU 可分别保留 | 网络失败耗时不是模型训练 CPU；不同主机可用内存快照不可合并成一个实验预算或吞吐结论 |
| `hia_backend_scope` | 本轮不改变既有 selected-24 Q13 join 限定 | Rust native 六命令验证不是新增官方 HIA 后端或性能资格 |
| `repository_scope` | 发布与本轮来源范围已完整对应 | 全仓所有关键行审阅仍 open；研究分支发表不等于最新 main 完全集成 |

其余 ID、exit 要求和历史 evidence 原序保持。`all_original_blockers_closed=false`、`twenty_hours_continuous_research_claimed=false`、`scheduled_continuation_tasks_created=0` 保持。新事实不足以更改 `latest_main_integrated` 或把历史 queued CI 升为 fresh PASS。

## 3. Desktop V2 失败与可复用字节

真实 job `1a2bc608495-49c7-77f6` 为 exit 1、failed、完整 durable stdout 159 B / stderr 0。终态原 stdout 绑定 receipt SHA `640db54086ae3fc2d66d448d242a2c0ab4208174e8af913d4efdbaac2a46fb58`；receipt 的报告 pin 精确指向 45702 B / `5b2621dbf138ebb7a74a36171c301f8cdd5bd3ee65a129dcd2c87d93c17516d8`。本轮核了这条原件连接，不接受只读 `passed` 的摘要替代。

4 次实际 whole GET 共保留 59550390 B：Torch 33229122、av 10485684、numpy 7472256、transformers 8363328。Torch 的具体失败为 socket read timeout，另外三项因首失败取消；4 项均未观察到 body EOF，且未保存可供直接承认的完整 prefix SHA。0 pip 命令、0 model、0 target。

报告的 work 观察为 elapsed 675.3752281500056 秒、CPU 11.893894826 秒；最终 receipt 包含收尾，为 676.4222106399975 秒及 11.917061734 秒。V35 说明引用的是后者，没有发生计时矛盾，也不能把网络墙钟当训练 CPU。

固定环境清单没有变化：39 wheel 总 289775794 B；5 个待修复的小模型元数据文件共 28441 B；15 个原模型资产与 11 份环境源码另有身份门。当前设计的可复用字节与新 suffix 上界已按保存的文件长度独立核对：

| 类别 | 数量 | 字节 | 准入限制 |
|---|---:|---:|---|
| V2 已完整验证的旧 wheel | 16 | 2518003 | 新恢复仍须核当前源、目标原字，不凭旧 `complete` 标签 |
| V2 四条失败前缀 | 4 | 59550390 | 必须现场完整稳定读取并保存当前 SHA；不能补造旧 SHA |
| V1 `hf_xet` 旧前缀 | 1 | 1048576 | 保存的 prefix SHA `d25fda4331702aa9836c0927e1c4299bc892697b406fff650b8044993c25057f` 不是完整 wheel SHA |
| 剩余 wheel suffix | 70 段，每段 ≤ 4 MiB | 226658825 | 新版本逐段协议、一次请求、完整最终 wheel SHA 尚待源审及实际 |
| 小文件 | 5 次 GET | 28441 | 固定原 revision/完整 SHA |
| 计划新 body 合计 | 75 次初始请求 | 226687266 | 静态长度预算，不是已下载或性能事实 |

详细 39 行与 5 资产 pin 在 `PREPARATION_CACHE_STATIC_ARITHMETIC.json`。原 V2 的 whole-GET 请求数门不能直接承接新 75 次分段 profile；新源必须明确版本化预算。所有 suffix 在最终 39 个完整 wheel 长度/SHA 验收之前仅是恢复材料。

协同作者另已明确：根拟议的额外 1 MiB probe **未 dispatch、未创建 AI395 文件**；正式首请求应是这 75 次内的 Torch segment 0，start=33229122、length=4 MiB。本项是协调消息范围，不冒充本包取得的 AI395 实际请求/结果。本审阅者没有发网络请求。

## 4. 云状态须分三条保存

| 保存来源 | 实际正常状态及原观察 | 可得结论 |
|---|---|---|
| `02_*`，normal `1a2bc6edcc0-49c7-7a9a` | exit 0 完整读回 cloud job `63c872ab-21f3-4adf-9469-4df99c05f9e7`：state unknown，AuthRequired，cloud receipt null，submit_attempts=1 | 原云任务未取得可证明的成功/失败终态；不得重提交或标已停止 |
| `03_*` 与 `04_*` | normal exit 3，完整 stdout 各 71 B：AUTH_KEYRING_LOCKED / authorization_required | 当前正式 Colab 授权门未打开；不把历史 ready 写作已分配 |
| `05_*`，normal `1a2bc712420-49c7-7b0a` | normal exit 0，完整 stdout 642 B；Kaggle candidate ready=false，TRANSPORT_ERROR，errno=-3、dns_failure、remote_effect_unknown=true | 本次刷新 DNS 传输失败；`authenticated=false` 不能据此推出账号永久无效或不可恢复 |

01 的旧 FileNotFoundError/unknown 观察原件同时保存，未删改。全部五组保存的 REQUEST/START/STATUS/LOGS 原字及两流完整性检查在 `originals/source/root_colab_reaccess_actual_v1/` 和 `CLOUD_NORMALS_AND_OBSERVATIONS.json`。本轮仅读取根先前真实调用的原件，没有新增 provider 刷新、登录或凭据访问。

## 5. 建议的账本处理

`V35_LEDGER_APPEND_PROPOSAL.json` 是独立、未应用的追加提案：固定中央原 pin、保留全部 44 ID/exit/status 原投影、只建议增加 V35 来源观察和上述有限事实，不把 source peer、metadata、准备失败或云 UNKNOWN 合并为科学成功。不新增文档型 blocker；当前可行动主阻断仍是完整资产与环境、fresh F/R 及有界 shared-W 来源/执行闭包、真实同任务硬质量与后续未触及评估。

本包不会修改 root 的发布源、已冻 profile、私有目标、任何 Git ref 或中央账本。Range/cache 恢复源另由作者冻结后独立审阅；本报告的长度核对不能当作那份尚未完成源审或实际恢复的批准。
