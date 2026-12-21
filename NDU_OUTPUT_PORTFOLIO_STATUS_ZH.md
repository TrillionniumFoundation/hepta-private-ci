# NDU 多模态输出组合：研究、实现与实际验证状态

## R11 当前结论与已实现边界

**这条路线可以形成明确的动态控制问题与可执行研究系统，当前已建立四输出生成原型、递归 NDU、固定质量约束和真实 HIA 局部算子。完整全模态基础模型训练仍在推进。**

本轮最重要的新结果有三项。第一，18 个固定算例完成独立有理数参考、36 次 HIA VM 和 36 次真实 native 对照，72 个返回值全部一致。第二，第二轮失败恢复的真实输出树已经逐叶分解：主要视频损失来自 Hamilton 配额在一个 F32 舍入边界的换位，同时存在较小但真实的内容质量下降。第三，新增两个源码审阅批次，并在独立工作树中推进 HNMF 代际溢出与饱和更新量修复；原依赖锁缺项已经通过 Cargo 正常补齐，剩余原门禁待完成。

本提交以 R10 的 5ed606290565c142690d68aa89ddbf152820235d 为父版本。原实验、拒绝结果、异常与回归记录保留在历史及本轮对应目录中。根目录状态文档说明当前结论；各 DELIVERY 与实际 exit/RESULT 说明具体范围。静态候选包中的“尚未执行”保留其冻结时事实，后续实际记录不改写原包。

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

## 4. HIA：局部 NDU 算子已经真实运行

F(u)=9u/8+u^3/64，CE=mean-variance/4。Core 接收 p,a,b in [0,65536]，返回 floor(65536*F^-1(CE))。原 3 blocks、284 operations 在当前 managed HIA 服务完成准入、直接生成、链接和执行；canonical JSON 与原 Core 值完全相同。

18 个固定案例包括 15 个标量例和 3 个历史真实 18 叶局部值。独立 Fraction 参考准备完成 1304 项检查、288 次比较。两个执行角色共 36 次 VM 与 36 次 native，ROOT 逐一比较 72 个返回值，全部一致。实际作业 1a298e856b5-d253-3d3b 正常 exit0，输出完整持久化。ELF 为 21912 字节，机器文本 9611 字节，frame 2400 字节，target x86_64-unknown-linux-gnu。HIA direct codegen 使用 GNU ld 2.42 链接。

两个角色使用同一 ELF，因此 outcome=unchanged，adopted=false。encoding check 是同一后端的完整重生成字节对照；独立 ISA 语义证明的适用子集没有因本次运行而扩大。完整 439424 字节成本账目保留 1981 条服务历史，明确归属本 context 的只有 4 条工具记录。外部 discovery/model 成本未完成独立测量，不能据此声称净加速或端到端收益。

三个历史局部例只由 host 按原权重恢复 CE、做一次 RHS RNE，再调用 native inverse；不再次扣费。解析误差界为 -13/(9Q) < output-original_root <= 4/(9Q)，Q=65536。它是双侧误差界。历史点 d082 的 79/96 不替换当前 5f668 的 80/96。

这里闭合的是“固定域局部 inverse 的参考、VM、native 接线与返回值”组件。全树带符号 NDU、tensor/GPU、反向导数、原始 encoder 与完整训练还需各自实现和验证。完整代码、执行记录、原生 ELF/object 的 base64 完整字节位于 hia_local_cubic64_managed_v2/。原 manifest 124/125 计数准备失败保留，修订使用独立目录并完成原 18 例。

## 5. HNMF 功能修复与正常门禁

B52 确认两处普通功能问题：代际计数 successor 的裸加法在最大值溢出；饱和截断后 proposal 中记录的 delta 与实际新旧值差可能不一致。候选使用 checked_add 产生明确 ArithmeticOverflow；合法的 MAX-1 到 MAX 保留，MAX 快照仍可读但没有 successor。权重和阈值 proposal 记录实际 new_clamped-old，原 eligibility、权限和应用规则保留。

补丁附五个新测试，原十四个测试保持。独立源码审阅完成；ROOT 在单独 worktree 落盘，原有 27 项生命周期工作树改动没有混入。实际 fmt 正常，随后原 --locked check 因现有 lock 缺既有 manifest 的依赖而 exit101，尚未执行测试。

正常维护命令 cargo update --manifest-path qualification/hnmf-reference/Cargo.toml --workspace --offline 已实际 exit0。原 24 个 package 的版本、来源、checksum 身份全部保留，新增 21 个依赖，总计 45 个；没有删除 --locked 绕过检查。新 Cargo.lock 为 10023 字节，SHA256 1512b6a2438dedba8385f0a4a940ef04c8176b500bbcf588a1618a944c20204a。其余源文件与 MODULE.bazel.lock 保持。Bazel lock 同步和后续原 check/fix/clippy/19 tests/self-test/verify 继续待实际完成，本轮只发布候选及已观察证据。

