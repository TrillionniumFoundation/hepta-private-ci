# Reflected HCSN upper32：d636 固定快照独立结果与数学复核

本报告固定检查 hepta-private-ci 的提交 d636347fce6be76881ec890a65a1e9b12fea583e。它接续此前 dc6deeb 快照的“准备完成、尚未执行”记录；没有重新训练模型，也没有把旧开发集改称新确认集。

## 1. 结论与本轮实际完成的工作

**原 upper32 三臂比较已经在 Colab CPU 上完整执行一次。其结果没有显示 Direct 的质量或训练时间优势。** 因此，本轮原计划中的“执行尚未运行的冻结比较”在新快照核查后停止，改为读取原件、核对结果与数学适用范围。没有创建第二个科学请求。

原结果具有实质价值：它证明这组类神经算子可以通过不调用 body VJP/JVP 的直接编辑产生合法、可执行的内部更新；同时给出了必须保留的负结果。Direct 的 24 次局部批次更新均被接受，但固定 fit panel 和开发集 CE 都略有恶化。BP 搜索与 plain BP 的全部更新和最终预测逐字节相同；本次搜索的额外查询没有改善 BP 的终点。

本轮独立核查已经完成：

- 从固定 GitHub 对象保存 20 份协议、源文件、结果和审计记录，并逐份核对 Git blob 身份。
- 找到原作者保留的既有 RESULTS.zip，以只读方式核对完整 21,510,946 字节、Git blob、SHA-256、2,076 个 ZIP 成员的 CRC，以及 ARTIFACTS.json 中全部 2,075 条成员大小和 SHA。
- 按原包 INPUT_MANIFEST 核对 33 个非二进制成员，含源与支持材料；核对三份实际输入。这里的 33 项不是原报告“27 个冻结源文件”的改写，两者统计范围不同。
- 直接比较 BP 搜索与 plain BP 的初值、24 个更新、终值和两份终点预测，共 28 个文件，确认字节相等。
- 对 384 个搜索候选和 78 个三臂检查点，共 462 份参数数组，直接比较相对于原初始化的 134 个冻结坐标，确认逐位未变。该检查没有冒称重新计算 128 个预检扰动。
- 从完整保存记录重新汇总局部门通过数、选择 tau、轮次时间与安装误差极值，并与摘要、原生 SUMMARY、原始字节核查结果对账。最终 104 项记录一致性检查通过，失败 0。
- 静态核对 forced-drive residual 到自由轨迹误差的有限时域推导，见第 5 节。

上述“通过”只说明这里明确列出的保存证据、算术和合同一致。本轮模型 forward、body VJP/JVP、模型有限差分、训练更新和新回归求解均为 0；它没有重跑原作者的三份离线代数审计。复核源、执行回执和每项检查随包保留。

## 2. 版本、请求和资源生命周期必须分开

原始科学源的入口是 [EXECUTION_PROTOCOL.json](sources/EXECUTION_PROTOCOL.json)、[RUN_PLAN.json](sources/RUN_PLAN.json) 与 [run_comparison.py](sources/run_comparison.py)。原始包和实际结果分别绑定：

| 对象 | 固定身份 |
|---|---|
| 科学 source freeze | 9ea7e0641c721818e683bd2eaa4535f0f1f848e5 |
| 协议 SHA-256 | b51758c59a0676362db6d4043dd1ca2e923437194ee040e8b47d5579d9410d5a |
| 原生 binary SHA-256 | b59c347c1d5afcf71732f693f0e2d063de6a8ea2f673476ad099aec15ced3867 |
| 科学请求 | hcsn-da8d-reflected-comparison-cpu-v1 |
| 原结果发布提交 | c1cf61fe1457baa3c7ce8245bca689873eb06100 |
| RAW_RESULTS.zip Git blob | 4f821e45183f41d8a9a2774639934742deb824aa |
| RAW_RESULTS.zip SHA-256 | 68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f |
| 原结果成员及展开大小 | 2,076 个；39,655,110 字节 |

[CLOUD_EXECUTION_RECEIPT.json](sources/CLOUD_EXECUTION_RECEIPT.json) 记载科学请求只提交一次，最终 COLLECTED，计算成功、远端执行停止、release confirmed。五个原生阶段的实际归档回执均为 exit 0，且没有未知工作尾部。原始 ZIP 在本轮从既有共享工作区直接读回，与上述已发布身份一致，见 [原件核查回执](saved-original-local-v2/RETRIEVAL_RECEIPT.json)。

旧 CLOUD_REQUEST_IDENTITY.json 仍保留 scientific_execution_started=false。那是执行前封存的源请求声明，不能继续当成 d636 的当前运行状态，也不应为了更新状态篡改原冻结文件。当前状态应由后续 execution/result/lifecycle 回执说明。

