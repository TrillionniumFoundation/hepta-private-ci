# NDU 多模态输出组合：研究、实现与实际验证状态

## R12 当前结论与已实现边界

**这条路线已有明确的动态控制定义、四输出生成原型、递归 NDU 和真实 HIA 局部算子；共同质量可行点与完整全模态基础模型训练仍是主要研究目标。**

本轮实际闭合两组功能修复：HNMF 代际溢出与饱和有效增量通过全部原七项门禁及 **19/19** reference 测试；浏览器服务的真实 class-host 接口修复通过原 fmt 与完整 npm test，**90/90** 通过、零跳过。两组最终源码及 HNMF Cargo.lock 随本提交落到正常项目路径，未部署生产服务。

全仓静态审计新增900路径已由ROOT完成原件、连续区间与集合验收，固定版本正式覆盖为 **2693/12636**，剩余9943。新 NDU 方法则已补齐固定 Hamilton cell 内的正确媒体导数、完整状态切线和半步经验预留量提议；组件完成独立静态复核，完整新求解器与协调器尚未作为科学实验运行。

本轮父提交为 R11 `0d3aa26b4cdb6361d3c821245d6b07efb07eca76`。以下历史数值保留原实验口径，新的实际记录不改写冻结时的静态包。原接收点仍80/96，thetaF=null。

## 1. 原目标怎样落到可训练、可推理的系统

输入 encoder E_phi 应把文字、声音、图片、视频转换为生成过程的初始状态 X_0。完整状态需要描述各模态当前内容、未完成内容、共享上下文、剩余时间和算力预算；必要时包含信念状态。控制 a_t 决定生成、继续、修订、停止和跨模态资源分配，共享参数 theta 决定受控 forward 和 decoder。终端质量 G 评价联合输出，过程代价按合同记账。

有限版本的核心是带状态和预算的递归控制：
- X_0 = E_phi(input)；
- X_{t+1} = T_theta(X_t,a_t,noise_t)，其中动作有离散选择与连续资源量；
- U_T = G(四份最终输出、实际费用)；
- U_t = A_t^NDU(U_{t+1},X_t,a_t)，并在可容许动作中选取满足质量与预算约束的最优控制。

Merton 类问题在这里提供动态资源分配、收益相关性和风险控制的建模结构。连续 HJB/BSDE 形式需要先证明状态充分性、受控动力学适定性和递归效用的时间一致性。token、STOP、reset 与配额跳变保留其离散或跳跃结构。现有连续极限、变分和伴随文档继续作为理论基础；金融模型的闭式比例不直接给出共享神经网络权重的闭式解。

训练与推理共享同一状态、动作、效用和物理输出合同。训练阶段以真实 rollout 与 decoder 质量估计价值和约束，用共享 theta 更新改善未来的动态选择，再将原始 encoder 参数 phi 接入同一预算比较。推理阶段根据训练后的价值、预算和实际反馈重新选择后续动作。只有在相同输入、费用和评估预算下胜过固定组合、普通期望目标与现有方法，才能建立端到端收益结论。

当前研究模型有 827123 个参数、16 个块，其中四个受保护块共 291920 参数。输入 bank 仍是预编码 embedding/mask；现有 adapter 接收四组 768 维输入。模型确实先产生文字、图片、音频、视频，再最多执行两次模态修订或 STOP，终端仍保留四份输出。有限树包含 9 个 actor 节点、73 条叶路径和 76 份载荷；联合质量为 sum(q)/8+min(q)/2，费用按固定合同扣除。原始四模态 encoder 的联合训练尚待接入。

源码审阅还确认：生产侧存在 Q24 NativeInferencePort、prepare/resume、版本与恢复绑定以及动态选择消费者。但该端口的 profile 明确 fresh_encoder_forwards=0、production_authority_claimed=false，它尚未与当前 F32 研究模型、真实 decoder 和递归 NDU 数值合同构成同一端到端运行时。已有 Bellman build_targets 也不等于完成了策略或模型训练。具体源码对应见 B52/B53 的 GOAL_INTEGRATION_ZH.md。

## 2. 当前可行性障碍：共同质量点仍未找到

R10 的第二轮实际恢复使用固定 48 次 F64 VJP、2304 个 Gram 元素、1 次 LP、三个预定步长，生成 24 棵输出树、1824 份媒体并检查 288 项质量。原接受条件、96 项共同约束、受保护块和原始范数中心保持不变。

