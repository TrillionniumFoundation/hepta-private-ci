# 真实共同驱动的动态份额：最小独立实验合同

## 1. 问题、来源和当前状态

问题是：同两个输入、固定 W/head、相同两次 flow/一次 reset 及 cash 预算下，按已发生状态选择共同驱动的份额，能否严格超过最佳每请求静态份额？这是一个新的有限控制资格，不更新 W，不拟合 actor，不写 owner adoption。

科学父接口来自 home-only 四模态 MF `3e1b9d6a1e04d6ee8dcd72ab1a7987330feb2d93f27dd3274de49469cbc13707`；main 比较固定在 `9733f3e4a13727dbd92070086aef744519ab544d`。本合同不是已实现源码或已批准 normal。producer、reader、资源资格和 actual 均未完成。36 项有限极限关系、shared-capture 恢复资格和旧固定四等份来源都不构成本实验 actual。

## 2. 份额进入真实转移的唯一接入口

顺序固定 T,A,I,V，对应 packet 模式 `(0,2,1,3)`。预注册三份额：

\[
a^U=(1/4,1/4,1/4,1/4),\quad a^{TA}=(1/2,1/2,0,0),\quad a^{IV}=(0,0,1/2,1/2).
\]

同一实际 parent 上先求原 actor、四 kernel、四路 `_drive`。对每个共同 16 原子事件 b 和驱动坐标 j，保存如下 binary64 顺序：四个 `product[m]=RN64(a[m]*drive[m,j])`，然后 `s0=RN64(product[T]+product[A])`、`s1=RN64(s0+product[I])`、`held[j]=RN64(s1+product[V])`。禁止重排、fused operation、跳过零乘法或剪裁。U 分支必须逐词等于父 `_mixed`，包括 signed zero。

这个真实 held drive 保持 16 个原 `q.step`，再调用原 `ActiveStep.forward(mask=15)` 更新全部四模态 raw/output。**份额是共同物理增量的暴露系数，不是计算时间配额或模态开关。** TA/IV 的零份额也不跳过 kernel、drive、active、codec；实际费用与调用完整保留。

同一 parent 的四个实际 F64 概率词经原 340-bit 法则得到同一 16 原子律。份额不改变这个本步条件律，但改变末状态及以后重新求出的 kernel。比较不靠“同 seed”命名，而靠固定原子序号、四符号、四概率词、完整权重及各实际 drive 的逐项对应。完整枚举的 RNG 调用数为零；未来在线抽样另行绑定 sampler/randomness。

不得把实际非线性 q.step/actuator/hard codec 的效果偷换为一个局部二次型。本文定理的式 (9) 不用于为这三个真实候选生成“解析最优份额”。可保存 held-drive 的完整交叉矩作诊断，但它不是任意 critic 的 Q/S，更不是 hard 质量导数。

## 3. 输入、parent、时钟、Stop/reset 和费用

固定父代码明确指定的 B-after W、selected 94-head、两份 promoted encoder 输入及原 hard target law；不能默换后来已更新的 ordinary-W owner。每行仅一次 `prepare_root/common_static`。所有候选从同一 current physical/raw/output/cache 出发；不重新 prepare_root 伪造递归。

保持物理时钟 `16*(2-remaining_flows)` 和 actor 原 reference clock `depth/2, remaining(depth)/CAP`；现金字段不替代 reference clock。允许份额规则读取完整已见 parent、progress、cash、remaining flow/reset、已发生历史，不得读未来事件或 target。

现金原式保持：P=1/2000，cap=1/16，root=`static_total[15]-emit`；有 flow 时 decision P；Stop 完整 emit；flow=`refine+4P`、首次 entry P、减少一次 flow；值按 `(G-flow_fee)/(5/4)-entry-decision`；reset 支付 P 和 decision、减少一次 reset、不消耗 flow。reset 的物理状态取同端点同 W 的 origin，raw/output 原样 carry 当前 parent。每个节点仍有 Stop，root 不允许 reset。

