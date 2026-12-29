# 独立 query head 与匹配 static head：真实 full400 上的有限训练合同

状态：源码候选，尚未执行新模型图、资格或训练。该片是两个独立 decoder 的可执行研究接口，不声明模型净收益、总体可行性或最优 Merton 策略。

## 1. 固定来源与不能恢复的身份

理论依据固定于 cb5ff0b1f0117fd63820997cd6770bc10015fd6e。完整 Optional 源闭包按 ba1e0b5b843bdb7927d05097bd46d0fd46ab06b7 / a6f58cfcfa6cae7a6663eb0673320ed436f2b0d6927337d4ccb8229fec7859ba 原字保留在 qualified_optional/；它继续验证原 15f4 observation 闭包和 40bb full400、12ac weighted implicit driver。

旧归档是 82b7d14f56a9a3473bc66c3a13d10df6b6539f05c67478b14b68849b5376d29d，21,326,230 bytes。旧 runner 保留了完整物理返回、terminal、反向原件和源码，但没有显式保全全部 847 个输入模型参数字。不能从梯度、输出或 sin 公式宣称逐字恢复旧权重。

本片采用明确的 derived anchor：在新锁定 CPython 3.14.4 / NumPy 2.3.5 环境中，仅首次资格调用一次原冻结初始化公式。八块模型参数共 847 个 F64 字以及 mean、冻结 prior/channel 权重全部立即保存。可见输入从旧 stop terminal 的可见输出区域逐字读取，未知位置置零；完整目标假设从同一原 terminal 的 ScoreSupport 读取，仍只送入离线评分。实际原 static19 的已保存 F64 CE 作为硬参考，不使用近似显示数字、独立读回的尾位或新 bare 值替代。

新物理轨迹和初始 head 与旧保存的 51 个全状态截面及三个 head 逐字比较，记录相同字数和固定对称尺度误差；预先接受数值门是 3e-13，精确不相等独立报告。通过此门也不证明 unavailable 847 原参数相等。若门失败，不调阈值、不重试。新裸分支必须实际重算 CE；如果低于旧硬参考，必须报告它初始不可行，不能因有一个名叫 baseline 的动作而宣称可行。

首次资格密封后，训练只读该 ANCHOR.npz、完整资格清单和同源/同环境成功身份，不再次调用初始化公式。原 BareBaseline19 的代码、原结果、旧锚和旧动作合同均不改；新 derived bare branch 也从不训练。若新菜单全不满足旧硬参考，结果是 no_feasible_candidate，不偷偷返回不合格的裸分支。

## 2. 参数与真实动力学

原 anchor 八块：body76、adapter48、encoder320+5、driver5、belief-driver15、原 head336+42，共847字。新 query head 和新 static head 各为 W∈R^(8×42)、b∈R^42，共378字，互相独立；初始化均从新 anchor 的原 head 完整复制。原 847 字、prior/channel、normalizer、价格、评分规则始终不进入 optimizer。

生成器复用真实 HCSNQ001：8 cells，每个有 boundary、40 active、8 refractory age、escape；400 个存储坐标受8条质量和约束。parent16 从真实 ResetDeposit 初态执行。查询通过同一 parent 的历史15特征生成 K，以同一隐藏目标假设形成二值事件概率与 Bayes 后验，再由后验驱动两个真实 child16。新 head 仅将对应8个归一化 boundary 投影为10个 token logits 和32个缺失像素 logits。

K 的参数和物理参数对本片优化变量恒定，不等于一般 state→K 导数为零。本片中 head 位于所有 carry、K、posterior、held-input 之后，且不反馈到 child。因此对这378个参数，所有物理 feature、K、posterior 的 Jacobian 确为零。缓存这些物理量是该固定依赖图的精确重用，不是把状态梯度删去作为近似。本片不推广到 encoder/body/channel 或中间输出反馈可训练的情形。此前完整400反向仍在继承源码内，但本片不会为一个精确零的 head→state 路径伪造 reverse 调用。

生成接口没有 ScoreSupport、realized Y、label 或目标图像参数。离线 scorer 才接收联合目标假设。目标扰动资格允许评分改变，但不得产生新的 encoder、K、head 或 carry 调用。

## 3. 完整评分与两种目标

令 r_ie 是 context i、观察事件 e 后的固定8维 feature，新输出为 o_ie=r_ie W+b。Token 保留全部十类 categorical law；缺失像素用 sigmoid，已见区域复制输入。评分仍是原连续像素、完整 token 期望合同，不是 argmax、PNG 量化或 straight-through。

