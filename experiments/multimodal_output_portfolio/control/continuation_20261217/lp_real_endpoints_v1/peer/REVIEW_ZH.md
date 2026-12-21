# LP 系数返回原模型：独立静态审阅

## 结论与确切范围

在本次已读源码、完整差分和模板合同内，未发现阻断性的数学、接口或控制流问题。此结论允许 ROOT 接续正常原件绑定和独立审阅，不是实际生成、质量可行、模型最优或部署通过。当前作者模板的八件 LP 产物及完整原始终态共九组身份仍为空，PROCESS.request 为 null；模板本身不得发起运行。

本审阅不改作者冻结包 edfe0227e40440399d8b1df45881b0cef18bf4ab。两新科学源为 composition 19eb14ee42704aaf190f32100752dc670e13adb2（307 行、18364 B）和 driver cc3daea598129b95d432422760c15bb182842886（1490 行、87790 B）。composition 全文已读；driver 继承已完整审阅的 437d509f24305e894c3ca8e2935832ae36a74a27 基线，18 个差分块全部读完，并对新旧完整文本作双向逐字重建。新增准入、历史参考和主调用上下文另行逐段读回。binder 8e0ea396a37ec40b274dcec1b45b8d286f54a1fa 的 218 行全文、637 行 INPUT 模板、完整 PROCESS/MENU/WORK/THEORY/接收计划及 DEL 均已读。

本次仅执行字符串、JSON 身份与结构元数据核对：127 项通过，14 件作者 payload 共 224608 B 逐件 bytes/SHA256/Git 一致。没有执行或导入任何候选 Python，没有 AST/compile、H、LP、模型、codec、receiver、项目测试或 ref 变更。上一轮独立 LP peer 977cab1943b97d0c532994ff040a13062b0f72e2 继续独立保留；它不代替本次生成源码审阅。

## 1. 差分和继承边界

本次独立重建 DRIVER_EXACT_DELTA.patch（ceea67606b194fc0f6469d8e85e7e60f4ea041ec）正向等于完整新 driver、反向等于完整旧 driver。差分为 18 块、241 行新增、116 行删除。逐个提取顶层函数的缩进正文，独立确认：

- actual_cohort、archive_tree、load_training_packets、assess_endpoint、original_bundle、load_anchors、structural_report、quality_status、restoration_decision 九个实际评估/决策函数正文完全相同。
- freeze_endpoints 仅将所选模块名 signed_kappa_restoration 改为 lp_direction_composition，计算和字节冻结过程不变。
- need、finite、scalar、hexes、frac、rational、f32_vector、validate_protected_layout、mask_full_vector、headroom、compose_direction 共 11 个基相关函数正文与原 e4e26ebb2498bf8839db8e6d6c92059269591c31 相同。

第一次文本提取器错误地把 actual_cohort 后的顶层 MENU 和函数间空行算入正文，产生了不相等的元数据诊断；它没有指出源码缺陷。该原诊断独立保留。修正后的提取规则在下一个非空顶层行前终止，只统一分隔空行，所有 21 项关系均吻合作者独立声明。未用 AST 或执行源码来取得这些关系。

十个既有科学 helper 的原 pins 被模板保留；本次未再次宣称全文审完它们或增加全仓覆盖。十二件完整 source 总计 323182 B，两新源和模板针一致，均在显式 131072 B 单 source 帽内。

## 2. 同一初值、原生行及原基

新任务仍以完整 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 checkpoint 为 θ₀，827123 个 F32 词、16 块。旧 λ1 的 0f54dab2… 部分恢复点没有成为新初值、训练锚点或 1/8 半径中心。

48 个 native 行按原文件、顺序、完整 SHA 和 16 块布局读取。原 helper 要求的“下一步 2304 个收缩”字段被明确保存为历史字段，新任务计数为 0；此变更不偷偷重构 Gram，也不声称原 helper 已证明 VJP 数值正确。当前任务从旧完整 proposal 取 48 个正二次幂尺度和保存 A，绑定原行身份；不新选择 σ、不执行范数核或 2304 收缩。

