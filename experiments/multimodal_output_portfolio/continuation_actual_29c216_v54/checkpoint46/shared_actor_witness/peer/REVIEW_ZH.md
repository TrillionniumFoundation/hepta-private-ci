# 固定 W 共享 actor 保存输入路线：独立数学与源码审阅

## 1. 结论、身份与审阅边界

结论为 **CONDITIONAL_SOURCE_AND_MATHEMATICAL_ADMISSION**。在冻结的有限 DS 图、完整成功来源及下文运行前提下，未发现要求修改本次冻结源码的确定数学错误或保存 ABI 阻断。此结论不是实际运行准入：本审阅没有运行提取器、actor、witness、route、旧 gate、项目函数或原模型；没有取得新的 H、云、native、Git 或科学实际。全部新 actual 保持 null。

作者为 `repo_audit`；独立审阅者为 `ndu_theory_resume`。本报告没有以作者自审替代独立阅读，也没有把执行元数据的哈希校验称作数值实验。

| 对象 | 完整身份 | 本次范围 |
|---|---|---|
| witness 路线 MF | `7787a9b660d7d01c85673dbaebcf7caa72928fb5a76335390b0f8ca5b4e7016c`，11086 B | 14 新 Python 全文、完整控制和数据合同、12 inert Python 与 registry、相关原 DS 源码全文 |
| witness 原 ZIP | `103dc0df5b4078a9f47eb91f83d9e6869bc15d651cc5f7e7bf858dbcbd067a14`，613680 B | 70 payload + MF，71 成员 CRC/完整原字核同 |
| improvement 父 MF | `e9059ed9c834e88e6dc26178f4b39146c3bbb1c44eb64266f219fd440dc22d9d`，5895 B | 数学正文、原 gate、实验与输入合同全文；全 30 payload 字节保全 |
| improvement 原 ZIP | `d223eec5b2ad922dd03b8e92c6b4201e24589dd1ee6e6fe988fea4a1a933a89d`，87150 B | 31 成员 CRC/完整原字核同 |
| improvement 正文 | `72e35443ccadc988850bbb93abc2d4ff3caf6a31da292caa48c74ebb781c01f2`，28988 B | 完整条件证明；先前全文读本与本次父原件逐字相同 |
| 原独立算术 gate | `846e5ce819e374c885cea81538affcc3cb4939eb9818d09c3c89f6380710b347`，26089 B | 完整阅读；新包副本与父原字相同 |
| 唯一 DS 科学父源 | `bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758` | 来源、图、费用、硬收益、law 和原独立 reader ABI；没有声称本轮重新审完该父全部科学实现或其 actual |

35 件复制源逐件与原位置完整字节比较相同。保存了两包完整 MF、ZIP、全部 payload、copy map、AST 和准确读集。62 份 Python 文本通过 AST 解析，其中包含重复保全的历史源码；这不是 62 次函数执行。新活跃源码为 14 件，不把继承副本虚报为新增实现。

本次没有读取或准入尚未冻结的 `ndu_shared_actor_training_v1`。本包完成的是保存图到可见 actor 前向、有限值包围及独立 gate 的接线；它没有训练 actor，也没有更新 W、encoder、hard decoder 或条件 law。

## 2. 父数学命题的独立核对

固定正概率向量、固定 h>0、β≥0，算子为

\[
G_{h,\beta,p}(v)=m-h\beta\left(\sqrt{1+\operatorname{Var}_p(v)/h}-1\right),
\qquad m=\sum_i p_i v_i.
\]

其值导数

\[
q_i=p_i\left(1-\frac{\beta(v_i-m)}{S}\right),\quad
S=\sqrt{1+\operatorname{Var}_p(v)/h},\quad \sum_iq_i=1
\]

与实际源一致。固定 p 时，S 是中心化 v 的仿射像与常数项组成的欧氏范数，因此 G 对 v 凹；现金平移不改变方差，故 G(v+c1)=G(v)+c。凹性和现金性质在全空间成立，保序性则需要单独的域条件。

### 2.1 全空间与真实值盒不能混用

对 0<p_i<1，有

\[
\operatorname{Var}_p(v)\ge\frac{p_i}{1-p_i}(v_i-m)^2.
\]

所以在全实数域使所有 q_i 非负的充要条件是

\[
\beta\sqrt h\le\min_i\sqrt{p_i/(1-p_i)}.
\]

