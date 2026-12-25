# Visibility 位条件组合：来源、同 μ 构造与可执行边界

## 结论和当前状态

本后继把固定的七个完整策略，按请求输入零起始第 64 坐标分成两个合法可见状态。它不新增 encoder、不改七组网络参数、不按 ID、标签或目标选择策略。这个可观察性结论只适用于原 corrupted-digits prototype 明确提供 visibility mask 的输入合同；没有证明一般真实图像、音频或全模态请求已提供同一个坐标。

原 12 维纯矩阵核心已由 Root 报告一次实际 V8 资格 28/28；这不代替本后继的新字节提取与矩阵构造资格。本稿及新 Python/JS 尚未运行，实际 partition、feature H 与条件 LP 结果均未填入。旧七列 constant LP 的真实最优值保持历史事实，没有重算或改写。

## 1. x[64] 的具体生成来源

固定 normal ref 94c2ca2f5cd1de0fa980e65ec8d8ef9c7589652c 的 joint_control_digits_20261220/data.py，blob 3f24fda8fe94498545667a80a836f216fb7eee70，6356 B，SHA256 9c949c117fd3a860b5baef521c9dd9e520acc10b5c2366d4628dcfec7b5d53db，已全文读取。准备摘要指定的 source commit c02642f8d4333d7af066cbd2c30be98c1d0e599b 中同一路径也已全文读取，字节完全相等。

prepare 的顺序是：由 [20261220, original_sample_id] 初始化 RNG，选择噪声 sigma，生成固定长度 Gaussian 噪声并裁剪，然后执行 visible = rng.random(64) >= 0.3。它把 noisy*visible 写入 x 前64列，把 visible 写入 x 后64列。因此 x[64] 是请求中第一枚 visibility bit，并非评分函数的输出。

visible 的表达式与分支不读取 clean、label、目标评分或模型未来输出。clean 只参与前64个观察像素的加噪，labels 参与事先固定的分层划分；这些事实不能被误说成整个数据制作没有使用标签。ID 参与原离线固定 RNG seed，所以本稿也不声称 mask 与 ID 在统计上独立。后继只读取收到的 mask 字节，禁止依据 ID 重生成 mask 或建立 ID→动作表。

原准备摘要 blob 0168bffe3efd5f2e357efdb88a3f9e7eb47e071a，3406 B / 8e94e107bcfe4f784c611f9f4e8b89cd99367eefe111ae991c463a5404849982，记录同一 commit、1078 个训练样本及 train.npz 的 912e9076… pin。其 x 数组身份是 befdfab7b21f5eca13543150e94af644bdd30d3a23bd2b18f30d5308ca85bf0b。该身份按原 data.py 的“排序 JSON shape/dtype + NUL + C-order 原字节”定义，不是仅裸 payload 哈希。新提取器重新核这个精确身份。

原完整 archive 的 TRANSPORT_RECEIPT，blob 65fc25d09ddc781f31979a986a6ae460a217eeb4，262115 B / 33509585b79aa4e14d099f8ea1c751fae5083dda67e175c032c5d91902d70d44，同时保留 src/data.py 及 data/train.npz 的上述完整身份。它还给出 data/manifest.json 25871 B / 7fbdc483ffc253ed9f2a6ff94fb00db064107b47a568b83c049633473bf30e9b 的成员身份；本轮没有提取或全文读取该 archive 成员，故不把它列为本轮已读正文。链路消费的是已读源、已读准备摘要及固定数组/文件身份，不把一个未读取的 manifest SHA 冒充其内容已证。

## 2. 模型何时能读取这个信息

已读 model.py blob 6653e8041cc9214523510f2f23d6d7df3e412929，10136 B / 0bb7226a00ab257126227f1a4bbece4f33d604c3db7c15425255ea7bf4a82f16。draft(inputs) 先要求 [N,128] float64，直接将 inputs 送入 encoder；tree(inputs)、action_probabilities 与 terminal_mass 都不收 target/label。target、label 只通过 reward/flat_rewards 进入终端评分。这不是仅依据文档名称推断，而是实际函数参数与调用链。

common.py blob 1a8104b54f489ba08e613c5337a436985082496d，7157 B / 17515a801cef2f56fb6a0d97f2ec737b732f335399d718314c5a836c53be5952，保持 x、target、label 分开的 tensor 数据入口。原 rescore plan c50e642275d819c5dfe7778df56f14444286cc43，32143 B / 382d4175b23c9aed884416544fcd5fece2020fc95e69a964a42118a595a3b4ce，明确七列共用这些 model/common pins、同一 P1078 与 C512 原文件。

原协议 d8e426c4372c10199eee3079ed0b675abc6dce4c 与低成本协议 d681c25197e6c6bd0ea54899deda479f9b5a6bc1 也明确：输入为观察像素与 visibility；ID、标签、clean target、sigma、分数与未来输出不属于模型特征。本后继的策略选择时间早于完整策略的 encoder 和任何后续网络调用，因此只读已经给定的 x[64] 合法。把这个选择移到模型输出后、换成 target-derived gate 或额外运行 encoder，都不在当前结论内。

## 3. 实际字节提取门

P 为固定 train.npz 211074 B / 912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5；C 为固定 data.npz 101091 B / 1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47。EXPECTED_PLAN.json 是原实际七列表的23781 B / 1aa39e6a671f8de5c4b243038d2e1cb0a759459ddbc0909dab31c16425f8eb1c。所有原1078/512 ID及顺序保持，不抽样、不删行。

visibility_feature.py 在任何 JSON/ZIP/NPY 解析前核这三个完整字节 pin。NPZ 中只打开 x.npy/id.npy；完整 archive 的读取和哈希当然覆盖其压缩 target/label 字节，这一物理读取明确计费。它不打开、解压或解释 target.npy/label.npy 的 payload。

