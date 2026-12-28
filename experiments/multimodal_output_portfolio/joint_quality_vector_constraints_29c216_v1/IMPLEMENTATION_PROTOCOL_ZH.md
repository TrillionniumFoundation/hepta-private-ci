# 联合质量向量接口、实施差分与固定资格设计

## 1. 已有源码能做什么

以下路径均为已读本地旧原件；本包不修改它们。完整 pins 由 restored/remote metadata 封包阶段再核，不能将本次 offline 状态称为已完成 SHA/AST。

| 旧接口 | 已有能力 | 新质量向量要求 |
|---|---|---|
| paired source/hl_arm.py | 同 B2 BEFORE、独立 Joint 与 mask15 Direct、全梯度/方向/新 hard 输出 | 保留同起点和失败；不复用更新后的 Joint 充当 Direct |
| dependencies/lower/source/lower_terminal.py | 四项独立 lower 返回，再按原 joint 规则组合 | 四项质量种子要分别提取；当前 joint seed 不是四行 Jacobian |
| dependencies/lower/source/lower_live_port.py | 原 full reverse、一次 step 1/16、偏好/event 词比较 | 不能靠固定偏好头权重省略实际系数/事件 law 语义 |
| dependencies/shared/mm4_live_reverse.py | J 的 state/feature/generator/actor 双路径；最终 embedding cotangent | 目前单个 J、tape 单次使用；不能直接把同一 live tape 调五遍 |
| dependencies/base/core/modal_proposals.py | 全 11 块保存 raw proposal，再逐块 box clip | clip 后须重新检查实际位移；新 QP 后不能套独立 block normalization |
| hardfloor source/hard_gradient.py | 固定终端/动力学，21 路径 hard CE 的 policy-only 梯度 | 不包含 generator 跨硬 codec 或 encoder 梯度 |
| hardfloor source/control.py | 两标量归一化梯度和、两候选字级 gate | 不是四质量约束 QP；F64 word gate 不自动成为实数验收 |
| root_policy_smooth_reference_v1 | 指定可达 toy 域内 H50/J90 参考 | 不适用于新增 encoder/generator 或任意 raw 域 |

旧八 generator 块共 16,120 词；modal_drive 是 (4,5) 共 20 词，critic 是 22×5+5 共 115 词，合 16,255 个新词。旧 23 块、kernel、foundation encoder 不因这些词有梯度而成为已训练。shape/identity 必须再由实际 owner 验证。

## 2. 本包四模块的调用顺序

1. **bounded_rational.py**：拒绝 float/bool，公开 Fraction 输入最多 256 bit，内部最多 4096 bit；单调用最多 300,000 次被计数的有理算术、270 个保全项。
2. **feasible_direction.py**：solve_gram(K,b,labels,retain=...)；输出 KKT face、乘子、各方向点积、度量平方和完整 lift 系数。verify_farkas 独立验证线性不可行 witness。
3. **step_acceptance.py**：robust_slopes → bounded_steps；实际 owner 物化后用 displacement_check；完整新硬输出及严格区间准入后才用 accept_reference。
4. **exploratory_registration.py**：只检查新探索性注册与 actual root/runtime/observation 元数据一致性，不调用模型，不启动任务，不替代授权。

所有模块导入时仅定义函数/常数，不调用候选。retention callback 必须先完整保存 request/face/return，返回实际 durable ACK 与 SHA。该 callback 不是本包实现的存储器；新 outer 要绑定真实存储及绝对截止。调用方仍须完整保留失败前缀。输入请求本身须先由 outer 以固定字节门读入，避免把不受限对象交给回调。

KKT lift 是
\[
d=M^{-1}\bigl(g+\sum_i\lambda_i a_i\bigr).
\]
它是全参数块的同一线性组合，不是只更新一小组 logits。输入 K 必须由同一次 owner、同一完整 Jacobian、同一固定 metric 产生，并保存原列及构造原件。PSD/KKT 不能认证一个没有来源的矩阵就是真实梯度。

当前 API 公开输入仍受 256-bit 门；若某个上游精确输出超过该门，下一调用会拒绝。禁止静默截断、扩大 bit 门或将资源拒绝改成数学不可行。新配置需另版本。

## 3. 新 full-Jacobian 的最小 ABI

实际 producer 至少应输出以下不可混用身份：