P 在 adapter_w、adapter_b、head0_w、head0_b 四块置零，词区间与原布局逐项对应，共 291920 保护词及 535203 自由词。headroom 仍为 |θ₀|≤3 时 1、否则 4−|θ₀|。每列先 P，再乘 h，再除原 σ；从 F32 升为 F64 保留原表示值。源仍核 finite、CPU、shape、各列分量上界和 headroom 界。

保存的精确范数/原生 VJP/Gram 见证属于有身份的数据引用。这里只重构列参与合成并检查分量，不重新证明完整列 L2 上界、VJP 图或 A=GᵀB。这些范围在正文、接收计划及 RESULT 语义中明示，不能因为端点质量通过而补写为已证。

## 3. 系数和 F64 合成的数学含义

COEFFICIENTS 必须是本次正常 LP publication 内的完整 384 B：48 个 finite F64，代表值的精确 Fraction L1≤1，无容差替代。LP 源/INPUT、原 proposal、manifest 七件 payload 和全部八件文件均完整绑定。数值 status=0、success 和 option forwarding 等仅是候选准入条件，不能推出原实际 κ 可行。

在原基确实满足 ||Bₖ||₂≤127/1024 和 |Bₖᵢ|≤hᵢ的条件下，精确 Σ|cₖ|≤1 给出 ||ΣcₖBₖ||₂≤127/1024 及逐坐标 headroom 界。这是旧基证据的条件命题。执行中固定 k=0…47，每项独立 F64 乘法，再原顺序 add；不改为融合归约或矩阵乘法。模块检查实际分量 ≤127/1024+2⁻⁴⁰，但该分量检查不是 L2 证书。

保护方向为零仍不足以保留 −0，因此实际 checkpoint 的四块走原字节复制分支；自由词才做 F64 λD、F64 加法、box4、F32 ties-to-even。全部三个完整 checkpoint 先冻结和读回，随后才开始真实媒体生成。每个端点的最终 F32 总编辑范数独立相对 θ₀ 检查 ≤1/8，不以名义基范数或方向 guard 替代。

## 4. 保存 A 的原单位检查没有改变实际门

composition 使用保存 A 的 2304 个 represented F64 词，按精确有理数解释。原 96 个 law/context/modality 位置完整保留；文本零行仍在，fine64 共用 continuous 代理行仅是既有局部代理约定。原 κ、真实 Q₀、signed d=κ−Q₀ 和向上表示 dbar 分开核对。

固定 96×48=4608 个乘积重算 aᵢc。t_req=max(0,max(dᵢ−aᵢc)) 和 tbar_req=max(0,max(dbarᵢ−aᵢc)) 分别与 LP 保存值核相等；两套 t₀ 及两旗标分别报告。若 t>0，只是弹性模型的可行上界；t_req=0 也只是保存矩阵上的结论。

两旗标 false 不提前跳过端点，不 veto 原实际 filter，也不自动令真实科学门失败。这是预先写定的合同，PROCESS、INPUT 和完整 driver 相符。反过来，任何代理 true、数值 optimal 或 weak dual 信息都不能代替实际完整 96 κ、文本、domain、动作、保护词、总半径的验证。该任务不重新认证 LP dual gap。

## 5. 实际媒体、三律、分区和恢复选择

原真实调用链和有限菜单不变：8 个 train context，3 个 λ=1、1/2、1/4，24 棵树；合计 24 initial、192 advance、216 policy、1824 head/emit/decode/feedback/quality。eval 为零，无新目标臂、foundation encoder forward、RNG 或自动追加 round。

每 θ 重新构造 actor 表，仅该 θ 的八 context 共享；每候选实际重建 cohort root 类和全局 child 的 (context,leaf) 成员。不得沿用旧公开分区。CELL_EXIT/PARTITION_CHANGED 与 domain/科学门分离；不可用 profile 保留 unavailable，不能填零、clip 或改用 mean。完整三 law、三 NDU profile 均保留，NDU 不参与恢复选择。

