# 12 个独立 Cell 补丁 native88：V1 独立静态审阅

## 结论与覆盖

本报告固定未引用树 `fafeb6566aa68f948370f13589ea2db1591a0c6e` 的 `disjoint_rank_one_native88_v1/`。16份实际source（全部Python、配置、软件锁、协议和freeze）与另4份说明/身份文件已全文阅读；44,591 B生成差异文件已取得并核身份，未逐行阅读，也未从历史基线重放补丁。完整UTF-8取回后，15/15 freeze成员及16/16 source manifest成员的size/SHA256独立匹配。

**V1有一项必须修正的协议矛盾，修正前不作为内部一致的最终准入包。** `PROTOCOL_V1.json.gate` 仍描述旧共享补丁布局、nearest-protection/4半径和“same candidate once”重叠规则；正确的新生产路径使用6,528 B交错factor、18,432 B独立补丁和多重命中拒绝。作者已接受保留V1、另建R1。其余已读生产路径未发现第二项必须修改的接线。

本轮0 import/AST编译、0 NPZ解码、0模型/实际参数读取、0量化/路由执行、0资格/HIA/normal plan/execute/collect，未改作者源码或commit/ref。这是静态源码结论，不能预报科学成功。

## 1. 必修：旧gate合同

V1协议blob `737ef366e7c856a0a62081370c55692c8c4f0661`，11,632 B，SHA256 `96cbda82c037b5ef1b3c45812ce862ad6ac66b4eef5ad36b39288d331d6780bc`。旧gate描述连续6,144 B中心、96 B半径、1,536 B共享candidate，以及旧半径/重叠政策。

新geometry、pins、router、driver和中文说明实际一致：

- 12条交错544 B：512 B prototype raw F32、24 B已存F64系数、8 B u64半径。
- factor 6,528 B，SHA `031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d`。
- 12×3×128×4=18,432 B绝对补丁，SHA `65e92cc316ce7fc280913d4c924b98d0ccf939f6f017b5f7185d8d4a6640f10d`。
- route0父、route1..12对应cell_index+1；多个命中拒绝。
- 冻结新半径来自保护距离与其它teacher距离的最小值/16向下取整，本次不重算。

全Python未找到读取protocol的gate字段；真实输入和trace对照使用geometry、固定pins和router常量。因此这是可审合同自相矛盾，不是已发生模型失败。只需修协议块及相关freeze/manifest，生产Python与科学输入保持。

## 2. 真实按Cell选行和完整head

router验证factor/bundle全SHA与长度。每prototype按原F32位值执行既定Q16规则，检查中心唯一性、合法范围和12个固定半径；24 B系数不参与权重重构。

`ExclusiveCPUHeadGate` 将固定bundle按小端F32解释为(12,3,128)，复制并检查4,608词有限性，再建立12份固定三行tensor。父三行来自实际模型并匹配父行SHA。模型须CPU/F32、完整50304×128原torch.nn.Linear、bias=None、untied；实际lm_head/getter/parameter须同一对象，不能有既存hook或替代instance forward。

每次pre-hook只接收本次最后位置实际hidden，不接收target、label或gold。合法query完整扫描12×128距离；非法域返回父并记录原因，多命中抛错。固定三行由index_copy_切换，前态和写后位值均检查；hook返回None继续原完整50304行head，不替代为三行GEMV。

该接口按一次模型调用的最后hidden选一个补丁，对该次完整head使用它；不声称每个历史位置分别路由。要求串行独占模型，不是并发锁或生产热替换证明。

## 3. 祖先数据与科学门

12输入在数值import之前完整读SHA。旧六NPZ计划解码18数组/152行，仅作为祖先证据和已存父对照，不重跑baseline。每条factor prototype的512 B须等于对应旧teacher hidden，且在modelload前完成。

|对象|实际比较|明确边界|
|---|---|---|
|12 teacher|新完整head的margin≥1、teacher i选择Cell i、hidden及50301未编辑logits逐字一致|不要求新三行logit等旧共享W1|
|四条自由递归|实际argmax推进，EOS即停，原目标含EOS且每步margin≥1；匹配原前缀时核hidden/outside/Cell|偏离前缀无gold，按负面保留|
|64已暴露保护|route0、全部50304 logits逐字等原parent，独立1/5000差与argmax门|不是只核三个编辑行，也不是fresh holdout|
|旧candidate A/B|核祖先身份/hidden/历史链条|不作新12补丁logit答案|

