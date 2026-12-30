# 真实共享 W、双模态联合转移与初始 G+：独立源码同行审阅

## 1. 结论与固定身份

结论：**ADMIT_SOURCE_ONLY_WITH_EXPLICIT_ACTUAL_PREREQUISITES**。在本报告列出的完整新源码、关键父接口、冻结差分及正式交付范围内，未发现仍未修复的确定阻断。草稿阶段发现的三项 saved-reader 关系缺口均已在冻结前补齐；最终活跃源码与已读修正版同字。此结论允许 root 继续其独立主审、真实来源准入及有界运行流程，不代表 producer、reader、质量、梯度精度或资源容量已经实际通过。

固定包为 `runtime_hia/encoder_joint_initial_source_v1/source_package`。以下相对路径均以该目录为根；本报告、逐项核对和所读原字保存在 `repo_audit/encoder_joint_initial_source_peer_v1`。两者完整绝对前缀均为 `/workspace/library-files/hepta_private_ci_29c21622_work/`。

| 对象 | 完整身份 |
|---|---|
| SOURCE_MANIFEST.json | 85,915 B；`f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca` |
| 完整 SOURCE_ORIGINALS.zip | 4,977,410 B；`7030b4852ad4fbd5f9283049c88a2c527c46e00f04f7205f6da9b476a22ae85b` |
| 作者 HANDOFF.json | 10,239 B；`8ab9e3167cb2fa22fe49f5905f82a079b48b8de416cc45eab0276196142a0423` |
| 最终 jwr_joint.py | 17,544 B；`2d277cf32618ddb31e052cb6ce9cb849be7a1b6763ca9389e0779c9758178021` |

独立全字核对为 466 payload、467 ZIP 成员、4,884,208 展开字节、192 Python AST；其中新活跃 Python 45 件。385 个父成员与 W、integration、derivation 三个完整父目录逐字比较一致，分别为 300、64、21 件。父源身份分别为 `b40d5d93e3138d610e4d5f268eb343ee888605ef69b2f309a8c79d22059eaf0e`、`5cc537e372fb787190004780a2d638d00fd6de7fe2cea30f87deb8cf06bf2352`、`7eb2ebd5e700d79544b39249e19d170d921811d381c9ada889ec9e55eafeb7e0`。

作者所有 actual 槽仍为 null，producer 九项、reader 五项 root review flags 仍为 false。审阅者没有代填这些 flags；没有调用 H、导入项目、执行模型/codec/native/reader/候选/科学函数，也没有改作者源、Git tree、commit 或 ref。本轮执行的脚本仅做本地完整字节、JSON、AST、压缩运输及来源元数据核对。

## 2. 实际阅读范围与证据

已全文读完 22 个新 producer 模块、19 个新 saved-reader 模块、4 个新 controls；共 45 件、6,109 行。主要链包括 `jw_current/transition/generate/codec/law_risk/value/adjoint/projection_bridge/proposal/endpoint/experiment`，对应的 `jwr_current/joint/codec/risk/value/adjoint/mixed/proposal/pipeline/lifecycle/ledger`，以及两侧完整入口、来源、normal、资源与保全代码。五份 README/interface/resource/root-sequence/cloud 文稿、注册表、全部模板和 11 份源外 normal 亦已完整核读。

关键父接口另全文核读了原 `am_step`、`modal_execution`、`natural400_adaptive_actor_core`、`gc_capture`、`ow_endpoint`、推导 THEORY，以及保存端的 `saved_graph/saved_words/n4_fraction/inert_json`、旧 W 输入/来源/环境/scope/baseline 等。父闭包其余文件的全字继承核对，不冒称为本轮每行重新完成的语义审计。

`snapshots/snapshot01`、`snapshot02`、`snapshot03`、`final` 保存各次读取的完整正文与 SHA；三个 dependency readset 保留关键接口原字。`FINAL_SOURCE_BYTES_REVIEW.json` 记录全部成员、ZIP CRC/SHA/EOF、AST 和父文件比较。`FINAL_DELIVERY_BYTES_REVIEW.json` 记录 294 项本地元数据关系、全部 11 normals、四份完整 stdin、三段运输拼接及 gzip 原字还原。`READ_RANGE.json` 列出阅读级别，避免把 AST 或 hash 核对算作函数语义审阅。