充分性由上述不等式得到；必要性可令除 i 外所有值相同、让 v_i 向正无穷增大，逼近该比值上确界。等号情形在每一个有限 v 上仍有 S 中的正的常数 1，不能将极限上的零写成有限点必有零。零概率坐标应删除后讨论，单点支持无条件。

实际 DS 不使用这个全实数保序结论，而使用 K=[−1/16,1]。盒宽 D=17/16、S≥1 给出

\[
15/32\le q_i/p_i\le49/32\quad\text{(flow)},
\qquad47/64\le q_i/p_i\le81/64\quad\text{(initial)}.
\]

flow 使用 h=1/4、β=1/2；initial 使用 h=1/2、β=1/4。沿同一凸盒的线段积分导数，因此保序且 L∞ 非扩张；不能把这一步扩展到未准入的 critic 值域。

父文给出的合法 law、盒外单值 16 反例成立：p=51/1024 的原子对应 q<0。它说明仅有“概率合法”和“风险函数光滑”不足以保证全域比较，并非实际 DS 输出已越盒的证据。

### 2.2 own-policy 优势与误差传播

比较两个策略时，中间导数的积分权重 \(\bar q_i\) 沿两套真实孩子值的线段定义。由于两端都在 K，\(\bar q\) 为概率且满足同样比例界。flow 的孩子差乘 γ=4/5；reset 的孩子差不折扣；Stop 无孩子。这给出有限图上的逐节点优势与损失递推。

DS 禁止 root reset，任一实际路径至多两次 flow 与一次其间 reset。Stop-only 端点精确时，统一的决策误差上界的路径系数至多

\[
1+\gamma+\gamma=13/5.
\]

若连末端 Stop 残差也用同一个非零 ε 控制，必须再加 γ²，得到 81/25。允许 root reset 的其他图分别是 14/5、86/25；不能将它们与本图的动作集互换。gate 使用逐节点、实际动作依赖的递推而不是硬套 13/5，因此保留了更细的结果。

对非负孩子误差 E，集合

\[
\mathcal Q(p)=\{q:\sum q_i=1,\ 15p_i/32\le q_i\le49p_i/32\}
\]

确实包含所有 flow 线段积分权重。先放下界、再按 E 从大到小填剩余容量，是线性函数在该概率盒上的精确上确界；交换论证成立。initial μ=(1/2,1/2) 对应

\[
\max_{q\in\mathcal Q_0}\sum q_i E_i
=\frac{81}{128}\max(E_0,E_1)+\frac{47}{128}\min(E_0,E_1).
\]

这要求固定同一 μ，不能把 parent_nu 的诊断权重混入主接受目标。

### 2.3 optimal、own 和 critic 三者分工

baseline/proposal 的 own 值都必须递归使用自身孩子；全动作 optimal 包围另递归对所有合法动作取最大端点。选择某一动作的 own upper 不是全动作 optimal upper。父文与新源均作了这个区分。

任意线性 score 可以作为 critic 近似，但必须报告相对于正确 Q 的完整误差；分数本身不因名为 critic 就成为真实价值。gate 中的误差与 greedy gap 是从全部合法动作计算，未以平均训练 loss 代替 sup 误差。三例当前权重是预注册整数构造，不是已学习的神经策略。

概率变化的 TV 常数 \(D+\beta D^2/2\) 与 TV=半 L1 的约定一致：flow 为 1377/1024，initial 为 2465/2048。这些条件界不是本轮新发现，也不替代固定 W 时的原 law 来源关系。

## 3. 从完整实际来源到规范化图

### 3.1 原 DS 成功是实质前置

`wa_admission.admit` 固定父 MF、源码 ZIP、父 profile/root/output、W 和 head。它要求原 DS producer 与独立保存 reader 的成功，并将 root admission 的五个真实资格、两 job、当前新 source MF 和输入 identity 相连。模板全为 false/null；提取脚本没有自动把它们改成通过。

实际入口读取 reader 原 archive/report/receipt，再取 archive 内 producer 原件和 normal。两任务共八份 request/start/status/logs 保留完整原字；H 封套从 `content[].text` 解析唯一原文本，不把 JS 浮点解释后的 u64 数字当原件。终态需成功、exit0、无 timeout/retry、完整 durable logs，stdout 与文件 receipt 做正确的语义比较，未错误要求 compact 与 pretty JSON 字节相等。

