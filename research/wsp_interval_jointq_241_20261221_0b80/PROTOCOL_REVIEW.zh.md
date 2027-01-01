# 校准保守终点修复与全 Q 一致性：执行前协议

状态：源码实施与独立审阅阶段，尚未执行候选、Actor、DP、PMF 或新世界生成。以下规则一经根线程审核并形成完整输入/源码哈希封套即冻结。实现修正必须留下旧稿与原因；看过本事件结果后不得修改规则并仍称同一确认。

## 问题与固定六臂

本事件针对已归档 J196/Hepta Neuron renewal 模型。它不把该模型等同于 Pocket4 当前 321M Laya，也不改动活跃训练。E6 压缩 checkpoint SHA256 为 e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4；R3 为 90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。

| 臂 | 冻结规则 | 新增信息或容量 |
|---|---|---|
| E6 | 原完整 Actor 的 first-legal-argmax | 基线 |
| R3 | 原完整 Actor 的 first-legal-argmax | 既有参考 |
| point_A | 父 E6 选择 4/5 时，以 bank[7] > 1/2 选 5，否则选 4；其余动作保持 | 解析状态读出重接；不训练 |
| robust_A | 父选择 4 时仅在证书 L > 1/2 才改 5；父选择 5 时仅在 U < 1/2 才改 4；其余动作保持 | 固定校准区间、区间前向与数值保护 |
| terminal_B | 固定 binary64 顺序 twice=2*p、q4=1-twice、q5=twice-1，Q0..3 原字保持，first-legal-argmax | 仅重接终点分数；不改 continuation Q |
| joint_C | 仅从 checkpoint transition/decoder、public 与合法 state 构造 own graph，再做该规范有限图的有理数 joint-Q maxDP；平局取最小合法动作 | 额外 DP、准备时间和每世界表容量；不是同容量权重修改 |

bank[7] 是当前已完成观察条件下、绝对 deadline=6 时符号为正的预测质量。它不是 full-information posterior，不读取尚未完成观察。动作 0/1/2/3/4/5 分别为 STOP/WAIT/READ/REPAIR/SUBMIT_0/SUBMIT_1。A 两臂必须验证 4/5 同时合法。

## 允许信息和隔离

构造入口只接收 checkpoint、public/state/mask/root、已保存 E6/R3 forward50 和候选源码。准备进程从旧封套拆出这份 allowed view；候选进程不打开 ORIGINAL_INPUTS 或 raw_laws、truth_transitions.npz、joint_protocol.json 的 truth_raw、teacher Q、原结果汇总。旧基线值仅在评价进程读取。完整 states/topology 用 public、legal、successor 穷举所有 failure/0/1 完成分支重建集合，包含零概率分支；与允许视图逐状态核对，禁止按真值边过滤。

`allowed_context.py` 只 AST 选择原来的 checked_mm/MM、legacy public_features、joint task 的纯合法性/状态/Oracle 定义、NumpyPolicy、OwnTableLaw、outcomes 与 law_graph；不执行 planning.load_context 或 run_head_edit 顶层。Oracle 在 C 中只获得 OwnTableLaw，不获得独立真值。静态 source whitelist 与允许输入清单均保存哈希。运行时读取审计记录所有文件打开；意外打开未声明的研究数据即整个事件失败。

C 生成的 raw own graph 在候选动作封存以后，才由评价进程逐字段核对保存 learned graph 的 F64 数值字、边顺序、fee、posterior、reward 和概率和误差字段。随后统一按原 value_core 约定，将各 continuation 行的存储概率精确有理数归一化，terminal reward 保留原 F64 字。C 的 maxDP 完整保存每状态 6 个有理数 Q（非法项为 null）、V、全部最优动作 bitset、每合法动作的最优性间隔、state/mask/public 绑定。只有两图身份和逐状态 max 复核均通过才称“该规范有限图 Bellman 最优”；不称未知环境最优。C 最优集合只属于 legacy terminal reward 字语义；posterior-canonical PMF 口径没有另做 maxDP，不能称 C 在该口径也严格最优。

