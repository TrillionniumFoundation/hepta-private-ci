# 输入、一次成本与拒绝边界：源码准备 v1

本文件是未执行提案。`SELECTED_INPUTS_DRAFT.json` 只从已保存 manifest 与 case 元数据形成，没有打开其列出的 889 个实际载荷。没有开展实际教师 BFS、行组装、SciPy 调用或实际头计算。

## 固定输入和角色

唯一监督策略是已完成过滤事件的 `filtered_direct_q147`。完整 177 轴为 old 1、train 16、validation 16、IID 72、OOD 72，共 76,984 状态；所有世界此前已曝光。没有从七臂成绩中重选教师。

| 角色 | 文件数 | 保存字节 | 用途 |
|---|---:|---:|---|
| 固定教师动作 | 177 | 76,984 | 被压缩的既有控制器 |
| 原 own 规范输入 | 177 | 7,921,965 | 只用原 masks、正边与 case 身份 |
| 原 H48 | 177 | 18,756,516 | 固定读出特征，不重算 encoder |
| 原父 Q6 | 177 | 1,642,066 | 固定终点分数与实际保护字交叉检查 |
| 原父动作 | 177 | 76,984 | 原轴和父身份，不替代教师支持 |
| 父/参考实际 196 参数及两份绑定 | 4 | 11,815 | 精确差、147 轴、49 保护字、半径 |

合计 889 文件、28,486,330 保存字节；gzip 展开必须另设逐件及累计预算，不能把压缩输入字节冒称完整内存开销。原 own JSON 同时带有旧安全信息，但本新约束只使用 masks/normalized edges/case 身份；不使用其 advantage 来择目标或拟合。其内容属于允许 own 模型，不包含 independent law。

原序列化父体 SHA `f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033`；固定 q147 参考体 SHA `e8c77066fc8c4a870cb0166b1a9be8abfa551ca56ab6c9be84698ab9eed476df`。同一绑定区分 row-major 196 体和逐头 49 参数排列，不能交换这两种布局。

过滤器科学原事件 H `1a29d46afea-d253-976e` 已 durable succeeded 0，原输出 manifest SHA `e29f96eda3f5a14b2d36f7160f79d0d4f5e6737e43af5473057d0955e1f9e9a1`，GLOBAL_FILTER_SEAL SHA `92f51b7b1888865146c96423a0d4fa7b1405daf8a8132517736708bedc69efd2`。后续执行前仍需完整核原状态、日志和被选成员身份，不能只依据本段文字。

原 producer 的允许继承来源是成功的 actual-ray v2 H `1a29d349b3b-d253-95bd`，不是历史未知的 real147 事件。既有 profile SHA `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`。原 177 父完整 Q/action 已复现；新候选仍必须在教师支持上新算原 cached head，并记录真实调用数与 CPU。

## 单 LP 的数值边界

`lp_proposal.py` 当前只是未调用函数。拟用 `scipy.optimize.linprog(method='highs-ds')` 的一个调用，固定 presolve、55 秒 solver time limit、200000 iterations、1e-10 primal/dual tolerances、steepest-devex。SciPy/HiGHS 的实际已安装版本与完整来源 pin **尚未发现/冻结**，因此目前不能发起真实 solver 事件。

官方 SciPy API 文档查询已保存，不能把网页版本当作 ROG 安装版本。1e-10 容差大于拟议早索引间隔 2^-40≈9.09e-13，故成功 LP 很可能仍不能证明严格赢家。这个差距是明确的提案限制；不把 solver 成功写成数学合格，不在看到结果后放宽独立精确门或改间隔。仅有浮点状态 `infeasible` 也不构成不可实现证明。

每个原精确约束先以正 scale 缩放后转换 binary64；检查非零系数/界不因转换消失。原精确行仍是权威。对偶 marginals 若要给上界，必须取适合最大化问题的相反号，并除对应 scale；原 marginals 只保存，不能直接当原行的乘子。存在错误符号或非有限值时不生成对偶旁证，不通过事后 clipping 隐藏问题。任意真正非负的精确乘子给的上界仅针对该强化 LP，不是模型质量证明。

独立 solver 进程不能同时运行原 NumPy/BLAS head。其新导入 SciPy 可能增加另一 BLAS 共享库；最终 head 进程必须在 NumPy 预加载后、载荷释放前和完成前核原完整 profile。Python 3.14 的 `_ast_unparse` 与 ZIP 的 `encodings.cp437` 延迟模块须在闭读 hook 前按实际依赖预载，不为运行便利放宽科学输入读域。

## 有界阶段草案

