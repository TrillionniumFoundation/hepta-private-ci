# 真实 Laya：暴露身份与 PRICE→ACT 前置检查

## 当前结论和现场身份

当前这一代的未曝光父子配对样本仍未被证明存在。历史原件可以形成可核对的局部暴露账本，不能自动补成全祖先、全部试验和所有选模读取的完整账本。新增离线组件已完成 7 个固定控制，仍保持 `complete_exposure_ledger_proved=false` 和 `unseen_paired_quality_evaluation_admitted=false`。

新只读状态记录的纽约时间为 2026-12-27 03:15:24.419：ADMITTED=0、RUNNING=0、COMPLETED=114、FAILED=2。最新候选仍为既有 `8fe51f…5bf5a`，219,353B 原件 SHA 保持 `4e394fc9…e0ca6a9`。该候选原注册状态仍为 NO_FORWARD_TRIAL、future_observations=0，不是模型质量拒绝。资源诊断仍报 HOST_FULL_MEMORY_PSI_PRESSURE，full memory PSI avg10=13.41、avg60=6.22，MemAvailable=16,380,223,488B。该状态明确不是 worker 准入；两文件读取也不是原子快照。本轮没有启动进程、GPU、训练或重启未知作业，没有把新训练 calendar 条件重新套到历史离线 capture。

## 身份账本能证明到哪里

绑定真实 job、候选 manifest 和父 manifest，独立重建 PRICE 的 64 个两行 step：32 个唯一 PRICE 行身份，4 个 epoch、128 次呈现。measurement、父/初始子/最终子 32 行 forward receipt、calibration 的行集合一致。这些是已见 TRAIN。

ACT 有 80 个两行 step、40 个唯一 closed-action 行身份、4 个 epoch、160 次呈现。PRICE 和 CLOSED_ACT 使用不同身份命名空间，不能相加宣称 72 个独立输入。候选还记录 512 行 eligible pool 统计，仅有训练的 32 个 ID 不能代表该池或所有选样暴露。父 manifest 记有 17 个 optimizer unique rows 和 19 个 scored rows，却没有在该 manifest 内给出可逐行闭合的身份账本；更早祖先、被拒绝/回滚的 fit 和既往质量/选择读取必须另补来源。

新 known ledger 是这些绑定原件的可追溯下界，没有反推缺失数据，没有查看新预测优劣后挑选子集。已有 `paired_price_replay.py` 已负责 PRICE7 的完整输入、模型、标签承诺、来源事件/区间去重和冻结后评分；本次没有重复造 scorer。它的完整 coverage audit 是外部前提，新组件不会替它伪造五个 coverage=true。

一个具体时间边界来自本 job 固定的 `resident_train.py`：先构造含 `created_at_ms` 的 record，随后才执行 PRICE calibration.fit，最后生成 candidate_id 并 immutable 写出。因此 created_at 或 training_end 不能单独充当“全部训练及校准结束”的证明。后续冻结要绑定实际全部 fit/calibration 完成收据及完整暴露闭包，不能只看时间较晚。

## 原数据流和已有共享

固定 `laya.common` 的链路是 marker 表示 → scorer → masked F32 logits → detached softmax → top1、top1−top2、归一熵、选项数四项 → 与 pooled h 拼成 772 维 → ACT 第一层与 GELU → 256 维 ACT 最后层输入。detach 只切梯度，值依赖仍在。

原 `resident_predict._prediction_outputs` 已有同查询 RAW 父子表示共享：先完成子模型整次 forward，ACT 来自子自己的 PRICE；捕获 scorer 输入后用父完整 scorer 重算父 PRICE。不同 role 输入仍各走正常 forward。此优化是已有实现，缓存只在该次调用内存中，prediction/input JSON 不持久保存 scorer 表示或 pooled h。