原 DS producer 的两段逻辑 archive 逐段固定完整 pin 与 token，整逻辑流 SHA、每个成员 CRC/SHA/EOF 和目录都检查，不拼接第三份大型 ZIP，也不拿 summary-only RESULT 代替完整原件。独立 reader 来源摘要与其 source-before/after 原字闭合。原 DS 数学、物理、codec 完整资格由这个确切 prior reader 和 root admission 提供；本新提取器没有假称自己再次实现全部 physical/native 验证。

新的 gate 前置只保存规定的八份小原件，原始大档不重复复制。原八份 normal 合计超过 12 MiB、五份基础原件超过 16 MiB或其他输出超过固定帽时整项拒绝，不允许截断后通过。

### 3.2 typed 与 ACK ABI

继承的 `Retained.decode` 真正返回三项：`(value, typed_report, dense_report)`。新 `take` 严格解三项，核两份 report 和原 ACK。没有复发只取单值或误把返回字典当另一层 wrapper 的历史接口错误。

`GraphView` 只恢复 inert 容器与原 numeric word 对象；registry 原字固定，数组保存 dtype/shape/order/raw words，dense tuple 保存每个逻辑 instance 的别名，不调用原模型类构造器。选集包含完整原 INDEX entry 和实际读取 CAS member pin。ACK-only 检查在来源表中独立标识，不冒称其正文已重新 materialize。

本次全文读了 12 件 inert Python 和 registry；它们与原 DS 的完整副本逐件一致。小图 decode 的类型支持包含 tuple/list、Fraction、F64、WordScalar、WordArray、bytes 和 inert dataclass；不存在此前那类只支持纯标量却消费 array 的接口缩减。保留失败数值的底层 word 能力也不授予其通过高层 hard/p/interval 合法域检查。

### 3.3 同一 node、law、费用与 hard 关系

`wa_extract` 逐行取真实 graph index、费用、全部 child maps、各当前 law parent、全部五类 node value。硬收益来自同节点的原 bound-hard-return，四模态精确 Fraction 位于 [0,1]，joint 精确等于 `(四项均值 + 四项最小值)/2`。

因果关系接回当前 node、bundle、全生成 seal、原 target release、hard return、class value；children 在 parent 值之前，law 的 physical/current identity 与 T,A,I,V 四个原返回顺序相符。四事件 mode 对应原 packet 索引 (0,2,1,3)。完整 16 概率和、正下界、所有子路径及历史/现金/Fuel/entry/ticks 均核对。

三种 share 在同一当前节点共用该节点的真实 law，但对应不同真实 physical children。这里没有把三种 share 当作三个新概率 law，也没有把“同一随机 seed”当联合相关律证明。16-law 的多项式、原物理实际和排序来源继承自确切 DS 完整 reader，而不是由本包重新调用 law 函数生成。

固定 W 为 1572864 B / `3b564a94559705ba73e4e11808e0d4658b21283893f169d9994446e1849d470b`；head 为 `5eeea514760cff24309f93af68295c206f88c897e8f1cb7cd195df3f9a47aae9`。提取没有将后来的 W 或其他 endpoint 拼入当前图。

## 4. 有限图、费用与合法性

两请求最多 422 节点、452 个合法动作、26 个 16 原子 flow。每行最多 211 节点。root 只能 U；第二次 flow 或一次 reset 只在首次原子 0/15 后允许；reset 后保留流次数、既付 entry、时钟和内容，并消耗 fuel。每个非 root 恰有一个入边，无孤立节点或合并状态，按 `(remaining_flows+remaining_resets)` 逆拓扑评价。

全部合法动作由新 `wa_graph` 和原 DS budget/child map 两套关系一致确定。它没有从旧选中策略反推一个缩水动作集；全动作 upper 也没有包含原图根本未生成的动作。结论仅属于此 422 节点受限图，不升级成原全 818 图、连续 simplex 或 unrestricted history policy 最优。

费用位置与原 `ds_value`/`dsr_value` 一致：

\[
Q_{stop}=H-\mathrm{emit},\quad
Q_{flow}=\gamma(G(p,F_{children})-\mathrm{flowfee})-\mathrm{entry},\quad
Q_{reset}=F_{child}-P.
\]

存在剩余 flow 的节点再扣一次 controller P；根结束后再扣固定 common-prefix fee。flowfee=refine+4P，entry 仅第一次 flow 扣，reset 不除 5/4。现金按未折扣原路径费用减少，不再从效用重复扣现金余额。原费用由保存的精确 F64 提升/有理字段接入，没有用漂亮十进制重写。

现金归纳为每套真实策略值提供 K 不变域。新算术仅把已证明的 K 与向外区间求交；空交集拒绝。它不是把不合法 predictor 或任意真实值截断到 K 后冒充保序。