早期 metadata-only 探测是另外一个请求。其旧 release 返回 FIXED_RUNTIME_NOT_FOUND、效果 unknown，不能追认为当时已成功删除。新 [CLOUD_METADATA_LIFECYCLE_FINAL.json](sources/CLOUD_METADATA_LIFECYCLE_FINAL.json) 记录同一原 ID 的官方只读检查发现 assignment_count=0 后，将预约退休为 RETIRED_REMOTE_ABSENT；remote_mutation_performed=false。这解决了现时预约状态，保留了旧删除调用的不确定性。它与后来正常 COLLECTED 的科学实验不是同一事件。

本轮还确认 ROG 上存在官方 hepta-compute、hepta-colab-account 和 hepta-kaggle-account 入口。没有改 launcher、账号配置、release registry、锁或额度，也没有对上述原科学请求调用 execute、取消或重提。

## 3. 这次比较回答的具体问题

所有臂都使用同一 166 参数 reflected-profile 数值初值、相同物理常数、相同 24×32 个训练索引。仅 upper4×8 的 32 个有效坐标可变；134 个 raw 参数冻结，包括全部 90 个 readout 参数。初值来自已训练的模型，是 warm start，不是从零训练。

两个搜索臂共用方向无穷范数上限 0.01、八个有序 tau、合法性检查与自由 forward 验收规则。候选必须使当前批平均 CE 降低超过 1e-10，且正确数不下降；满足者中取 CE 最低者。plain BP 的查询预算较小，不能当成同查询数对照。

| 路线 | 实际方向与选择 | Body VJP |
|---|---|---:|
| BP search | full166 VJP 后投影/变换到 upper32，负平均梯度乘 0.01，再按共同上限缩放；八点搜索 | 每批 32 次 |
| Direct search | 固定头 CE 目标、可达性限制、forced reflected law、以当前系数为 anchor 的约束回归；同一八点搜索 | 0 |
| Plain BP | 与 BP search 相同方向，合法时直接采用 tau=1，不做候选 forward 或改进门 | 每批 32 次 |

Direct 没有 body 反向传播，但使用解析输出 CE 误差，并通过全网自由 forward 评估候选。称它“全局无导数”或“消除了信用分配”都超过证据。当前 BP 实现先计算完整 166 参数和输入 cotangent，再取 upper32；其时间不是优化后的 upper32 专用 BP 的下界。

共享的方向上限也不意味着共享的实际步长。BP 的小梯度可能根本不触发上限；Direct 的回归位移则可能被压到上限。因此本实验比较的是两条冻结的完整算法路径，不能单独识别“方向质量”或“步幅”的因果贡献。

## 4. 原始结果、完整成本与负结果

下表与归档原生 SUMMARY 对账相符；没有重跑网络。详细原记录见 [保存审计摘要](sources/SAVED_RECORDS_AUDIT.json) 与 [完整 records 结果](sources/saved_audits/records/RESULTS.json)。

| 路线 | Fit CE（256 行） | Fit 正确 | 开发集 CE（1,495 行） | 开发集正确 |
|---|---:|---:|---:|---:|
| 共同初值 | 0.8309671709835369 | 195 | 0.8831609065662771 | 1135 |
| BP search | 0.8304012455510146 | 195 | 0.8825013837894863 | 1133 |
| Direct search | 0.8310530662655956 | 195 | 0.8831634244285529 | 1133 |
| Plain BP | 0.8304012455510146 | 195 | 0.8825013837894863 | 1133 |

Direct 的开发集 CE 相对初值增加约 2.518e-6；BP 的 CE 降低约 6.595e-4。但两者正确数都净减少 2。最终正确数相同，不代表相同质量：Direct 的 CE 比 BP 高约 6.620e-4，逐例错误位置也不同。256 行 fit panel 属于训练序列，1,495 行开发集已被以前研究曝光；这里没有独立测试集结论。

| 每臂原生工作 | BP search | Direct search | Plain BP |
|---|---:|---:|---:|
| 当前批 retained forward | 768 | 768 | 768 |
| Body VJP | 768 | 0 | 768 |
| 已评估搜索候选 | 192 | 192 | 0 |
| 候选新增 forward | 6,144 | 6,144 | 0 |
| 通过局部门的候选 | 96 | 93 | 不适用 |
| 被门拒绝的候选 | 96 | 99 | 不适用 |
| 实际更新 | 24 | 24 | 24 |
| 终点评价 forward | 1,751 | 1,751 | 1,751 |

384 个搜索候选及 195 个门拒绝候选都保留。Direct 选择 tau=-1 共 14 次，tau=1 共 9 次，tau=0.125 共 1 次；不能把回归提出的正方向自动解释成自由网络的下降方向。BP search 的 24 次选择都是 tau=1，与 plain BP 的 28 个检查文件实际字节一致。