规范选中路径收费与离线枚举全部候选的真实 CPU/IO/保全成本分别报告。份额比较多做的工作不能因规范收费未变就说免费，也不能把全枚举成本冒作单一路径已收费用。

## 4. 预注册图和四个比较类

首次 flow 的份额固定 U，作为共同 warm-up；root 仍可 Stop。保持父图限制：首层 16 事件中仅原子 0、15 可继续或 reset，其余 14 个只 Stop；两个继续节点及各自 reset 节点允许 U/TA/IV 三个 flow 选项。最多两次 flow、一次 reset，绝不称完整无限时域或无约束两层图。

| 类别 | warm-up 后的份额限制 | 比较范围 |
|---|---|---|
| Uniform | 全部 U | 固定四等份子图 |
| GlobalStatic | 两请求和所有状态同一份额，3 种 | 最佳有限网格全局静态 |
| PerRequestStatic | 每请求固定一个份额，3²=9 种 | 更强静态对照，主门使用 |
| DynamicGrid | 每个允许节点选择一个份额 | 状态依赖有限类 |

每个类别都完整保留原 Stop/reset 选择，不能只给 DynamicGrid 优化停止规则。图只生成一次；不同类别在同一保存图上求值，不重新执行九遍模型。

DynamicGrid 的选择若使用完整 hard 表，就是离线 oracle 控制资格，不能称 target-free 在线推理。另预注册一个份额诊断规则：对同父实际 kernel 概率词的精确有理数，令 d=(uT+uA)-(uI+uV)，d>0 选 TA，d<0 选 IV，d=0 选 U。无论结果好坏都保留；不能事后换规则。该份额规则不读 target，但若 Stop/reset 仍依赖 hard 表，整体仍不是 target-free 控制器。

真正“动态份额已展示”必须有 witness：同一输入的两条正概率可达历史，在相同 physical depth、cash、remaining flow/reset、entry 状态下，选择不同 flow 份额；保存 parent identity、概率、所选份额、held/output 全词。若没有，报告 `NO_STATE_DEPENDENT_SHARE_WITNESS`，不能把固定策略改名为动态。

## 5. 初始测度、值区间和严格门

每个候选均使用原 ordinary hard codec 与四模态质量 `((sum(qs)/4)+min(qs))/2`，包括当前 Stop 的完整四 payload。所有 joint 候选全部 seal、原 ordinary N2 全 seal 完成后，才进行唯一原 target release。

值盒仍为 K=[-1/16,1]，flow h=1/4、beta=1/2；初始 h=1/2、beta=1/4。flow 上 beta*span(K)=17/32<1，故每个值梯度 q_i 至少 `(15/32)*p_i>0`；初始层至少 `(47/64)*p_i>0`。因此可从子值全部下端/上端分别传播 G 区间。新图必须实际核全部现金和值盒，不从旧实际结果继承通过。

独立保存两类对象：

1. 有限类最优值包络：本节点为 `[max(action lower),max(action upper)]`，后继取该类的最优包络。
2. 具体策略的 own-policy 值：按固定 tie `Stop,FlowU,FlowTA,FlowIV,Reset` 选最大 lower 的合法动作，再由这条已选策略的实际后继计算。

不得把第一类的 upper/lower 拼成一个不存在的执行策略，也不能因 max-lower 选择就声称真 argmax 已分离。

外部两请求的 μ 固定为 (1/2,1/2)。本新控制资格以原初始 G 聚合器对固定 μ 的 `U_mu` 为主指标；每行 V 全存。父本由固定 W embedding 得出的 ν 全程冻结，并另算 `U_parent_nu` 供旧来源比较。**这里明确换成固定请求测度的控制研究，不称原 learned-ν 训练目标原字未变。** μ/ν 均无训练和事后重加权。

