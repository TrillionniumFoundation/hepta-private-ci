# NDU 多模态输出组合：研究、实现与实际验证状态

## 方向与当前实现

目标可以写成 encoder 初始化生成状态、共享多模态受控 forward、递归 NDU 联合效用和动态资源约束。现有研究小模型已经先产生文字、图像、音频、视频四份输出，再选择最多两次模态修订；每个终端仍保留完整四输出。已有联合质量为 sum(q)/8+min(q)/2，并按原合同扣终端费用。

当前输入 bank 含预编码 embedding 和 mask。adapter/fullθ 的已有工作不等于基础原始 encoder 已端到端训练。产品会话、canonical JSON encoder、agent 调度和 rollout 恢复也分别有自己的真实功能，尚不能替代数值状态、NDU 或权重冷加载。具体消费链见 joint_output_control/JOINT_OUTPUT_CONTROL_ZH.md、GOAL_INTEGRATION_ZH.md 及 B47—B49 的接口审阅。

## 最新实际结果：F32 前向 / F64 伴随

新科学作业 1a2982e7dd8-d253-3311 正常 exit0，完整固定菜单通过；实际用时53.716055 CPU秒、65.2482834961 wall秒，峰值RSS431779840字节。运行在真实1GiB、swap0、单CPU、nice15载体，原180CPU/240wall工作门及188CPU/250wall出版门保持。

| 检查 | 原F32完整运行 | 新F64连续一阶模型 |
| --- | ---: | ---: |
| 固定方向比较 | 203/216，13失败 | 216/216 |
| raw-actor坐标比较 | 960/960 | 960/960 |
| 原值比较 | 24/24 | 24/24 |
| 完整参数VJP | 96次F32，16块 | 96次F64，16块 |
| checkpoint与原质量门 | half，79/96 | 同一half，79/96 |
| 训练臂、新checkpoint | 0、0 | 0、0 |

新实现保留原F32参数、前向运算和舍入，实际 autograd.grad 对全部827123坐标的16块F64 chart执行反向。独立saved-forward JVP源文件逐字不变，原误差门2^-32+2^-10·max(|native|,|reference|)未改。策略导数在全部活跃概率消费均经过p/sum(p)的条件下使用等价的成对F64中心化公式。

生产者完整读取16个FORWARD.bin，共58365696字节，与原manifest和原独立接收逐件SHA/bytes比较通过。ROOT已完整接收8份FUNCTIONAL JSON，共2331911字节，逐项重算216与960项误差及原阈值，全部一致；最坏方向误差/原阈值约2.97429e-7。独立接收器v3作业1a29848ab1f-d253-33f5已正常exit0：251次完整文件读取99878776字节，16个容器58365696字节全部接收，3392片段与14580704个有限词核验，1216个head和288个state/policy绑定通过。216/960/24原门、480个整数RNE导出及72个policy_b差投影链接全部通过，CPU3.427154秒、wall7.3732490661秒、RSS61005824字节。ROOT完整接收RESULT/manifest/原生exit及witness并核SHA；RESULT为a876c1aba8fb3a95ab080331bcc183f6196f40c9。其余15个完整梯度数组仍未保存，相关SHA及channel/alias摘要不冒称独立重算全VJP。

这是固定点上明确的一阶连续模型，不是硬F32、Q32、Hamilton或codec舍入的普通导数。旧作业1a297eca272-d253-307b的13项失败原件保留，当前θF仍为空。实际源、具体INPUT、peer、终态、完整JSON见 joint_ndu_bundle_f64_adjoint_v2 和 joint_ndu_bundle_f64_adjoint_peer_v2；独立接收实际证据见 joint_f64_adjoint_receiver_v3。

接收器v2作业1a29843e8c7-d253-33d2已确定exit1：顶层canonical节点列表覆盖同名JSON函数，影响后续context和最终报告出版。ROOT及旧静态peer均未事先检出此缺陷，旧原件与结论保留。v3仅更改三处列表名为canonical_ids，使用新目录/输入pin；原菜单、容差和资源上限不变。修复后独立接收通过不能回写旧失败为通过。

## 原质量可行性进度

