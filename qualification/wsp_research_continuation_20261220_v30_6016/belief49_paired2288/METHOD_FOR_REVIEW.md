# 同平台 BP4 / 固定 B49 候选：原 2288 状态配对前向验证

状态：准备稿；未运行模型、求解器、训练或新的数值端点计算。此为新配对问题，绝不重投旧未知 single-unit / joint-Q+B 科学身份。

## 科学问题与冻结对象

唯一候选为 b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb，来源是原一次 B49 LP 和已完成的真实 SAME50 门。基线是原 BP4：1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134。不能按本次2288结果改参数、再解LP、改变标签、筛选状态或选择新的checkpoint。

恢复的 X85 为1555840字节/68a8ce70ef1aaf8937c26ba4182b24fb57bb50563756d7a3b381458867539abe。来自原完整8750966字节/27525ea587acbcb8c1b104b1bbe4b3ec502c7b56970ca538b01ce02e8aab37bd的Library包；353内容和1个总manifest已逐SHA核对。没有重新public43、represent或压缩测量。

原 MASKS、LABELS、ROW_IDENTITIES 共2288行保持原字与顺序，前1387行为design161，后901行为fresh128。这里的fresh128是已经曝光的历史域名称，不能把本实验称为新的OOS。原mask静态计数为每模型7582个竞争比较（1372行5个合法动作、654行3个、262行4个）。合法动作按原索引升序处理，同分选较小索引。

## 真实表达式与“完整”的范围

本门覆盖冻结输入X85上的完整85→48→4神经前向；不是从raw world重跑represent，也不重新计算解析算子、mass33、bank9或value/transition law。原joint_deploy.py的表达式为：

    h = np.tanh(w1 @ x85 + b1)
    out = w2 @ h + b2
    p = float(1 / (1 + np.exp(-np.clip(out[3], -700, 700))))
    q = [0., *out[:3].tolist(), 1-2*p, 2*p-1]

先逐字确认候选所有非B字节与BP4相同，包括完整w1/b1。因此每行只计算一次共同body，再按固定“BP4先、候选后”顺序分别执行两个完整4输出head。H共享是明确的公共子表达式复用，不声称执行了两次body。所有矩阵运算仍逐行GEMV，不改为batch GEMM。

原R checkpoint仍绑定；候选完整196参数（含四偏置）的精确R4范数重新核一次，并与已保存SAME50门的精确分数一致。候选原字不变。BP4全4324参数及候选head196参数的实际F64数组，总4520个字，以纯整数F32 exact-lift逐字检查；±0与次正规转换覆盖，但不宣称全域FTZ/DAZ控制。

## 首要结果与严格边界

主结果报告两个模型在全部2288目标上的匹配数；列全所有“基线对→候选错”“基线错→候选对”“两者仍错”“动作不同”状态位置，不以净增加掩盖回退。分别报告design/fresh和原SAME50子集，三者均事先固定。验证成功的强条件为全部目标通过；保护条件另列“没有基线已正确项回退”。运行成功和质量成功分开。

每个模型分别做原合法argmax和独立target-vs-competitor比较；对索引小于target的competitor用严格大于，其余用大于等于。两套结论必须一致。所有合法动作保持原集合，不换成更有利标签。

两个模型在相同H、当前数值平台、固定调用顺序下配对。Q0..3的9152个原字进行成对比较；任何差异完整保留，不能默默用一臂的Q覆盖另一臂。当前H与原保存H的109824个字也全部比较并保存差异mask，但历史H不同不自动判新平台计算错误，不替换旧LP输入或重跑以求匹配。

原SAME50的两组保存Q和profile作为历史参考。比较当前50子集的原字与历史原字，历史profile差异保留。真正的同平台对照来自本次共同body的两个head，不来自历史46/50与新50/50的直接拼接。

本门不执行DP，不输出“已验证NDU提高”。动作变化本身不等于价值收益；即使动作相同，若下游使用Belief改变law或终值算子，也不能据此自动继承旧价值。原law、收益语义、世界、Reset/停时闭包均不修改，本门没有重新资格它们。没有新的OOS、全域FP或生产部署资格。

## 预注册次数

| 项目 | 最大且成功时完成数 |
| --- | ---: |
| 公共body逐行GEMV | 2288 |
| np.tanh向量调用 | 2288（共109824元素） |
| BP4 / 候选四输出head | 各2288，共4576 |
| clip / exp / sigmoid | 各4576 |
| terminal表达式 | 9152 |
| argmax行 | 4576 |
| argmax内部比较 | 15164 |
| 独立target比较 | 15164 |
| 同行非B输出字比较 | 9152 |
| 当前H/原H字比较 | 109824 |
| F32→F64实际参数存储字核验 | 4520 |
| 候选原完整196维精确R4门 | 1 |
| 新represent/public43/解析算子/DP/世界/标签/候选/LP/反向/优化器 | 各0 |

不为失败项追加forward，不调平台、不换精度、不按差异重跑。全部处理顺序为0..2287。实际started与completed分开；调用前intent不当作返回确认。

## 数值与资源封套

复用已实际通过的数值profile helper与原F32整数提升门。科学源码在NumPy导入前验证CPU45/46、wall由外层60、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单affinity、nice15及六项线程环境1。真实threadpool_info、fegetround、Python/NumPy/BLAS/libm/libc映像均记录，前后profile须一致。loaded-libc RTLD_NOLOAD cache只用于避免threadpoolctl额外fork，原线程数查询不修改。既有libseccomp禁止额外进程/线程/网络/io_uring；无安装、SDK、求解器导入或额外child。

内部CPU39秒、wall49秒为提前失败检查；不是另一个kernel总额。旧2288body实际CPU2.919202627秒，旧50head实际CPU0.667644304秒，只作成本参考，不声称新组合已经测量或硬保证40秒完成。预算超限保留原结果，禁止自动增加限额或重试。

采用紧凑8字节事件journal：逐行body两操作、双head各8操作及行边界共38事件，2288行共86944事件/695552字节。事件由(row, arm, op, phase)和保留位组成，文件偏移提供序号；每个操作的started/returned分开。原raw H/Z/OUT4/p/Q、两个动作及匹配/比较字节数组完整保存。每行摘要最多192字节，完整身份引用固定ROW_IDENTITIES输入。

worker所有原输出总额限3670016字节；单件≤4MiB；最终固定OUTPUTS.zip≤4MiB、ENTRY_RESULT≤64KiB，含SDK两份≤64KiB保留attestation仍在8MiB总回收预算以内。逐行同步不写巨大的重复计数字典。正常完成或可捕获失败均封包；硬终止可能留下部分原件/缺最终归档，必须按normal collector实际回执标不完整，不能补跑。

## 标准云路由与待选物理执行地

优先标准hepta-compute v14 private-input：≤16文件、单件≤4MiB、合计≤8MiB；X85满足合同。旧测量的inline812668>262144仍成立，不绕过内联cap。已安装private协议SHA c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae；源码完整静读。

本轮两次旧private stage在ConnectionError附近失败/未知，未闭合完整private archive→child→attestation资格；B49和SAME50是inline成功，不能替代private staging资格。新的phase sink只有隔离fixture的11项功能结果，尚未安装。当前“有正式接口”与“该输入链已实证成功”必须区分，不能声称Colab永久不可用。

本稿先冻结同一科学核心与完整数据，准备普通private入口；若root选择有具体原因的有限local CPU封套，需另冻结唯一物理执行地、解释器和完整argv，明确不是Colab结果。两种venue不能都执行，也不能在科学unknown后换venue重跑。此稿不发任何plan或科学调用。
