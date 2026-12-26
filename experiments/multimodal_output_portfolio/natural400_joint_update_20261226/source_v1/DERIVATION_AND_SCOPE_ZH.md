# Natural400：一轮实际权重提案与完整硬门闭环

## 1. 原件、范围和参数

初值只能从已成功的 47 组资格 C 段恢复。恢复器的三个 helper 沿用 stage343 原字；natural400_frozen_c 仅修复已实际失败的 snapshot 后缀碰撞，改为原完整名称语法 fullmatch，唯一性条件不变；普通哈希/只读 validator 恢复 17 块 825327 个 F64 参数及冻结 innovation kernel 的 32 词。没有重新运行 sine 初始化器，没有恢复并不存在的 Adam 状态。历史静态 B 取原 train N8 的实际 CE 返回字，而不是文档显示数或旧 full885/Gram 数值。

旧 fullchain v2 的整体 FAILED 永久保留。新训练准入同时要求其独立只读数值审计的实际 RESULT、独立 finalizer4 的实际 RESULT，以及 47 原件完整成功门。数值审计不等于重跑或修好旧外层。恢复器新核 source/executor/science 和选定 outer 文件；完整旧 ZIP 的 CRC/SHA 检查继承固定 root 原回执，不冒称本程序新遍历整包。

参数分为 input 12409、四 head 812736、body/control 182。input/head 原 box 为 ±4，control 原 box 为 ±16。原 400 维状态、C0、hard codec、收费和来源域均不变。内部 innovation law 是目标无关的公开状态生成分支，不是真实隐藏目标后验。8 train 与 8 已暴露 eval 构成有限开发输入，不提供样本外保证。

## 2. 为什么四个 N2 的根不能算术平均

令第 b 个二行批次中当前目标的逐行值为 u_bi，η=4。局部根
u_b=−η⁻¹ log((exp(−ηu_b0)+exp(−ηu_b1))/2)。
全 8 行根为
U=−η⁻¹ log((Σ_b exp(−ηu_b))/4)。
这与对八行直接使用均匀权重的 CE 在实算术中相等。外层导数
ω_b=exp(−ηu_b)/Σ_j exp(−ηu_j)，因此全梯度是 Σ_b ω_b ∂u_b。

代码分别汇总 recursive NDU 根与 external CE 根，并保留各自的批次值、tilt 和 objective identity。提案的 ω 与局部 cotangent 必须来自同一份 proposal objective。不能用实际 hard 根的权重去乘 proposal bars。新纯资格以固定八个标量检查这个值和链式权重恒等式，工程容差 1e−13；它不是参数梯度资格或 IEEE 区间证明。

原 C 是 N8。训练前额外付费执行初值 N8 static 和四 N2 static，逐原字保存 input 输出、完整四 state、readout16、四 head；原件→N8 与 N8→N2 按固定 1e−10 + 1e−10 relative 比较。32+32 个实际 payload 必须逐字相等，gross Fraction 必须精确相等，CE/NDU 根差 ≤1e−12。bitwise 标志另报，不以容差通过冒充相同字。这个门只认证 θ_B，不外推任意更新参数。

## 3. 明确有偏的提案向量

只有 incumbent dynamic 的四棵完整 N2 树用于提案。每个原 train row、每个模态生成一块固定 PCG64 高斯噪声，K=1；同 row 的 21 个节点共享该噪声，正负使用同一字。噪声仅覆盖实际缺失且被 hard codec 消费的坐标，四尺度为 (1/8,1/2,1/2,1/2)。一次固定种子，禁止重采样。

168 个 pair、336 个目标无关实际 compose 返回全部保全以后，才对这些返回评分。条件目标 law 是原 row 的 singleton Fraction(1)，不是从 encoder 推断的分布。完整保留两符号的原 hard 评分、gross 均值、external exponential moment 以及 score bars。

固定 ε 的 hard 输出不作路径差分。Gaussian score-bar 不是该固定样本标量的路径导数。经非线性 C0、CE、随机 outer tilt 形成的 ĝ 一般有偏，也不必是任何已保存有限样本标量的精确梯度。代码与结果不得称其无偏或保证真实平滑目标上升。

每个批次的 objective bars 经既资格的完整物理 VJP：head、actor logits、innovation p、C0 local full-state credit、20 条 carry 边、唯一 initial，最终回到 input；held x 的各 tick credit 完整求和。全八行汇总以后，17 块分别令 d_j=ĝ_j/max(1,||ĝ_j||₂)。恒等式 ĝ·d=Σ||ĝ_j||²/max(1,||ĝ_j||₂)≥0 只针对返回估计向量。只有另行证明 ĝ 是真实梯度时才可作对应局部上升解释。本合同不作该证明。