新的 joint-F64 Phase I 已完成四份生产者全源码、数学与载体独立审阅，24件作者payload与4件peer payload均已ROOT正常全文接收。新实验从同一d082半步锚产生48条完整F64质量VJP（317615232字节）、全部2304项新矩阵，求一次LP，固定先冻结λ=1、1/2、1/4三个完整F32 checkpoint，再运行24棵实际生成树与288个原质量位置。四保护块原字、原677d球心和1/8总半径、原96κ、H/S筛选和排序保持。两个proxy flag不替代真实质量门。作业1a298780242-d253-35bf已正常exit0，134个产物399825181字节，实际104.960677 CPU秒、118.5005065 wall秒、父进程峰值RSS533450752字节。三个点原κ分别81/96、80/96、79/96；完整步最大缺口变坏，原固定H/S排序仍选半步。新半步H=1.8722181397144548e-8、S=2.0730075509569484e-7，相对原半步分别下降49.831%和50.233%；原θ0距离0.0038657657878642775，96项baseline非退诊断全部通过，剩音频14项、视频2项。它明确跨越旧算法cell，但全cohort公共分区保持，不能写成仍在旧局部cell内。

独立冷验1a29881890b-d253-364a随后正常exit0：三个checkpoint共2481369个F32词重新核验原点精确半径与四保护块，24棵树、1824媒体发射/解码及完整三law/三profile assessment、结构、端点与选择记录逐字相等。冷验234次完整文件读取199626913字节，44产物31146091字节，CPU50.754826秒、wall52.3793023秒、RSS388087808字节。ROOT完整接收三个endpoint并以整数有理算术重算288行κ/质量/q0/margin/deficit、全部H/S、原筛选与固定排序；接受5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22为下一轮部分恢复锚，θF仍为null。ROOT接受件d54a1cd95d4458ca5a66766aa799078bcdf5d7fb保留了冷验与ROOT算术的不同范围，不声称ROOT下载并重新推导全部原始梯度或独立数学算法证明。代码与具体合同见full_theta_joint_f64_phase1_v1，完整peer及载体增量见full_theta_joint_f64_phase1_independent_peer_v1。

第一次新载体1a29872bd8a-d253-357f已确定exit1，失败发生在科学入口前。独立普通载体诊断1a298738196-d253-3586确认systemd不支持动态设置RuntimeMaxUSec，swap前后均未改变。第二载体仅设置自身新unit的swap0，将HeptaRuntime外层超时从270收紧为255秒，实际回读1GiB/单核/CPU5/nice15后执行同一科学源码与INPUT；原180CPU/240wall工作、189CPU/250wall出版及189/190CPU硬限不变。没有改写旧失败或UNKNOWN。

第一轮anchored真实工作及独立接收已提交a7c25cfad3b54455f647796e150b49c6ca11cad8：

| 端点 | 原κ通过 | 最大正缺口H | 正缺口和S |
| --- | ---: | ---: | ---: |
| 历史锚 | 79/96 | 3.42868099484e-7 | 1.64569927715e-6 |
| 完整步 | 86/96 | 2.37253832692e-7 | 6.28775854739e-7 |
| 已选半步 | 79/96 | 3.73182635698e-8 | 4.16542687325e-7 |
| 四分之一步 | 79/96 | 2.02916531227e-7 | 1.11642617390e-6 |

原固定选择规则先比较H、S，再比较原θ0距离与固定顺序。已选半步使H减少89.12%、S减少74.69%，但仍有音频14项、视频3项未过；这些是固定字节/样本质量约束的残差，语义大模型收益仍需另外测量。原96κ、四保护块、原θ0总半径、文本等式和生成域保留。

原κ来源和θ0可行性结构已审阅，见 original_kappa_theta0_feasibility_structure_v1。原θ0不是所有当前连续/fine质量条件的共同可行点。取得同一θF之前，均值/NDU/资源三臂训练不能被标为公平完成。静态v2接口已有72VJP、2448收缩、3次目标LP、9个实际候选及全部冷加载合同，见 full_theta_global_ndu_training_interface_v2；尚无该三臂实际训练结果。

## 数学闭合到哪一层

固定概率、固定公共分区、固定有限图和共同非负域时，已证明量化前递归NDU关于终端质量凹；联合mean/min质量的超梯度、真实方向导数、可分凹质量响应的资源KKT和Q32误差传播均已分开说明。动作取max、改变概率律或共享θ不自动继承这些凹性结论。

连续控制推导采用随h变化的F_h、共同合法域、条件创新矩和统一余项，局部生成元为：
V_t+L^aV−α||σᵀ∇V||²−βV−γV³。
STOP障碍、累计费用状态、有限跳跃项、量化尺度与条件下的指数变换比较原理已有证明。固定当前9/8与1/64不能直接当作h→0族；完整离散过程收敛及共享θ全局最优仍需另外建立。

