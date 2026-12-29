# 实际源码边界与最小接合

本审查的生产输入 ref 固定为 8c17cfb0fec4a041628dd4915a8b94854d24f288；未把后续只改论文的头误作重新执行。受控 capture 是独立冻结的 final533bf 候选，不声称它已在该 ref 运行。所有21个原件的完整 path、Git blob（有直接原件者）、字节和 SHA256 见 SOURCE_PINS.json。

本包只写研究证明/接口，没有生产 Rust patch、没有编译或测试结果。下表区分“源码确有能力”与“后继需要实现”，不把被读取的源码当实际运行。

## 1. 已读取的实际路径

下列路径均相对于 codex-rs/hepta-ndu/src/；三个 controlled_action_capture 文件来自 final533bf 的 candidate/，其余来自固定 ref。

| 文件/函数 | 源码事实 | 对本接缝的约束 |
|---|---|---|
| controlled_action_capture.rs / ControlledCaptureClockV1 | origin 为 live Instant，量子固定；raw ns 与 public tick 分开 | 新 live 事件不能收 caller 时间戳；公开更细时间时必须扩 history |
| controlled_action_capture.rs / ControlledCapturePortV1 | prepay、produce、acknowledge 三个 blocking 回调；有 delegated work/output writer | 没有完整 partial-publication channel；改 digest 不会补出实际事件 |
| controlled_action_capture_owner.rs / execute、execute_observing | public execute 用自身 clock；scripted reader 是模块私有测试 seam；实际回调结果先留存 | 不得公开测试 clock 或把 unknown 副作用变成功 |
| controlled_action_capture_cohort.rs / prepare_post_payment_cohort | conversion precharge8192，同账户创建/持有 EpisodeCohort；C0是已经测得总费用；Done fee0 | 只代表已付后的 committed service；不覆盖更早共同决策 |
| episode_work.rs / EpisodeWorkAccountV1、EpisodeCounter | Arc 私有累计，scope non-Clone；显式增量 charge，首拒绝吸收 | 新 scope仍同Arc；公开报告不能复写真实累计 |
| episode_work_meter.rs / EpisodeWorkMeter::new、charge、checkpoint | private offset 核对原counter与report，不从任意report新建预算 | 新trace数值走此meter，拒绝foreign账户/重置局部前缀 |
| cohort_event_source_v2.rs / CohortObservationProfileV2 | CompletionOrSurvivalOnly 与 OtherSignals 是不同声明 | 新partial-mark来源必须新profile，不能伪装V2合法 |
| cohort_episode_v2.rs / prepare_source | 非CompletionOrSurvivalOnly拒绝；duration==0拒绝；完整sample/evidence验证 | 原V2边界不动；不能只把该条件删除 |
| cohort_episode_v2.rs / prepare、next_partition、prepare_fixed_policy_valuation、evaluate_fixed_policy_valuation | private source/partitions/progress，同账户operation guard | 合格后缀可内部复用；缺完成对象不能接受detached child值 |
| cohort_valuation_v2.rs | COHORT_NUMERIC_WORK_V2=8192；TERMINAL_WORK=256；fixed public Done program | 沿原收费和fixed-policy语义，不增加隐藏逐行控制 |
| cohort_valuation_prepare_v2.rs / prepare_valuation | public Done key/program/assessor与源顺序绑定；post duration可为0 | 新层不能跳过来源/完整membership校验 |
| cohort_valuation_solve_v2.rs / solve_valuation、done_values、waiting_values | 先gross−完整C；Done组先均值后post flow；waiting混合Still/Done后一次tick flow | 费用和信息顺序应直接保留；不额外flow每个Done |
| riccati_cohort_numeric_v2.rs / transport_counted_sums_v2 | mass1..16384，duration0..9；outward mean→exp bounds→两个mass1端点 | 可重用零tick；纯数值返回不含physical authority |
| riccati_common_clock.rs / exp_bounds、riccati_terminal_assessment_v1 | u0有identity分支；deadline上限11；terminal函数是原一次净值边界 | 不新造指数内核、不改费用效用 |
| riccati_counted_law.rs | duration0不被排除；common clock/common C 绑定 | 不能给一行偷偷传不同branch C |
| riccati_joint_model.rs / evaluate_joint_counted_riccati_metered_v1 | 原不可变 JointWorldModel 提供完整prediction，copy/数值接meter | 新trace条件视图不是随意重fit/重命名原样本 |
| riccati_graph.rs / 原图、进度和receipt类型 | 前向无环图、完整catalog、private completed/累计工作接合 | 未提供自由外部continuation setter |
| riccati_graph_validate.rs | duration>9拒绝但允许0；child index前向；child clock=parent+duration；child C=parent+同row fee | 可表达zero-tick规范形，不能把branch fee放进同一common-C row |
| riccati_graph_solve.rs | terminal调用原assessment；按原joint law逆向运输；保interval与private progress | 复用数值可行，来源与live admission仍要接 |
| modality_portfolio_ledger_state.rs / record_payment | service payment receipt去重；实付fee必须等于已选point-table fee；unknown阻断 | 随机fee需要新staged分支，不宽放旧等值校验 |
| modality_portfolio_ledger.rs / confirm_evaluation | 实际Plan clock必须等于projected；原journal创建Execute reservation | 不重复reserve；更早Plan时钟不能免费移出根 |
| modality_portfolio_ledger.rs / confirm_service | 实际clock/C/公开atom和原session ACK同时核对；真实返回先留存 | staged不能拿平均duration或postpaid singleton冒充旧completion |
| modality_portfolio_episode.rs / EpisodePortfolioLedgerV1 | 同private counter包住全部Plan/Refine/Emit；rejected_receipt保已返回观察；无mutable inner/account setter | 在原owner扩显式方法，不能另造owner或权限成功wrapper |

