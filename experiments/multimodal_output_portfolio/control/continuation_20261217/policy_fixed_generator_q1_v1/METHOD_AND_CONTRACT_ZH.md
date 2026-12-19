# 从实际 policy855 继续的单次 generator 更新 V1
## 1. 本次范围与来源
本次仅一条 generator_joint_gated 链、Q=1；没有重新初始化、重新搜 policy、四臂重跑或新 encoder forward。旧 920 实验及其负结果原封保留。
符号固定 θ=827008 个 generator F32 词（14块），φ=115 个 policy F32 词（2块、460 B）；完整 checkpoint 为827123词/3308492 B。
已选完整原件为 ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2；φ 为 dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d。
九件固定只读入参共6677293 B，完整读取、稳定属性/原字身份核对；RUN不允许 latest、隐式路径或外来替换。runtime独立60件验收为9060f7eefea18f2835cb95975e621df3e62ac90b，角色表d59392005b48daa35c829b048d0e87795dc36006。
旧 baseline_layout.original.json 内部 SHA 仍属于 dfa478…旧完整基线。代码先核其原字及旧checkpoint，再仅替换派生layout的内容SHA绑定新ef11；不冒称派生layout是原始新layout。
完整旧/new checkpoint 区外3308032 B逐字相同，策略区[57088,57548)逐115词核原diff，唯一变化coord106。原policy已获train严格CE改进，不声称其通过严格B或自然部署。
ROOT实际执行授权在本包外；文件摘要不是source-job认证。本轮只重复核九输入及原bank，不重验所有旧60叶，也不新增空的授权receipt。

## 2. 加载、梯度、候选与原科学门
from_checkpoint按显式SHAPES/offset/size读取有限[-4,4] F32LE词；零构造后copy，完整checkpoint再次输出必须原字相等。没有pickle/torch.load、initializer、优化器状态或RNG采样。
两个φ参数requires_grad=False，并从梯度/更新列表显式排除；固定φ的policy(h)仍参与计算图，不detach h。14块范数是本版本新口径，不能称旧16块范数。
保旧joint surrogate、STEP=1/8、全14块global norm clip、[-4,4]参数盒；没有factorized或ungated路径。固定φ不意味着固定h、概率、整数counts或新θ的law。
原Hildreth V2 repair函数全字复用，仅head0内部修正；γ=1/256、margin=1/128、半径8、64sweeps、4CPU/8wall cooperative门不变。solver到时可拒repair并保soft candidate，不能记作完成64sweeps。
CPU RNG只比较import之后到加载后和运行结束的真实状态；不把这项观测扩成runtime所有熵来源证明。
新加载baseline必须真实跑8train全树；72节点F32 policy原字、整数counts、584叶counts、strict输入SHA494442…、旧严格interval字段和固定μ质量全部等于已保存selection855。
完整proposal checkpoint及layout先保存，再重建8train实际树及新law。选择只用train严格interval CE改进门和原固定μ四模态严格质量改进∧所有路径完成门；两者交集才commit，否则HOLD。
旧 θ 的law不用于新 θ 评分。原codec/tree/e51 core、全部合法菜单、STOP/FAIL及零质量与零概率叶保留；输出目标只在构树后评分，policy不消费video_id或目标。
决策先落盘；然后真实8eval baseline与8eval retained两批，并保原固定generator oracle和32代表媒体。eval不反向选候选；HOLD也完整执行上述后验观察。
执行成功允许科学HOLD/零改进，不把程序passed写成严格收益通过。异常保存已有prefix与可写final，未完成调用/费用不填0。

## 3. 完整媒体原字与可复核范围
旧tree_record只存SHA/length/head SHA/feedback/quality，旧全媒体只32代表，不构成全反事实媒体独立重评分。
本Q1的32树每棵全部76次实际codec emission原字按payload次序串接到一个bundle；共2432份payload，四模态各608份，32新文件，不去重、不改变科学顺序。
新record schema为neural-media-complete-tree-payload-v1，保source_record_schema、全部原payload记录、76个offset及bundle完整bytes/SHA。length和每段SHA来自对应原payload记录。
worker落盘后全bundle回读原字相等；parent逐32树/2432段核连续offset、长度≤32768、SHA、每模态19项、末尾无余字及完整manifest。
parent只做原字/结构/hash，不调用codec或重评分。后续接收者可用同源codec与已固定target原件逐段decode/quality重评分，但那是另需明确执行的计算，不能称本收件已经完成。
全部canonical tree payload保存包括未被实际counts选中的输出及失败分支；不包含repair探针raw/logits、surrogate中间张量或梯度数组。新输出不追补旧920所缺原媒体。
32代表媒体仍另外保存，作为按counts/原顺序选择的便捷副本；不是按target质量选代表。
独立重评分还需本包冻结codec和目标bank原件及完整映射；不把仅输出ZIP称不依赖来源的完整实验环境。

## 4. 固定资源与产物
原600外wall/576child绝对截止/480,481 CPU/1GiB/1CPU/nice15不增加，原96MiB总产物、512KiB父保留、4MiB单文件、32768双日志保留。
4批×8树=32；规范树2432 head+decode、288 policy、256 advance、32 initial、2336叶；4strict/4content/1contentgate/1oracle。一次surrogate另608head、72policy、64advance、8initial，不混入serialized-output计数。
repair另8–16initial、24–48head+decode；完成全调度理论总head3064–3088、policy360、advance320、initial48–56。公式不是实测全调用trace，失败前缀保原观察。
旧83 child输出上界13907864 B；新32bundle各≤76×32768=2490368 B，共≤79691776 B。115 child合93599640 B＋父524288=94123928 B<100663296，余6539368 B；成功总120文件。
上述严格界只用原32768 payload门，不用推测的zlib细节缩预算。单bundle<4MiB；32tree JSON、manifest、verification原cap不增加。完整映射额外JSON在原cap内实际写出时强制检查。
一次proposal诊断union含LF29304<32768；所有互斥repair分支联合上界，不是本次实际proposal大小。
新增I/O计入原wall/CPU；RSS、wall、输出实际值、commit和质量结论均待真实终态，不宣称资源必够。归档/接收必须按本完整范围另审，不沿旧16MiB reader。

## 5. 物化与审阅边界
正常18文件物化保持原数据程序和50/60s、128MiB限额，只十个TASK路径改名；八个既有origin只同字读取确认，不覆盖。九件policy continuation原件由parent实际读取，不伪造为物化输出。
source集合仍九件＋RUN；三个实变源码为model/worker/parent，另manifest/RUN身份级联。原admission/frozen_phase/codec/tree/core不换算法。
本包只静态候选与纯数据检查，无AST/import/编译/模型/候选运行，无H/tree/commit/ref。完整正逆差、旧负结果、构造reader负记录保留；真实执行和任何授权仍由ROOT决定。
