# Rust PhaseBelief 增量源码审计

审阅者：/root/general_ndu_solver。结论：SOURCE_REVIEW_WITH_OPEN_INTEGRATION_GAPS。
固定提交：41c783c2aa3fee85108c9000074717891b89826a；仓库 TrillionniumFoundation/hepta-private-ci。
前次基线 06bd3a6b356f5027329b050ea0a1c2a24da4f2c6，完整审计包 e3ed79b0b7eceb0b57cf9adee973ae970623fc87。
不覆盖之后 main，不重复 ROOT 的 native_full/PFT/clock 工作，不声称全审 35 commits/177 paths。

## 结论与覆盖

新源码确实提供固定速率四相位后验的 typed Cell 状态、持久日志 replay，以及从当前已提交父状态生成两个同模型 shadow child 的完整路径；不能再称只有 export 或设计。
本轮没有确认的数值/克隆/日志接线必修错误，但它未闭合未知速率 Gamma、P256 Q 区间、自然校准、四模态联合 law 或真实 ActiveOwner consumer。
完整读 16 件、138,362 B、3,793 行，15 个阅读组最大 448 行；另将 lib.rs 与前次完整基线比较，只新增一个 mod 和四个 pub use。
配套 READSET_V1.json 有每件固定路径、Git blob、bytes、独立 SHA256、阅读范围、历史文本差异与九个测试字面名。cell_journal_history.rs 仅取得身份，未计入全文语义覆盖；AGENTS 与前次相同。
AST/import/fixture/candidate/reference/model/test/H/provider/ref mutation 都是 0。下面的源码判断不是运行成功声明。

## 原文定位

以下相对路径都在 codex-rs/hepta-neuron/src/：
| 文件 | Git blob | 全文行数 |
| --- | --- | --- |
| phase_belief_cell.rs | bc3725afb1c61390913a7df9aafb7b0d2d975569 | 381 |
| phase_belief_clone.rs | 9b4db4cb720007f5efe29e7afd9c6d7f66bd4cce | 319 |
| cell_journal_phase_clone.rs | c99c73a47221471bfdd31b69510fdd33c1b19ad0 | 133 |
| cell_journal_genesis.rs | ae648812942a71cb704a337fd1f9b84aa3445cf3 | 259 |
| cell_journal_readback.rs | 7cb07f3a3690d159734d7792779e84aa671af074 | 192 |
| cell_journal.rs | 0a96b1fdcb3b37540d73043bad2b2792ac74a704 | 641，分组读 |
| cell_journal_export.rs | 92880646167cc2e33ccc474d45ccf9ffb11ed6f0 | 102 |
| cell_journal_codec.rs | cf8d577456b810a2e6e8d77b81afc8923269b186 | 467 |
| cell_journal_transition.rs | 8831f0073fc16989f69dbd54de9098bf255e3937 | 92 |

固定源码入口：[phase_belief_cell.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/41c783c2aa3fee85108c9000074717891b89826a/codex-rs/hepta-neuron/src/phase_belief_cell.rs)。

## A. 固定速率后验的数据契约

phase_belief_cell.rs 27–128：NumericPhase 拒未知字段；原 JSON、normalization、generation、runtime、clock epoch 进入身份。rate_bits 是 [1e-6,1e6] 的 F32；两个传感器 emission 正负互补、同正/负阶段相同且符号对称，floor=2^-24。不是任意观测密度入口。
131–249：checkpoint 私有字段保存 config/scope/objective/body/predecessor/input、sequence、整数观测时间及四个完整 F64 probability bits，编码量 272 B。前驱身份、序号、严格增长时间、gap<=2^53-1、有限非负归一概率均检查。
251–323：drive 仅两个 {-Q,0,+Q} 观测及两个零填充，prediction 四坐标全零；0 为缺失。首次事件从均匀相位先验锚定时间，后续先传播到观测时刻，再乘当次 emission；两个同时观测乘积依赖条件独立模型。
forecast 只推进副本，保存后验仍处于实际观测时间。Q=2^24，输出 [plus,Q-plus,0,0]；prediction_error_q24=min(plus,Q-plus) 是 profile 不确定性摘要，不是自然标签误差界。
339–377：有界正 Poisson 项、循环卷积、至多七次平方，大参数分支为均匀相位；属于同平台 F64 算术，不是向外 P256 包围。真实安装与物理时钟的认证仍由 host 提供。

## B. Replay 的真实行为

cell_journal_codec.rs 24–89 保存普通 commit 的 tick、receipt、checkpoint digest，不保存每次 p4 原字。
cell_journal_transition.rs 14–91 在 append/replay 调同一纯 kernel.step，重算并核 checkpoint、身份、费用、策略及 deadline。因此“未重新派发外部 encoder/model transport”成立，“replay 不做滤波计算”不成立。
cell_journal.rs 114–218 的 writer open/recover 可写 header/genesis、修剪未完成尾部、sync、将完整丢 ack 帧交 witness；不能充只读入口。已见证历史缺失仍拒绝，不得据缺文件推断零执行。
261–326 维持 frame<=131,072 B、journal<=64 MiB、max_records 1..65,536。共同 open_with_bootstrap 还核 genesis 至少 1+3*children 条记录；Phase 专用 open 没有漏掉该限制。