当前可证明的上界是 21,417 教师支持状态、107,085 比较行、10,494,330 CSR 非零项。它们是上界，**实际支持/行数仍未知**，没有已执行计数。CSR 使用 little-endian float64 data、int32 columns/rowptr；最坏约 126.4 MB。应流式按世界生成，不能驻留一千万个 Fraction 或 Python tuple。

拟议一次事件顺序为：

1. 精确输入与教师支持/BFS、全部比较轴、CSR 原字封存，CPU soft/hard 为 85/86 秒。
2. 单独 solver 进程读封存 CSR，仅一次 LP，最多 60 CPU 秒；不读取世界或评价数据。
3. 新隔离验证进程核实际参数几何与独立精确行，再以原 producer 新算教师支持动作，CPU soft/hard 为 85/86 秒。

控制器源码已补齐，仍未执行。父 CPU soft/hard 为 6/7 秒，solver 为 60/61 秒；硬帽相加为 86+61+86+7=240 秒。三个 child 先建且在 stdin 门等待，父再降低自己的硬帽，避免子进程继承父 7 秒而无法获得原阶段上限。只有前阶段明确 exit0、完整输出读回后才单次放行后阶段。准备/solver/验证活动墙钟为 100/90/110 秒，父接受总墙钟≤350秒，真实外层 GNU timeout KILL360；H封套390秒仅用于回收终态，不增加内部科学时间。

父地址空间64MiB，未放行 child 各64MiB，唯一活动 child832MiB；全部三 child 仍在等待/活动时的最大软地址空间和为832+64+64+64=1024MiB，保持整体1GiB。阶段退出后方可激活下一阶段。单核 nice≥15，不能把 native HiGHS 线程池数量冒称已固定为1；实际 CPU 亲和与总资源帽仍有效。输出配额准备176MiB、solver16MiB、验证32MiB、父元数据8MiB及六路日志各4MiB，总256MiB；单件128MiB。终末写盘、目录fsync、stdout flush与原H完整终态另行核对。

有界 Fraction 词法最长4933位十进制，数值最多16384位，launcher明确设置int_max_str_digits=6000。exact_budget.py在每次受控有理数乘加前扣操作并核最大32770位中间上界，结果另核16384位。准备/验证上限为6000万/4000万次；计数不是任意Python指令总数。gzip逐件最多16MiB、累计256MiB，按剩余量限制decompress，允许额外1字节作为拒绝探测并在失败时仍记入expanded_bytes；硬AS同时覆盖解码内存。

SciPy身份已由正常H read_file/file_info取得：实际1.16.3及7个关键源码/扩展文件，见SCIPY_STATIC_SOURCE_PINS.json。原metadata脚本UNKNOWN不重放，不能将这些正常读取写成该脚本完成。合成事件将先捕获完整已加载solver源与共享库集合；真实solver必须逐字复核同一集合。真实producer在独立无SciPy进程，仍严格匹配既有NumPy2.3.5/BLAS完整profile。两种数值身份分别保存。solver profile每次全量读取上限512MiB，前后两次最多1GiB I/O，另于CSR/载荷读取账本计入；它们的CPU、内存和墙钟仍包含在同阶段60/61秒与832MiB硬帽中。

当前已知 Colab 私有输入合同为最多 16 文件、8 MiB 总量，不能直接容纳上述 889 文件或最坏 CSR；不能自动拆成新科学问题或沿用已 UNKNOWN 的资源。后续先核正式当前云能力，若不匹配再准备明确的 ROG CPU 封套。本文没有调用 provider、plan 或派发。

## 必须保留的结果分类

- 原件、轴、源、profile、资源失败：事件未获得科学结论，保留阶段进度和原输出。
- 浮点 solver 无点、超时、警告或状态失败：保留一次结果，不换解法或重跑；不能宣称数学不可行。若有完整有限点且没有警告，非零状态也只将该一次点交独立核验；即使最终动作合格，仍不称 LP 最优。带警告的提案不释放到后续实际头阶段。
- 点违反盒、49 字保护、精确代理或严格间隔：不接受模型修改，不能自动回父冒称成功。
- 精确代理通过而实际 producer 动作不同：拒绝；两个数学语义明确分开。
- 真实支持动作全部匹配且原图/支付身份成立：只可复用该固定 own177 教师的完整轨迹和收益；新增模型容量仍 147，但新增离线构造/求解/核验成本全部报告。

原教师本来包含 17 个逐世界 CVaR 恶化实例，压缩成功不能消除它们；跨世界 pooled 正结果也不是新泛化或生产 NDU。参数可能改变但策略不符合教师时，不以“有改字”替代收益。
