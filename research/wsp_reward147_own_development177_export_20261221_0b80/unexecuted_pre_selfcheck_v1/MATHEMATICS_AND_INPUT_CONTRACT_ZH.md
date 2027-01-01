# development177 的 reward-only 147 参数允许输入导出合同

状态：仅源与协议准备。没有执行实际世界导出、模型、隐藏层、head forward、DP、拟合或新候选。此前只读元数据选择 H `1a29c6b20d9-d253-8458` 已 durable exit0；该工作只读原四份 manifest/protocol 与归档 index，未打开任何科学 payload。

## 1. 精确输入轴与来源

固定原 development177、76,984 状态，全部已曝光；两个 64 世界集合不进入构造。完整选择清单为 `SELECTED_INPUT_IDENTITIES.json`（486663 B，SHA256 `2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30`）。它包含 1254 个对象、32809778 B：每世界 public/states/masks/root、缓存 forward50、H48、原 out4、父动作、own 原图及父 own canonical remaining VALUES；另含父/reference 实际参数与八个源码对象。

来源为完整旧196归档（152472944 B，SHA256 `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641`）的明确内容地址，不根据本次数值挑选对象。源事件 v3 protocol `3c58812c8282cc15b8cfcf852a8e1f3117e1ea9c273a0002c25ca89deed5105a` 已完成原301块复用与4世界接续；不把旧未完成 v2 application 当全量封存。

父 canonical VALUES 确实单独保存。首例 `evaluation_inputs/01510` 是 own canonical 父值（2226 B，SHA256 `51174f19988b555e5e5ff06bb886b3564466916266f1502f6dbc0ca3a88c6e8c`），不是 legacy terminal-reward-word 值，也不是 C 最优值。每个原源路径与内容地址都在固定清单中。

预备复制器只从原 ZIP 读取列明的1254个 member 原字，核 SHA 后放到独立 allowed 目录。科学导出器只获此目录、清单及冻结源的读取权限；原 ZIP、原联合评价目录、independent law、truth、R3、C optimal 标签和两个64集合不在读域。复制阶段不解压 member 内 gzip、不解释图或价值。不得将整个原 ZIP 暴露给科学进程后仅依赖文件名自律。

## 2. canonical own 奖励和父策略核验

每个存储 binary64 mass、posterior、fee 先转换成其精确 dyadic Fraction。合法 continuation 行按 `p_e=mass_e/sum(mass_row)` 精确归一化；保留全部原边，包括零 mass 边、child、即时 fee，要求严格前向 DAG 和 tick+1。没有累计费用状态要求。

终点 canonical 奖励是 STOP=0、SUBMIT_0=`1−2p`、SUBMIT_1=`2p−1`，这里 p 是 own 图保存的 posterior word 的精确 Fraction。旧浮点 terminal_reward word 仅验证有限和轴，不用于 canonical 计算。

对全部合法动作作一次保存值代入：`Qπ(s,a)=Σ p_e [Vπ(child)−fee_e]`，或对应终点 canonical 奖励，再得到 `Aπ=Qπ−Vπ(s)`。父动作必须合法，并严格满足 `Qπ(s,a0)=Vπ(s)`、`Aπ(s,a0)=0`。这是对已保存父值的全状态 Bellman 等式核验及一步 advantage 计算，不做 maxDP、策略评估递推或重新求值。严格 DAG 保证通过所有父等式的输入 V 唯一对应该父策略。

## 3. 六动作、147坐标与真正 producer

原源码 `joint_task.ACTIONS` 为 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1。实际 head 是四行 W2[4,48] 的48项矩阵点积，再分别加 b2；第四行经原 sigmoid 得到 p，完整 Q 为 `[0,q1,q2,q3,1−2p,2p−1]`。first-legal 按0至5扫描，只在严格大于当前分数时替换。mask 必须与原 pure `legal(public,state)` 相同。

147 可编辑坐标依次为前三行每行48个W2字再接该行bias；Belief的48个W2字与bias共49字逐字保护。safetensors body 的192个W2字后接4个bias，与 theta49 的行内交错排列须逐字互相重建。父原头SHA `05ba53e319dc0bec062edb0dd69738d6717a3ff67f7a13823635428c14cb222b`；direct_q147原头SHA `73312ac8558e9534c11b01d7ecb40487d47bdc9e6a09a50170c3edbace7cf960`。

原 theta49 父SHA `97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8`，reference SHA `b078c4a008961cce7044f6588b0fdb558c5dadc93b49f2833206a9da74145380`。精确 reference 差必须由两组实际参数字相减，不读取浮点 subtraction 保存的 EFFECTIVE_DELTA 作为精确差。原半径平方固定 `7473634191514381335401/18889465931478580854784`，需同时等于父前三行参数平方和除4。

令 φ=[H48,1]。WAIT/READ/REPAIR 的理想实数 head 对参数具有对应49维 block 系数 φ、固定 offset0；STOP和两个提交方向对147坐标的系数全0，固定分数取缓存父 Q。用于安全半空间的局部仿射表达为 `Q_parent(a)+F_a δ`：前三动作 F 为相应 φ block，另外三动作 F=0。它在δ=0与实际父分数逐字一致，但不能冒称对任意δ与实际 F64 48dot+bias 等价。后续参数必须另经真正 producer 检查赢家；本导出阶段不做该 forward，也不把线性可行当实际动作已通过。

## 4. 含零安全半空间

对每个负 canonical advantage 的合法动作 j，以父动作为 a0。父实际分数差 `g=Q_parent(a0)−Q_parent(j)` 必须非负。若 j<a0，first-legal 意味着 g>0，固定保护 margin=g/2；若 j>a0，固定 margin=0。输出

`(F_a0−F_j) δ >= −g+margin`。

所以每个右端均≤0，零参数差始终可行。不要只为三个 continuation 动作生成约束：STOP和两种提交也能是负 advantage 动作或父anchor，必须通过完整六动作 F 映射处理。稀疏行只需最多两个49维 block 和公共 φ，不建立几十万行×147的 Fraction 密集矩阵。

若后续实际 F64 新赢家在每个状态的 canonical advantage 均≥0，有限 DAG 策略改进给出同一 own-law 对父 E6 的均值非回归。该结论不包含 R3、independent law、CVaR、价格或生产 NDU。原 UNKNOWN 费用资格不参与此 reward-only 合同；即时费用来自已冻结图，累计费用在合并状态上是否唯一无关。

## 5. 预算与交付边界

元数据明确最大1035状态/世界，输入最大单对象306333 B。拟议 opaque preparation 为单核 nice15、20/21 CPU秒、外30秒、512 MiB、输出64 MiB；拟议完整导出为单核 nice15、60/61 CPU秒、内80/外90/H120秒、512 MiB、输出256 MiB，每压缩文件≤4 MiB、每个解压/编码case≤16 MiB、终末保留512 KiB。输入数据32.8 MB超过当前Colab私有输入8 MiB总帽；最终执行路线与一次身份须由父代理审核，不把旧 UNKNOWN 资源当可用预算。

Fraction 标量上限16384 bit、运算前32770 bit、整数词法4933位、总精确操作20000000。每个数据文件、参数、源码、mask/动作、canonical父等式、全合法一步标签和所有安全行都要有保存记录。预算不足、标签不符或数值身份不符即失败，保留进度与原字，不改门、不更换集合或静默丢行。

输出是后续已单独资格的投影算法所需只含 own 的固定输入与核验材料，不包含新候选、解、模型质量结论。原32个投影合成问题与12个实际字布局夹具的成功不能代替本批实际动作验证。
