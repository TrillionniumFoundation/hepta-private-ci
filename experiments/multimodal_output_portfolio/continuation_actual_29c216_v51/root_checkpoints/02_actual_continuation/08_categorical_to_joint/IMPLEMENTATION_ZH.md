# 对当前代码的下一实施出口

## 1. 三条现在不能混称的执行链

|链|现成实现|能成立的范围|仍缺的部分|
|---|---|---|---|
|全枚举 N2 + shared-W 更新|`gc_forward.generate_row`、`gc_objective.evaluate`、`iw_experiment.run`|同一点完整新图、条件伴随提案、完整新硬端点接受；固定的两个输入|动态全域控制最优、encoder 充分性、硬 codec 的通常导数、外部采用|
|max2 单路径生成|`ld_current`、`ld_step.run_once`、`ld_budget`|从当前 full400/raw/output/cache 继续，按真实预算先抽行动/事件，至多两步，仅执行选中分支|该 max2 路径的 NDU 评价/学习与 Bellman 策略证书；真正同时多模态配置|
|多 active raw flow|原 `am_step.ActiveStep.forward/vjp`|固定 mask、同 parent/composed，多个真实 candidate/gain flow 及完整 raw/output/state VJP|共同 physical drift/noise 的联合控制、按 gain 比例的真实算力分配|

以上是逐字源语义；本稿未运行任何一链。源号与完整字节在 `SOURCE_SCOPE.json`。特别是原 `gc_forward.physical_child` 从 `root.state` 和 depth0 出发；不能在第二层直接调用它后宣称从当前状态出发。max2 的 `ld_current.physics_after_event` 才显式使用当前 parent，且有独立来源/时序验证。

## 2. 可复用对象及不可伪造的边界

保留每个当前节点的完整 \((S,R,O,C)\)、输入 packet/embedding 来源、base/actuator/critic/kernel owner 身份、paid 标志、已完成预算和 predecessor ACK。actor/kernel 在抽事件前读取当前状态；不可用抽到的事件或目标调整当步控制。新 transition 的 terminal 必须消费其实际返回的 outputs。

`ActiveStep` 的 mask 可以同时包含多个模态。每个 active 模态执行一个完整 candidate；inactive 的 raw/output 分别是父对象。选中 raw 的反传先组合 raw seed 与经过激活的 output seed，再将所有 candidate feature bars 汇到一次 readout pullback，另加直接 physical state bar。不能把 text 的 R=O 关系与数值模态的独立 raw/output 坐标混淆，也不能让一次已消费 live tape 重复反传。

原 active gain 域是 `[1/64,63/64]`、duration 域 `[3/4,5/4]`。mask 外的 gain 是 `None`，不是可微的零。固定 mask 内的下/上界可直接映射到本包 KKT 的 l/u；改变 mask 要另作离散比较并记整块价。不能把 `gain→0` 当成没有执行 candidate，也不能从一个 gain 乘数推断节省了相同比例的机器资源。

## 3. 最小新联合物理模型的明确选择

以下是新接口规格，不是声称仓中已有同名可调用 API。它没有实际请求，也没有替 root 选定下一次运行。

### J1：共享事件因子的两联合 child

1. 固定当前 P、mask、active gain、一个共同的条件概率 p 与参考增量定义；控制和 p 必须在事件之前完成。
2. 对两个 sign 分别构造一个事先定义的 joint drive，执行一个完整 physical rollout/composed cache。若采用多个原 mode drive 的线性组合，必须逐个保全原 drive 和加权操作；这条新的组合规则与费用属于新 profile。
3. 每个 sign 上调用一次原 multi-active `ActiveStep.forward`，全部 active candidate 使用该 sign 的同一 cache；构造完整四模态 successor/terminal。原公共准备不可重算成免费，也不能遗漏组合驱动和多个 candidate 的实际工作。
4. 两个完整联合 terminal 进入明确同一两原子递归算子。原两原子 C0 可复用的前提包括正确 domain、state-dependent preference、真实 q/p/increment 词、费用位置及新值域/正性门；不能只因也有两个 terminal 就跳过这些前提。当前 `ModalNativeAdapter.forward` 还硬限定 `conditioning.path==()` 和 `action in (1,2,3,4)`，GC 行形状也固定 Stop+八个单模态 child。新 joint mask/第二深度不能伪装成这些旧 action/path；需要独立版本的 conditioning/graph 接线，即使底层两原子数值算术原字复用。
5. 在线只抽一个共同事件，然后执行相应 joint child；离线训练/评价可以枚举两个。两种账分开，不能把离线全枚举成本谎报为一条在线轨迹成本。

