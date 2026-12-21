# Full93 提议起点的有限 video-null 修复

## 三个身份

原半径中心始终为 677ddee8…；ROOT 现正式保留的 filter 参照为 quarter 129e5fc1…（ROOT 5bf03036a6a86e4d75a32eeaecf4202a581f443d）；本次仅用于 fresh forward/VJP、b=κ−Q 的提议起点为被原 H/S 拒绝的 full93 acac6818…。三者不能合并。未得到 θF；这不是目标三臂训练。

## 有限方向族

在 full93 的八个已计费 quality 图中取得首次 video ±innovation 的 16 个实际 private input，每个16维，附 bias1形成精确有理 X(16×17)。按最左非零 pivot、最小 free column 的 exact RREF 固定一个 null 向量；以最大绝对坐标正规化为1、首非零取正。并保存其最近偶数 F64 表示、所有非零下溢以及 Xz64 的精确残差。rank≤16只给实数零空间，不给实际机器不变或有益方向。

重新计算全部48条 native F64质量VJP，不复用旧g/A。legacy质量沿R3已审API固定原 leaf mass，同时保留head→feedback→flow→后继head的完整媒体链；continuous沿原完整质量链。c2/video的C和legacy两条g沿z64的最大绝对斜率作为固定row得分，12288个row全部评分；按得分降序、pixel index升序取48个有对称box余量的row。全部得分为0时如实记录，不能称存在改善。

每个column只支持一个video输出row的16weight+bias。统一二次幂缩放（33个预定shift 0..32）使实际represented17词的精确平方和≤ρ²，且逐词绝对值≤min(1,4−|θfull|)。不用逐坐标headroom乘法破坏null向量。F64缩放下溢仍记录，实际represented residual重新精确计算。48列支持互不重叠。

保持原ρ=(127−ceil(1024||θfull−θ0||₂))/1024规则，并消费cold原精确范数。L1(c)≤1使理论总方向L2≤ρ、box有界；实际F64组成后另算816词的精确范数，再保留最终全827123 F32词相对θ0的原1/8门。三角界和1/1024余量不替代实际门。

## 单次求解与真实验收

从同一新48VJP重新计算全部2304个 GᵀB，每项按17个支持词顺序分开乘加。一次原signedκ LP（t坐标正规化、最小t、L1≤1），原96行全部保留；不沿用R3历史Ê、K或affine guards。将数值候选cleanup后按保存A精确有理检查原单位t与L1，保存weakdual，绝不称hard质量证书。

只生成一次D和原三λ=(1,1/2,1/4)，从full93写入。非selected参数原字copy，含−0；四科学保护块仍与θ0原字相等。所有三点均重新生成8完整树、3law/96质量/domain/text/actions、原θ0范数、public alias/partition及H/S。Hbar/Sbar唯一取quarter；不能用full93较差H降低接受要求。

实际first-video payload/head反馈、全部9 actor/state、非video payload与质量的逐字/精确相等另作条件验证。条件全真才可使用“路由与其它模态不变”的定理；失败必须显示，不能拿实数null证明掩盖。原科学接受仍是原96、domain/protection/norm及固定quarter H/S，不以新的算法条件暗改原问题。所有被接受点须独立cold三点全量重建。

## 为什么仍可能失败

若后继private view全在rowspace(X)，该nullspace对所有video输出都无理想变化。即使不在，chosen单null向量或48个row也可能不足；还有other contexts/video原门约束。F32写入/linear/tanh量化可能破坏首阶段不变，或方向不足以跨有益整数SSE阈值。因此不存在自动可行性声明；本轮只检验一个受限、有限、可审阅方向族。

## 有界新增成本

48 full native F64文件317615232 B、8 fresh forward29182848 B同原规模；2条score读取加48条matrix读取=50×6616984 B。score417792个F64乘项，2304稀疏收缩共39168乘项；组成816乘项。exact RREF/representability/48column norm与residual一律同200000乘除/32768bit上限（未实测），8个17词norm fixtures另136平方。最多48×33个norm试算；无候选、无additionalforward、无搜索型增大rows。

沿原parent180CPU/240wall工作与189CPU/250wall出版、whole cgroup包含唯一LP child、1GiB实际内存、512MiB产物。主总量可能仍由freshVJP/真实codec与cold支配；不凭稀疏矩阵承诺完成或性能比例。完整PROCESS和source闭包后才可由ROOT运行。