本轮新增并完成ROOT全文复核的 signed-domain/infinite-Bellman 证明见 ndu_signed_domain_infinite_bellman_v1：
- I=[m,M]、m≤0≤M、D=M−m时，给出CE=E[X]−αVar(X)的全律精确下界与F(I)端点不变条件。
- 全律单调条件为2αD≤1；共同合法菜单和续值构造、a_*>1时，Bellman续值收缩率为1/a_*。
- 当前profile的续值率是8/9，换概率律的TV常数10/9不是该收缩率。
- 唯一固定点与合法策略达到它的条件分开；共享θ和原质量门仍约束可实现性。
- 负域一般不保原凹性，现金平移不自动穿过隐式映射；终端费不能任意改成逐层重复扣费。
- 当前a=9/8时，右端/续值输入误差与根输出误差的无限迭代统一放大系数分别为8和9。实际浮点和量化仍需同域及各自误差界。

有限指标探针识别条件律与动作随机化命题也已复核。可控动作随机化在合法纯动作可选时额外支付动作间均值方差；物理四输出的联合生成和资源分配仍是另一层控制。当前概率floor不允许任意确定STOP，不能直接套无约束纯动作结论。

## 普通工程修复与原门

F44五路径修复把既有初始化持久化guard沿真实create/resume、Session::new的await边界转移。六个LocalThreadStore与三个Core回归检验正常完成、取消和清理责任。原thread-store测试234/234通过，三个新增Core回归在原整集也通过。原Core整集另有172失败和1超时，完整保留。

F46修复两条普通行为：新会话导入取得writer后的错误/取消清理责任；Git diff按URI自身语法处理路径分隔符并对header正确引用。九个最终实际后像均已通过原fmt与scoped Clippy；新增测试适配器误选inherent方法的早期编译失败也保留，随后显式trait调用修正已通过相同门。

已按项目原有helper获得锁定V8的配对archive/binding并核SHA；6个原构建步骤正常产生7个所需程序。默认上游资产404的早期失败未删除。原core+app-server测试作业1a29828805a-d253-32df在编译期结束为exit143，systemd原journal明确记录oom-kill；没有整集通过结果。后继1a298388136-d253-3378仅将Cargo构建并发从4降为1，保持4个测试线程、原超时、原retry/skip和12GiB上限，现已正常确定exit100：5168项中5164通过、1失败、3超时，另有原12项skip，测试阶段1480.676秒。五个新增导入生命周期测试全部通过；完整759342字节stderr、原生exit/witness/准入均已接收。另一次仅对3个超时项目的串行诊断1a298598f1e-d253-347d仍全部超时，正常exit100；保留原60秒/重试配置，未因失败改标通过。core要求的workspace整门仍待闭合。详见f44_f46_native_gate_recovery_v1及f44_f46_original_serial_timeouts_v1。

B47确认readonly evidence store首次打开失败被OnceCell永久缓存；F47修复改为只缓存成功打开，并新增同实例首次缺失、正常owner创建、后续恢复回归。与原门两项fixture修复合并后，14个实际源码路径已完成just fmt及core/app-server原Clippy，作业1a298672248-d253-3516正常exit0，原9路径字节全部保持。字面绝对拒绝路径fixture采用现有FileSystemPath::Path类型；权限规则与断言不变。3个聚合超时测试保留全部5+64+64个原输入与断言，使用已有test-case逐例调度；133次用例评估数保持，原单项60秒与retry/skip保持，但聚合调度和总时间预算发生明确变化，不能说旧3项原门已通过。新14源仍待native测试。详见f47_original_gate_repairs_actual_v1。

B49新增普通功能缺口F49-01（AgentRunner交付线程至首次提交之间的清理责任）与F49-02（goal终态与accounting/metrics/事件的共同目标版本）。F49-02的8目标已ROOT全文审阅并实际应用到同一隔离工作树，共22路径；原fmt及state/goal Clippy已正常exit0，1a29873f74c-d253-358c，实际22路径全部回读，原14路径字节保持；新测试仅一处冗余clone经Clippy移除，其余格式变化已核对。它统一goal-state→accounting锁顺序，保持同一目标ID贯穿计费、SQL RETURNING、回复及事件，并让旧计费回执只影响自己拥有的目标。25件静态payload完整接收；独立peer的7件payload71870字节亦已完整接收，报告全文复核，未见阻断本批8目标的静态问题；native测试仍待。delayed apply_external_goal_set顺序、同ID修订CAS、Unchanged idle回执归属和DB/事件取消原子性仍未闭合。F49-01最小生命周期修复及三项普通回归已完整静态交付，31件payload1040591字节全部ROOT接收并完成关键生产/测试全文审阅。它在首个提交await前持有精确child的清理责任，只有正常shutdown完成才按Arc身份移除，成功交付则同步解除。公开取消/成功集成与私有已正常关闭child后的真实Err回归分开。五目标已在隔离工作树实际应用；job 1a29883f415-d253-3671 的原just bazel-lock-update、just fmt、scoped fix和Clippy四步均exit0，完整终态和STEP_RESULTS已回读。本批发布其源码候选包与实际应用/四步回执，实际后像及native测试将在后续提交，尚未给native测试通过信用。