记 T_ie 为已对同一目标假设和 token 联合律完整积分的 terminal CE。静态头只用 parent feature：
V_Si=T_Si−19·price。
Static 是吸收停止，不经过 dummy cubic。

查询 NDU 必须保持非平移不变 driver 的费用时点：
v_ie=T_ie−18·price，
V_Qi=H(v_i0,v_i1;p_i,c_i)−19·price。
其中未来18=child16+head2，当前19=encoder1+parent16+controller1+query1。把全部37费用挪到 H 外是另一个函数，本片不这样做。

外部 CE 则独立按完整事件×target×token 的净奖励矩计算，查询每条实际路径 work37，静态work19。统一 η=4、price=0.0005；均匀两context总体矩，不平均条件 CE：
C_Q=−η^-1 log[(1/2)Σ_i Σ_e p_ie exp(−η T_ie)]−37·price。
NDU 的总体聚合为 U_Q=−η^-1 log[(1/2)Σ_i exp(−η V_Qi)]。这沿用已声明的有限 root CE 聚合，不宣称一般连续 NDU 唯一需要这种聚合。

外部梯度为
dC_Q=Σ_i a_i Σ_e w_ie dT_ie，
a 为完整 context tilted mass，w_ie∝p_ie exp(−ηT_ie)。

真实 NDU 梯度为
dU_Q=Σ_i b_i Σ_e H_(v_e)(v_i,p_i,c_i)dT_ie。
H_(v_e) 由原 implicit solver 的实际 pullback 取得，不用 event probability 或归一化 child credit 替代。Terminal pullback 同时保留 categorical 概率项和连续图像项。最后
bar W=Σ_ie r_ie^T bar o_ie，bar b=Σ_ie bar o_ie。
每个 local terminal/implicit 返回及最终 head projection 返回都通过旧15f4修复后的 reserve→compute→完整原件 fsync/readback 链保全。

## 4. g=0 与独立分支训练

资格额外检查一个明确的数学常数彩票：
M(g,θ)=(1−g)M_bare+g M_Q(θ)，g∈[0,1]。
它不冒充实际免费 learned gate。这里 g 对整个 cohort 是一个外部固定标量，且 bare 为固定的新 derived bare。其 head 导数是 query tilted action credit 乘 standalone query 梯度；g=0 时精确为零，而 query counterfactual 梯度可以非零。资格对外部 CE 和 NDU 两种聚合都检查这一点，并在 g=1/4 用同一批已保存 FD 重用比较，不增加 forward。

此恒等式与旧硬参考是两个问题。若新 bare CE 本身低于旧硬参考，则 g=0 在该新运行上并非可行。没有用名称、复制头或数值接近把这一差异抹掉。

Counterfactual 训练直接优化付费的 query branch，不把其梯度再乘部署 g；否则关闭 gate 会饿死 decoder 的一阶信号。该训练额外计算始终计入训练账本，不能作为部署免费工作。提升 query 分支也不保证会击败 matched static 学习对照。

## 5. 固定两阶段算法与对照

两臂独立训练，同一初始化、相同378参数规模、相同16次迭代、相同3个候选步长(1/2,1/4,1/8)、相同投影盒 W∈[-1,1]、b∈[-2,2]。每次先计算一个完整梯度，方向 d=grad/max(1,||grad||_2)，三个 projected trials 全部真实执行和保全；不因第一个较好而跳过其余试探。拒绝不退计算成本。

每次以当前实际 C 与旧原件的硬参考 C_B 比较：
- 若 C<C_B，进入 restore_external_ce，仅最大化完整外部 CE，接受严格提高超过1e-12的候选；NDU下降也可以接受，必须标为可行性恢复。
- 若 C≥C_B，进入 ndu_feasible，使用真实 NDU 梯度；候选先满足 C_trial≥C_B，再要求 NDU 严格提高超过1e-12。
- 同分按固定候选index，均失败则保留全部原 head 字，不中止预算；下一迭代仍照合同执行。

这不是全局可行性或最优性算法。16次有限试探可能一直不可行、零更新或停在局部点。严格比较是该固定 F64 evaluator 的经验接受规则，不是实数区间证明。若 query 从未进入 NDU 阶段，只能报告 CE 恢复训练；不能称完成了 NDU 优化。

最后固定五项菜单：derived bare19、query initial37、query trained37、static initial19、static trained19。全部报告；以同一旧硬参考先筛 CE，再按 NDU/index 选择一次。训练 static 头是独立候选，永远不改硬参考。若没有可行候选，selection=None。对这两个已经暴露且影响设计的 development context 的选择不是独立验证或泛化证据。

