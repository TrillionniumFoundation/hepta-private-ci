# Native176：同进程父基线与固定余量构造的独立静态审阅

## 1. 结论与阅读范围

结论：未发现需要修改冻结科学源才能进入 Root 准入审查的数学错误或必败接口。此结论仅为源码静态审阅；本审阅没有导入待测模块、调用构造器或 RNE、读取实际模型数组、运行模型、资格、HIA 或云任务，也没有修改原源、commit 或 ref。实际科学成功、算术图适用性和资源终态仍须由以后唯一受准入运行的原始记录判断。

本次完整阅读了 `rankone_matched_baseline_robust_v1/source/` 的全部 20 件冻结文件，以及父目录 `THEORY_AND_EXECUTION_CONTRACT_V1_ZH.md`。工具曾截断一个批次的显示；缺失片段已单独补读，不以文件列表代替全文覆盖。其他父目录文档不计入本次完整阅读范围。

- 科学树：`19503faf403736809d2a2b9a83fc30f009ea7a73`。
- 后续文档树：`a90f33e6469fdc5cfcc447db77ac108a3b6ee15e`，作者确认其中科学源未变。
- 冻结清单：`SOURCE_FREEZE_V1.json`，2852 B，SHA256 `30ce92db90b202415855f09d7a880a752b9e7ca6cd7af8998cccb986a88a6047`，Git blob `3e0b8ba52c47f0d3b1c6013e0726fe2ef6ee1d0e`。
- 理论稿 Git blob：`26dbb3644940e76a8ca621dbf0567b1ea1559dd1`。

配套 `REVIEW_IDENTITIES_V1.json` 记录全部文件的实际字节数、SHA256、Git blob 身份、阅读覆盖和冻结匹配结果。本文没有把未来 Actions 供应或 transport 当作已审科学源的一部分。

## 2. 单目标构造、RNE 与误差条件

`robust_rankone.py::construct` 只接受当前父模型的三行参数、12 个当前父 teacher 的原始 hidden/full-vocabulary logits 及固定目标。保护集输出未进入构造输入。每锚点要求有限 hidden、非零平方范数和既定域；目标属于三条可编辑行。

令当前目标父行是 p，s=||h||²>0，a=p·h，A=Σ|p_l h_l|，H=Σ|h_l|，M 是全部 50303 个非目标父原生 logit 的最大值。构造理想行 w*=p+d h/s，因此 w*·h=a+d，且 Σ|w*_l h_l|≤A+d。此秩一方向是给定锚点和给定目标增量的最小欧氏更新；不是整体多样本风险或真实 KL 的全局最优。

代码使用 u=2^-24、ζ=2^-150、η=2^-126、γ=128u/(1−128u)、β=255η/(1−128u)，以及 α=u+γ(1+u)=129u/(1−128u)<1。固定设计余量 τ=1/64。存储误差界和条件原生点积误差相加后为

    α(A+d) + (1+γ)ζH + β。

所用闭式

    d = max(0, [M+1+τ−a+αA+(1+γ)ζH+β] / (1−α))

给出条件目标下界至少 M+1+τ。分子非正时 d=0 仍成立；不能只证明正分支。代码另按实际存储行重算精确存储误差与绝对乘积和，并检查保守的 first-overflow 条件，而不是仅保存上述符号公式。

这里“条件”不可省略：同一原始 hidden；全部非目标原生 logits 与该同进程父调用相同；实际算术满足约定的完整 FP32、树深/节点数、舍入、下溢、无额外量化及输入 DAZ 限制。PyTorch 的具体执行图没有被这段纯有理代码证明。τ 是预先固定的设计量，不是从本次结果拟合的通用误差界。最后仍按实际完整词表 margin≥1 验收。

`exact_binary32_rne.py` 是原 2541 B/69 行固定源，SHA256 `59b22bce2744b4e17376f6d386b70095cebb007fe566d32772ce858282b2c456`。本次完整重读：有符号零、次正规/正规边界、ties-to-even、尾数进位和最大有限数到无穷的舍入中点拒绝顺序一致；输入使用精确 Fraction，不先经过 F64 组装。构造只对 12×128 个目标行坐标调用一次 RNE，另外两行直接复制当前父字节；合计 1536 次 RNE 和 3072 个复制词，12 patch 共 18432 B。