- owner / input / target binding / terminal definition / utility / fee / event-law / graph / active-mask / native-session 的精确来源；
- 可训练块顺序与共享参数 alias 映射；
- J 以及四个 H 的五列 cotangent，所有实际 raw/output/state/encoder 接口；
- 采用普通导数的分支和整个 candidate segment 的有效域；
- 全部 callback、完整输出、资源计数、失败和严格求值原件。

反向拓扑必须先累加同一参数的所有路径，再做 metric/方向。native full_state 已含 ψ 系数链时，不能把 coefficient_derivatives 诊断再加一次。每个 parent 的多候选 feature bar 先合，再一次 readout PB；raw carry 与 output carry 分开。共享 actor/value 参数不得冻结其中一条路径后宣称 full gradient。

当前 mm4_live_reverse 的 tape 会标记 reversed；新版本若复用同一 forward 做多 seed，要先明确 native handle 的真实复用能力及 source contract，不能用旧保存返回伪装新 live handle。可选择独立完整 forward，或实现获准入的多 seed/向量 reverse；真实计数须由最终调用图得出。

四个外部 H_m 是最终路径质量的 CE，其反向需要路径概率链、末端质量链、context posterior。不能将它们简单当作 NDU 的四次 terminal seed，因为 NDU 还含内部 C0、费用及不同聚合。已保存 per-modal lower 可作为提案，但只能在已证明 ordinary 分支内给连续 seed；它不是 hard codec 的跨分支导数。

encoder 的出口是每个实际 embedding 的 bar。只有连接到原 encoder forward tape、冻结 tokenizer/preprocessor、权重和实际 backend 的反向，才可报告 encoder 参数梯度。对 embedding 数组求导不等于训练 encoder；未有该向量接口时第一版应明示只训练 16,255 词。

## 4. 候选源/值语义绑定

新比较须固定具体 J 定义：归一化 CE 还是原 saved raw-log-word reference，是否采用实际 rounded coefficient word \(a\) 还是源码实数 \(1+\rho\)，以及所有后置费位置。它们进 objective_definition_sha256，不能在结果后选较好的一种。本文 normalized CE 导数只适用于相应定义；raw CE 对其直接 log-word 输入的导数是 \(-w/\eta\)，其它 normalization 链必须按真实来源加。

accept_reference 要求：
- 所有完整输入/目标/外部 utility/fee/law/质量定义一致；
- trial owner 和 current owner 不同；
- terminal_kind 是 actual_hard_codec_payoff；
- 四质量为固定 eta 的 normalized gross modal CE，证明域 [0,1]；
- 初始、当前、trial 各有完整新 forward、输出、严格 reference enclosure 和 all-path resource 原件；
- 独立 consumer 已接受这些原件，不能仅人工填 true。

该 helper 只消费已准入证据，不自行读归档或验证这些布尔值背后的事实。它返回条件性 sufficient comparison，不授予 launch 或自动写权重。若仅有 F64 点比较，应走不同的 saved-word 报告类型，本 helper 拒绝。

旧 word-real strict 桥只覆盖其固定 policy-only owner 和固定 hard terminal 图。generator 或 encoder 改变后，必须提供新的 terminal/state/law 输入闭包；不能继续沿用旧不变终端的 strict report。

## 5. 预算与 mask 分层

每一 discrete mask 枚举项先证明整个可达图的路径资源 \(C_\ell\le B_\ell\)，同时另核离线 candidate/reverse 总工作。失败已付工作不退回。全 skip 也可能有已付公共准备、actor、读回和 finish 成本。

同一 stratum 内若资源是固定计数，它没有可学习导数，直接作 precheck，不伪造一行连续梯度。若资源真依赖连续参数，则其 slack 梯度可以进入 A，方向和二阶预算一起保护。最多四个额外约束是本小算法容量，不说明实际系统最多四种资源；更多约束需要新版本或经证明的保守合并。

本包未实现 mask producer；已冻结 active-mask 设计里的 inactive 双 carry、active 整块成本、独立价格规则继续适用。固定 gain 影响 raw-flow 幅度不等于省算力；只有实际跳过候选并保存完整计数才是 compute allocation。

## 6. 固定代数资格设计（未执行）

这是可由 root 后续单次调用四模块的纯代数合同，不是新的训练结果。所有样例为作者给定有理数，不读取模型/target。八组语义固定，禁止按失败改矩阵：