保存端的静态 import 图覆盖 51 个可达模块，包含真实 `baseline_saved` package；两份所需 CLASS_REGISTRY 为同一 7,251 B / `15ae959df045408523aae71c30371df60cde1677215aac0ee4f5c909c4666479` 原字。图内没有待解析的项目模块，也没有 NumPy、Torch、subprocess 或 producer 数值模块导入。此结果来自源码 AST 和路径解析，未实际 import；动态外部来源仍须实际原件准入。

## 3. 四原子 law、G+ 与初始 law

`jw_law_risk.joint_law` 从同一真实 parent 的两条 kernel 概率词得到 u、v；不是把共同 RNG seed 当作联合分布。固定 κ=−1/2，D=u(1−u)v(1−v)，c=κD，按 (--,-+,+-,++) 形成

\[
p=((1-u)(1-v)+c,\ (1-u)v-c,\ u(1-v)-c,\ uv+c).
\]

原支持 u,v∈[1/16,15/16] 上，两个可能减小的原子均至少 287/131072>1/512；另外两个至少 1/256。四项和为 1、两边缘分别为 u、v。代码保留的 `dp_du/dp_dv` 包含 c 的交叉导数，和为零。κ是这一协方差构造参数，不能写成 Pearson 相关系数。

flow 的 h=1/4、β=1/2，初始 h=1/2、β=1/4。完整现金/质量盒为 K=[−1/16,1]，宽度17/16，故 β·width<1；在该域

\[
G=\mu+h\beta(1-\sigma),\quad
\sigma=\sqrt{1+\operatorname{Var}_p(v)/h},\quad
q_i=p_i\left(1-\frac{\beta(v_i-\mu)}{\sigma}\right)>0.
\]

因此本域 G+=G0；既没有靠错误裁剪 q 获得合法性，也没有把该结论扩成任意输入盒。对 law 切向量使用的
\(g_i=v_i-\beta(v_i-\mu)^2/(2\sigma)\)
与原推导一致，只在 Σdp=0 的规范下使用。reader 独立从保存 p、values、方差与平方不等式检查区间和 q/g；不导入 producer 的 risk helper。

初始 law 的 e0、e1 是两个实际 promoted text-unit 的首词，而非 root encoded 中任意替代坐标。`s(e)=e/(1+e²)`，ν0=1/2+(s(e0)−s(e1))/8，ν1=1−ν0；ν∈[3/8,5/8]。反向直接项是 `(g0−g1) dν0/de`，其第二个 e 的负号正确；不能用 ν 本身替代该项。

平方根采用固定 Q72 外向整数平方界，有限分子/分母位数门和 RNE 保存关系明确。伴随在保存子区间中点生成；以 η 为半宽，q 的值误差 L1 界 βη 可由负 Hessian 的协方差型半正定控制推出，g 的 Linf 界分别为 21809η/8192、55089η/32768。每个实际 RN seed 的舍入误差另记。**这些界不包住原物理 primitive VJP 的全部误差**；代码明确 `primitive_VJP_error_qualified=false`，hard quality 和当前选择的有限 policy 固定。它不是硬 argmax、codec 或整条 IEEE 程序的真实导数证明。

## 4. 真实 current-parent、三个时钟与收费

联合支路确实使用当前 q.State 四数组、完整 parent、当前 raw/output carry、cache、ACK 和历史。每个 paid atom 从同一 parent 的两个模态 drive 出发；固定份额 a=1/2，真实共同四原子事件。原16步 q dynamics、ActiveStep、实际 kernel/readout 接口保持，不用末端采样伪装动态 transition。

必须区分三种量：剩余有限 rank、actor reference depth/horizon 特征、实际现金/entry/reset 状态。actor 特征的最后两词为 depth/2 与 (52−7−18·depth)/52；现金并不替换这两个参考时钟。reader 现逐词核这些表达式的独立 RNE 保存关系。

reset 返回同 W 实际 root400 的物理状态，但保持当前 raw/output、entry-paid、现金与历史；不是重新免费生成旧初态。rank `2t+k` 严格下降，终点禁止 reset。固定 root common、非终点 decision P=1/2000、entry 一次、refinement/两次 P、emit、reset P 均按原来源字转 Fraction 扣费；next Stop 的余额保留门亦在。K 的下界来自总现金≤1/16、负费用折扣不使下界更差，质量≤1提供上界。此有限合同不蕴含连续时间终值一致性。

reader 的 current/transition/joint 检查绑定真实 root-return/common-parent、四模态数据、所有 carry 与 parent path；未以相同外观字符串代替 owner、ACK、raw 或完整 state 词。