主严格门为：选中 dynamic own-policy 的 U_mu.lower 严格大于九个 PerRequestStatic 类 U_mu.upper 的最大值，同时同预算动态 witness 成立。只有两者皆满足才记 `STRICT_DYNAMIC_GRID_GAIN`。区间未分离是 UNKNOWN，不是下降；反向严格分离可记静态更优。9 个候选、上下界、tie 和每行质量全部保存。

原 paid J 独立保留为回归：同一固定 W/head 的原 ordinary current N2 必须复现 B-after 五个值词和 18 份完整输出绑定。它不受新 joint 份额参数控制，故不要求伪造严格 J 改善，也不调用旧 W 接受器。新 U 改善不自动表示四个 H 均改善；逐模态/逐行/费用全部报告。

## 6. 全图计数与调用边界

每行可用 signal parent 共 5 个：root、两个继续节点、两个 reset 节点。每 parent 一次 actor、四个 kernel，三份额复用同一已保存条件律；不得跨 parent/cache/row/clock/identity 复用。

| 项 | 每行上界 | 两行上界 | 依据 |
|---|---:|---:|---|
| flow action context | 13 | 26 | root-U + 4 parents×3 |
| 物理分支 | 208 | 416 | 13×16 |
| reset edge | 2 | 4 | 首层 0/15 |
| 完整节点 | 211 | 422 | root+208+2 |
| q.step | 3,328 | 6,656 | 16/branch |
| active 候选 | 832 | 1,664 | 4/branch |
| joint payload | 844 | 1,688 | 4/node |
| actor | 5 | 10 | 同父一次 |
| kernel | 20 | 40 | 4/parent |

现金不够可依法减少实际数目，但必须保留禁止原因，不得裁图通过。节点 key 包含 portfolio id；不能把不同份额的输出并到同一个 `f<atom>`。

为保持原 current 回归，调用一次未修改的 `ow_endpoint.run(endpoint='current')`：18 N2 节点、256 q.step、72 payload、16 active，8 LINEARIZE+8 VJP；加 HELLO/QUIT 是**一个 worker、18 commands、8 contexts、8 VJP**。这些原 VJP 实返全部保留但不用于更新；joint reverse 与 shared Torch VJP 不运行。

合计上界：**440 节点、6,912 q.step、1,760 payload、1,680 active；唯一 target release、三原 target body 全读；零 W proposal、零 foundation forward。** 价值比较属于新有限递推，不能伪称零数学调用；saved consumer 才是禁止模型/codec/求根重演的保存核验。

U 子图的 83 节点/行应与父算法同输入的原数值链逐词对应。新 profile/key/identity 不同，保存显式映射，不冒用旧 identity。如果没有父科学 actual，不能将该新内部回归写成沿用旧 PASS。

## 7. 类型和最小源码改动

`share_id` 固定为 U/TA/IV；`share` 为四个 dyadic Fraction；`parent` 为完整 current 对象；`signal` 是同 parent 的四个 kernel 实返；atom 为0..15；held_words 为五个 little-endian binary64词。history 同时带 action、share_id、atom/signs，predecessor/origin/carry 仍独立。

| 新模块 | 精确父接口 | 必加关系 |
|---|---|---|
| ds_contract | jw_contract | 三份额、μ、tie、全部枚举和计数 |
| ds_mix | jw_transition._mixed/physics | 四乘三加逐词、原drive/body、held保持16tick |
| ds_generate | jw_generate.generate | 同父signal once、三份额keys、211节点和全carry/reset |
| ds_value | jw_budget.selected_values / jw_law_risk | optimal包络与own-policy分开、9静态组合 |
| ds_endpoint | jw_endpoint / jw_codec / ow_endpoint | dual seal、唯一release、422bundles新ledger、原J回归 |
| ds_witness | jw_current.summary及实际kernel | 同预算份额切换及预注册无target份额诊断 |
| saved/dsr_* | 冻结jwr_joint/tree/risk作参考 | 全typed/source/archive、份额词、图、现金、风险证书 |