## C. Shadow clone 已实现链

cell_journal_phase_clone.rs 41–61 从 live owner 的 witnessed_checkpoint 创建没有公开 constructor/deserializer 的 genesis。
cell_journal_export.rs 57–100 要求当前已提交 checkpoint、对应原 operation/request/receipt、该 partition 无 pending，返回前核独立 witness。公开 observation 不是签名或持续 freshness；其他 partition 可 pending。
phase_belief_clone.rs 90–170 冻结父完整 F64 位、时间、来源 header/frame/operation、frontier/epoch/revision 和两个 child definitions，并核 frame 上界。
173–317 限恰好两 child、同 agent/run/principal、numeric/model/runtime/normalization/physical clock、候选/限额/schema/metric；只允许新 cell/config/bundle、generation+1 和 parent lineage。不能换 rate/emission 后沿旧后验。
child 保留父概率位、sequence、观测时间，重绑 config/scope/body 与 lineage/input digest；首次真实 child step 才再推进。不是重置先验或虚构观测。
phase_clone 63–109 在同一 genesis 帧安放两个 child，cold reopen 要原 source/targets/identity。父仍可写，无 fence/cutover；lineage receipt 不是 effect/参数发布/推断权限。初始 child seed 不能冒充已有决策。

## D. 明确的只读接缝

普通 Phase 的 CellOwnerJournalReadbackV1<W,CellRoleKernelV1<PhaseBeliefConfigV1>>::open 可用。
readback 41–133 用共享锁、现存 witness、完整日志尾；snapshot/lookup/pending 都核 witness，不创建/修复/前移。
但普通 open 生成 CJ03 header；137–192 唯一特殊 genesis readback impl 的 K 为 TemporalTraceConfigV2，对 Phase receipt 返回 None。Phase clone 的专用 reopen 属 writer，可修复或 witness 日志，不能充零副作用 fallback。
若 consumer 确需独立只读 clone，最小新增点是复用原 Phase genesis 验证和 shared-lock/from_locked；不要走 writer recover。普通非 clone 消费者无需这个新入口。
已有合法 live writer 的 snapshot/witnessed_checkpoint 可观察已提交 child；仍需区分 seed lineage 与 child decision。

## E. 旧实际与当前源码的精确关系

完整读 RUST_INTEGRATION_RESULT_ZH.md（c199ace573d1cf992d88276e05c945df6f4434cb）、RESULT.json（636c3c2ec7fab76e06416fd5eafdbe24e9647d61）、TESTED_MANIFEST.json（f21286cc7b4a5fdd875e8027b9af6c5320592f91）。
旧回执报告 503 executed/503 passed/0 failed/1 skipped、六项 Phase 测试，同时明示 phase_clone=false、new_os_process_reopen=false、phase_pending_inference_readback_test=false。本轮只引用已留报告，没有重审所有原日志或重跑。
从 e367716b6b1edc02d3670bcdc9f52dfe51c1003d 实取两个历史源码，并精确命中 TESTED_MANIFEST：
- 旧 core 2d89f03adbb5b1903714ba6fd7c9257ab72b0dfb，SHA e8f2868833263e8c709b769dcce47b31a55ca852255a92767c23114b29e410c6；当前只加 warm_clone 模块三行，原滤波正文逐字不变。
- 旧 journal tests 5eb198667e5ba27894ce1cc7a2c4eec36170f896，SHA 2a4a71f165c8c6704465bd5ef984b4157a0273f3dcf9b712a4a30f4f44c05c23；当前只加 clone tests 模块三行，原两个方法逐字不变。
当前四方法 core tests 与 numeric fixture 也命中原 manifest SHA。
新 clone tests 58f213054c3bf3bc082727f404a1bfbe2a009d2b 全 461 行有三个方法，覆盖父/双子完整状态与 replay、不兼容 child/原件不变、当前来源/pending 拒绝。真实 file/witness 测试源码仍是同进程 drop/reopen。
fixture transport 为手写 observation port，延迟/内存/成功和宽松 calibration gate 是 fixture 设置；九方法源码不等于真实模型、自然校准、daemon admission、HIA 或九项已运行。
旧历史报告的 phase_clone=false 应保持；新 clone 能力由增量记录说明，不倒改旧结果。

## F. Gamma 与固定速率 Phase 不可混同

