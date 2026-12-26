# 两个合成情境的真实硬输出资源分配首片

状态：源码候选，尚未执行。唯一计划是一次固定两情境实验；不读取自然银行、历史 target 或 eval，不运行 Hepta/QVI、actor、kernel、C0、反向或 HIA。本片把已审资源分配接口落实到真实 codec，不把模型无关修复称为已完成物理模型控制。

## 1. 实际原件与新范围

原字复用 video_residual.py（7992733f…）和 natural400_media / common、memory_codec、neural_media_codecs 全闭包；视频 V2 源 manifest 为 2d7a0c1e…，完整来源在 VENDOR_PINS.json。五个已用 n4 保全模块同样逐字继承。新的 image_horizontal_repair.py 是前一 allocation packet 的原字函数，真实生成 768 个缺失 RGB8 样本。

初态是显式制造的 post-head 输出数组，不是原825327参数 owner：文本64×257全0、图像3072全−1、音频16000全0、视频12288全−1，共47808个 F64 词。原 natural400_common.owned/seal 将这些词固定。所有修复只替换输出工作区的指定缺失位置，最终走原 media.compose → serialize → decode → visible check；不能用算出的质量直接替代输出。

原视频算子每块处理两帧的各192坐标，共16块、6144赋值。此次四次完整视频修复实际调用64个原块。图像四次完整修复实际写3072个缺失样本。每次完成的四模态 bundle 都写独立40个原 payload 文件，再完整读回、独立 decode、核可见字。未选择的合法动作也实际生成，不仅留理论分数。

## 2. 固定数据与信息顺序

A/B各占1/2。文本输入为A_，目标A!；音频全0。A的图像可见区域和目标全255，视频可见首末帧和目标全0；B反过来：图像0、视频255。损坏输入严格使用原 mask 的128填充，音频missing填0。两者可见样本数均16449。

五个实际控制固定为 none、image、video、allocator、direct_allocator，按此顺序各生成A/B。paid allocator只读两个可见样本image[0]与video[0]，比较其除255后的分数；直接对照独立比较两个整数。两者都收费，输入、预算和信息集合完全相同。二者不接收context名称、targets、已评分表或候选收益。

全部10个实际生成及40个payload读回完成后，才调用固定合成target构造器、序列化并保存8个target payload，随后评分。这是明确的API/调用顺序门；合成fixture本身公开，不伪称秘密target的密码学隔离。它不触碰自然数据分割。

## 3. 新预算与真实费用口径

定义新单位ν=1/16000。共同base6+emit9原单位合为120ν；另加共同setup/copy费
f=1/1024+16449/2^24=32833/2^24。
此共同base15是本合成目标的声明常数，不表示执行了旧模型的15个算子；实际named calls另记。

图像完整块收费startup1+execution1=2ν；视频完整16块收费startup1+execution8=9ν；可修复预算9ν，二者都做需要11ν，因此有实际竞争。控制器另1ν。固定模式不收费router；两个input-only分配器都收费1ν。本新价格不是把旧V2“完整视频修复1原单位”偷换成已校准微块价格，也不修改旧profile。

三个合法α对应none/I/V的完整工作分配；π是选择这三个动作的策略。源里不把π softmax当四模态物理资源。text/audio这次没有可选块，因此全四模态一般allocation仍未实测。

## 4. 独立真值与严格有限结论

原评分是 q_m∈[0,1] 的 G=Σq_m/8+min(q_m)/2。缺失图像占1/4，错误幅度255，所以A不修图像时q_image=3/4；缺失视频占1/2，所以B不修视频时q_video=1/2。其余模态全正确。由此固定真实gross表：

|情境|none|image|video|
|---|---:|---:|---:|
|A|27/32|1|27/32|
|B|11/16|11/16|1|

这张独立手推表只用于核实际codec/SSE返回，不用于生成或替代评分。所有实际质量使用原Fraction返回；MSE分母、byte-Levenshtein和min切换由原codec计算。额外跨模态一致性项在本片λ=0；没有把不存在的consistency extractor计入实验。

收费allocator的两行净值为(1−123ν−f,1−130ν−f)。对任意η>0，min(R)≤CEη(R)≤E R。因此
CE_allocator ≥31740/32000−f，
max(CE_none,CE_image,CE_video)≤29242/32000−f，
严格余量至少1249/16000。源用实际hard净收益的Fraction重建这两个界，要求精确相等。此证明不依赖普通libm误差符号。η=4的exp/fsum/log只给显示数值，不能称严格区间或IEEE全图证明。