J1 的共同事件因子是新建模假设，不等于四个旧 mode kernel 各自的 p。共同噪声也不保证内部配置；若所有 mode 对因子的响应完全一样，固定总投入下风险可能不变。要有内部收益，须检查实际局部 Hamiltonian 的曲率/KKT，而不能仅看同时激活了四个模态。

### J4：四个条件事件因子的联合 law

若各因子条件独立，可明示乘积 law 并枚举最多 16 个 sign 组合；若相关，必须给完整联合 law 或可执行耦合，不可只给四个边缘概率。每个组合必须产生一个共同 physical state/cache 和四 output。

此时一般需要多原子、多维回归或另定义的递归风险算子。当前 Rust/HIA 两原子 d=1 接口不能被四次独立调用后简单相加来冒充联合 C0。即使最终目标是多个输出质量之和，非线性 inverse/风险/费用通常也不允许这样分解。新联合算子及其 VJP 是明确剩余实现，不由本包代造。

## 4. 同点 local allocation 与完整目标验收

每个可行 mask 的完整实际固定成本先扣在声明的位置。然后在该固定面建立一个局部 quadratic：g 是当前 declared Hamiltonian 的线性项，M 是其负二阶曲率或一个明确的近似模型。若来自条件 hard 表伴随，这个来源必须保留；不能改名成真实硬生成梯度。

数学控制预算 `c.r<=B` 只有在新模型真正定义了连续可分资源时才是资源约束。若 r 仍是原 gain，它最多是显式 gain/amplitude 约束；原 whole-candidate CPU/现金成本不随它线性变化。实际计算余额仍由原完整 work/cash 账检查。二者可以同时存在，但不得互相替代。

局部求解器可用已有小规模 QP 或固定面解析式，输出 r/λ/μ/ν。新 `allocation_certificate.certify` 独立精确检查其所声明二次式；不要求信任求解器迭代终止标签。随后仍要按声明的完整 joint transition 产生新图，比较完整实际 J。四 H 取舍完整报告；只有用户另有规范要求，才将具体质量下限加入接受门。

若使用保存 F32/F64 落点，需以实际词表示重新检查 box、预算和 proposal 条件。精确 quadratic 证书不会证明 F64 乘加的全图导数，也不会证明 hard codec 单元稳定。若有严格真实目标包络，可以比较 `J_trial.lower > J_current.upper`；否则只作明确的 implemented-word 端点声明。两者都只覆盖完整绑定的实际端点，不证明全域最优。

## 5. 训练与部署应共享的合同

训练的有限图必须与部署在同一可见信息下使用相同的行动集合、joint transition、条件 law、停止/horizon/reset 次序、预算可行性与收费位置。actor 输出连续 r；事件 sampler 输出外生/条件随机变量。若训练优化 simultaneous r，部署却把 r 当作概率只选一项，二者不是同一动态控制问题。

要把 critic 作为控制依据，至少有两条明确路线：

- 使用完整充分状态或一个经证明/限定误差的 representation，学习该联合控制的 continuation 值，再给同一状态域的误差/策略改进条件。
- 保持有限固定状态测试，只做真实完整端点/有限轨迹比较，并如实限定为局部方法证据，不把该证据代替全域 critic 证明。

固定外部效用可以有 state-dependent ψ，但其观测态含义须固定。shared-W 改变内部表示后，偏好项也可能变化；收益不能自动解释为用户偏好校准成功。本轮 ψ 两切口工作由 runtime 独立负责，本包不复制它或填入未来归因结果。

## 6. 下一实施前必须已有的输入，而非新增治理框架

|必需项|理由|当前状态|
|---|---|---|
|具体 joint drive/noise/预算模型|决定真正 Hamiltonian 和推理分布|原 max2 单模态接口不提供；J1/J4 必须择一明确新定义|
|同 parent 的真实输出生成及 VJP|防止独立图相加或复用旧 raw 冒充联合|多 active raw/gain 部分现成；joint physics/联合 law 部分缺|
|固定外部效用及 fee placement|风险与非现金可加 inverse 决定真实目标|当前 GC 可作为来源，不可自动搬到新时间缩放|
|local g/M 的来源及误差范围|KKT 只认证声明的 quadratic|本包只提供证书检查器；实际系数尚无|
|新 profile 的有限调用/保全上限|多个联合事件显著扩大真实工作|必须由具体 caller 逐调用算出；本稿不虚构总体运行预算|
|完整端点或全域 verification 条件|区分实际可接受改进与全局最优|前者现有框架可复用但要新来源；后者未成立|

最小切入不需要重写 foundation encoder，也不需要先假设最优协方差。它需要先把一个真实同时控制的状态转移定义出来，再对该转移的目标训练和验收。原 max2 单路径、iterative-J 固定图改进、FULL94 输出律各自保留原定义；本稿不将其中任何一个重新命名为已经完成的连续 portfolio。