## robust_A 的校准合同

原训练源 commit 36e9ddd099e09688593bccf2c32d1dfabc39ac99、归档 ref 5b69a046d886cf4c2a73c50e58197360ea15d8f5 的 64 条校准记录已实核，计数为 [[32,0],[0,32]]。E6 decoder 与原 fit53 完全相同。固定 decoder 在同分布 packet 条件下，每类错误率 e0/e1 的主上界为 u=1-(.005)^(1/32)。采用已独立有理二分向上包络：

`u = 25962099484088433367995814956404908353 / 170141183460469231731687303715884105728`。

两类×5 fits 的 Bonferroni 同时覆盖率至少 .95，条件是原校准抽样合同成立。主候选不使用更窄的 fixed-fit δ=.025。候选集合 C(e0,e1)=[[1-e0,e0],[e1,1-e1]]，e0/e1∈[0,u]；公共 sensing noise N(r) 与 decoder 相乘，不能把 C 直接当整条观测链。区间不包含未知 transition 漂移，也不是开放域 decoder 覆盖保证。

每个存储 transition 行先用精确分数归一化，定义本证书的 proper Markov reference，再逐项向外转换 binary64。起点为公共 prior 两个精确 1/2 原子。六个 step 的非负未归一化 mass 区间依次前推；只在已完成 history 的 completion tick 乘 N(r)C 的仿射四角点包络。最后分正/非正质量 N/M：L=Nlo/(Nlo+Mhi)，U=Nhi/(Nhi+Mlo)。零分母回退 [0,1]，不剪枝、不按结果缩窄区间。

主界不采用全路径 likelihood ratio 的统一最小比值。后者在 r=1 等边界可能为零而过松；0<r<1 时 N(r)C 的正下界为 min(r,1-r)(1-u)，所以不能笼统称“任何观察都退化 [0,1]”。本事件不把该辅助理论界增加为事后第七候选。

数值保护另见 NUMERICAL_BOUNDS.zh.md：33 项正 dot 取 66 次 RNE 的包络；精确下界为 fl/(1+2^-53)^66，上界为 fl/(1-2^-53)^66，再向外舍入。结构零保持零。运行前核对正中间量不下溢、无溢出及 RNE/float64 合同。另由保存 bank 字和原 raw-table 运算的相对误差包络形成 legacy word 区间，最终取 physical 与 legacy 两区间的凸包。这使严格侧边判定同时保护 proper-model 证书与原 finite-word 评价语义；不混称两者逐位相同。

若真实允许模型的 endpoint posterior 位于证书内，A 保持所有 stop/continue 动作、观察时刻和任务费用，4→5 的条件收益至少 4L-2，5→4 至少 2-4U。根价值为父占用率乘这些局部增益之和。该结论在额外算力价格为零时成立。若本次切换增添成本 k，需相应严格增益 > k；本事件不从曝光结果拟合 k 或阈值。

## 顺序与复用

第一阶段固定全部 241 个已曝光世界：development177 和 previous_validation64，状态共 105400。复用 241 单次同 epoch 的原完整 Actor 输出，新增 Actor 次数必须为零。输入清单 b597d6f0a36700ecc0bf5d7a34c06eac5af6f807ddcb457bbaec2ea332bc4814；完整归档 88d9a18ef717a657bf14d1ef73cab2f115bf5a567a82ce92219481af40cf5c28。所有六臂规则在该阶段前冻结；该阶段是开发机制检查，不是新 test。

E6/R3 的 legacy 价值复用全部 241 已保存精确结果。point_A/terminal_B 的旧 177 动作与原语义事件逐字核验后复用其 legacy 价值。新 robust_A/C 的两 law 价值各 241 次、A/B 的旧 64 各两 law 新算：legacy policy DP 上限 1220 次。C 准备 maxDP 独立计数 241 次。完整 PMF 的 posterior-canonical DP 是新的验证目标，六臂×两 law×241=2892 次；PMF 同数 2892 次，全部显式计成本。