不能只改 C.PORTFOLIO。jw_codec.ledger 目前显式最多166bundles，recorder、单行graph、schema、budget actions、saved逻辑也限制旧图。必须逐一建立新精确上限和完整delta，不能删除校验或任意加大帽。

reader 不import/重跑producer、模型、codec、q.step或sqrt。它从全档typed字节、请求/实返/ACK、矩及sqrt端点平方证书独立核；held每步RN64由独立整数实现检查。若某旧reader函数内部重算sqrt，就不能同时声明0sqrt，须换证书消费或另列明确计算合同。

## 8. 当前main的接合边界

main的 JointForward.execute(batch_id,control_action,actions,update_control) 接受离散action元组、最多四模型；NeuralAdapter.execute_admitted没有exposure参数；functional_capture.functional_actions(index)是八轮固定计划。不能向payload追加一个没有实际算子消费的shares字段后就宣布连通。

最短路线是上述已有q400同父驱动入口。以后迁到main真实图像/视频模型，需要明确新adapter对齐何种张量增量、联合噪声、费用quote和原子提交。当前shared-capture只能按已证范围复用owner/恢复机制，不能用3e模型图冒称main具有同一动力学。

本合同仍是离线hard-oracle资格。在线生成还缺target-free critic/Stop/reset控制器、只生成已选分支的driver、实际观测到shares的有限算子和每步预算扣减。HIA编译、加速和在线最优性没有actual。

## 9. 有界资源和失败保全

第6节有组合计数证明，但不能从旧wall或比例保证完成。每行83→211、单端点166→422，最大sidecar、索引和驻留raw/output必须重核；虽然总数低于父三端点552节点/8448qstep/2208payload，单记录和单时刻峰值不能由总数推出。

实现的硬限草案可用父home-only已明示的work14400s、close1800s、absolute16200s、normal16500s、CPU15300/16200s、AS8GiB/normal10GiB、nice15、单CPU。保全仍为evidence48GiB、run metadata2GiB、ZIP52GiB、单件256MiB、900000 evidence files、262144captures的不可退款写前帽；fresh free125GiB和1000016inode门不能以历史样本代填。

这些是建议失败边界，不是充分性证明或可派发normal。需先给全部return/sidecar/索引最大字节式；若完整注册图不能保全，应在派发前正式改资源合同，不能剪枝。准备占用空间后重新观察，按用户云优先核新task-owned资源/来源桥，不将旧ready当已分配。新3e observer后来也因free不足而FAIL；本合同没有把3e路径当前空间称合格。

所有错误保存已fsync完整prefix、attempted/returned/durable计数和未完成清单；source before/after、私有505、输入/model稳定性、native close、文件reservation、ZIP high-water、全CRC/EOF/SHA均不能删。缺source-after、closing error、partial archive不能PASS，source install/metadata也不是科学通过。

## 10. 成果和下一步

必出参数/input pins、全current-parent图与双seal、每atom/share的drive/clock/cash/held/state/output、全payload/质量、四类策略和9静态组合、每行V、U_mu/U_parent_nu、witness、原paid-J五词、实际CPU/IO/native/codec成本及完整archive/独立reader。

结果允许严格动态网格优势、UNKNOWN未分离、严格静态更优/下降证书或真实执行/保全FAIL；witness独立报告。严格优势也只限两输入、注册稀疏图、三份额、固定W/head和原hard目标，不外推连续单纯形、一般请求或训练收敛。

实现次序：先ds_mix、ds_generate、dsr_joint与单行对象字节证明；再ds_value、ds_witness及全部对照；最后dual-seal endpoint和完整outer/reader/资源绑定。当前只完成可审定义与源映射，所有actual为null，不伪称源码已经可执行。