| 步长 | 通过约束 | 最大缺口 H | 缺口总和 S | 相对原中心 L2 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 86/96 | 4.835396443637963e-7 | 9.035720965927277e-7 | 0.005021941298456719 |
| 1/2 | 79/96 | 4.839014123987269e-7 | 6.108608845590296e-7 | 0.0044435405022946045 |
| 1/4 | 79/96 | 4.817356929463728e-7 | 6.553993345872244e-7 | 0.004154558587970958 |

三个候选全部拒绝。独立冷重建逐字节恢复对应 checkpoint、输出树、媒体、评估和决策。当前接受点仍是 SHA256 5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22，80/96，H=1.8722181397e-8，S=2.07300755096e-7。thetaF 仍为空。通过项变多但最坏缺口扩大，不满足原恢复规则。

原过滤器的已接受步骤势函数证明保留：m=96、eta=1/16，H=max(d_i)，S=sum(d_i)，C=1425，Phi=C H+S。若 H'<=H 且 [H'<=(1-eta)H 或 S'<=S-eta H]，则 Phi'<=(24335/24336)Phi。它给出已接受步骤序列的条件下降；下一可接受方向的存在性仍需建立。

有符号余量修订保留已可行行的负 b。共同可接受步长的量词是“存在一个 lambda，使全部 96 行同时满足”，不能给每行独立选 lambda。三点菜单中存在一个成功点，也不同于要求三点全部成功。事后残差只能用于诊断，尚不能充当未来邻域上的统一误差界。完整修订与独立审阅见 full_theta_signed_slack_r2_independent_peer_v1/。

## 3. 本轮新定位：配额换位和内容下降分别量化

本轮先完成第二轮全部 288 行的精确余量诊断，再从四个原输出归档只提取 context 2 的 TREE.json；提取作业正常 exit0，未生成新模型、梯度、媒体或候选。随后按固定四树、36 个策略节点、36 个质量坐标与 2628 个叶项完成精确有理数分解。

采用明确的一种恒等式：
Delta Q = M + P，
M = sum p_new*(q_new-q_old)，
P = sum (p_new-p_old)*q_old。

M 包含新路径概率与内容差的交叉项。这个代数分解不冒充唯一的因果干预解释。对 legacy_hamilton16/context2/video，三个步长的配额项完全相同：
P = -207673/409101926400，约 -5.076314399873e-7。
内容项依次约为 -5.61718e-9、-5.97895e-9、-3.81323e-9。

实际 Hamilton 规则是在五个动作上先各保留一个配额，再分配余下 11 个；当前 floor 向量为 [1,1,1,1,4]。在节点 1、2、3、4、7、8，视频动作失去一个配额，图片动作得到一个配额。原视频/图片 remainder 严格间隙仅为 11/67108865 或 11/67108863，约 1.64e-7，来自一个 F32 字差。半步、四分之一步在六个节点变为精确平局，原 index 顺序选择图片；全步部分反转、部分平局。27 个候选节点检查中 18 个退出原 cell，均为同一个 winner_loser_3_1 条件失败。叶分布总变差为 1/32。

continuous_q 与 fine64_q 的视频内容项也为负，量级约 4e-9 至 6e-9，配额项仅约正 1e-11。因此仅固定 legacy 配额还不足以使全部约束通过。后续方向必须同时控制实际 F32 cell 边界和真实媒体质量误差，不能只冻结一组权重便声称状态相关概率不变。

作者诊断执行 97716 项检查、26430 个有理数乘积。ROOT 另写独立重建程序，从原四树的 180 个 F32 字、原叶路径与 payload 身份重建三种概率律，执行 127336 项检查、36288 个有理数乘积；36 坐标、2628 项、27 个 cell 比较完全一致。零新增 model/codec/VJP/LP 调用。作者初版把两个数组用对象身份比较导致失败，原失败和一行修订已完整保留。新结果没有产生 thetaF 或改变任何已拒绝候选。

记录位于 roundcontext_r2_context2_content_and_cells_v2/、其 root_independent/，以及 roundcontext_r2_context2_tree_extraction_v1/。

## 3.1 新提议：固定 cell 媒体导数与同基状态切线

旧 legacy quality lift 使用 qH(anchor)+qC(theta)-qC(anchor)，其梯度包含连续路由贡献。在实际 Hamilton 配额固定的区域内，这部分贡献不会成为真实的路径概率收益。本轮新增 quality-only wrapper，只 detach 完整73叶的路径质量权重；媒体→反馈→flow→后续head仍连接。连续质量保留原张量，原 global NDU 接口不修改。需要重新计算48个质量VJP，不能沿用旧legacy梯度。