## 5. 双图 generation、完整输出与目标释放

每个 endpoint 具有完整 joint 图和独立 ordinary N2 图。joint 每 row 至多62节点、14 flow、56 paid branches、5 reset；两 row 为124 bundles。ordinary 图另有18 bundles，因此每 endpoint 最大142 bundles/568 payload，三个 endpoint 最大426/1704。这里不是把42个数值调用误称42个输出，也没有把父包的18当作18个独立样本。

`jw_codec` 先完成 joint 全图输出生成、四模态 payload 和原 codec 全字 readback/seal；随后 ordinary 新 N2 的18/72也完成保存。JointTargetFence 绑定同 endpoint/W/input/head/run、两套完整 ACK 与顺序，之后才开放原已曝光 target consumer。旧3个 target body 每 run 首次读取一次；最多 current 和两个 trial 各一次 release。保存 reader 在完整 all_ret 内检查 fence，不把 scope 过滤后不存在的记录当作来源。

起点是原 B W，1,572,864 B / `3b564a94559705ba73e4e11808e0d4658b21283893f169d9994446e1849d470b`。current ordinary endpoint 对原 B 的18 bundles、五值词、head、费用和 owner 做回归。trial 必须按新 W 的真实返回重新评分；不把旧跨 W 不变量错误沿用到新端点。所有 scope 的 I/V 输出 carry、固定输入与实际 T/A 变化保留原来源关系。

这仍是完整离线 hard-quality oracle 实验。已曝光 target 的许可与先生成后评分的 fence，并不能转化为线上无 target 推理资格；云运行也需要真实可读输入、固定原环境/native 和完整来源，不是把一个纯 Python 小包即可替代所有依赖。

## 6. 混合伴随、同 origin 两提案与双验收门

`jw_adjoint` 对选中有限 policy 的当前物理图回传，16步 q 的完整输入种子按原顺序相加，两条真实 drive 各有 a=1/2 的链，并回传 kernel 法律导数。reset 物理导数回到同 W root，raw/output carry 的身份不被抹掉。原 body/drive owner 的导数仅作诊断，没有偷增训练参数。hard quality 在该条件反向中固定；这也解释没有凭空添加硬输出梯度。

`jw_projection_bridge` 保留 ordinary 五列 GC reverse；原 Jbar 与新 Ubar 逐词 RN64 相加后形成一个 F32 seed，送一次共享 W 的八输出 VJP。它不是八个独立 owner，也不是两个方向各更新一次 W。完整393216个 F32梯度词与其 F64 promotion 保全；初始 law 的直接 e 项在各 row 输入回传时接入。

步长固定1/512、1/8192，两个提案都由同一 current W/同一 mixed gradient 产生，先保存再评分。原量化位移、96个各4096坐标的 exact-slope blocks、分母2^1223、proxy和6144个 unit 词的 drift≤1/1024门仍在。不能从连续 proxy 正性推出量化位移正确；实际 displacement 与完整点积另核。

eligible 同时要求原提案/信任门、原 paid J 实际 binary64 词严格增大，以及 `U_trial.lower > U_current.upper`。四个 H 为完整报告，不是隐含接受门；有限集合只在 eligible 内按原 J gain 最大选取，平局较早槽。没有外部 adoption。新 U 中间固定旧 ν 的分解使用保存旧/新 row 值，是明确的实数诊断，不冒称另跑了一个 mixed-state endpoint。

**U 的精确适用范围：** `jw_budget.selected_values` 按最大下界选择动作，并取该动作自己的 lower/upper；它没有把所有动作的 upper 取最大。因此这里的 U 是实际选中 policy 的严谨值区间，不能称为原图最优值的全局 upper，也未证明动作是真实值的唯一 argmax。代码显式保留 `max_lower_policy_not_certified_true_argmax`。双门证明的是同一已注册选择规则输出的两个 policy 值区间分离，不是所有可行策略全局改进或 hard-codec 可微优化。

## 7. 独立 saved reader 与三项已关闭缺口

reader 使用纯保存图/词、Fraction 与整数平方/舍入关系。它不重跑 foundation、actor、kernel、q、codec、native 或 producer。入口先核新源全闭包、原完整 normal/status/logs/receipt、全部 ZIP 字节与成员 CRC/SHA/EOF；随后完整 retained entries、CAS、嵌入 ACK、顺序、来源、scope、generation、paid J、U、伴随、提案及选择关系。失败 prefix、normal不完整、source/input-after变化均不能由内部 `passed` 字段掩盖。

