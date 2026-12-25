# 固定STEP600模型的used_T单偏移搜索：实验协议 V2

状态：SOURCE ONLY；当前没有导入模型、解码NPZ、执行forward或编辑checkpoint。V2理论b3481da9…为数学合同。正式执行前把下列文件身份、运行时和源码写入同一freeze；三份实际STEP600、完整旧输出清单及旧真实终态已恢复并在本轮freeze逐字绑定。

## 1．固定对象和唯一比较

使用既有shared-credit的seed 7103、8207、9301三个STEP600最终generator/actor，包含各自原mean/scale。不得换成matched端点、初始模型或旧unshared模型。每seed独立搜索一个共同偏移c，不逐输入选择c，不更新生成器、critic或其他actor参数。

训练选择集合固定为旧512条输入及其原target/label，保留原顺序和全部条目。旧data.npz的已有身份是101091B/SHA1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47；其内部键、dtype和shape由原训练载入合同核对，不生成/重抽数据。它是已使用的训练集，不是新holdout。

偏移集合精确为C={−32,−30,…,−2,0,2,…,30,32}，共33值。c=0是唯一基线，直接使用原参数字节。其余值只写alpha[90,2]←old+c·scale[90]、beta[2]←old+c·mean[90]；每次从同一原参数复制，不能累计叠加编辑。0先评价，其余按c升序评价；全程CPU/F64、单线程、零BP、零optimizer、零抽样。

主选择量为512个输入分别计算的β=5 CE再取等权平均，CE沿用torch_objective.conditional_utility（SHA8b9facae…）及原净回报/费用。不是先混合输入再算一次CE，也不是固定critic的OCE代理值。保存质量、期望MAC、净回报、route概率及CE；选择只用该平均CE。

## 2．实际参数评价和固定数值节点

本候选采用标准化JointLowCost执行路线，模型源a03e34fd…；不在本轮偷偷改成raw export、门控残差或HIA实现。train按原顺序固定32条一批，最后无残缺批，共16批。每seed每批只构造一次真实完整body tree，缓存全部载荷、特征、原token核与320叶回报；body不随c变化，缓存绑定参数/输入/dtype/批形及源SHA。

对每个c，以真实编辑后的alpha/beta调用原三个节点族actor，重新取得根、post-T、post-I的全部logit与概率，随后构造完整P叶质量和CE。不能用η+c缓存值代替真实候选排名。η+c及S4分解可作同一缓存上的提案诊断，单列与真实参数结果的差异。

P评价明确为上述固定F64完整树及旧conditional_utility数值结果，不把它冒称无舍入实数。局部分布有限、非负、归一误差采用原proposal_masses的2e−13门；完整叶和、logit/概率最大差及非零位差均保存，禁止为目标值重归一化P叶。

q52声明为本次固定32批、完整树数值节点上的共享prefix参考law：初始token一个核、每个初始k的根actor/T-token/post-I actor/IT-token核、每个(k,j)的post-T actor核，各只取该固定节点的一份CDF。沿用proposal_masses.py（SHA5d1eb7e9…）的累计后归一、精确ceil中点cell计数，Q=2^52；按物理路径乘节点cell概率，完整叶有理质量必须严格和为1。

这个q参考使用已有转换算法，但数值节点/批形已在这里单列，不等同任意selected-only batch程序或旧forced-row参考的字面law。正P但零q的叶、消失的正概率CDF区间、所有CDF/整数计数及完整prefix索引均记录；原helper拒绝条件照旧。不得叶级独立换核后再修正总质量。q的CE同样逐输入再平均，单独报告，不套P的光滑导数。

## 3．选择、接受与负结果

每seed先在全部有限且通过P结构/分布门的候选中按实际P平均CE取最大；q门另列，不预先用它过滤P赢家。严格F64相等时依次优先|c|小、再c小，所以完全平局优先0。不能看旧validation表现改变c、网格、价格或输入。

同时保存c_P（P排名赢家）与研究接受c_accept：若c_P≠0，只有其保存F64平均P CE严格高于c=0的对应均值、平均q CE不低于c=0的对应均值，且参数/菜单/费用/分布验收均通过时接受；否则c_accept=0，并保留赢家、失败项及负q差。这个额外q门不改变已报告的P格点赢家，不伪称q全格点最优。