原训练 PRICE cache 同样只在本 job 中保存 scorer 输入，每次重算活跃 scorer。ACT 阶段另存真正的整条 ACT head 输入，依赖最终 PRICE，也只在 job 内存。可选 parent-action cache 保存固定父的 ACT logits，不是 PRICE 变化后可复用的 hidden。`frozen_price_numpy.py` 属于不同的 24→32→7 小模型，不能充当当前 Laya 的 CPU 替代。

|拟复用位置|本次 adapter 可变的上游|必要条件|
|---|---|---|
|scorer.1 输入|无 adapter；仍依赖原输入和固定 base 前缀|参数层面可共享，还要有真实捕获及一致模式|
|scorer.3 输入|scorer.1 的 A、B 和其后 GELU|这两个上游因子变化便拒绝旧 hidden|
|act_head.2 输入|四 scorer 因子及 PRICE 派生 confidence|即使两 ACT 因子同字，也拒绝跨 PRICE 修改复用|

真实 current 和已冻结 diagnostic 两个 9,988B 工件的 ACT 两 tensor 完全相同，四 scorer tensor 不同。固定控制检测到 scorer.3 有 2 个上游变动、act_head.2 有 4 个，所以“ACT 权重没变”不构成复用旧 ACT hidden 的依据。diagnostic 是四 scorer 回到历史父值、ACT 保留当前值的既有工程原件，不是完整历史父策略，没有能力提升含义。

尚未执行的冻结 104-forward capture v2 记录 scorer.1、scorer.3、act_head.2 的实际 pre-hook 输入，没有 pooled h 或 act_head.0 的 772 维输入。即便之后合法准入并捕获成功，它首先支持上游不变时的局部编辑；若同时编辑 PRICE 并重算 ACT，需要另行冻结 pooled h/act_head.0 输入、mask、完整 tokenized 输入、源、batch、grad/backend/dtype 的扩展。不能反推 logits 为 hidden，也不能把旧 256 维 GELU 输出当新 772 维输入。本轮没有修改 v2 源码或调用预算。

PRICE 外部 centered-Brier calibration 在完整 forward 后施加，没有反馈到 ACT confidence。只改该校准可以重放既有 raw PRICE，但仍是已见数据上的冻结输出重放。固定 evaluator 的 ACT 目标是 frozen parent 回答是否正确，不能悄悄换成 child 正确率，更不是交易许可；联合评价应保留该目标角色和源码身份。

## 最小离线修复与实际验证

`lineage_dependency_preflight.py` 和 `qualify_preflight.py` 是新增研究侧车，没有改训练服务或生产规则。它重建实际 step/row/calibration 约束，输出明确不完整的已知暴露账本，并按固定数据流拒绝不合法 hidden 复用。它不加载模型，不制造 activation，也不设置独立数据通过状态。

执行前源码、请求及真实小输入已封存 Library，随后一次 7 控制全部通过：真实 episode 一致但仍不完整；错误父身份拒绝；缺 PRICE receipt 拒绝；epoch 顺序变化拒绝；自报完整不能升级证明；同 ACT 但 PRICE 不同拒复用；同权重也不能制造 activation 文件。全进程 CPU 0.255850 秒、wall 0.277138853 秒；主体 CPU 0.162205877 秒，分开计账。0 Torch、0 GPU、0 原生、0 模型前向、0 新样本、0 checkpoint 写入。

闭合的是两个可执行前置条件：局部身份账本不得当完整未曝光证明；hidden 复用不得越过 PRICE→ACT 的真实依赖。独立新样本、实际 activations 和当前 Laya 能力提升仍未闭合。

完整源码和输入 SHA 见 `SOURCE_AND_INPUT_BINDINGS.public.json`。8 个历史 release 源逐字匹配当前 job 的 runtime pin；installed common 与原 capture v2 由上一轮实际源绑定和本次字节身份继续绑定。仓库检索覆盖 laya exposure、lineage、consumed_rows、parent-action-cache、既有配对准备和 CACHE_SCOPE_CLARIFICATION；不声称穷尽 prior。共享 scorer 表示、内存 cache 和 PRICE-only 评分明确归属已有实现。
