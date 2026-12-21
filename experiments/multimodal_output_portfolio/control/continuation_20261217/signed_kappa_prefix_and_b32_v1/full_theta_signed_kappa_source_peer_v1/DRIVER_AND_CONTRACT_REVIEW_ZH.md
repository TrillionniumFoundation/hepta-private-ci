# signed κ：完整 driver 与合同的独立静态审查

## 结论与边界

已完整读新 driver 1182 行、core 773 行、两份完整差分、INPUT、PROCESS、WORK_BUDGET、README 与 RECEPTION_PLAN。当前固定版本未发现阻断性实现或数学错误，可以进入 ROOT 的独立 staging 审核。这个结论不表示已运行模型、求解器或接收器，不表示存在可行 θF，也不保证在原预算内完成。

本次从旧 L2 提案转换到原始 κ 的改动是事先固定的新方法：文本子空间、signed RHS、去除附加 nonregression 硬约束、新 row preconditioner、固定有限 filter。旧负结果、旧 291 行问题与旧合同保持独立；没有追溯改判。core 的完整推导见同包 CORE_REVIEW_ZH.md；更早数学 peer 为 f5170316b6ccc4d7d7b50b5f3f5c3705e43ded4a。

## 固定对象

| 对象 | bytes | SHA-256 | Git blob |
|---|---:|---|---|
| core | 41733 | bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03 | ddfb0cf722002fa83daed9919f73ea9103d30760 |
| driver | 69134 | 62e4b621ede2aa92aeba94bcd12dcccdddde6e55d9d89f1f1875fc30698c0057 | 6457f798f8cd4220dc8e4e628e7fad699d26f8a2 |
| INPUT | 19101 | 8e995562ce6242c7eddbe71d9f11acd8190c1292cff5a73887d2ef01fef904ea | 42363325e70fbac1e28d1a404b24ac7a970849f4 |
| PROCESS | 11028 | 3bae200dad18401901ed92c93c29393525feedbdee3fddf7bbb81c84d9a36af9 | d30a8600660d7ebe73b5ae8ef6e5a31a9345445c |
| WORK_BUDGET | 7734 | 37c1ce6bb473a03d20aa517028b21e7ba7f1eecd2ea12b4213f77abda342af2c | b27eefab9818b7d24e2592bc0d233b1055417c04 |

metadata 308247 正常 exit 0，908 checks，独立逐字核了 12 份 source pin；十旧源与旧目录完全相等，2285B NATIVE_REUSE_BINDING 原字相等。旧 driver 0b6ebb753d6eafe05ca356eefe0d5842e24fe317 的 21 个 hunk、170 新增／87 删除恰好重建本 driver。独立 core metadata 0b9809 的 724 checks、13 个 hunk、272 新增／65 删除也完整通过。两组共 1632 项都是字符串、布局、hash、JSON 和预算算术核验；不冒充科学测试。

源与合同只读后像由本包记录。若作者之后更改任一对象，必须按新针另核；本意见不自动覆盖未来变化。

## 1. 两个代理证书与实际端点完全分开

run 把完整 layout 传入新 propose_direction，返回完整方向、FINITE_PROPOSAL 和 exact_model_check 后直接 freeze_endpoints，没有根据两种 t-bound 布尔值跳过候选。CANDIDATES_FROZEN 在任何新树前保存三份完整 F32 checkpoint。

restoration_decision 中，exact RHS 与 upper-F64 RHS 检查仅被复制为两个诊断字段。候选、scientific 列表、filter 和 θF 没有使用这些布尔值作 veto。INPUT.selection 同时要求 proxy_model_pass_required_for_actual_assessment=false 与 proxy_model_pass_required_for_actual_selection=false；PROCESS.failure/acceptance 与 README 同义。

