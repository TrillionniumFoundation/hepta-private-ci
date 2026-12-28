# 唯一固定 Joint Raw-Gain 向量资格

状态：SOURCE_ONLY。科学与 H/normal START 由 root 唯一负责；作者只写源、核原来源字节及 AST/compile。不运行本矩阵、候选、量化或训练。新 profile 为 `ndu.mm4.joint-raw-gain.flow-qualification.v1`，key 为 `ndu-joint-raw-gain-first-29c21622-v1`。旧 H2/paired/portable 不变。

## 固定矩阵与先后顺序

原 B2 shared checkpoint 全58数组与原23块/kernel从已核源恢复，不选择后生最优权重。只用原 ordinal2/3：P18_08、P31_06。每行原 root+四静态 candidate 后，按原 decision/kernel 计算全部四 law；仅固定 mode0、sign+1 走16tick，得到本原语固定 parent。原旧 control 权重不更新。

按以下10案固定顺序，各案两行：center、zero_gain、generator_minus、generator_plus、gain_minus、gain_plus、physical_minus、physical_plus、raw_minus、raw_plus。center gain=(1/8,3/16,1/4,7/16)，duration=1；zero_gain全零。四类方向/掩码在所有端点前冻结并保全，步长2^-15，见 gain_directions.py。禁止重新抽方向、步长、样本、tolerance、gain或重试。

center 每行做一次完整 VJP；另外18个 row forward不做反传。20个 row forward 全部调用四旧 candidate，合80；warmup额外10个 candidate、32ticks，不计入80而消失。中心 VJP 共8个 candidate PB、2个 readout PB。四方向各用 N2 ± 值与中心 N2 directional bar 比较，共4项经验门。结果负面或资源失败也完整保留，不更换设计。

旧 Recorder 完整输入65调用、checkpoint61调用、warmup每行44调用，共214调用。原输入流程有8次真实 public observation decode、8次F32 promotion；没有新 encoder forward。primitive本身没有 native C0进程、LINEARIZE/VJP wire、target释放、hard serializer 或 hard score。旧 text.forward 内部实际产生 winner 诊断，不能因此声称没有任何 argmax 算术；它不是新的 emitted payload/质量评分。

## 固定调用预算

成功路径20组候选主算术共5,794,400次列明乘法、6,092,640次列明加法；原 candidate numeric tanh为298,240次，新增混合 raw 的 numeric tanh另298,240次。原 head/初始化/QVI/stencil、所有PB、seal、哈希、typed I/O有自身完整返回和源路径；这两组乘加计数不是总 CPU 指令或实测耗时。

四个 physical endpoint 额外重算4个 readout/head composition；warmup4个 composition。原 head每次31360 numeric tanh，不能将它或原候选的未被采用 tanh称作没计算。raw ± 端点的4次原输出更新和probe的20×376 text tanh另列。固定 budget向量只消费源码实际声明的粒度，最终原账本与实际函数计数同时返回。

最大2048个完整逻辑 capture、24000个 evidence文件，超界失败；额外 metadata count64。最终保留的 critical actual counts 必须是20/80/2/8；四FD、2个zero-gain全词比较与214个旧Recorder账本均必须闭合。完整条目数和 part/blob数量按真实返回记录，不以压缩率推断。

## 资源与执行

数学及其每返回耐久I/O共480秒 wall，关闭最多60秒，绝对总deadline为 min(entry+540, math_end+60)。截止用不可捕获的非零退出，不再尝试大归档；先前 durable prefix 和完整 normal错误必须保留。CPU soft/hard=500/540秒，AS=3GiB，1CPU，OMP/OPENBLAS/MKL均显式1线程。wall与CPU是不同额度，不借用portable约406秒墙时当训练CPU估计。

typed evidence硬上限240MiB，unique未压缩blob232MiB；run control8MiB，archive report7MiB，receipt1MiB，完整原件合计≤256MiB。完整ZIP_STORED上限288MiB，开始前该filesystem至少1GiB可用。原NPZ所消费member的未压缩字节合计先验门14MiB；导入后、读输入前虚拟内存门1GiB。压缩与typed引用都不代替原字全检。资源门是失败保护，不承诺未运行案例一定在480秒或3GiB内完成。详见 RESOURCE_BOUNDS_ZH.md。

正常执行模板仅绑定原 ROG Python3.14.4/NumPy2.3.5的实际文件和输入原路径，不隐含准入Colab/Kaggle。完整 artifact最多288MiB，不能硬塞既有96MiB云profile。root若选择另一host，须另版明确环境/输入/资源合同。

原 `run_once.py` 单进程无模型子进程；原完整27类库导入仅为了旧owner/tape类型。source-only安装器不导入这些候选，只AST/compile。read-only预飞只完整读20个既有输入/receipt与3个原环境文件，不decode、np.load或导入NumPy；这些读必须记为准备I/O而非零访问。

## 保全与准入

每个 old Recorder 和 h2_calls request/return/partial 走新 Store。源先写完整表示/fsync父目录，再完整typed+words比较，最后发ACK。整个run close后全typed读回，原 archive库存/EOF/CRC/SHA全部逐成员验证。资源/磁盘本身失败时不能伪造完整保全成功；不会因失败自动再次执行函数。

真正准入先要完整source+publisher/root_review binding、精确private-file预飞和root实际授权。新root_review、sourcecommit、normal/START/STATUS/LOGS、archive身份在模板中均未知，不造passed。独立 `verify_saved.py` 从实际4normal原件、完整archive/disk/typed来源核查20/80/2/8、4FD原返回、所有case引用、三类原账本；不重算exp/tanh/模型/VJP/FD。其单独只读预算wall300、CPU240/270、AS3GiB、输出16MiB，不混作科学调用预算或实际成本。

资格不自动采用新权重。本矩阵两对generator扰动仅为局部差分，没有trainstep、评价选模或hard质量结果。即使PASS，原生同law C0/CE、控制目标、实际hard验收、完整路径BPTT、foundation encoder/decoder训练仍是后续独立事项。