## 2. 明确可复用的 crate 路径

纯数值内部入口为：

~~~rust
crate::riccati_common_clock::transport_counted_sums_v2(
    preference: [FixedQ32; 2],
    duration: u8,
    mass: u32,
    lo_sum: i128,
    hi_sum: i128,
) -> Result<CohortTransportArithmeticV2, RiccatiErrorV1>
~~~

其在 riccati_common_clock.rs 以 pub(crate) use 重导出；新NDU模块可调用，不需要把它改成新的公开authority入口。调用前仍由同episode meter预收原8192，结果保留后checkpoint。duration0并不省略这一结构费。

原净值入口为 crate::riccati_terminal_assessment_v1(gross,C)，返回原合法区间；不是调用者把 C 藏到 outcome 后再从 terminal 扣一次。

原 EpisodeCohortV2::new(account) 会领取同账户新 private counter，不是零成本reset。新owner必须先保该handle再执行会失败的prepare，失败后同账户仍吸收且可检查原prefix。

## 3. 尚缺的最小类型/能力

1. 公共event的有限完整wire、真实delivery/clock边界、部分观察I/O（当前blocking端口没有）。
2. 私有完整trace bank→公共前缀membership，原行重复引用不增加独立样本。
3. 能消费该membership的固定策略staged递归；先复用纯运输，避免伪装成旧Joint预测。
4. 原ledger内的staged selected menu/fee-upper/实际公共后继验证。当前point选择receipt不能替代它；只有committed值还不能直接给全局两action比较。
5. 新数据结构/循环的完整工作报价与失败前缀测试。本文只固定已有8192/256费率与沿用原账户，没有声称新增最大形状已落在200M内。

不需要修改：canonical utility、既有P来源、PointV1等值合同、原 payment/ACK authority、原Cohort profile、原Joint sample/evidence唯一性、原全局账户控制。若最小后继缺host真实delivery或pending owner，就明确不可admit。

## 4. 来源和审阅状态

SOURCE_PINS.json 列出的原件在本任务中从已固定父包或 exact Git blob读取；这些是来源字节身份，不是新行为测试。工具runtime切换清空store后，本文与接口从对话中已写的完整原文恢复到本地；PROOF初稿17054B/SHA1f6fd880…及REGRESSION4772B/SHAe4a0792d…均对回切换前pin，随后仅给proof增加“中间graph点仅私有规范形”的一句范围澄清。完整源pins仍可直接从同Git对象/父包复核，没有重新运行任何入口。

runtime_hia 对新两世界prepay例做了独立纯符号核对：Late−68/21、Early−152/49、gap20/147、错误mean-duration−32/9；该消息不被写成执行PASS。任何新正常门/数值参考都未派发。