五个阶段合计 21,725 次 task forward、1,537 次 VJP。Direct 另外支付 245,760 次 forced phase、61,440 次 forced law step、96 个回归问题中的 384 次 active-set 分解与 RHS，以及目标、可达性和完整记录成本。这些工作不能因 body VJP=0 而记作零。

| 阶段 | 原生训练及轮次证据 wall s | 原生子进程 wall s | 原生子进程 CPU s |
|---|---:|---:|---:|
| 共同 preflight | 不适用 | 0.317185314 | 0.279047 |
| 共同初始评价 | 不适用 | 4.834718554 | 4.684658 |
| BP search | 17.048734187 | 20.783864406 | 20.536275 |
| Direct search | 18.219592977 | 22.238084253 | 21.794484 |
| Plain BP | 2.783270812 | 6.536988473 | 6.477031 |

训练时间已含轮次证据写盘，进程时间还含最终评价与退出。两列是嵌套计时，不相加。Direct 此次训练 wall 约为搜索 BP 的 1.069 倍、plain BP 的 6.546 倍；plain BP 少做了 6,144 次候选 forward，不能抹掉这个预算差异。Direct 保存更多中间证据，也不能由这一次墙钟外推无记录实现、不同设备或优化后 BP 的速度。

原 owner 含归档 wall 为 58.290551245 s，bootstrap 加 owner 为 59.022347630 s。二进制编译另记 7.503311972 s，构建和打包的外围时钟已经包含编译；云分配、绑定、观察、回收与发布传输也应独立保留。一次固定顺序测量不提供时间方差，更没有质量匹配的训练提速结论。

原作者三份离线审计分别报告 records 21,052 项、Direct 代数 36,864 项、realization 2,624 项，一致性失败均为 0。Direct 审计确实做了 408 次 NumPy solve 等新增代数计算；这不是“零计算”。本轮核对了这些记录的声明、来源和相互一致性，没有把这些既有计算冒称本轮重做。

## 5. 数学复核：目标下降如何约束自由模型

[DRIVE_RESIDUAL_PROPAGATION.md](sources/DRIVE_RESIDUAL_PROPAGATION.md) 给出的主线在声明的实数、固定网格、有效状态域下成立。我核对了实际 [hcsn_qvi.rs](sources/hcsn_qvi.rs) 的状态、reset 和 Euler 更新、[reflected_ops.rs](sources/reflected_ops.rs) 的反射上边界、Call/Risk 字段，以及原包 [network.rs](saved-native-controller/network.rs) 的同一旧状态读取、lower→upper 耦合和均值/终点特征；没有发现需要否定该条件性结论的确定问题。

设候选实际安装的有效系数为 θ，forced reference 的设计行为 X*，逆 sigmoid 驱动为 d*。应使用最终实际系数的残差

$$
r_n=X_n^*\theta-d_n^*,
$$

不能用未缩放回归解、尚未安装的方向或另一个 tau 的残差代替。令边界差 B_n 与概率律的 L1 差 E_n 组成 u_n。相同初态、固定 lower 四个 cell、可行的 reference/free 状态，以及全域观察界，给出非负系数递推

$$
u_{n+1}\le M u_n+q|r_n|,\qquad
u_n\le\sum_{j=0}^{n-1}M^{n-1-j}q|r_j|.
$$

第二式由第一式及 u_0=0 逐步代入得到。矩阵非负保证可以保持分量不等式。若初态不同，还必须增加 M^n u_0；本合同不能省略不相同的初始化误差。

人口概率的关键拆分为

$$
T p-T^*p^*=T(p-p^*)+(T-T^*)p^*.
$$

固定 admissible T 是非负列随机矩阵，所以第一项的 L1 范数不超过 E_n。第二项仍包含速度变化和 reset 新坐标的敏感性。原文按列分别处理 active 与 releasing-age 通道，得到最大值上界；再用和代替最大值形成保守线性 M。这一步没有由“概率总质量守恒”推出“整个反馈网络收缩”。

原文的 M 的右下元素至少为 1。这个特定非负上界不能证明严格的全网收缩；也不能反过来证明真实轨迹发散。有限时域上界在不收缩时仍成立，但可能被放大到没有实用意义。把边界差截到已知区间宽度、概率差截到 2，只能防止界值无意义膨胀，不能制造 CE 改善保证。

若所有 r_n 都为 0，在相同初态和该有效域内，递推给出全程误差为 0，forced trajectory 被自由网络精确实现。这是无需 body reverse pass 的一个明确充分机制。一般的低平均平方驱动残差却不是这个条件：不同时刻的残差经不同矩阵乘积影响最终和均值特征，需要保留传播权重。

再看固定头。以目标 logits 为参考，设其概率为 p*，标签为 y，自由候选相对目标的 logits 差为 z，原始到目标的 CE 降幅为 D，q=p*-e_y，则有精确恒等式

