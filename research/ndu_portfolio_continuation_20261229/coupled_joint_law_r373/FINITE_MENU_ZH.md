# 固定联合耦合资格菜单 v1

状态 SOURCE_ONLY_UNRUN。没有风险求根、模型、训练或 native 执行。原 40/52 菜单不改；复制已审 probability_interval_v2.py 的完整 7557 字节，SHA256 97ac934fe3d3b5e9e3f1b58a27cf881d312a710dc2d9995f1931448a6faedafc。

## 冻结计数

9 个 joint pair，各执行左右原 law 和 Γ 上两份 lifted law 共 4 次 solve，合计 36 次；不连续 readout 的两个确定 law 再 2 次，总 **38 次风险原语**。另有 1 个 density compression、8 个输入拒绝。最终 **230 顶层 predicates**，自有 sqrt 区间 21 次；原语内部断言不重复计。

root_bits=80、sqrt_bits=112、maximum_iterations=512 固定。二分静态上限 19456，括区扩张为 0；每 solve 内部至多两次 sqrt，连自有调用总上限 97。真实计数等实际运行后记录；当前全部执行数为 0。全部 nominal law、Γ 和 payoff 是完整精确有理数据，不是经验样本。

## 九个 pair

| ID | 定义概要 | 预定数学期望 |
|---|---|---|
| C01 | 均匀二原子 (3/8,0)，整体加 1/8，β1、δ1/16 | 内点、风险差 −1/8 |
| C02 | p=(1/4,3/4)，(4,0) 对 (3,0)，β1、δ4/9 | 两边 robust Q=(0,1)，值2/9，差0；原 R0 差负，原 tilt 均非负资格失败 |
| C03 | 同 p/β/δ，(8/3,0) 对 (5/2,0) | 左活动面边界，右内点，差 (2√931−61)/72>0 |
| C04 | (1/3,2/3) 的 (−1,0) 细分成三原子 | D=0，不同支持维数、风险相同 |
| C05 | 名义零质量、不同标签，仅 Γ(0,1)=1 | 零质量不分配风险概率；两值零 |
| C06 | β0，不同 nominal p，同 payoff(−1,1) | 风险差精确 −1，无 β>0 除法 |
| C07 | 相同 cost/clock/child-state 边际、不同相关性 | STOP 与 CONTINUE 选择翻转 |
| C08 | 将 C07 真实成本和状态错误独立化 | 错误 reference STOP 有真实损失，受 2e 界覆盖 |
| C09 | shared H、两 binary 条件独立 decoder | joint p=(5,3,3,5)/16 对 (3,5,5,3)/16，方差5/32对3/32 |

完整输入为 MENU.json，不能仅用概要重建。所有 beta/delta 为定义的效用尺度，不当作真实云耗时。C02 的原 R0 差为 (9−8√31+2√307)/36<0；C03 右值77/72−√931/36，正差因3724>3721。保两 profile 各自结果，不能互换。

C04 精确零差来自结构恒等式；两个根区间可以有非零宽度，仅要求合法包含/相交，不将打印相同小数当精确零。

## C07/C08 完整 STOP/费用

根 budget=1，直接 STOP=3/10；continue 两后继各半。high 的 child STOP 值1、discount1；low 的 child continue 到固定终值0、discount1/2。阶段 reward0，cost 在 Y 中扣一次，remaining budget=1−cost。

C07 左 cost=(0,1/4)、Y=(1,−1/4)；右 cost=(1/4,0)、Y=(3/4,0)。β1、δ1/16：
QL=7/16−√29/32<3/10；
QR=7/16−√13/32>3/10。
由 √29>22/5>√13 得左 STOP、右 CONTINUE。STOP 不再过风险或 h，孩子值为已定义的完整有限环境。

C08 左取真实 QR；右将成本和状态独立，四原子均匀 payoff(1,3/4,0,−1/4)，QI=7/16−√21/32<3/10，因为√21>22/5。错误模型 STOP，真实损失 QR−3/10>0。Γ 保后继状态而允许费用差，m0、Var(D)=1/32；检查实际区间损失≤2e，η=ρ=e_child=0。

## C09、compression 与不连续 readout

H 各半。左 h0 两成功率均1/4，h1均3/4；右第一 decoder 不变、第二成功率交换。条件于 H 独立，payoff=−(Y1+Y2)/2，β1/8、δ1。两均值−1/2，方差分别5/32、3/32，所以左风险更低。

Γ 由同 H、第一输出相同、第二输出 maximal binary coupling 构造。源码从条件定义重建 Γ 并核冻结矩阵，不能由边际唯一恢复 joint law；这不是自然全模态模型。

额外 compression 使用均匀2×2 Γ、联合密度[[0,2],[1,1]]：χ²=1/2；row 压缩密度(1,1)、χ²=0；column 压缩密度(1/2,3/2)、χ²=1/4。β=δ=1，payoff 期望保留，真实 Ψ penalty 的区间严格下降。

不连续 readout：状态−1/16与1/16，f=1{x≥0}，β1/8、δ1。真实风险0与1；假装 readout 是1-Lipschitz的 W2 界小于1，必须识别其前件不成立。

## 比较与失败标准

同 Γ 风险与原 law 风险区间须相交。两个真实 solve 的区间相减形成差区间；理论区间来自完整 m/v。检查相交和计入保存数值宽度后的包含。原 R0 使用原语返回的 original_value 独立作同样两项，不新增 solve；C02 另核原差负。此前口头211为未冻结草稿，新增 original 对照后最终230，未重播任何已执行版本。

严格正/负与 STOP 必须区间严格分离，unresolved 失败。完整 root/q/χ²/primal/value/original flags、输入和 Γ 全保留。8 个拒绝是负 Γ、错row、错column、名义law不归一、β负、δ零、浮点概率、未知child mode；拒绝必须发生在 solve 之前，不自动截负或归一。

Root 审完后决定一次有界运行：

    python3 QUALIFY_COUPLINGS.py --output /a/new/output/path

output 必须新建且在冻结 source 外。候选没有 provider/网络/Git 调用；本任务未运行该命令。执行前核 SOURCE_FREEZE，再 import 候选；成功或失败都 finally 核全部源和 freeze。

START/RESULT exclusive-create，单件≤4MiB、总输出≤12MiB，最终 RESULT 预留2MiB。work 保 pair/solve started/completed、current case/solve、实际二分、自有 sqrt started/completed。原异常、附加完整性失败分开保存。最终写/关闭/回读失败仍输出≤64KiB结构化 stdout 失败摘要并退出非零，不覆盖原错误；硬杀或完全不可写 stdout 不在保证内。

normal-provider 状态由外部真实 owner receipt 决定。候选不能自行产生该资格，也不产生 native、训练、自然语义或性能收益证据。实际结果只能在真调用后新增，不能回填本 SOURCE_ONLY 菜单。