对全部3²=9个确定性paid策略，复用六个已实际生成的合法动作行，统一再加同一controller费。逐行精确净值唯一最优是A选I、B选V；所以它在此有限paid表上使指数矩最小。独立context混合下，随机化策略的矩线性，逐行纯最优也不会被随机化改进。没有因此证明连续动作、神经权重、自然样本或有C0递归树的全局最优。

直接allocator必须与allocator对应的四模态完整payload、净收益和费用逐字/精确相等；它是同信息强对照。本片不制造无用tick，也不声称前者胜过直接实现。两者tie固定选择较早的allocator名称，只是报告规则。

本片无C0，NDU_single_leaf只是单终端特例，等于池化CE。非零cubic/tanh控制、共享状态、不同深度和未来费用由已有理论另行覆盖，本例不替代其实际资格。

## 5. 固定实际工作及保全

完整成功计划639次named调用（含整个study），每次真实request和return分别完整捕获。原typed记录器处理Fraction、bytes、tuple/list/dict、原dataclass和只读NumPy数组；不向Meter传Path、loader、函数或manager。闭包可以持有输出目录，但实际request保留明确的路径字符串、参数字和source/commit绑定。

调用矩阵在PROTOCOL.json及synthetic_success.py逐项固定：10 compose、40 payload write/read、56 serialize、136 decode、120 visible checks、10 exact_reward、40 modality quality、10 joint quality、4 image work、64 video block。14个池化结果包括5个真实arm和9个复用表策略；实际28 exp、14 fsum、14 log。没有为有限表再生成图像/视频。

59个额外snapshot（含所有检查、全部generation、每个图像block原返回、最后success门），加1278个request/return，共1337 captures；639个call_intent和finish两事件，共641 events；总1978完整frames。16项完整检查，成功门在完整study已保存之后运行。named计数不是全CPU算术计数；validation、hash、index、codec内部循环和I/O的成本由实际wall/CPU共同承担。

原Store每帧fsync+exact readback；实际返回先保存再做后继门，额度/期限拒绝保留真实前缀。64MiB raw门、原1MiB尾事件reserve、单帧<64MiB、2048原件、160MiB聚合原件读回门、写完后96MiB ZIP门明确分开。原Store允许一次完整返回跨raw门后拒绝下一操作，不把超额返回说成未执行。

## 6. 真实环境与一次执行合同

本独立desktop环境来自正常元数据job1a2b2b72988-d253-300c6：CPython3.12.3、/usr/bin/python3.12、NumPy1.26.4。新ENVIRONMENT_LOCK.json固定解释器及此次实际加载的105个NumPy源/ELF文件；math/zlib均为builtin、实际ModuleSpec及native路径仍另记。没有把该有限文件锁称为整个NumPy发行包或OS预认证。原ROG V1在root正常host_health确认SSH不可达后保持0科学；旧源/旧AST不变，不声称两个环境的运行词相同。本版只改变环境身份、路径与元数据，固定fixture/价格/codec/工作矩阵原字不变。

只有root写入真实publication/授权收据后，监督器才可执行一次。源码和执行器均完整manifest核验，复制成新output/snapshot后实际执行该snapshot；commit不得使用占位40字。source和execution目录必须只有冻结平面成员，无隐式额外文件。

child45秒协作预算（含setup）、CPU50/55秒、AS768MiB、单文件128MiB、nofile256；outer在Popen后等60秒，normal h总90秒/1GiB/CPUQuota100/nice15、线程全1。结束保存不绕过真实CPU/进程门，也不承诺任意OS I/O都在45秒完成。新科学仍未授权；源码中不存在自动重试。

失败时独立尝试failure、counter、frame readback、PROCESS、manifest和ZIP，首失败不改判。完整返回不等于成功，子进程exit0、所有内部门、无failed frame、逐原件SHA、ZIP CRC/SHA、outer exit0与normal h complete/durable必须全部成立。receipt为避免自哈希放在ZIP旁；若归档后出现错误，错误文件另留原目录/receipt中，不能声称它已在先前ZIP。

## 7. 待根审阅后的唯一入口

实际源root预定：
/home/qian-qi/work/ndu-modal-allocation-synthetic-29c21622-20261226-desktop-v1

source与execution平面闭包均在完整packet内。发布后root提供实际commit和PUBLICATION.root.json，唯一输出first_qualification_q1。先审源码和AST/compile-only记录，再运行这一个固定矩阵；不据结果修改阈值、动作、价格、fixture或重跑。后续若接真正Hepta状态或四模态可变工作，必须另立profile与同信息直接基线。