$$
\Delta \mathrm{CE}
=-D+q^Tz+D_{\mathrm{KL}}(p^*\Vert p_{\mathrm{free}}).
$$

Hoeffding 范围界及 log-sum-exp 的最大位移界给出可用的保守上界 U。因此平均 D-U 超过既定阈值是批次 CE 改善的充分条件；不包含正确数门，也不包含未来任务收益或独立开发集改善。原保存诊断中 4 个候选满足所计算的 CE 充分条件，另有 92 个不满足该充分条件却实际降低 CE，均不矛盾。不能把充分条件未满足称为必要失败。

原文还明确实际 binary64 字段计算存在 Taylor/expm1 切换与舍入误差，严格数值结论需要把已验证的每步字段、边界、概率误差加入递推。本轮没有构造 interval enclosure，也没有把完整传播界实际应用到全部候选；因此不称该推导已证明这次实验的训练收敛、连续 PDE 极限或部署性能。

## 6. normalized-BP 后续目录在本快照中缺失

d636 的 README 和结果评审链接到 ../reflected_normalized_bp_20261221/，并叙述独立归一化 BP 后续。但固定快照中：

- README.md 与 EXECUTION_PROTOCOL.json 的精确路径读取均返回 404。
- root 提供的完整 tools tree 为 6b375d00dd6383609cb9b15c96e03b35baabf374，837 项，truncated=false。
- 对全部路径检查，没有 normalized 名称匹配，也没有该目录。

这构成明确的交付和可复现性缺口，而不是已完成的第四臂。可能存在其他工作区的准备稿，但本快照未提供可执行源、二进制或结果身份。本轮没有根据文字自行重写这个算法，也没有把原来三臂的选择规则更改后再运行。

下一次合法执行至少要先交付精确目录、协议、完整依赖、输入、binary 身份和独立请求身份，并核对该请求是否已被其他工作推进。方向归一化是一个有意义的后续研究问题，但属于自适应 follow-up。即使有相同提议半径，也不自动具有相同选中步长、合法候选数、总查询数、终点质量或运行时间。

## 7. 读取失败、检查修订与成本保留

本轮先发生四个只读获取失败，原记录保留，没有据此重跑科学实验：

| 尝试 | 实际身份或终态 |
|---|---|
| main 本地 Git 对象提取 | 1a29c6a70d7-d253-8440；取到前三份文本后 timed_out / 124 |
| main 固定公共 raw URL | 1a29c702370-d253-84fa；timed_out / 124，未取得完整原包 |
| gh 固定 metadata + raw blob | 1a29c74ecb4-d253-8567；metadata 成功，raw 转送 exit 1；HTTP/2 peer CANCEL，wall 35.167995292 s |
| 单次标准 JSON/base64 + HTTP/1 适配 | 1a29c78ad9d-d253-85c0；exit 1，读取流错误，wall 53.362001458 s |

这些是获取与观察成本，不是训练成本，也不证明原 Colab 科学任务被取消。之后直接只读已存在的原 archive，避免继续网络转送。没有恢复退休 target，没有更换权限或资源预算。

原件检查首版因本轮新检查脚本的路径正则双转义，未选中参数数组而失败，wall 0.904335920 s。修正新 v2 后实际 exit 0，wall 1.787421347 s、CPU 1.784054993 s。原件与首版脚本/失败回执均保留。

元数据检查首版错误要求“摘要对象”与“包含逐轮明细的完整对象”整体相等，发现一项结构差异；共同数值字段没有冲突。新 v2 改为核对共同字段，并从全部轮次明细实际重汇总摘要的接受数、tau、时间和误差极值，104 项通过，wall 0.077337541 s、CPU 0.077338458 s。该修正没有忽略或删去额外字段。两版源与输出全部保留。

## 8. 对原目标的含义

这次原件支持“可编程神经算子内部可以进行直接编辑并实际执行”，同时明确否定了“只要省去 body BP，这条 Direct 路径就已具有质量或训练时间优势”的推断。它尚不建立通用 foundation model、从零学习、跨模型能力汇总、独立泛化、标准 Transformer/SNN 对照优势或 HIA 训练加速。

生产侧的 source-aware readout、固定原始 anchor、持久模型采用与来源撤回，是另外一条工程证据链。不能用小型 HCSN 科学试验替代真实 owner、epoch、当前来源、发布与采用边界；也不能用生产采用测试的通过替代这项研究的性能与泛化证据。

本轮完成的边界是：原三臂请求去重；完整现存原件的独立字节与选择性结构复核；真实负结果和完整成本的对账；条件性数学桥梁的静态复核；明确识别 normalized-BP 在固定快照中的交付缺口。没有重复训练、没有删除原始失败，也没有宣称剩余科学 blocker 已全部关闭。