上述严格比较是预先固定的数值判定，不是实数严格排序证明；近零差如实标明，不能仅凭符号宣称有意义改善。根/post-I舍入差保存而非强称逐位guard。非零c的指定q-CDF拒绝保留有效P和全部P排名，该batch的32条q指标记为unavailable（不表示32条均各自触发拒绝），不做q子集均值。P非有限或其他异常仍停机，不偷偷修复；模型/输入/菜单/收费身份变化，或任一seed基线c=0的必要验收失败，则正式运行失败停机，不能跳过该seed或另换数值核。执行前如需追加数值容差，须在源码冻结前明列，不能看结果补阈值。

保留全部99个候选及逐输入结果；3个seed分别报告，所有负向/不接受/位差/零q和边界最优c=±32都保留。最优只限33个已声明值，不称连续全局最优。新研究结果另存，不覆盖原STEP600或改变生产指针。

## 4．成本和输出

固定训练评价上限：3×33=99候选（含3个零基线）、50,688个输入候选评价、每个law共16,220,160个叶权重；没有新生成随机路径。body完整树48个批调用/1536个输入；actor为6,082,560个96×3节点。按原模型实际Linear尺寸，body计划939,835,392 MAC、实际原actor计划1,751,777,280 MAC、独立logit审计另计1,751,777,280 MAC，总计4,443,389,952；由实际调用计数核对，不包含exp/log、CDF、Python、复制或I/O。

完整fit区间包含checkpoint读取/模型构造，ledger分别记录已完成的body、actual actor、审计actor、评分/q及数组写入阶段；完整run和外层区间另报wall/CPU，不把各重叠区间相加；搜索和验收费用均计入任务账本。无backward/Adam成本，也不能把0 BP自动解释成比旧训练快。各政策期望推理MAC与整次搜索计算费用分表。

输出含99行总表、3份选择/接受记录、每候选512条输入指标、所有320叶回报/P质量以及可重建q叶的完整数值节点/CDF/cell计数、非零P赢家编辑前后两元素hex/完整actor字节和未编辑参数身份（其他c按固定原参数、c与源码重建，不称逐c保存两标量原记录）、所有失败与完整streams/实际退出。大数组压缩流式保存到任务持久目录，小manifest/摘要回收；不为省空间删负例。

## 5．固定执行与来源

本轮不追加开发集评价。对两个已指定任务根的有限只读查找没有恢复可绑定的旧validation；这不表示设备上全局不存在开发集。输入仍严格只有原512训练条目，结果不支持独立泛化结论。

科学源为原model/path_math/torch_objective/proposal_masses/coupled_uniforms五文件的逐字副本，加已独审kernel/io/runner三文件。source与execution、inputs、evidence分目录冻结；三份导出的actor/generator须逐字对应原STEP600模型参数，且buffer身份同旧checkpoint metadata。原训练全局manifest绑定actor、generator、STEP600；旧3份RESULT完成600步与原工具succeeded/0/complete/durable终态一并核对。

执行源包含本轮stdlib gate/child/collector、原7343B/a242cbb4 Owner与旧CPU RUNTIME。实际CPU runtime14个固定文件已再次只读核字节。准备V1在任何模型导入/任务根创建前发现新增单链接门与旧环境不符；原failed1保留。只读实测NumPy METADATA的nlink=10、Torch libc10.so的nlink=3，其余12件为1。V2只对这两条精确路径绑定上述实际链接数并核首末稳定；源码/输入仍要求单链接，所有原bytes/SHA和路径门不变，不改环境。此绑定是旧选定解释器/NumPy/Torch文件身份，不是完整stdlib/native闭包或对恶意解释器的证明。父进程使用-I-S-B、子进程沿旧CPU科学环境-I-B；不更换或修复共享环境，不安装库。首末核所有源、输入、runtime pins及原输入文件。

父Owner只拥有一次由Popen返回的child/group，wait600秒，leader reap5秒、ECHILD drain5秒，H监督660秒/2GiB/CPU100/nice10；OMP/MKL/OpenBLAS=1。时限为故障上界，不是计划运行20小时。无自动科学重试；unknown只观察原job/key，不创建替代任务。实际子退出、父退出、双流EOF和首末身份都必须成立。

独立新输出保存全部候选、压缩数组、错误、实际调用账本、Owner事件与完整清单。setup早于fit.try时由上游保存错误，不能承诺每种setup失败都有fit数组；最后I/O异常以真实非零退出为准。原模型文件与生产指针保持原样，成功与否不以收益正负判定。格点最大和研究接受分开报告；不将一次无BP搜索称为全模态训练完成或BP整体替代。