将正F32 raw词写成 U_i=2^149 w_i、T=sum(U)、k_i=floor(11U_i/T)。固定原 winner 集W的精确条件为 floor 下侧11U_i-k_iT>=0，上侧(k_i+1)T-11U_i>=1，以及全部 winner/loser 对的11(U_i-U_j)-(k_i-k_j)T>=delta_ij；i>j时delta=1，否则0。实际端点仍须检查正词和原基础配额。固定全部节点counts可令legacy叶概率不变，故质量变化只剩旧概率下的媒体项M0。

提议使用同一新基上的raw-policy切线K=J_w B。代码包含首head、完整反馈、canonical flow1/flow2和policy的参数项与输入项。严格行保留full-step原正gap的一半，弱行保持非负；这给出三个lambda的**仿射预测**符号闭包。真实F32端点仍要逐节点整数核验，半gap不自动给出机器端点保证。

一个固定半步LP采用 (A/2)c+t>=b+Ehat、原signed b、完整cell行、L1<=1与原theta0球心。Ehat来自明确的旧点诊断，三条legacy/context2媒体斜率另计新收缩；未估计的21行保持unestimated。经验预留量不是未来统一误差界。仍只产生一个方向，完整评估原三个步长与96项硬质量并冷重建；模型flag不替代原科学门。

完整证明、六份组件源码和有限工作菜单位于 `full_theta_routing_cell_reserve_components_v1/`；独立窄peer位于 `cell_reserve_critical_components_peer_v1/`。已核三关键组件与原799行joint/335行native接口，未宣称新JwB数值验证或完整child运行已通过。新child/coordinator执行仍待完成。

## 4. HIA：局部 NDU 算子已经真实运行

F(u)=9u/8+u^3/64，CE=mean-variance/4。Core 接收 p,a,b in [0,65536]，返回 floor(65536*F^-1(CE))。原 3 blocks、284 operations 在当前 managed HIA 服务完成准入、直接生成、链接和执行；canonical JSON 与原 Core 值完全相同。

18 个固定案例包括 15 个标量例和 3 个历史真实 18 叶局部值。独立 Fraction 参考准备完成 1304 项检查、288 次比较。两个执行角色共 36 次 VM 与 36 次 native，ROOT 逐一比较 72 个返回值，全部一致。实际作业 1a298e856b5-d253-3d3b 正常 exit0，输出完整持久化。ELF 为 21912 字节，机器文本 9611 字节，frame 2400 字节，target x86_64-unknown-linux-gnu。HIA direct codegen 使用 GNU ld 2.42 链接。

两个角色使用同一 ELF，因此 outcome=unchanged，adopted=false。encoding check 是同一后端的完整重生成字节对照；独立 ISA 语义证明的适用子集没有因本次运行而扩大。完整 439424 字节成本账目保留 1981 条服务历史，明确归属本 context 的只有 4 条工具记录。外部 discovery/model 成本未完成独立测量，不能据此声称净加速或端到端收益。

三个历史局部例只由 host 按原权重恢复 CE、做一次 RHS RNE，再调用 native inverse；不再次扣费。解析误差界为 -13/(9Q) < output-original_root <= 4/(9Q)，Q=65536。它是双侧误差界。历史点 d082 的 79/96 不替换当前 5f668 的 80/96。

这里闭合的是“固定域局部 inverse 的参考、VM、native 接线与返回值”组件。全树带符号 NDU、tensor/GPU、反向导数、原始 encoder 与完整训练还需各自实现和验证。完整代码、执行记录、原生 ELF/object 的 base64 完整字节位于 hia_local_cubic64_managed_v2/。原 manifest 124/125 计数准备失败保留，修订使用独立目录并完成原 18 例。

## 5. HNMF 与浏览器实际功能修复

HNMF 使用checked_add处理五处successor，保留合法MAX-1→MAX和可读取的MAX快照；权重/阈值proposal记录new_clamped-old。原eligibility、权限及快照不可变规则保持。补丁五项新测试与原十四项共同运行，实际19 passed、0 skipped。

正常离线Cargo维护保留原24个package身份，补21个既有manifest所需依赖；新standalone Cargo.lock为10023字节。随后Bazel同步、locked check、原fix/clippy、完整reference tests、registry self-test/verify七步全部exit0；MODULE.bazel.lock逐字不变，最终两源码也未被这些门禁改写。实际作业 `1a29926a734-d253-421f`。

保留三个历史阻碍：初次locked check101、V2的30秒git-status预检超时、已知终态重试时Bazel127。后一项确认是控制器PATH遗漏已存在的~/.local/bin；V3只加入该已观察路径并绑定先前实际失败，未安装或替换Bazel，也未更改原测试选择、超时或retry。临时nextest只去掉standalone不存在包的override，原通用配置保持。