第二阶段始终保持原六臂不变，使用固定原 generator closure，一次产生新 64（32 IID+32 OOD）。历史 JSON 解码后的 signature 集合数 4304，JSONL SHA f68617422c3876661b3b43ccd339a5744c7a0d5355f304a68cd974a869760a4b；mirror SHA 7bd594b4f820946ffae395b1d83de342f6fcfc10bb5d94da3433c0da97232140。先一次取得并 fsync 131072 字节熵 tape，随后用原 PCG64/六次 choice 和固定每 domain 4096 proposal slots。只排历史；遵循原规则保留批内重复并报告，不为凑唯一数补抽。槽数不足则失败，不减样本、不换 seed。

保存全部 64 public 与签名、再保存全部 64 full state/mask/两 law 图，形成总 manifest；在这之前禁止任何新 Actor。随后新 E6/R3 各状态仅一次完整推理，两者同 epoch；其余四臂复用 E6 数字。候选文件全封存后才运行真值评价。原 generator wrapper SHA 0929b489f76f7673cc2990d58b91a4ca57082a13dbc46e44636fb390cb7a91c1；新 source/output pins 一次冻结。开发结果不能改变此确认。

## 完整支付风险与数值双口径

支付 PMF 在状态×累计 fee 的精确有理键上传播质量：STOP 得 -fee；SUBMIT 按保存 posterior 拆成 +1-fee 与 -1-fee；continuation 使用规范化原存储边及逐边原 fee。保留全 PMF，不合并近似价位、不截尾、不 Monte Carlo。输出 loss CVaR95（上 5% 损失的 fractional mass 平均）、完整 mean 和至少 payoff support/mass。

PMF 的 mean 必须逐根精确等于使用 `2*Fraction(posterior)-1` 的 posterior-canonical DP。旧 legacy terminal reward 是先浮点运算再保存的字，两者可能差若干末位；另报两套根/全状态值的差，不强求旧字相等。旧 177 A/B 的原结果保持不动。

每 root 报相对 E6/R3 的 legacy 和 posterior-canonical 收益、正负零数量、首次遇到动作修改的概率、所有决策调用数、terminal certificate 调用率、continuation 次数、累计任务费用、额外每调用价格的 break-even。C 另报全冷准备 CPU、表容量、加载和查表成本；不要把实验总 CPU 分摊成未经测量的臂延迟。

## 冻结验收和资源上界

每候选均完整报告，不根据结果挑冠军。价值门要求两 law、每状态均不低于 E6 和 R3，且 IID/OOD 每组的根平均收益相对 E6 严格正；legacy 与 posterior-canonical 两口径均检查。风险门另要求每 root 的完整二元支付 CVaR95 不高于两个基线。机制门分别检查 A 两臂 stopping/fee/occupancy 恒等、robust 证书合同、C 同图 maxDP 最优集。失败候选一律不晋级，不部署。

即便上述有限图门全部通过，也不自动标为 production NDU：真实额外推理/准备价、未知 transition、decoder 迁移和外部数据未被该试验覆盖。零收益 root 的正额外费用会阻止逐根净 nonregression；必须直接报告。

资源：ROG 独立目录，单 CPU、nice=15、BLAS/OMP 全 1 线程。241 阶段 CPU 900 秒、wall 1200 秒、内存 2 GiB、输出 512 MiB。新 64 阶段 CPU 900 秒、wall 1200 秒、内存 2 GiB、输出 512 MiB；每 world 状态上限 5461、共 349504，最多 699008 新 Actor。每 PMF 状态×费用桶与输出支持合计上限 10000、分数位长上限 16384。超过任一上界保存明确失败，不能扩大后冒称同一次完整成功。正常期望为分钟级 CPU，不为满足时长而延长实验。

任何机械失败及此前已生成/暴露数据计入 ledger；修复须单独版本，不丢弃失败记录或重抽样。报告、完整源码/封套/原输出保存 Library；私有 GitHub 只推小型完整可复现索引和源码，CAS 不覆盖其他线程。