## 6. 收费与实际调用

单路径静态19；查询37。新 counterfactual query cache 在 head 之前真实执行 encoder1、controller1、K1、parent16及两child32，51单位/context；两个 head 再加4，完整查询枚举55。Static cache17，head2。训练缓存只省去本来与 head 无关的重复物理执行；没有从部署37/19中扣掉这些单位。

首资格准备两个 cache，实际64个批量 q.step，批量2即128 tick-examples。后续37次 decoder evaluation 共55个 head call；scoring-only 一次不重做 head/carry。抽象 forward总工作356单位。另列 terminal57、implicit38、terminal_reverse14、implicit_reverse2、head_reverse9；不把这些额外实际CPU说成免费。

训练重新从同一密封锚建立两个cache，64个批量 q.step。每臂初始1次评价+16×3试探=49次；另实际 bare1次，共99次decoder评价、148个 head与terminal、98个implicit、48个terminal_reverse、32个head_reverse。Query 进入 NDU 的迭代数k决定额外2k个implicit_reverse。抽象实际forward总工作728单位；所有拒绝包含在内。两臂计算图不同，匹配参数和优化预算不等于硬件时间相同。

Ledger 中列明的 scorer、反向等算子有各自实际调用计数；哈希、Bayes、缓存校验、存储和原件读取的额外开销包含在总墙钟和原件字节中，没有声称逐项独立计时或独立 counter。以上价格是声明的抽象合同，不是瓦特、GPU时间或商业成本结论。完整科学片不实现新的 lazy single-event部署器；37是同一物理合同的单路径计费，当前训练/资格执行明确是反事实枚举，不将55算作已执行37。

## 7. 首次资格、资源与限制

固定4个 head方向、两步长2e-5/1e-5、两目标、两臂：32 FD比较。g=1/4追加16个重用FD比较；5遗漏各8见证，共40项，要求至少一项坏残差大于max(10×对应好误差,1e-10)。遗漏是 token law、图像项、query implicit child derivative；不能只证明梯度不同而不与FD对照。

另有18个前算子拒绝、6个纯两阶段选择反例、真实 static 无query账本、完整240个基准/initial原子、头复制/互不污染、target-only-score、原轨迹/输出的41,052坐标比较。资格0 optimizer更新。所有模型调用固定；保存返回后再验收。

仍用64MiB科学前缀、单文件4MiB、完整archive32MiB，CPU85/90秒、AS2GiB、单CPU、child90秒、outer入场/等待deadline120秒；外部h上限150秒。父I/O和调度不是硬实时中断。首次失败保留原始source、日志、operator返回与完整prefix，不自动重试，不调阈值。若科学通过但完整archive超过cap，整体保全仍失败，不能缩包冒充成功。

本片没有读取517确认集，没有新自然四模态数据，没有大模型权重训练、全局NDU解、真实传感器校准、生产权限或HIA调用。它闭合的预期范围是：真实 full400 物理图上的独占 decoder 参数、完整双目标 head VJP、固定基线与匹配学习对照，以及可审的有限训练/失败合同。是否产生任何净收益必须等固定首资格和后续获授权的训练实际完成。

## 8. 首执行前保全修订 v2

v1 的5c520b9d科学清单、1974197b执行器和完整源ZIP65ee701e保留，均未执行。v2仅修改自写I/O/最终保全、资源读回和上述记账措辞，数学、参数、阈值、次数、候选顺序与继承48源不变。

新增两个原字相同的 checked_io.py，分别随科学源和执行器清单绑定：对完整bytes循环os.write直至写全，零进展或非法返回报错，再fsync和逐字读回。自写JSON先一次完整编码，再走同路径；源码副本、旧原件窄复制和新锚快照同样使用它。继承15f4算子返回保全不改，也不把新增接口资格宣称为已经执行。

outer的EXECUTION、完整prefix归档、最终receipt分别尝试。某个元数据写失败不跳过后续可行保全；ZIP内部manifest写失败也仍尝试保留已有前缀。各错误尽力写stderr并写入后续回执，任何finalization错误使最终进程失败。Child close、PROCESS和FILE_MANIFEST同样独立尝试。外层原始stdout/stderr与进程终态是必要证据：一次失败的receipt写可能留下完整或部分候选文本，不能仅凭其中的passed字段忽略权威非零exit。不可用文件系统或硬杀仍可能阻断持久化，不宣称无条件成功。

Child实际setrlimit后逐项getrlimit，ADMISSION分别保存requested_limits和actual_limits，再检查一致；affinity仍读回。此修订不改变任何请求资源上限。