原 filter 是 H≤H₀ 且 [H≤15H₀/16 或 S≤S₀−H₀/16]，H/S 只由原 κ 负部定义。硬性 Q≥Q₀ 非退化门数量为 0，旧差值仅诊断。所有三个候选结束后才按 (H,S,精确 F32 编辑范数平方,固定 λ 顺序) 选角。θF 还要求全部 96 原 κ 及实际基础门；仅残差下降仍只能是 PARTIAL_RESTORATION。正常 exit0 表示完整实验，不表示共同可行。

## 6. 旧 79/96 参考接口确与原件相容

独立完整读取并核字节的旧三记录为 RESULT a24e93d04a6525ab573894288d92e66f618429d2、RATIONAL 3a4753e959ba7e48c3e4d718bdc01df712084665、STRUCTURE 2a14460a7055deeee590dd3daff263af8e8b7ff3。它们是既有正常独立接收结果，未在本次重新评分。

静态逐字段确认新 admitted_previous_partial 读取的 normal、23279212 checks、lambda1、thetaF=null、三份 classifications、每份96行、完整 detail pins、候选 checkpoint/保护/文本/范数/filter 字段实际存在并对应。历史结果没有被改写。新 driver 未来会逐坐标有理联接 κ、Q₀、H/S，并报告旧 79/96；本 peer 不执行这段重算。

历史保留规则仅在新 round 已选点的 (H,S) 严格字典序更小时选新记录，等号保留旧点。它不改变新 round 的 filter/rank，不用 heldout/NDU，不重新播放旧模型，不自动采用 checkpoint。

## 7. 观察、资源和失败出口

正常60 scopes、120边界、122 snapshots、160事件帽和最大嵌套3有显式合同。时间是 inclusive，ru_maxrss 是进程累计峰值；不以 recording_failed=false 单独证明完整日程。异常中断保留原 trace，不能填成正常菜单。原失败、未知 job 与部分结果均保留。

原 Torch 环境、CPU0/单核 nice15、真实1GiB cgroup/swap0、180 CPU/240 wall 工作上限、189 CPU/250 wall 发布、189/190 RLIMIT、255 service、270 外层等待、8MiB单产物和256MiB总产物保持。LP数据任务独立12/20预算另计；合并成本没有被伪称同一预算。没有 HOME/home/CODEX_HOME 覆盖，没有新依赖安装或模型下载。

正常预期59文件仍须逐件原字节验收，不能只认数量。缺原生行、身份不合、非有限值、真实 codec/model 错误、超限或不完整终态均保留真实失败前缀。所有三端点必须完成，即便第一端点可行。原域不可用仍保存结构及96位置，不造成功。

## 8. ROOT 绑定器与剩余门

binder 全文只使用标准库；读取固定模板 SHA、八件 LP 原件及完整 H wrapper，要求原 job 正常 succeeded/exit0/完整持久终态且未 cancel/timeout/retry。实际 H wrapper 尚未知，若形状不合应保留错误并另审，不能修改谓词来猜成功。

它只填九组 null pins、终态 origin 及 binding_state，构造新 INPUT hash，再替换 request 中两处准确 hash。科学菜单、源、阈值、预算不变；不启动 H/systemd、不修改科学根、不求证 LP/神经结果。四个绑定产物需由 ROOT 接收、正常 Git 固化和逐字审阅。execute_now=false/prepared_statically 是编制元数据，不构成运行许可；许可仍来自 ROOT 的真实前置准入和独立 dispatch。

尚未闭合：实际 LP 正常原件/eligible系数；具体 INPUT/PROCESS；新的独占 metadata stage；唯一实际生成；完整独立端点 receiver；共同可行 θF；原 VJP/Gram/范数独立重证；后继 NDU 目标臂、全模态产品/HIA 集成。此静态通过不提前关闭这些门。