| 审阅发现 | 原缺口 | 冻结前修复及最终范围 |
|---|---|---|
| EJI-S01 | atom序号与 drive的 signs分别自洽，缺固定 atom→signs 关系 | exact tuple、每项严格 int、全值等于 (--,-+,+-,++) 对应原子，再接真实 drive request |
| EJI-S02 | q trace参数内部自洽，但缺根 body、固定 drive owner 的完整外部词桥 | 四 common actuator owner 完全同字且 identity相同；drive args[1]接完整 drive_raw；trace.parameters接原 root.initial_tape.body |
| EJI-S03 | actor request前13特征已核，后两参考时钟未接实际depth | 完整 base/body/encoded/current-state请求桥；独立RNE核 depth/2、(52−7−18depth)/52 两词 |

三项均是 reader 缺失关系，producer 的正确原接口未被修改。snapshot01→02→03的完整原字与差分保留；最终 jwr_joint 为上列2d277身份。本报告不把这些静态发现写成已发生的 actual failure，也不把修源码写成实际 reader PASS。

native 概率词也必须来自各 scope 两实际 physics signals，而非只在 conditioning/raw±weights/step内部闭合；冻结父 reader 的该完整桥保留。新的 joint p 则从两个真实 kernel scalar词接独立四原子检查，不混入普通 C0 的另一概率ABI。保存反向的数组形状、词序和加法顺序明确；正零/负零规则在 `jwr_adjoint` 中单独处理。

reader 可证保存返回之间的精确关系；它不会独立证明未记录的全部底层模型浮点算术或 native 数值理论。完整科学结果及其实际选择仍须日后正式运行、完整 normal 和全部原件读回后另行准入。

## 8. 资源、失败保全与有限调用界

单 run 至多3 endpoints：12 roots、48 common candidates、720 active candidates、6144个q steps、426 bundles/1704 payload。current joint最多112个活跃 context、40个选中 ActiveStep VJP和20个 kernel VJP；ordinary current还需要原图自身的context。共享 W VJP只有1次。ordinary native单worker为 HELLO1、24 LIN、8 VJP、QUIT1，共34commands/24contexts；原5秒command、60秒累计IO、CPU20/25、AS128MiB保留。新 joint 风险是已界定的有理/平方根处理，不虚计为额外旧native命令。

producer 工作14400s、关闭1800s、绝对16200s，normal16500s；CPU15300/16200、AS6GiB、normal内存8GiB、单CPU、nice15、固定单线程/离线环境。writer evidence32GiB、raw30GiB、run sidecars2GiB、ZIP35GiB、report128MiB；启动可用磁盘72GiB。98,304 captures、600,000 evidence files、单图/池/实例门保留。不能通过删图、截断、跳过读回或隐式加限额绕过失败。

这些是硬帽及有限结构上界，**不是运行完成或AS6GiB必够的证明**。完整INDEX/report/源闭包与decoded graph仍有材料化峰值；达到内存、字节、条数或时钟门应 FAIL，并在同一关闭预算内尽力保全。最终 RESOURCE 文稿已明确这个边界。reader工作/关闭钟同上，输出3GiB、需7GiB可用磁盘，单成员128MiB、全producer档35GiB/600256成员帽；LRU缓存不等于整体RSS上界。

工作闹钟异常转入固定 absolute close；关闭闹钟为 os._exit(124)，不能被一般异常吞掉后无限延长。文件O_EXCL、显式mode/file fsync、目录fsync、完整EOF读回；完整source before-after及reader全部load描述原件的关闭复核保留。普通异常保存failed prefix和上下文关闭，完整归档失败或preservation error不能产出PASS。初始化早于writer的失败只有normal可保证，未声称所有故障必有完整档案。

## 9. 生命周期、metadata、安装与正式 normal

`jwr_lifecycle` 从每个实际 flow_receipt 取得已发行 active context。current 的每个 context 恰好 reverse 或 release，且 reverse集合必须等于完整反向结果中的 consumed_active_keys；两集合不交，剩余0，release_errors为空。trial记录不得出现reverse/release，也不得伪称创建了可复用live反向context。每row最后的close记录都接真实physical_branches。原ordinary native另核一个worker所有命令/context、current VJP先于任何trial和最终QUIT，不能用joint局部context关闭替代native关闭。