## 5. 共享可见 actor 与信息隔离

`MAKE_ACTOR` 使用两套固定 5×9 整数参数矩阵作为 baseline/proposal，参数在每个策略内部跨两请求和所有节点共享。九维输入是常数、剩余 flow/fuel、cash、已付 entry、已发生 ticks、首次原子 0/15 与最后一次 reset。它不读取 hard、target、p、children、teacher value 或未来事件。

`infer_current` 是显式输入到 masked linear score/first-tie action 的纯前向；Stop-only 直接 Stop，不伪造无限 margin。key/identity 用于来源连接，不进入数值 feature。完整 visible bytes 而非仅 feature hash 被保留；相同 feature+mask 的共享预测一致性由 `VERIFY_ROUTE` 独立重算。

`MAKE_ACTOR` 的阶段输入只有完整 VISIBLE、提取 RESULT/receipt 和固定数据合同。它不打开 GRAPH 或 teacher 文件。提取阶段曾合法看过离线 target，不等于后续 actor 前向得到 target；这由明确的文件与函数参数边界支持。

这个隔离结论不保证九维特征是完整 Markov 充分统计。不同内容/latent 可映成相同 feature、产生最优动作冲突；父文正确保留 alias 限制。当前 actor 也不是 target-free 在线系统的完整实际准入：三例只说明可独立复算的有限 source 前向，尚需真实运行和部署 current-state adapter。离线 oracle 不得作为看似 target-free 的在线 fallback。

三个固定案例完整保留：`identical_stop`、`stop_to_uniform`、`uniform_to_visible_reset`。后两例没有必然改善承诺；所有负收益、区间重叠和 HOLD 必须保留。原 parent_nu 仅诊断，不改变新主目标的 μ=(1/2,1/2)。该主目标明确采用 initial h=1/2、β=1/4 的静态请求风险聚合，并非无条件等同外部均值，也不称这两请求是同一输入的随机场景。

## 6. 三张值表与真正不同路径的保存验证

`wa_witness` 为 baseline、proposal、optimal 各自生成完整值表和全部合法动作 risk witness。baseline/proposal 的每个 flow 使用各自孩子 lower/upper，reset 也用自身孩子；optimal 的孩子来自 optimal 表，对全部动作取端点 max。它额外将 optimal 结果逐节点与原 DS dynamic 的完整 optimal 包围比较，并核 initial，提供原目标一致性连接。

新 witness 风险路径使用中心化方差与 `isqrt` 得到 72 位 dyadic 根包围，逐端向外舍入。旧 gate 的不同路径使用

\[
\operatorname{Var}_p(v)=\sum_{i<j}p_i p_j(v_i-v_j)^2
\]

重算 operand，只验证保存根两端的精确平方关系、72 位格和相邻端点，不调用 isqrt。由 sqrt 单调性，平方条件足以准入向外区间；再由 K 上的 G 保序分别计算孩子全 lower/upper。这是有数学依据的独立算术路径，不是高精度浮点相近就算通过。

`VERIFY_ROUTE` 不导入 witness 风险核、原 gate 或 DS 数学 producer。它独立重算九维 feature、全 score/tie、当前合法 mask、所有 gate 图字段与实际提取图、参数和来源链。它明确不自称完成 risk 算术；最后还必须运行原 846e gate。

`ALL_ACTION_Q` 是完整诊断原件；route 未逐项算其数学值，这个范围在结果中明确。真正被独立 gate 评价的是 `GATE_INPUT` 三表和所有 action/child/平方关系，不应把诊断文件的内容身份误当额外独立数学检查。

单例上限为 81 个 enclosure、162 个 root point；中心化方差实际项上界 2508，代码保守帽 2592。gate 至多 19440 个 pairwise 方差项、0 次根求解。三例合计至多 486 个新 isqrt，未运行。actor 每例最多 80 个九维点积、720 个乘法；这些计数未混入旧模型/native/codec 调用。

### 6.1 严格接受及风险界的逻辑

新 actor 的真实初始严格改善必须有候选 own lower 大于 baseline own upper。gate 的强化下界 `max(direct_lower, −loss_bound)` 不会凭损失界制造正改善，因为 loss_bound≥0；若该 max>0，则 direct_lower 也必定>0。同动作优势使用精确恒等 0，避免区间宽度把 identical-stop 虚报为下降或上升。