浏览器生产入口真实构造BrowserProfileHost类实例，旧service却要求Object.prototype普通对象。本轮仅改本地host准入为非空、非数组object，并保留原七个callable方法、wire plain record、ParentFinalUseAuthority及完整FinalUse。原三测试正文保持，新增真实host/channel/authority/memory-journal的正常生命周期与indeterminate→reconcile→close两例。原fmt及npm test实际exit0；90 passed、0 failed/skipped/cancelled/todo，两新例为ok6/7。实际作业 `1a2993af5de-d253-433b`。

实际源码和日志分别位于HNMF原件目录及 `browser_agentd_class_host_v1/`、其ROOT实际门禁目录。这里只闭合这两项功能差错，不声称部署真实浏览器或其他F53发现已闭合。

## 6. 原生依赖构建仍受外部取消与缓存消失阻碍

R10的agent首次提交owner五项生产文件已发布，并完成原Bazel/fmt/fix/clippy。state/goal/agent的原生回归仍需要完整依赖工件。

V4构建曾在五项完成、第六项开始后收到取消，exit -15且未超时；旧target随后消失。V6使用新独占target及原六项Cargo菜单、七工件、27源码针。其实际作业 `1a29912151a-d253-4094` 也于第一个CLI构建期间取消，exit -15、timed_out=false、完整终态已保存。任务目录内存在匹配nonce的cancel-request.json，但不含发起者或原因；不能据此归因给用户、其他代理或某个故障。

随后只读观察确认V6 target及CLI工件不存在，RESULT没有生成；两份Cargo日志仍在，未被当作完整构建通过。ROG与AI395硬件状态已读取，ROG有约40GiB可用内存，迁移或重建前仍需验证实际源码和工具链。没有把重复启动编译当作消除此阻碍。

原core/app历史5168项运行中5164 pass、1 fixture fail、3 timeout、另12 skip继续保留；静态审阅和部分依赖编译不替代这些回归。

## 7. 正式审计覆盖与剩余目标

B37–B54新增900个固定源码路径已完成团队完整语义阅读与ROOT原件验收：11233543字节、298317行、2332个有效连续区间。40条不完整历史阅读保持零计数；旧1793路径逐一保持相同blob，新900无重复，正式并集2693。总目录12636，剩余9943。86个原始类别减项仍pending，精确逐类别剩余数未成立。

正式覆盖固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`。观察到main为 `6007681c4e37a4d99ea03890a670628737e0cb5f`，独立树比较确认17个修改文件和一个新增文件；增量完整验收另行进行，不直接转记成current main全量完成。B55新50份候选已到，尚未纳入本轮2693正式计数。

B54核实旧Q24 ridge路由、memory训练/发布/撤销、native bank与真实调用消费者，同时指出若干大slot测试的stride重复使用同一旧head，不能把名义slot数当独立技能规模。实际Rust状态更新和恢复存在，和当前共享827123参数模型的完整训练链仍须逐接口接通。

| 目标 | 当前实质结果 | 下一闭合条件 |
| --- | --- | --- |
| 全局NDU动态组合 | 四实际输出、受控修订、递归价值、条件下降 | 共同96约束thetaF、同预算三目标训练与泛化 |
| 提议可靠性 | 288行诊断、36坐标分解、新fixed-cell媒体导数与同基切线 | 新单方向真实三点与冷验证 |
| encoder到输出 | 预编码输入、共享827123参数模型与真实decoder | 原始四模态encoder接入同一训练合同 |
| HIA | 18例参考和72次VM/native一致 | 全树符号域、导数、tensor/设备端及真实收益 |
| HNMF修复 | 原七门全过、19/19测试，生产源码/lock发布 | 更大端到端系统集成独立评估 |
| 浏览器class接口 | 最小修复、完整包90/90测试 | 剩余cleanup/in-flight问题与实际worker集成 |
| Rust生命周期 | 多批源码和原fmt/clippy完成 | 构建取消/缓存丢失消除、原scoped/core/app门 |
| 全仓审计 | 固定2693正式覆盖、900源完整区间验收 | 其余9943、分类86、main18文件增量 |



计算优先级继续采用 HeptaRuntime Colab/Kaggle。原 Colab UNKNOWN、Kaggle HTTP_ERROR，以及云 profile 的4MiB单文件/8MiB输入不能承载本轮317MB梯度载荷的实际证据保留；当前原生 fallback 沿用已说明的资源边界。没有创建每小时续研任务。研究推进由推导、真实候选、失败定位和正常修复组成，尚未声明20小时已完成或所有 blocker 闭合。