producer、controls与reader分别核自己的完整manifest与实际源目录。reader再核producer原SOURCE_BEFORE/AFTER、B/A/58b6/F/V6独立来源及实际loaded-module路径；完整505项58b6锁包括非Python数据。逻辑历史身份与物理admitted副本不混淆。新reader入口只从 `saved/` 和 `dependencies/W/saved/` 装入项目保存模块，完整source与列入loaded清单的原件在关闭时重读；args.input本身按完整pin读入并保存使用，不将该文件的整段运行期stat稳定性额外写成已检查。

`MAKE_METADATA` 读取真实新observer，保全原B binding/report；draft不读取target body，九项flags全false。final只接受单独供应、完整pin匹配的draft/review与精确字段集合。`input_identity` 是排除root_review后的完整规范化JSON加换行SHA；producer admission与reader使用同一口径，没有将旧W的输入身份冒作新joint身份。

reader-draft要求本次producer的passed receipt、source hash和whole-archive/report三元身份，四完整normal及1–64件root origin。它在此阶段只保存大archive描述，不冒称全文读大档。reader-final仍需root五flags、actual_new_reader_execution=null、new_scientific_execution_authorized=false。reader正式入口要求真实job同identity、原argv/env_keys、退出0、两streams完整offset/EOF/字节/持久化以及stdout语义等于receipt。中间wrapper需要保存原封套和其真实唯一text；不能经会改变u64的序列化改写工具原件。

所有11份normal已逐字段核对，新KEY为 `ndu-encoder-joint-initial-shared-W-29c21622-v1`；producer output为 `first_joint_shared_W_v1`，reader为 `first_saved_v1`。四安装normal使用API字段`stdin`，不是旧`stdin_text`。三个part为614400、614400、170802B，每份完整stdin≤1MiB；合并gzip为1399602B，再解封为上述完整4977410B/467成员原ZIP。四段嵌入installer与manifest中的`controls/INSTALL_SOURCE.py`完全相同，没有运输版隐藏差分。

installer阶段0同步新ROOT的父目录；每个新文件O_EXCL+fchmod0444+fsync，全部目录按深度关闭，随后逐字读回、全inventory、AST、完整源ZIP及三段原运输复核。原旧source/output不写入。安装工作180+关闭60、绝对240、normal300秒；observer60+15/75、normal120；metadata300+120/420、normal480。各AS/CPU/normal memory字段与源码合同一致。

前六normal仅在其实际依赖成立后可用；producer-final、reader-draft/final、两actual templates的未决SHA/路径仍显式null，不能原样派发。11个keys互不重复，两份source-bound actual normal只把正确MF填入原source模板。保留的 `EXTERNAL_INPUT_DESCRIPTORS.original.json` 是旧W的原清单；其中 `new_binding.*` 明确为父版字段名。本包真正B_binding与current observer路径来自新`BINDING.template.json`，文稿已说明，不当作旧路径当前存在或本包observer已通过的证据。

云偏好与实际主机不能通过文字替换。已给formal仅为desktop合同，环境是固定原venv/native、旧F与admitted58b6来源；没有声称这个源码包可直接在不同云环境获得同一科学资格。root仍需实际current observer、完整外部来源、磁盘和资源检查、known-key reconciliation及完整root review。

## 10. 最终边界与后续准入

本报告已关闭的事实是：冻结源身份、三项缺失保存桥的源码修复、完整新增接口的独立静态审阅、完整父字节继承、资源与失败路径的声明一致性、运输/metadata/formal normal接线。未执行的事实仍是：本新producer、完整saved reader、云资格、实际时间/RSS/档案规模、new W严格双门结果，以及实际primitive VJP误差资格。

后续结果应分别报告过程成功、原J词门、所选policy的U区间门、质量H各分量、初始ν归因和外部owner采纳；不得把任一单项扩大为全部目标闭合。当前没有理由修改冻结f4cb89、替换原B起点W、放宽资源或省略完整readback。root完成真实输入与自己的flags后，可按已给独立keys推进；如发生新实际失败，应保留本包与失败原件，另立精确修正版。

附记：独立元数据checker初版曾把root flags误当作嵌套`flags`对象；实际模板为顶层字段。原checker与失败说明保存在`verification_history`，按原模板修正后294项字节/字段检查通过。该事件是审阅工具自身的schema假设错误，未触发任何项目调用，亦不是作者源码故障。