## 全仓审计与产品接线

固定9b849快照的正式接受覆盖仍为1793路径，对应DD25正式快照1795。B37—B50为待完整验收的增量；B50作者候选累计2493个固定路径，全仓12636个blob仍未闭合。这些覆盖不自动转移到后来main提交。

B47—B50新增逐段阅读200个原源码，确认真实的AgentControl、SessionTask、扩展贡献者、browser chat/recovery、memory/goal和实时多媒体消息消费链。B49的50源848431字节、41件证据payload4897123字节，以及B50的50源763771字节、40件证据payload5067582字节，均已ROOT完整接收，但不把原作者metadata检查数写成项目测试或正式全仓信用。H7 writer当前明确observation_only、reward=0及model/propensity/support not_applicable；它尚未给数值NDU训练供有效样本。研究四输出mean/min+max2refine的既有能力保留；当前产品消费者还需接入实际原始encoder、共享状态和checkpoint、同一law/费用/profile、数值NDU/梯度与四模态工件。普通agent/environment-ready、JSON序列化、rollout和localStorage恢复不等于这些数值接口已实现。B50进一步核对本地图像/音频的消息排队、远端compact与嵌入式server消费链；这些路径没有完成原始encoder权重训练。新增普通功能待修F50-01共享notes目录正常并发创建、F50-02 in-process shutdown发送前无界等待和F50-03状态guard跨回合归属，均仅静态定位，未作利用或故障复现。

HIA已有verify→emit→compile的直接原生入口；当前托管发现含v1—v8、Linux x86-64、GNU ld与独立native refinement范围。单unsigned scalar/acyclic/64操作/16块限制属于特定证明子集，不能写成整个后端上限。旧Q16 cubic1/32与当前1/64需统一；本轮NDU原生核及完整张量/梯度接线尚未实际验收，旧failed127与另一UNKNOWN均保留。

## 云资源与未决原任务

已优先通过HeptaRuntime正常使用Colab。新floor64检查的qiqian资源已分配并唯一提交，job 2f515885-0283-4c19-bc29-78e9a66c0bd2。外层H正常结束，云作业仍RECONCILIATION_REQUIRED/unknown。完整32条原阶段记录表明prepare/claim完成、第一次archive_put抛出ConnectionError，随后refresh为FileNotFoundError。官方只读stage-inspect读到匹配claim，archive/request/status在本次观察缺席；没有科学终态或结果。

已沿原身份请求取消，回执仍没有确认cloud_execution_stopped。没有重放、强制释放或手工改写原日志。它预定的64STOP+64固定媒体floor上界仍没有实际科学通过结论。Kaggle此前候选为HTTP_ERROR。见 fixed_media_floor64_colab_execution_v1。

旧half-DAG Colab原job be7688eb-b513-4830-8fa8-ffe21eea6802保持unknown；旧anchored第二轮1a297693a1a-d253-2b53已正式retired_unobserved、未来启动被封住，但历史执行结果仍未知，原请求不得重放。这些边界与新F64作业的正常结果独立记录。

## 正在继续的主线

新F64全量独立数据接收已完成，继续从已冷验的新80/96半步，用独立的RoundContext区分原θ0、旧功能验证点、父生成锚与新当前锚，重新构造全部梯度与矩阵，推进原96κ共同可行点；在同一θF上执行既定三臂比较。随后推进原始encoder联合训练、独立heldout及语义跨模态评价，统一研究/Rust/MP1/HIA的状态、profile、量化和错误合同。普通源码审计、已定位生命周期修复与原测试门并行继续。

当前记录明确保留实际完成、静态证明和未完成事项。没有建立每小时续研任务，也没有将单个长实验或累计机器时间写成20小时持续研究或全部blocker闭合。