因此，一份实际满足所有原 κ 及文本、域、参数门的端点，不会仅因有限代理 c 的 t-bound 未通过而被排除。反向也成立：proxy 通过不提供实际可行性。core 的精确不变量或输入准入失败仍可以结束为保留前缀的失败；“proxy 布尔失败仍评估”不等于所有硬错误都必须忽略。

## 2. 文本保护与逐字更新

freeze_endpoints 先验证 D 为完整 827123-word 有限 F64，并逐段验证四个保护范围为数值零。按原 16-block SHAPES 遍历时，adapter_w、adapter_b、head0_w、head0_b 不执行乘法、加零、clamp 或转换；先核 model load 后的原字节，再跳过该块的写操作。

最终 checkpoint 重新读出后，四段先与 θ0 原字逐字比较，再作显式原 bytes copy；随后必须保持 layout SHA 相等。这不是事后掩盖保护块发生过改变：若此前 bytes 不等会先失败。原 −0 因此不被加 +0 改写。

其余 535203 词保持原规则：单独 F64 λD 乘法，单独 F64 θ+product 加法，box4 clamp，F32 RNE，逐块写回。三种 λ 固定为 1、1/2、1/4，3×827123 词的实际差、平方和与 changed-word 统计仍全部保存。真实 post-F32 L2² 以整数网格计算，比较 squared×64≤2^298；名义 L2 定理不替代这个门。

RECEPTION_PLAN 已明确新接收器需采用“保护词原字比较／自由词原运算”两个分支。旧 receiver 若对所有词执行加零公式不能直接复用。新 receiver 的实际代码尚未存在于本审查范围，不能把此接口要求称为已接收通过。

## 3. 原 96κ、全部媒体与三分配律保留

quality_status 的 target 现在逐行等于原 floors[c][m]，不再是 max(κ,Q0)。每 law 的完整 32 坐标与原 floor 对齐，三 law 共 96。Q−Q0 与其 pass 布尔仍保存，但不参加新硬门。没有缩小原 κ，也没有用新的基线重写阈值。

实际端点固定完成 24 棵树、每树 76 次完整媒体链，合计 1824 发射／解码／反馈／质量操作；每棵树的 TREE、CALLS 与全部媒体 bytes 同存 ZIP。全 19 个文本 payload 逐字对 target，所有 73 叶文本质量也检查。布局、policy F32、原三 law、三 profile 都来自当前 endpoint。

structural_report 在 profile 可用性判定之前保存当前 9 节点 counts、fine64 记录及 literal root/child 等价类。全 cohort child 成员为 (context,leaf)，没有按 root 人工拆分从而丢 alias；局部分区与全局分区同时保留。CELL_EXIT／PARTITION_CHANGED 不自动冒充科学质量失败，也不假称原局部导数保证继续有效。

unavailable law 保留其 32 个坐标位置。quality_status 不对缺失质量补零，不允许其通过 filter 或全部 κ。assessment.comparison 的每个 profile 都有明确 unavailable 对象，本 driver 读取 primary profile 的诊断不会因缺少该键而错误地把合法 unavailable 前缀变成 KeyError；该接口已再读原函数 342–386。

本任务没有新 baseline 前向；八棵 baseline、完整 baseline assessment 与四个旧正常 receipt 固定读入。bank 仍只加载 train，64 次 target/input decode；没有 eval、encoder forward、VJP graph、抽样或目标臂。

## 4. 有限 exact filter 的正确含义

令 H=max[κ−Q]+，S=Σ[κ−Q]+。本固定原 anchor 经完整身份与已保存 baseline 事实要求 H0>0；这是针对同一个 677d 起点的受限入口，不是一个接受任意已可行 baseline 的通用函数。

filter 固定为 H≤H0，且 H≤15H0/16 或 S≤S0−H0/16。所有量由 Fraction 精确比较。H 分支给 H<H0；S 分支在 H≤H0 下也给 (H,S) 严格字典序下降，因此源码的 descending 断言有前提充分的数学依据。它不声称未来无限轮必然抵达 H=0。

