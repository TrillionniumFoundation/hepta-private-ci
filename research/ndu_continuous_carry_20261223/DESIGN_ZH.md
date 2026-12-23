# 持续 F64 Hepta 状态的最小反馈接线

当前是 SOURCE_ONLY：三个薄模块和紧凑检查函数只做源码、AST和身份核对；没有候选导入、资格、训练或数据读取。旧物理、科学接口和原结果均未修改。稳定性由本目录单独的 STABILITY_ZH.md 限定实数/固定步长范围，不另造轨迹实验。

## 实际缺口和原核能力

现有 PhaseMedia.initial 在开始调用一次 PhaseInitial；PhaseMedia.advance 委托原MLP，并未继续积分上一完整膜/适应状态。仿射读出本身不是reset：若h恰为上一完整状态的归一化值，实数上CENTER+SCALE*h可恢复全部16坐标。F32往返是另一个精度问题。

原PhaseNetwork支持任意正input_dim、有限非零U0、完整initial，以及全层terminal/input/body VJP。旧bridge/vectorized接口仍通过旧check_body固定U0=0、24活动body坐标。本候选保留原标量run/pullback，固定input_dim=1；N个样本逐条运行，不声称批量加速。SOURCE_BINDINGS.json固定原三源、旧loader和审阅上下文。调用方先核原loader/manifest，再执行原load_reference，保留唯一reference实例和唯一新模块类型。

## 状态与公开驱动

只在任务开始作 z0=c+α reshape(h_encoder)，c=-.2、α=.1、|h_encoder|≤1。随后物理state为不可变字节支撑的F64 [N,2,4,2]，step直接接上一transition.final。F32 readout副本不得回写下一物理state；API拒绝直接F32/错误shape，但无法从人为重造的F64字节认证其来源。

读出ℓ=(vec(z)−c)/α是独立F64副本。冻结head/policy没有hidden≤1硬拒绝；原encoder/advance含tanh，而旧PhaseInitial读出也未必有界。因此这里只说新长期数值范围需实测/合同准入，不虚构旧接口界。可以在未来消费者选择显式有界读出及其VJP，本模块不偷偷添加tanh或裁剪物理状态。

先生成非STOP输出，观察真实公开反馈，再形成：
    φ=[ℓ16,onehot5(action),feedback16,onehot3(remaining_after),mask4]∈R44
    u=tanh(wᵀφ+b), |u|≤1
    z_next=Φ_body^K(z;u).

remaining明确指动作后的预算，与旧advance(...,remaining−1,...)一致。投影44权重和1bias另计，|w|≤1、|b|≤4。u是可学习公开输入压缩，不能称一维充分保留28个公开动作/反馈/预算/mask坐标。无target/context参数也不证明真实调用target-free，反馈来源仍须新tree绑定。

STOP=4由外层终止而不推进；薄接口拒绝STOP。只接受生成动作0..3、remaining0..2和四位mask。合法动作/费用/预算守恒是外层ledger责任。K=0是恒等接口，不能冒充真实收费精修。

物理调度保持原升序sample-and-hold：第一层保持u，第二层保持当前宏步刚更新的下层endpoint x−boundary，每层两次RK4子步；事件内K宏步共享同一u。这不是同时耦合的连续多层ODE。

## 一阶接口

carry_reference.step完整保存initial/final、held_input、四参数块、所有原Trace和工作计数；原Trace包含全部stage/rhs/slopes。pullback接收两层全部16坐标terminal，返回terminal/initial、[K,N,1] input_sequence及时间求和后的held_input。U0[4,1]、bias0[4]、U1[4,4]、bias1[4]合计28，分别返回每样本贡献与共享求和。|U0|,|U1|≤1、|bias|≤4；forward超盒拒绝，不暗中投影。

feedback_step合成：
    z_bar=(D_zΦ)ᵀz_next_bar+(D_zg)ᵀ(D_uΦ)ᵀz_next_bar.
间接项回旧state，不送新encoder。跨事件把后一initial cotangent接前一terminal；共享参数逐事件求和；保持输入u的K项cotangent求和，不能平均。只有连接最初encoder时再乘α，readout对应1/α。

feedback cotangent只是对给定16维连续观测的偏导。可微feedback还须由上游接回decoder；实际argmax/EOS/PCM/codec未自动可微。soft反馈是代理；真实随机decoder须另加score项。本候选没有Torch注册，不能宣称旧入口已端到端训练或BP-free。

## 物理域和资格边界

dt=.1、substeps2、风险权与固定三源不变。state可越过[b,H]；channel按端点常数延拓，状态继续演化，没有first-passage、reset、反射、refractory或年龄队列。理想解析延拓的C1解释不等于实际小差截断/IEEE程序全域经典可微。这是持续fixed-H phase，不是已完成reset-HCSN。

非有限输入/中间值拒绝。有限但极大的数也可能浮点溢出；不声称全有限域浮点稳定。新|u|≤1给第一层drive上界5，旧U0=0是4；固定线性RK4收缩与有界forcing可用于实数状态包络，但不是整体Jacobian收缩、内区保持或梯度良态。固定u可逆性也不能直接推广到u=g(z,o)。完整trace与physics signature前后相符，不能混旧斜率与新epsilon/gamma；信任实际API产生的trace，不做对手工伪造dataclass的安全认证。

真正生成器接线需要持有physical_state/history/output_cache/budget，重新建立公共条件核。F32读出碰撞但F64记忆不同的状态不能不加证明就合并；也不能用私有target/context/sign拆分actor可见状态。每个feedback事件新增phase工作，费用是否计入须明确，不能称免费或沿用旧端到端性能结论。

## 紧凑检查函数（前瞻，尚未执行）

check_carry.run_checks(engine,emit)是普通函数，无新外控框架。固定N=2，无RNG/真实数据/optimizer：
1. K=0恒等与零input/body VJP。
2. 4宏步与2+2跨chunk完整16坐标字节相同，初态、held-input及四块body adjoint一致。
3. 非零U0下初态、input、四body块各一个方向差分。
4. 两反馈事件的旧state间接项非零；初态、两个feedback、w、bias、共享U0各一个方向差分。
5. STOP拒绝且原state不改。

共16个检查、12个方向、48次±h/±h/2 objective，h=2^-18；Richardson=(4D(h/2)−D(h))/3。FD误差门2e-6(1+|解析方向值|)，分段adjoint门2e-12+2e-11 max(|a|,|b|)。这只是执行前固定的有限数值门，不是对新域已通过的声明。所有实际state/stage分支与baseline相同且离分支面正距离。

emit在每个完成的扰动后先保留完整trace，再保留最终比较。全成时65个记录：48点、16检查、summary。数组显式保存dtype/shape/原始words_hex/SHA；不把dataclass直接普通JSON序列化。完整source/原stdout/stderr/首次异常由一次调用方保留，不自动重试或按结果改容差。新Torch/批量速度/真实生成器训练/新typed-law准入均未包含。

调用示意：
    ref=admitted_original_loader.load_reference(reference_root)
    engine=CarryReference(ref)
    z=engine.initial_from_encoder(h_encoder)  # 任务开始一次
    t=feedback_step.step(engine,z,a,actual_feedback,remaining_after,mask,body,w,b)
    z=t.final                               # 完整F64原状态
    adjoint=feedback_step.pullback(t,terminal_all_layers)

当前CE实绩仍是terminal entropic特例；本模块是未来全局recursive NDU的连续微观转移接口，并未完成一般NDU或通用大模型全局最优性。