完整有理见证、逐词返回/误差与部分构造进度均有留存路径。声明的 4096 bit 是规范化 Fraction 的检查点门，不是所有临时整数上界；RNE 自身另有输入位门。显式 Fraction 操作账本为 8+12×1428=17144，上限 50000；F32 解码数为 384+12×(128+50304)=605568。此账本不计 Python/GCD 的底层指令，不是 CPU 速度证明。位数、操作或留存预算失败不能当作数学不可行证明。

## 3. 同进程接线与物理恢复

`shared_native_setup.py`、`gated_native_inputs.py` 和 driver 在数值导入前绑定来源与软件。原六个 NPZ/18 个数组只用于冻结历史来源及比较；原 12 patch 的身份保留，但它们不替代本次构造。当前父模型严格加载、CPU/F32/eval/no-grad，head 为无 bias 的 50304×128 Linear，body/head untied，受审 hook 和 forward 形态有明确检查。固定版本与类源 SHA 不能被解释为跨 CPU 的数值逐位保证。

执行顺序可从源码确认：先做 12 次当前父 teacher capture；验证父状态没有改变；仅基于这些 capture 构造一次并写出完整构造记录；核尚无 candidate 调用后才安装 gate。保护集和候选结果没有反向参与构造。

gate 在 candidate 角色只使用真实 hidden；parent 角色明确旁路到 W0。它不读取目标、prompt 标签或 golden 来选路。原完整 head forward 被保留，不以三行单独 matmul 冒充全词表执行。每次调用以最后一个 token 的 hidden 选头，验收也是该调用最后位置的完整输出；这里没有承诺同一长序列每个位置都另行选路。

冻结 router 对全部 128 个 hidden 词完成有限性/域/量化检查后才允许球命中。量化、闭球边界与固定 12 球未改；candidate 只能选择当前已冻结 patch。完整选中 head 的期望身份由父原始字节和对应三行 patch 拼接计算，而不是只检查三行。

物理恢复操作复制完整父 head；随后验证全部 76 项参数身份回到父状态。其余 75 项不是通过保留副本逐项强制写回；若它们被意外改变，完整恢复门应失败，不能宣称已经恢复。正常和异常路径均拆除 hooks，并保留待写的阶段数组、部分记录及后置身份检查。该实现是一个受拥有进程内的固定请求合同，不证明跨线程共享模型的无锁并发安全。

## 4. 176/2272、递归输入与历史负结果

完整正面路径的每侧调用为 12 teacher、32+32 个既定保持输入及 12 free；每侧位置为 120+438+458+120=1136，配对上限 176 calls/2272 positions。首 12 次父 teacher 没有 gate，其后至多 164 次 head hooks；candidate query 上限 88。driver、evaluator 和 outer 三层分别核对调用及位置账本。

递归 free 由本次 candidate 实际 argmax 追加 token；出现 EOS 就停止，不补齐历史长度来凑 176。parent 的反事实调用使用同一个 candidate 前缀，未偷偷改为父自己的另一条 greedy 路径。最早 EOS 时每个请求仍有一次 free，故完整执行可以少于 176；此时对应递归科学门仍可能为负，记录不能删。期望四链完整成功才要求冻结的 12 free 与完整位置数。

历史匹配使用完整输入 IDs 查找，找不到时标为不可用/不通过，不把错误前缀套到旧 golden。历史跨环境漂移有独立结果字段；同进程 matched 门成功不能把旧 V5 的 negative 改写为成功。旧历史 teacher/free 的比较还区分不变行与旧三条编辑行，不能把旧 W1 的编辑行当本次父行。

本次 64 条保持输入是已知、已暴露的固定输入，不是新的 iid 样本或总体保持证明。7 次完整状态观察覆盖初始、anchor 后、各阶段及恢复；新构造次数为 1，solver/backprop/tokenizer/HIA 和重新选半径均不在执行路径中。

## 5. 完整词表验收与三种结论