filter 通过还须完整域、所有文本、五动作、实际 L2 与四块原字通过。三个端点都评估完后，按 (H,S,exact edit squared units,固定 λ ordinal) 唯一选最小者；无随机择优或事后改步长。

若存在实际完整可行端点，H=S=0，因 H0>0 必然满足 filter；它在字典序上优于任意仍有正违反的候选。故选择不会把一个 partial 放在一个合格可行端点之前。θF 只在被选者的完整原 96κ 为真时出现，名称仍带 PENDING_ROOT_RECEPTION；partial 仅保存进展，自动采用和目标臂都为 false。

## 5. 与 global NDU 目标的关系

三个 profile 的实际 NDU 和差值完整报告。original_training_gate_pass 仍作为独立目标改善诊断；它不参与恢复排序，也不等于新 θF 条件。

这轮是在共同起点建立可行性的有限提案，允许在真实 κ slack 内退让个别 Q−Q0。它既没有优化原 global NDU，也不能仅凭 filter 接受称为原目标提升。后续 mean 与 NDU 训练比较仍需同一经过 ROOT 接收的完整 θF、相同预算与约束；本 source 不启动这两臂。

冻结四块的子空间是充分的文本保持方法，未证明它包含所有原 full-θ 可行方向。一个负结果不能推出完整参数问题无解。新的 mask、重标定和去冗余会改变有限求解路径；正 row scaling 只能在正确 dual 对应下保持精确 primal 轨迹，不能冒称收敛加速。

## 6. 资源、来源与启动合同

INPUT 的 12-source closure 与真实本地字节完全一致；source cap 明确从旧 65536 改为 131072，以容纳 69134B driver。它不改 8MiB output-file cap 或 provider profile。实际 INPUT 19101B 仍在 driver 独立 65536B 输入帽内。

相比原 L2 合同，其余 budget 字段与 systemd_properties、unset_environment、set_before_torch_import 全相等：180 CPU／240 work-wall，189 CPU／250 publication-wall，189/190 RLIMIT_CPU，255s service，1GiB cgroup、0 swap、CPU 0／quota100%／nice15。没有 HOME、home 或 CODEX_HOME 覆盖。

四次完整 native 读取总 635230464B；39,701,904 原 F32 words 不因 mask 而免去身份接收。Gram 仍按 202 次 BLAS matmul，完整 1,905,691,392 数学乘积计费；mask 零项没有被当作更短科学菜单。新增精确 row/certificate 工作也在原时间帽内，性能未知。

PROCESS 给出明确 scientific argv、cwd、unit、key、properties 与纯 metadata stage 要求；它主动标明并非已经发送的 H request。ROOT 仍须用实际可用 H profile 包装，核新 unit/task 与正常 staging 原件后唯一启动。execute_now=false／prepared_only=true 只是本包未执行状态，不替代 ROOT 的实际 launch gate。

云协议资料是原 ROOT 观察的来源绑定。作者没有重新查询当前 readiness；本 peer 没有 H/provider 调用，不能从这份合同宣称某云账户此刻仍可用。当前 60s／4MiB 单文件私有协议与本完整菜单不兼容的理由保留，是否采用明确 desktop fallback 由 ROOT 的正常协议判断负责。

## 7. 开放项

下列项目没有被静态 peer 关闭：新科学是否在预算内正常结束；新方向／新媒体是否产生完整 κ 可行点；新 2304 浮点收缩是否由独立接收器重算；原 48 VJP 是否由独立计算图重证；新 endpoint 的字节、质量、NDU、选择与 θF 是否独立接收；后续共同 θF 上公平双目标训练是否成功。

本 peer 可关闭的是这份明确新方法的源／合同静态接线疑问。历史失败、unknown、旧负结果和其来源不变；没有项目测试、科学重跑、H 调用、ref 更新或部署。