NPY 只允许小端 f32 x 和 i64 id，固定形状，v1/v2、≤1024字节 header、严格 bool 的 C/F order。F-order 按字节重排到 C-order，不将 float32 转换成另一个浮点格式。全部 x 字检查有限 [0,1]，后64列只允许 +0、−0、+1。只有第64列进入 gate；−0和+0同为状态0，但原词仍保留。

C 的全部 canonical x 字节必须等于 P 前512行，ID完整序列与两个既有 raw-ID SHA均必须相同。C/P join 使用 ID 只为了核身份；最终 gate 位从对应 x 字节按行号取出，不从 ID 推导。输出保存 raw-word hex、bit、完整 IDs、数组与来源 pins。没有 hash、cast 或缺省操作能把非二进制值自动归为某一格。

八个新 synthetic 字节例覆盖 C-order、F-order/负零、dtype拒绝、非bool order拒绝、非二进制mask拒绝、NaN拒绝、重复ID拒绝，以及 target/label 故意为无效 NPY 但未被解压解释的正例。它们不读取实际 P/C。实际 feature 值只有 Root 新运行并完整核收后才能填入 binding。

## 4. 两块有限问题及同 μ 公式

设 s_i∈{0,1} 是固定可见位，w_{ra}≥0、Σ_a w_{ra}=1，a=0…6。变量 y_{r,a}=w_{r,a}（a=1…6），w_{r,0}=1−Σ_a y_{r,a}，共12个变量。每个输入先按 s_i 选择这一行权重，再选择一整个原策略；不在七个网络内部混合张量或逐层换策略。

用精确整数表示每个保存 binary64 值乘2^1074。主目标系数 C_{ra}=Σ_{i∈P}1[s_i=r]M_{ia}。归一化分母始终是整个 P 的1078，不是各格样本数；空格的完整系数为0。

对 C 大小 K=512、每个顶点k及四指标j，令 Δ_{i,a,j}=v_{i,a,j}−v_{i,0,j}。矩阵系数为
A_{jK+k,6r+a−1}=(K−1)Σ_{i∈C}1[s_i=r]Δ_{i,a,j}+K1[s_k=r]Δ_{k,a,j}。
其统一分母是 K²2^1074，恰为 μ_k=(511/512)uniform_C+(1/512)δ_k。代码没有在每个格内重新归一化 μ，也没有只检查各格自己的顶点。

独立 rawMAC 使用同一式，保留全部512行。moment 的 T_{k,r,a} 用 M 代替 Δ，所有512 ratio 直接由 Σ_{r,a}T_{k,r,a}w_{r,a} 与 baseline 比值构成。saved_normalized_MAC 与 rawMAC 不相互替代；前者仍是原第四指标，后者为额外准入。

当 w_{0,a}=w_{1,a} 时，两个 mask 相加恰为1，因此 C、全部2048行、512 raw行及全部512×7 moment 分量逐项折回原六维表。新实现用精确整数另做这个完整 constant-collapse 核，共18951次等式比较。原 admitSevenCatalog 三源完整复用，仅调用其准入/系数构造；没有调用或重跑原六维 solver。

## 5. 精确与候选的职责

新 builder 最终调用已固定的12维格式核，保留2120bit系数门。候选只是产生最多一个12行basis；所有最优性仍要求25个12阶det恢复、完整 primal/dual、两块原14列对偶、零gap及所有原硬行。65536bit算术与位界只沿已冻结核心；本包没有把旧32768bit资格推广。

新4个 builder 例分别检验可见位条件改善而constant目标全打平、交换位标签时同样改善、所有bit相同则空块并折回constant、非二进制位拒绝。小例固定表的 conditional objective=1/2、ratio=1/2，constant objective=1。它是系数构造 oracle，不是真实七列表的结果，也没有重复原理论中另一个“constant只有baseline可行”的反例。

## 6. 新费用与失败边界

提取：两archive、8 central成员、只解4成员；32次member read预约、1 MiB解压预约、831000个实际选中NPY字节（包括headers）、4096 header字节、512 AST节点、203520个x词、101760个mask词、1590个ID和1590个feature词。canonical payload总826800 B，完整C-prefix比较262144 B；哈希≤8 MiB，主工作20秒，feature JSON≤64 KiB。文件读取、Python/源码身份与结果写入由薄外层另计。

JS准入完整保留原catalog work；额外重新解码37730个固定P词，避免访问旧函数私有 decoded 列表。额外输入≤128 KiB，新增整数容器总预约≤131072 cells，新的构造/恒等核使用单独已固定1M-operation work；候选与exact再使用各自原有限work。所有阶段共用更早20秒deadline。归一化残差仍由原admission保存，不能假设旧保存MAC精确等于raw/18000。

实际 binding 必须由 Root 对新的 feature完整原件、producer RESULT/MF、实际完整H及固定模块/source freeze 填入。空binding拒绝。JS核消费Root冻结的字节pin和声明，不伪称它自己重新读取NPZ或远端H。未取得实际feature闭合前，不运行实际条件candidate。

## 7. 推理与科学范围

一次读取4字节mask词、一次二值判断、两行权重的选择不增加 linear MAC，但仍有读取、比较、取样和调度成本；当前没有把它们填成实际零费用或声称部署完成。所选完整策略的原encoder/continuation MAC不能复用另一个策略的结果。新增 encoder、输出后才决策、依据标签查表或外部新数据均需另立合同。

精确结论只针对同一epoch、固定binary64保存表、一次root可观察bit与其两个有限simplex。它不证明 q+ machine law、神经参数全局最优、holdout泛化、真实端到端训练或全后端HIA闭合。前面的原40项worker失败、薄caller未成功父以及原科学端点证据均不被本包改写。