`logits_metrics` 将有限F32无损提升后作Fraction差，核全词表与压缩竞争者margin一致。保护精确差、argmax与近似KL独立。F64 exp/sum/log统计保留负舍入值，不当严格KL区间或准入门。±0数值相等但完整位比较仍能检出不同模式；argmax沿实际NumPy首次最大索引政策。

7门有完整字段/布尔schema。完成但质量失败可为completed_with_failed_scientific_gates且child exit0；outer accepted_scientific_terminal表示执行证据完整，不等于所有科学门通过。

## 4. 加载、状态与恢复

只有一次config/init/to-F32/safetensors/strict-load链。冻结loader仅允许same-key或唯一legacy-head重命名；映射单射全覆盖、无collision、shape一致，保持原tensor对象，不使用strict=False。strict调用失败可能已部分复制，不能声称0tensor装入。

成功加载后保存完整父head及76字段身份，四个stage结束各观察完整状态。所选head的期望SHA由父完整字节与选中1,536 B片段拼接形成，不数值求解或RNE；其它75字段需相同。finally分别移除自有gate、关闭capture/输出、恢复完整父head、核76字段，以及source/module/software/input后读。各收尾错误独立记录；主入口与outer都要求齐全，失败不能绕过恢复门。

这些是冻结、串行、可信Python执行的完整性合同，不声称防恶意扩展或OS级隔离。源身份核验并不自动证明任意外部软件实现正确，实际软件版本与官方类源pin仍需运行时满足。

## 5. 次数和完整成本

正面恰88模型前向/1,136输入位置，分为teacher120、保护A438、保护B458、自由120。早EOS不补工作；完整负面可有80..88次。attempted/invoked/returned/validated及位置分别记录，outer复核4stage、真实自由链和零baseline计数。预留位置不冒充硬件工作。

12资产每次全量sweep为59,662,304 B，child前后各一轮。setup新增12prototype字节绑定、1,536中心Q16、12半径读取、4,608patch词finite检查。factor+bundle为24,960 B，不能声称只有1,536 B的新参数场。完整父head tensor复制和期望哈希父字节各25,755,648 B，另占内存/费用。

上界为88query、11,264 query量化、135,168距离坐标、88次1,536 B行复制、4次期望head哈希（最多103,022,592 B提交）。完整state观察6次；四份新NPZ最多17,754,984 B；64对全词表近似KL另计。它们是指定动作账本，不是所有Python/C++指令、allocator或网络成本。

内层成本/IO在最终result写入前截止；outer wait4覆盖唯一child完整退出CPU/RSS和有界cleanup。父/child/运输可能重叠，不可简单加总。provider/monetary费用不能由本wrapper推断。

## 6. owning outer、预算和失败

完整读了gated_native_outer.py与原wire_process_cleanup_v2.py。create-only输出、固定source/input manifest、一次Popen、owned PID、wait4、480 s观察deadline及晚到终态拒绝均接通。child CPU450/460 s，outer500/510 s、alarm550 s、cleanup5 s；单核/nice≥15、AS8GiB不是RSS限。正常profile总600 s/work1GiB/artifact32MiB不变；未来运输entry尚未构建，不能提前算已准入。

Popen尝试但无handle时，cleanup后强制terminal_unknown=true、完整child CPU/RSS=null，不将process=None当0工作。只kill/reap自有process group；原未知和partial成本保留，不自动重试。

每文件与24MiB科学总量有监控/最终门；metadata1.5MiB明确排除stdout/stderr，后二者仍计总量。小cap由轮询检测，32MiB per-file是kernel门；overshoot保留并拒绝，不报告预算成功。完整inventory排除自引用outer receipt。

普通错误、部分capture/trace、source后读和各cleanup错误有记录。结果写失败或最终receipt超cap会标retention_incomplete；fallback明确不保证完整内存原件已持久化。因此本审阅不声称任何磁盘失败或超限错误链都能保存全部文本；实际收取还需核文件SHA、日志EOF和provider产物。不能由artifact32MiB推出stdout完整留存。

## 7. 交付范围

除第1节gate合同外未发现必须更改的生产接线。保留V1记录，待另建R1精确delta与新身份后补充定点结论；不重跑旧资格，不借本静态报告预写12margin、64保护或EOS成功。

本包READ_COVERAGE_AND_IDENTITIES_V1.json记录每份tree/path/blob/bytes/SHA和覆盖等级。原生成diff未全文审，已明确区别于实际16 source全部阅读。所有报告内容只含本实验源码/科学合同；无实际模型数组、无无关凭据、无全局ledger。目标repo公开，.private后缀没有隔离效果。

Root独占真实准入和commit/ref。indexed13是另一独立source-only任务，本报告不派发它，也不混用两项次数。