nextest 临时配置只删除引用 standalone workspace 不存在包的十个 override 块，保留通用规则、timeout、retry、Junit 与四线程设置；没有改变生产配置。实际格式化八个 diff hunk 已完整核对：production 除 use 排列/展开外原字不变，测试仅布局与尾逗号变更。

具体目录为 hnmf_reference_generation_delta_v1/、对应 peer、lock_consistency 与 generation_delta_actual_v1/。

## 6. 原生依赖恢复和已发布 Rust 修复

R10 的 agent 首次提交 owner 五项生产文件已经发布，并完成原 bazel-lock-update、fmt、fix、clippy。state/goal/agent 的原生回归仍受依赖可执行文件可用性阻碍。

V4 私有构建 1a298ac45ac-d253-38da 已被原生终态确认为 cancelled、exit -15、未超时、输出完整。前五项 Cargo 完成，第六项已开始；没有完整 RESULT，不能按成功接纳。随后只读观察确认旧私有 target、RESULT 与 zsh 工件均不存在。取消和目录消失原因仍未知。后续 systemd unit 的 Result=success 不覆盖原进程取消终态。

V5 cache 恢复方案在执行前被实际路径观察推翻，保留为未执行历史。V6 改用新独占 target，完整六项 Cargo 菜单、七个工件、27 项源码针、V8 配对、模块锁与原资源预算保持；重读旧取消终态，若旧路径重现便保存并拒绝继续。V6 实际已启动 job 1a29912151a-d253-4094；本提交快照为 running。它正常完成后仍需原 scoped tests 与后续门禁。

原 core/app 历史 5168 项实际运行中 5164 pass、1 fixture fail、3 timeout、另12 skip 保留；静态审阅或依赖编译不替代回归结果。

## 7. 全仓审阅覆盖和剩余工作

B52 新读 50 个源码、681650 字节、19255 行；B53 新读 50 个源码、409815 字节、12283 行。显示截断项均零覆盖，并取得完整替代段。候选累计 2643 个固定路径，固定总体 12636，剩余 9993；正式 ROOT 覆盖口径仍为 1793，DD25 对应口径 1795，未自动升级。另52个分类路径待处理。

本轮审阅源固定在 9b849ab60cb26677831b3fcac409317093e9585e。实际 main 观察为 6007681c4e37a4d99ea03890a670628737e0cb5f；旧版本源码审阅没有转记为当前 main 全量完成。

B53 新功能缺口包括：BrowserProfileHost class 与 plain-object 校验形态不匹配；stop 错误时 driver 与 host 的 cleanup 责任不一致；client 在异步端口返回后才登记 in-flight。Host 已有 durable dispatch/UNKNOWN/reconcile，不能从 client 局部缺口推出整个 backend 会重复执行。这些问题仍待普通功能复现与修复。

| 目标 | 当前实质结果 | 下一闭合条件 |
| --- | --- | --- |
| 全局 NDU 动态组合 | 四份实际输出、受控修订、递归价值、条件过滤下降 | 固定96项共同可行 thetaF、同预算三目标训练与泛化 |
| 方法可靠性 | 288行余量诊断、36坐标逐叶分解、F32 cell 条件定位 | 同一候选同时控制配额边界与真实内容误差 |
| encoder 到输出 | 预编码输入、共享827123参数模型和真实decoder | 原始四模态encoder接入同一训练合同 |
| HIA | 18例参考与72次VM/native一致 | 全树符号域、导数、tensor/设备端实现与实际收益 |
| HNMF 修复 | 明确源码差分、五新测试、fmt与依赖锁修复实际通过 | Bazel/原剩余门禁通过再落生产源码 |
| Rust 生命周期 | 多批源码与原fmt/clippy完成 | 新私有构建、scoped/core/app/workspace门禁 |
| 全仓审计 | B52/B53百份源码与研究/生产接口映射 | 其余固定源码、正式覆盖复核、当前main差异 |

计算优先级继续采用 HeptaRuntime Colab/Kaggle。原 Colab UNKNOWN、Kaggle HTTP_ERROR，以及云 profile 的4MiB单文件/8MiB输入不能承载本轮317MB梯度载荷的实际证据保留；当前原生 fallback 沿用已说明的资源边界。没有创建每小时续研任务。研究推进由推导、真实候选、失败定位和正常修复组成，尚未声明20小时已完成或所有 blocker 闭合。