原 Gamma model 086e29f9f2e8e348a93a7fe2db5ec6f400f7d085 保存未知恒定速率、截断计数和相位混合；已审理论针对该完整潜变量 law。
本 Rust profile 只有单个固定 F32 rate 与四相位权重。相位边际或均值 rate 一般不足以恢复未知速率预测核及其相关性。
例如 Gamma(shape=2,rate=2) 的未跳转概率是 (2/(2+t))^2，而固定均值 rate=1 是 exp(-t)；两函数不同。这是条件模型区分，不是新算例执行，也不是 Rust 固定速率 profile 的数值错误。
真正 Gamma 入口需独立版本 kernel/state/codec，保存混合权、计数帽、累计物理时间、截断尾误差和模型身份。可复用 typed journal，不能把现有四维 checkpoint 改名承担它。
若原 killed-count cap 后来变大，已丢越界路径也不会因扩数组恢复；该问题属于后续 Gamma adaptive 任务，不是本轮 clone 的能力。

## G. 最短 state/action/objective 接点

| 接点 | 现有可复用能力 | 真实缺项 |
| --- | --- | --- |
| 观测到 Phase | parse_numeric、CellRoleEncoderV1、typed step/journal | 两传感器观测语义、实际来源/时钟及 emission law；fixture port 不能冒 production |
| 已提交预测状态 | 普通 CJ03 readback；live witnessed_checkpoint | 当前 frontier/pending、host witness 身份、使用期限；clone 独立只读入口另缺 |
| 预测 law 到 moment-NDU | Gamma V3 共同盒 TV 模量、真实 M9 beta 条件 | 完整 action 条件 law/输出轴/费用/失败/cleanup、同点数值区间；ambiguity 不能代替 Q interval |
| ActiveOwner provider | second paid wait 内 provider.evaluate(raw,same Work,partial,checkpoint)，见原审计 | Phase 更新/读取/转换/估值都要同一预算和绝对 deadline；结果与实际提交 frontier 对齐 |
| 动作执行 | 原 JointOwner/JointForward 收费、complete/failure | Cell receipt 不代替 owner ticket；跨日志恢复须明确，不能增加镜像扣款 owner |

最短只读 consumer 可以保留两套原 owner 的不同职责，但必须绑定其实际状态，不能声称已经原子合并。没有新增 provider 或放行未校准区间。
Phase 没有 P256 outward value/signed-gradient/law-error 输出字段。转换须独立保留 F64/Q24 表示误差与真实 law 误差；给 float 数组换类型名不形成包围。
旧 Rust generation 的 Expected/Entropic 与原 implicit moment-NDU 目标区别没有被五个 lib 新行消除。风险 beta 与 Gamma prior rate beta 是独立字段。
ActiveOwner 的 post-paid frozen-family gap 不自动覆盖等待前立即 STOP 的全策略类；新的预测状态也不把单轨迹输出变成条件期望 lower。

## H. 条件与最小后续动作

固定 profile 的时序、参数绑定、同平台状态恢复在本 readset 内可核。自然数据、完整后验 TV、物理时钟误差、跨 owner 对齐和动作全目录仍需真实来源。
M9 原 9 beta<1 只证明其共同盒充分单调条件，不代替 rhs 准入、费用条件、实际 law 或所有历史的共同校准事件。多步保证必须与同一信息集合、目标和冻结政策/动作族相对应。
优先定义普通 Phase 的真实只读 provider 记录，绑定 numeric/runtime/clock、Cell checkpoint/receipt、JointOwner post-planning frontier、完整目标/费用/输出轴；先核是否有实际观测生产者。
只在需要 clone 独立观察时补专用 readback。若目标是未知速率 Gamma，另设 kernel/state schema，不能把 generation+1 当参数后验迁移证明。
后续资格应区分固定速率 Phase、Gamma 新 kernel、跨 owner consumer 三种对象。本轮未启动任何一项。
结论限所读源码，不声称整个仓库不存在别的分支实现，不声称默认路径已承接 ActiveOwner 或训练闭环。

## I. 复核结果摘要

| 项 | 判断 |
| --- | --- |
| 真实 typed Phase kernel/state | 具备，固定 profile |
| 完整 F64 后验与整数时序保留 | 具备，host/runtime 前提保持 |
| 普通日志外部无 redispatch replay | 具备，仍执行纯 kernel 验证 |
| 同参数双子 shadow clone | 具备，无父 cutover 权限 |
| 原 source/child/clock/lineage 拒绝门 | 所读源码与测试设计一致 |
| 普通 CJ03 只读 readback | 具备，完整已见证日志 |
| clone 专用独立只读 reopen | 本 readset 无对应入口 |
| 原六实际测试的数值源延续 | 精确正文对照成立；不覆盖新增三测试 |
| Gamma mixture、P256 Q、自然校准 | 未由本次 Phase 源实现 |
| ActiveOwner 同 Work 的真实 consumer | 未在本轮源形成 |
| 已确认需改冻结源码的缺陷 | 无；保留上述集成缺口 |
| 本轮科学/AST/provider/ref | 全 0 |

Gamma V3 六段独立附记另存 48de6f6a7047cecad383034c0d85afd07eb291e9；继承原 V2 peer/反例，不替代本 Rust 源审。