## 4. 真实试步与风险门

学习率 1/16，alpha 固定为 1/2、1/4、1/8。每次从同一个初值沿同一完整方向提出参数，投影回原 box，保留投影前有限检查、clipped/changed word 计数和完整 NPZ。三个试步全部真实评估；不会因为第一个过门而省略其余工作。

每个候选都真实生成全八行 dynamic 与同一完整 owner 的 static。两个模式都完整输出并保全后才评分。四 N2 的 hard CE/NDU 分别汇总，使用相同收费/law/η，未将 LS surrogate 或 score估计用作接受值。

历史 B 固定。若对应模式的 incumbent 低于 B，Phase I 要求其 hard CE 严格增加且至少 2⁻²⁴；仍未达到 B 的改善可以推进训练检查点，但不能作为合格部署。若 incumbent 已达到 B，Phase II 要求绝对 CE≥B、hard NDU 严格增加且至少 2⁻²⁴，并要求 CE 不下降。所有比较把已返回 F64 词转成精确 Fraction 点作比较；这不是 underlying real enclosure。

先在 dynamic 过门试步中按当前 phase 的 CE/NDU 选最大，精确平局取较早试步。没有 dynamic 过门才在 static 过门试步按 NDU 选；两者都没有则保留原权重。此规则最多产生一个训练检查点更新。

## 5. 训练检查点与部署选择

九行原表永久保存：历史 B、incumbent static/dynamic、三个试步各自 static/dynamic。确定训练-final generator 后，部署候选限定为历史 B、incumbent 两模式、该 final generator 两模式。每行同时满足自身接受规则和历史 CE 门；选返回 NDU 最大者，平局按表原顺序。这样保留同一最终完整 head/body/input 的 static，不把旧头替代为“匹配 static”。

其他试步虽已测量并完整保存，不进入本合同的 final-generator 部署菜单。本轮不宣称在九行中全局最优，也不宣称做了独立匹配训练的静态对照。训练检查点可以是仍低于 B 的 Phase I 改善；此时部署可以回退历史 B。两份 NPZ 和身份分开，不把部署回退说成参数没有变化。

choice 的完整返回帧与 CHOICE_BEFORE_EVAL.json 必须落盘后才展开 eval C snapshot、读取 eval bank/targets。eval 只计算已选部署 owner 的 static/dynamic，加 θ_B 的新 N8 static 以合法通过原 Bank 目标门并复核原 eval B。若训练检查点与部署 owner 不同，该训练检查点的新 eval 未运行并明确标记。eval 不回流方向、试步或选择。

## 6. 全部实际工作与停止

计划完成时：train 33 棵、eval 9 棵，合计 20 dynamic N2、20 static N2、2 static N8；400 rollout、6400 batched tick、12800 example tick。4 完整 VJP/80 rollout reverse/4 initial。实际 unperturbed emission 896，加 proposal 336，compose1232、serialize4928、decode9984、score_leaf1232。C0 forward240批/480行；若 Phase II 则 C0 reverse40批/80行，Phase I 为0。这些是预注册数量，不替代未来 actual counter。

静态路径费15；动态16/34/52，floor训练部署均1/16，单位价1/2000，setup/copy沿原模块。离线展开整树所付的全部物理、codec、评分和拒绝费用另计，不当作只执行所选路径的硬件成本。没有 lazy 或 native 加速宣称。

1200秒工作上限覆盖导入、新纯门、实际恢复、所有模型、原件保全和读回。child/outer 另有原硬上限。源码不延时、不自重试；首次算术、兼容、身份、保存、预算异常均停止此版本，保留已完成 prefix、原失败与实际计数。完整 returned capture先保全才作后续断言；聚合清单引用已保存的真实返回，不再次序列化四棵整树。最终完整 index 使用已通过四组资格的一行 str(call_id) 修复，不能把旧失败改为成功。

新训练行政 capture 上限为65536。原32768小于固定28569次call产生的至少50738个请求/返回capture，尚未计算回调；因此本新profile仅将n4_return_pack的该常量改为65536，原四个其余共享模块、原字格式、3GiB raw、64MiB frame、200000 frame数、1200秒工作界均不变。旧格式资格与旧原件不改写；此项不增加任何模型/试步，也不将旧存储资格称作新界的运行证明。
