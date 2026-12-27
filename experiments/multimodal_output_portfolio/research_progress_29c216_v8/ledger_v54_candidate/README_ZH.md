# v53 → v54：独立研究台账候选

## 状态与用途

本目录只提供 root 可审阅的新候选，不替换共享 `RESEARCH_BLOCKERS_20261225.json`，不写 Git、ref 或 index。原共享文件仍为 schema `hepta.output-portfolio.research-blockers.v53`，159479 字节、SHA256 `a8e2e7aec12a7de74a1022590d966579a5ac4b279588eecb4647f21d59078073`。其全部原字另存 `ORIGINAL_V53.json`。

候选 `RESEARCH_BLOCKERS_20261225.v54.candidate.json` 是 175296 字节、SHA256 `759aa9db0e17d1bb7682e841b7c8d9634bf8a0fd28f21d5595a40524aa420d4b`。原 43 项顺序不变；31 项逐 JSON 值不变；12 项仅更新 status、在旧 observed 后追加带标识的新段落、在旧 evidence 之后追加来源。原退出条件及其他字段保留。新增第 44 项记录固定有限时域 Poisson 的实际与独立纯读回。

这不是对旧台账全部历史证据重新验收。原 v53 全文已解析并逐项保留；本次语义更新限于 `CHANGESET.json` 所列 12 项与新增一项，20 份已经保存的公开小原件/审阅报告见 `EVIDENCE_PINS.json`。不存在通过新数学函数、模型、native、codec、目标或远端调用重建证据的行为。

## 证据与结论的更新

| 范围 | 新台账记录 | 保留的限制 |
| --- | --- | --- |
| V7 文本完整读回 | 原静态 15 科学结果与独立读回已闭合：12540 检查、458 完整图、1230 CAS、201 命名调用、8 新载荷、752 原 logit 词、6 份未变 IAV 载荷 | 仅两个已曝光 development 输入；IAV 字节不变不代表 IAV 语义学习。V7 发布的是相应来源与完整验收证据，不主张本候选另复制了 59 MB 原科学归档 |
| 固定文本硬/平滑指标 | hard `.8171203397496236 → .9067922397560976`；smooth `.41625306637618303 → .6978193375947664` | 保存值的读回，不是本次新增一次更新、encoder、评分或泛化实验；逐行原费用词不改 |
| N7 Joint 与独立 Direct | Joint external CE `.7092975779241191` 低于预先固定的 Direct mask15 `.7167445333863063` | 不把 Joint NDU 与 external CE 混比；其他 15 个 Direct 菜单只是诊断；两参与者各权重 1/2，7 视频不是 7 个独立参与者；历史标注/预训练暴露未知保留 |
| 有限时域 Poisson | 原正常作业成功；4767 请求/返回、10249 记录、48 检查、20 固定 oracle、8 Euler/held cells；独立 inert 读回通过 | 新 absorbing-Poisson/no-Stop profile 不能冒充原 B2/C0。原两个最优区间都包含对应 Static15，单凭这些区间不能严格判胜/判负。未来解析收紧必须另行绑定原字与统一条件 |
| HIA 混合证明 | caller 非空性 sat、内存/栈/模型终止三项 unsat 均符合各自预期；最终 Core-to-image 等价义务 timeout/UNKNOWN | 服务 completed、normal exit0 都不等于 refinement PASS。无 execution/adoption authority，拟定 4512 用例没有成为实际 HIA 数值运行；UNKNOWN 也不是输出错误的反例 |
| main 持久化修补 | root 已发布 main `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`：1 个运行文件与 6 份证据；14 个基础设施测试、198 检查、18 假 native 回调 | 没有真实 native/model 科学调用；不等于整 main CI 通过、生产激活或 fsync 性能改善；没有声称该 main 提交已合并入研究分支 |
| 新硬终端下界 | 冻结源码及本次独立 peer 允许固定纯 8 组资格；完整 codec 条件、局部二进制浮点舍入门、所有 VJP 分支和实际 native_steps 投影已静读 | 本候选仅记 source-only 准入；33 请求/25 返回/8 拒绝是资格计划。Live outer/全部资源与目标准入仍待闭合；下界目标上升不自动证明真实硬质量上升 |

`all_original_blockers_closed` 保持 false。完整模型的 encoder/generator/controller 训练、真实 IAV 语义、独立未曝光 holdout、参与者隔离、整体 IEEE/域资格及普通产品闭合等缺口没有被删去。

## 时间、版本与发布由 root 最终确定

原 v53 的真实字段形状在 `BASE_SCHEMA.json`。本候选顶层 key 集合不变，没有臆造每项必填 title；各项 exit 与旧证据仍在。

`research_head` 等三个已知发布字段暂绑定 root 的 V7 已发表证据提交 `8b078127ccd8f9a14ec20ab01a80dd0cafdfbcb8`，这是已知来源基线，不是一次新 remote-ref 观察。Poisson 实际、HIA UNKNOWN、hard-lower peer 与 main 修补的后续小证据分别列明，不能反向声称已存在于 V7 冻结时刻。

`base_main`、`latest_main_integrated` 与 CI 原字段保留 v53 历史值，并在 `current_source_and_agent_observations.historical_header_fields` 标记为历史；本次没有取得新 merge/CI 快照。候选 `observed_at_utc`、`recorded_at_utc` 为 null，明确等待 root 用真实最终观察/发布时刻填写。这是 v54 候选的待完成字段，不宣称原 v53 的 string 类型契约已经通过新发布消费者。root 接受候选后应在独立最终版本填写实际时间和最终发布来源，不能照搬旧时间制造新观察。

本目录的 frozen 候选及手头来源不再改；root 可另建 finalization 版本，不应把它们当已发表的共享台账。

## 实际执行范围

用于生成候选的唯一子进程为本目录的标准库元数据 builder，55 秒上界，实际约 0.078 秒、exit0、stdout 244 字节、stderr0。`BUILDER_REQUEST.json`、`BUILDER_PROCESS.json` 和两条原流完整保存。一次先前工具调用在派发前被平台中止，没有开始 builder，也没有产生第二次 builder 运行。随后封存器只进行原件身份、字段历史前缀、公开快照相等性检查，并写索引和交接；没有再生成一次候选。

执行只读取已保存 JSON/Markdown 原件，校验来源身份与已有计数，写本目录的候选和清单；未导入任何候选或科学模块。新科学、资格、数值 primitive、模型、codec、目标、native、H 与 Git 操作均为 0。独立封存再次检查原共享文件 SHA 与全部历史前缀未变。

物理目录位于 `/dev/shm/repo_audit_research_blockers_v54_candidate_v1_29c21622`，工作区 canonical symlink 为 `/workspace/scratch/29c21622cfa1/repo_audit_research_blockers_v54_candidate_v1`。root 应按后续发布流程持久化；此交接不声称 shm 能跨执行器重启持久保存。