`matched_exact_metrics.py` 先完整解码双方有限 F32 原始字节，用共同单位 2^-149 比较，再形成最大绝对差、带符号最小/最大差、逐字变化数和 first-index argmax。它没有在 outside mismatch 时提前退出，故 64 条原 1/5000 门的实际差值不会再被只读历史比较遮蔽。

必须区分：同进程完整 hidden 一致；各选路允许改变的目标行之外的完整 logits 一致；实际完整词表 margin≥1/保持≤1/5000/argmax/递归 EOS。这些是分开的门。route 0 要求父的全部 50304 输出原字节；非零 route 的 50303 个非目标词也包含另外两条名义可编辑但本 patch 未改的行。

teacher margin 使用完整词表最大竞争者，并在 F32 数的精确实数值上计算差；不会因再做一次 F32 减法而把不足 1 的差值舍入成 1。64 个同进程 pair 还保存完整词表近似 KL：稳定 F64 exp/log、下溢数量及未截成零的负舍入结果；这些近似值不冒充区间证明或接受门。

精确振幅平方除 8 是有限 logits、同温度 1 的通用 KL 上界。一个报告范围细节：通用 `row_difference` 也会对 128 维 hidden 返回同名 softmax-oscillation 形式的字段；该字段不是模型 token 分布 KL。本次科学门没有用它作 token KL；后续报告只应解释 logits 分支的 KL 字段，无需为此修改冻结科学源。

完整 pair 坐标上限为 176×(50304+128)=8876032，两侧词解码另计。静态检查这些计数与输入形状一致；本审阅未执行实际数值统计。

## 6. 资源、留存与失败边界

`matched_native_outer.py` 仍是唯一 Popen 科学 child，独立 session、wait4 与有界 cleanup。Popen attempted 但无 handle 时显式 UNKNOWN/费用 null；不能继承旧 helper 的零 child 费用假设。正常 wait4 返回后仍检查 wall 上限，晚到终态不能直接当按预算成功。完整 child CPU/RSS 来自 wait4，父计时有明示截止点，不与模型或构造耗时重复相加。

冻结 child CPU soft/hard 为 450/460 s，wall 480 s，AS 8 GiB、1 CPU、nice 15；outer CPU 500/510 s、alarm 550 s、cleanup 共用绝对 5 s 截止。未来普通任务总体路线为 600 s，尚需单独 transport 准入。

科学 owned 文件上限 48 MiB，元数据 12 MiB；主结果 2 MiB，构造和部分构造各 4 MiB，route/gate/forward 各 1 MiB，stdout 256 KiB、stderr 1 MiB。八个 NPZ 保存两侧完整 logits、hidden 和 IDs。原始数组容量为 176×201736=35505536 B；按当前 writer 的固定开销，正常八件约 35509968 B；八件的声明上界为 35511120 B。它们不能装入旧 32 MiB 收取合同，未来完整 transport 必须使用已声明的 64 MiB 上界。

单文件内核限制、较小文件门和约 50 ms aggregate 轮询并不构成绝不瞬时超量的全目录硬配额。超量应失败并保留实际可保全前缀；不能承诺任意失控输出都完整装进归档。outer 的 inventory_complete 初值 false，只有全扫描/全 hash 完成后才置 true；partial archive 不冒称完整 raw。后置来源检查、失败回执和最终写出失败状态保留，没有自动重跑科学。

outer 还对八 stage、全部 call/link 身份、构造原始身份与 1536 返回记录、gate/phase 计数作独立保存记录检查；它没有重做构造、RNE 或 forward。receipt 的文件/stdout 表示有固定合同，失败时 bounded fallback 不等同完整成功回执。

## 7. 准入范围

这份包具体闭合了旧跨环境 golden 与当前反事实父调用混用的接线问题，并为固定 teacher 设计了一次有精确存储见证的目标行更新。它没有证明实际 Torch 算术图符合 γ 合同，没有宣称保护数据总体泛化，也没有把已有 Provider8 合成控制迁移成真实模型通过。

本次无 must-fix；建议 Root 在后续实际报告中保留以下三项限定：条件解析余量与实际 margin 分列；同进程 matched 与历史 cross-environment 门分列；完整 negative、来源恢复和 whole-child 成本独立于进程 exit 0。所有原始 20 源保持冻结，本报告与身份记录写在 source 目录之外。