all-options optimal upper 用于有限类 regret；候选自己的 own lower 用于可行下界。不能以最优表下界当作实际 actor 实现了它。误差界、不劣界、严格改善与 unknown/HOLD 各有独立字段，不能互换。

父文提议的训练/验证和 16 次更新仍是后继研究合同。本 frozen 路线只有三个预注册 actor 对，不包含梯度、优化器或 16 步学习。任何训练后继必须保持候选自己的孩子和同一 μ，并新审参数更新及接受机制。

## 7. 关闭、来源完整性与运行限制

前四阶段均 create-only、禁止 symlink、原字完整 readback、文件和目录 fsync，输出计数/字节先不可退款预约。整个输入文件有 fd/path/token 前后关系；阶段 source-before/after 全 MF 和 executable namespace 相等，后继 `wa_chain` 重读完整输出清单、PROCESS、receipt 和每个已列原件，不接受仅 RESULT.passed。

| 阶段 | work / 绝对 close | CPU soft/hard | AS | normal timeout |
|---|---:|---:|---:|---:|
| extract | 900 / 1020 s | 240/300 s | 2 GiB | 1050 s |
| actor | 30 / 45 s | 20/30 s | 512 MiB | 75 s |
| witness | 120 / 150 s | 90/120 s | 512 MiB | 180 s |
| route | 60 / 90 s | 45/60 s | 512 MiB | 120 s |
| 原 gate | 120 / 150 s | 90/120 s | 512 MiB | 180 s |

单 CPU/nice15、无子进程、无后台 worker、无平台 API。前四阶段 work signal 抛异常，进入关闭后 hard signal 直接 `_exit(124)`，不会被 prefix 的 except 吞掉。硬关闭只保证此前 fsync 的前缀；完整 receipt、stdout 或归档未必来得及写，不承诺超时也成功保全全档。

提取完整大档需反复 SHA/CRC 读取，900 s 是有限失败上界而非已测吞吐保证。若现有硬盘/实际原件不适配，保持失败；不能删成员或降低校验换通过。

最后的原 gate 没有新四阶段的 source-before/after 外壳，代码没有伪称有。根正式运行必须另绑定 gate 的 846e 原字、输入、normal、完整 exit/log/result；不能拿先前 route 的 source-close 代替 gate 实际身份。新阶段的自存 PROCESS/receipt 也不是外部 H 终态；最终实际准入仍须根核对应 request/start/status/logs 和全部新结果。

模板 host/interpreter/path/input/job/实际槽未填，这与 source-only 状态一致；它们不是可直接派发的完成 normal。本审阅没有提供或猜测任何 opaque runtime 身份。

## 8. 尚未闭合的真实条件与否定控制

本次未观察新的 bfd325 成功 producer/独立 reader 或本路线运行原件，因此以下全部保留为未来条件：

1. 原 DS 完整两段 archive、原独立 reader、源码前后、两 normal/lifecycle 及 root 实际准入必须精确闭合；failed prefix 或旧 f4/J 结果不可替代。
2. 一次完整 extract 和三例 actor/witness/route/gate 的所有正常退出、source/input/输出字节与实际日志必须读回。不得只发布有利 case。
3. 四种未来 mutation 控制尚未运行。直接改已 pin 文件只证明 hash 门拒绝；若要验证更深语义门，应另审自洽新 pin fixture，并记录真实首个拒绝位置。
4. 不读取 reward 的 actor 前向不自动证明压缩状态充分、跨请求泛化或在线部署已完成；固定图内 oracle regret 也不是共享神经类全局最优。
5. 改 W、encoder、law、decoder 或新份额会改变真实图，不能复用本冻结图当新端点。后续应重做真实 forward、费用、hard target、归档及同目标接受门。

上述是明确的运行与科学适用条件，不是本冻结源的隐藏补丁要求。当前没有理由修改 7787/e905/846e 原字；任何新执行外壳或训练版本都应保持独立身份。

## 9. 独立审阅产物

`READSET.json` 按完整语义读取与仅元数据保全分栏；`AST_READSET.json` 记录每份文本完整 SHA 与静态 imports；`STATIC_CHECKS.json` 记录源、ZIP、copy、normal、flags 的实际元数据关系。两原包及所有正文在本包保全，保证报告所指对象可复核。

本审阅的元数据脚本只使用标准库做读文件、hash、ZIP/CRC、AST 和 literal 资源声明比较，没有导入或调用被审项目。原件未改，未发 H/Git，未执行任何模型、actor、isqrt witness、gate 或候选测试。最终源码结论仍为条件性，实际栏为 null。