| 组 | 输入与独立预期关系 |
|---|---|
| V01 | K 为 5×5 全 1，b=0：重复四质量行，不要求 LICQ；空 face 给范数平方与 g·d 都为 1 |
| V02 | g=(1,0)，A=(-e1,e2,-e2,0)，b=0：最优 d=0，当前切锥停点；不称其它 mask 无改进 |
| V03 | g=(2,1)，A=(e1,-e2,e1,0)，b=0：d=(2,0)，乘子仅第二行 1，g·d=4 |
| V04 | g=e1，A=(e1,-e1,0,0)，b=(1,1,0,0)：z=(1,1,0,0) 满足 zᵀGz=0、zᵀb=2 |
| V05 | 质量首行 sigma=a=0、B=2，正步 (1/16,1/32,1/64)：所有二阶充分门拒绝，不称实际函数必下降 |
| V06 | 质量首行 sigma=-1/16、a=1、B=0，步 (1/8,1/16,1/32)：前两步下界可行，最小步失败；检查非单调缩步逻辑 |
| V07 | 实际 clip 把 (t,t) 变 (0,t)，质量法向 (1,-1)，J 法向 e2：J 线性增益正而质量变 -t，实际位移门拒绝 |
| V08 | 注册/区间语义：global history unknown 可在新协议中保留；同 key launch UNKNOWN 拒绝；F64 点或 lower-only 不得进入实数硬质量门 |

V01–V04 的 Gram 由上列二维/一维向量的精确 dot 定义，输入原件须保存矩阵本身。未来 runner 可用独立有限穷举或直接闭式关系核对，而不是只复述代码 accepted 标志。V04 的无 KKT 与 Farkas 是不同输出。V08 的所有 pin 必须来自实际写入的 synthetic fixture 原件，不伪装真实 model admission。

建议第一资格最多 4 次 QP（均 k=4，合计至多 64 faces）、1 Farkas、1 robust_slopes、2 bounded_steps、1 displacement、2 reference-format case、3 registration case。最多 128 个公共保全项；明确这是一个运行的八组关系，不是八个独立科学实验。无本次实际结果。

## 7. 静态体积和运行条件

公开有理数输入分子/分母各最多 256 bit；内部各最多 4096 bit。一次乘除的瞬态整数最多约 8194 bit，结果立即检查。9×9 最大 Gram 和 8×8 elimination 的工作集有静态维度界；枚举不持有所有 face，只逐个交存储器。

为未来上述小资格提供保守外层设计：
- 单进程，CPU soft 40 / hard 45 秒，math 45 + closing 15 = absolute total 60 秒；
- AS 256 MiB，保全原字上限 24 MiB，最终 ZIP 上限 25 MiB，现场空盘至少 64 MiB；
- 每项完整 JSON 上限 170 KiB，至多 128 项，最多 21.25 MiB；其余请求、source、控制、INDEX 和 ZIP header 留在余量内；
- 分数以 numerator/denominator 十进制字符串保存，拒绝 float；任何超限必须保留实际前缀并非零退出，不截断后冒称 complete。

170 KiB 界是针对上述固定 k=4 的返回结构，不是任意自造输入或未来 full-gradient 张量。outer 仍须逐项实测并拒绝；不得以预期压缩率保证通过。本文**未提供并未执行**最终 normal/存储 runner；root 应按实际 host 独立封它及绝对 deadline，不能将此建议当 runtime 已准入。当前账户/资源状态不授予执行能力。

## 8. 真正 joint 试验的最小剩余条件

在旧两 development 输入上，可先做明确子空间的 generator+controller 试验；仍是曝光开发研究。必须先完成：

1. 五个目标的实际计算图/完整 joint Jacobian，或如实标为 proposal 的近似列；
2. source-frozen 单 owner、固定 metric、有限方向和步长，不按旧评价挑候选；
3. 全新 hard 输出及四模态完整评分、同 J 参考值、真实资源预算；
4. 若声称实数保证，建立 generator-changing 严格区间；若没有，只报告保存字条件接受；
5. 独立 Direct 从同 BEFORE、独立梯度、活动块与收费都固定，不能共享已更新 Joint；
6. 完整负结果、失败、未通过质量地板和 unknown history 一并保留。

没有这些输入，本包应停在几何/条件性验收，不产生虚构真实 regret、保证 gain 或全模型训练 claim。
