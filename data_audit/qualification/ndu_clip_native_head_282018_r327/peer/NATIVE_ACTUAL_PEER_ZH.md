# 首次真实特征 native Head 更新：独立实际结果审阅

## 结论与审阅范围

原始结果与冻结的程序、参数、图、私有账户及输出字节相符。候选符合原 EligibleShadowCandidate 条件：验证图 candidate lower 严格高于 baseline upper，分类错误未增加，accepted 数未减少。这是一次固定经验目标上的小规模 Head 更新接合成功；不是部署许可、encoder 训练、多动作收益或自然世界模型性能证明。

审阅者未运行 H、Rust、模型 forward、native CLI、Riccati/梯度入口，未改普通 Git ref。所有审计运算仅针对保存的原始字节和原结果。本次实际科学入口仍只有原来一次。

local 原件检查 482/482 PASS，固定依赖及 objective 身份另 35/35 PASS。环境随后离线，原 local JSON 暂不能重新读取。为使完整逐项记录不依赖临时存储，本包另外保存了从同一 immutable actual 重建的只读审计源码与结果：523/523 PASS。不得把这些数据核验相加，称为多次 native 成功。

## 1. 可核验的原件身份

| 对象 | Git blob | bytes / SHA256 |
|---|---|---|
| 首份实际包 | 6ccdf8e7db91b6fcf9738a8b39354a3009de8afd | 131339 / 7d8117b8067fabee5d3575b25e6820cb899880926b5e654128750004b5ecc906 |
| 完整实际包 | d6d6da7032a2863d3cb1456aefcc095860309f1c | 1415246 / 13d6a78c378715c7f6483d4963350d8d28c64d9a076f259a776dd92e12347edd |
| normal final14 capture | d8f6eec3eef257ef96ad896af9b5e272a5e72339 | 732580 / 2a118078a213d1b16bd6a6543f255bfeed511efcd4509a5aca719fbad12fecc9 |

完整 actual 的 29 成员、全部七个 native 输出、child stdout/stderr 已逐件核 bytes/SHA256。第二次只读恢复与第一次 RESULT 身份相同，不是再执行。原 H 为 desktop / 1a2bfb0895b-49c7-101bf，exit 0、complete/durable、双 EOF，无 timeout/cancel/automatic retry。H stdout 392 B 引用 RESULT 51514 B / c113aed12117a770c6c2fd41f9cbc4490dd4683559960e87ba237cdec8db9d2e；child stdout 292 B / 2615dd165afa047ab41ba0206358a1e73365a23ee00e66d5cdf8280384a5769f，child stderr 0 B。

normal 资格父版是 f7969f7b26c5d927761b0ef53bb3f32da122d9fc，tree 975505f86e1c056a4aa59b9ba92812a4ee29e440，加实际 final14。RUN 前后 51 个 source 记录（capture、14源、34fixed、workspace manifest、.git/HEAD）完整 bytes/hash/九字段 metadata 相等；runtime 和独立生产 ELF 也前后相同。这里是正常 build 后的非 test ELF，不是 test harness。Root 是唯一 native build/run dispatcher；审阅者未触碰已释放 target。

## 2. 数据与固定目标

训练输入 181392 B / 6ad93c735fa01a75ceece5e4cc3b39ada7c44741666ba017f5c249bfec0de089；验证输入 181374 B / 91f3983185820ee161a48fcbca134c95846219b7d7d4c6bc16b161be266275c5。审阅者从原 RUN 请求的 feature_texts 恢复两份全文，核 whole JSON、raw-LE feature archive、逐行 f32 字、sample/source/group、label、split、encoder/preprocess/recipe 身份与实际 report。

每行 2049 个有限 f32，布局 [text512,image512,product512,absolute-difference512,cosine1]，present mask=3。每 split 仅 4 个原始图像组，每图配 cat/dog 两个 prompt，合成 8 个相关 pair 行；不是 8 个独立图像。训练来自 batch1：猫 index9/17、狗27/40；验证来自 batch2：猫5/11、狗14/33。各 split 有4正4负，target=1 当 prompt 类与图片类相符。跨 split 的 group/sample/source 不相交。

相同图的 image words、相同 prompt 的 text words 对应关系已核。disjoint 是字节身份事实，不自动证明 IID；选样是预声明顺序规则。validation 已用于候选接受，不能继续称为未消费最终测试。官方 CIFAR test 未由本 CLI 打开或 forward。

上游真实 CLIP 执行由原 producer 证据负责。本审核已冻结特征文件及其来源标识接合，没有重读整个原始 CIFAR/下载链或重跑 CLIP。native manifest 中 encoder SHA/checkpoint/preprocess/generation/scope/purpose 完全不变，读取 encoder 产物不等于更新 encoder。

## 3. 实际 forward → 同图私有 credit

目标为 quarter-Brier：L_i=(1/4)Σ_k(p_ik−one_hot(y_i)_k)²。task_head_loss.rs 运行原 predict，保留实际 logits/probability 字，向外包围 loss，再要求唯一 Q32 ties-even，gross=−RNE(Q L_i)。本审从 24 个保存 probability 记录精确有理计算 quarter-Brier，逐个核区间包围、唯一 Q32 gross，并重建全部 evidence digest；没有重新执行 softmax/forward。

固定经验图只有1个 root、1条 assess action、8个 terminal。所有 count=1、M=8、source sample/evidence 原样保留；P=[0,0]、duration1、nominal fee0、terminal clock1。joint model 显式 synthetic=true：这是固定数据集的经验评估分布，不能用真实特征来源把它升级为物理转移 law。

FrozenTaskLossDatasetV1 私有绑定 account/context/split/identity/graph/target/source/features。TaskLossTrainingOwnerV1 检查 train/heldout/base/context 后内部生成所有 terminal value。入口没有任意 caller cotangent 参数。training graph 完成后，从同一 private primal 产生 credit；通过完整 dataset binding、graph/node/source、实际 loss evidence 与 net value重建 terminal evidence。八项重建均相同。

root credit=1；八 terminal credit 都为 [569199410,569199411]/Q。mean cotangent=[4553595286,4553595288]/Q；exponent_numerator_q38=17179869184，因此 log E=1/16。八个 pullback 均 completed/numeric_completed，无首错、同 graph digest、不同 seed digest、parameter_count10249。生产代码把 pullback replay 与原 loss forward 逐位比较。成功记录不替代对未发生失败分支的一般证明。

## 4. 固定一步与二进制实件

width2049、state_width1、rank1、K2，共10249参数。初始化40996B是10249个正零f32；temperature1、confidence threshold0.5，SHADOW_ONLY/DENY_ALL。固定 eta=1/32、maximum coordinate delta=1/32、maximum squared L2 delta=1/16。只有索引[6149,10249)的TaskOutput可变，[0,6149)保持。

aggregate-gradient.interval-f64le为163984B，即10249对有限有序f64端点。原算法逐坐标取 midpoint=lower/2+upper/2，proposed=old+(1/32)midpoint，再转f32。源码没有 clipping：不合数值、coordinate或L2约束即拒绝。中点只选择proposal，不是离散程序下降证明。

本审以保存gradient对全部10249个存储字核对，全部逐位一致，没有重算梯度。4032个变化索引与原列表完全相同，首6149、末10248，全属于TaskOutput。候选40996B/SHA 6f79ef1688a3082c796fa836268f530e344ad3d382576ab10bd148579fdf14a5；manifest1058B/SHA ef7fc78a7ae354c0bb627f64052e6b06ca81c44b91990060a6aa99d11ef4fe38；base manifest6252362fde35278bd77da2a8b18a360ad3710dc93591339e56902a34bb47644f。manifest仅改变Head lineage与weights SHA；其余合同、encoder身份、mask均核同。

最大|delta|精确为9576231/137438953472，约6.967625085962936e−5。精确L2²为3419797616787760157584998376970650957052329/23384026197294446691258957323460528314494920687616，约1.462450301729235e−7，在原报告端点hex 3e83a0f0e3b21a48、3e83a0f0e3b2234a之间，且远低于1/16。

“4032变化”不是4032个有意义的学习方向。local原字检查显示1982个变化位于理论抵消的text/image/bias：text最大1.0842021724855044e−19、image最大1.6263032587282567e−19、两个bias都是−2.168404344971009e−19；另外2050个位于两类product/absolute-difference/cosine。理想连续梯度的抵消不要求区间外舍入后中点仍精确抵消。这个约1e−19残差与原proposal算法相容，但不能忽略它而称actual f32方向完全等于共同标量梯度。

## 5. 验证结果与advisory决定

候选从序列化manifest+f32 payload重新经原loader载入，再作真实验证forward。验证行没有参与梯度聚合。baseline/candidate验证图完整rows/law/model/estimate相同，只是Head实际输出的terminal assessment不同。

| 指标 | baseline | candidate |
|---|---:|---:|
| NDU Q32 lower | −570346605 | −570340925 |
| NDU Q32 upper | −570346604 | −570340923 |
| pair分类错误 | 4/8 | 4/8 |
| accepted | 8/8 | 8/8 |
| 预测类 | 全为0 | 全为0 |

保守经验gain至少5679/4294967296=1.3222452253103256e−6；由两区间得上界5682/4294967296=1.3229437172412872e−6。这个区间结论继承已资格化数值kernel合同；审阅者没有重新计算指数或Riccati flow。

按保存概率字精确计算，baseline平均quarter-Brier=1/8；candidate=1298061257646652577908894502207395/10384593717069655257060992658440192，约0.12499875228753216。四个原始验证图像组的两prompt平均loss都微降，完整有理值保留在durable audit。逐pair则四个target1的loss略升、四个target0的loss下降，分类仍全为0，不能说分类性能改善。

EligibleShadowCandidate是原生产规则的直接结果：lower>upper，error不增加，accepted不减少。它只是一项advisory有限经验比较，没有adoption、promotion、在线policy修改、统计显著性或泛化保证。authority仍DENY_ALL。

## 6. 同一账户与实际工作

实际private account消耗174683467结构单位；layout quote195842955，cap固定200000000，issued_counters7，无first_failure/first_rejected_units。原源码费率、actual sizeof、11954 validation/17818 prediction/9008 clone及whole上界均核同。

| 私有counter | 单位 |
|---|---:|
| preparation | 36126273 |
| training frozen dataset | 1329075 |
| validation frozen dataset | 1329075 |
| native owner，含setup1 | 106779953 |
| training graph，含credit和8pullbacks | 27468247 |
| baseline validation graph | 825422 |
| candidate validation graph | 825422 |
| 总和 | 174683467 |

report的owner local_work_units=106779952不含setup1。training graph已经含primal825422、credit8577、8×3329281 pullback，不能把这些重复相加。copy/read/vector/aggregation预费和私有account贯穿训练、验证与输出；没有从公共报告重置账。

单位是保守结构预收费，不是实测CPU、物理能耗或NDU fee。本目标仍nominal fee0、logical duration1；不能用账户完整性宣称计算成本已在效用中回收。此前CLIP采集、下载、编译及wrapper物理I/O另有账，不属于native episode的174683467。

源码有24次loss forward；8次pullback各额外调用一次原predict，并各作一次算术tape replay，再反向。因此是32次原native predict、8次tape replay、8次reverse pullback。report的25个native对象是24个loss progress加outer owner，不是25次forward。encoder forward在本entry为0。

原子进程wall约0.439896222秒，wrapper约3.75秒，只是本次环境观测，不是benchmark或加速比。逻辑tick不应被替换成这些观测耗时。

## 7. 与直接Quarter-Brier梯度的关系

令theta只改变本Head的TaskOutput，8个atom等权1/8，P、clock、C、law和唯一action都固定。对原锚定连续扩展，设

m(theta)=−(1/8)Σ_i L_i(theta)+mean(epsilon_i)，

epsilon_i是当前native/Q32锚点冻结的数值残差。本次zero-head求导点概率精确(1/2,1/2)，各loss与Q32值均精确1/8，terminal rounding残差为零。

Phi_E(m)=4Em/[4−(E−1)m]，
Phi'_E(m)=16E/[4−(E−1)m]²>0。

故

grad_theta J = Phi'_E(m)·[−(1/8)Σ_i grad_theta L_i]。

本次E=exp(1/16)、m=−1/8，共同正标量为a0=1024E/(31+E)²，每terminal为a0/8。这与原mean credit和八个相同terminal credit吻合。若law、clock、cost或其它Head路径随theta改变，必须补对应全导数，不能沿用本简化。

相同固定law/clock/C下，Phi严格递增。有限candidate的NDU排序等于平均terminal net排序；按实际程序即平均Q32量化loss排序。接近量化边界时不能无条件换成未量化loss排序；本次保存概率的未量化均值也独立核出下降。

所以在这个单动作profile上，理想连续NDU梯度与直接负平均Quarter-Brier梯度只差共同正步长因子。理想NDU梯度步可看作直接Brier用eta·a0的步长；没有被识别出来的额外方向优势。本实验未运行独立Brier/BP对照，也没有证明WSP胜BP、多动作控制收益或更快训练。真实执行了NDU数值核、credit和strict区间接受，但在此特例它们对应同一损失的单调变换。

区间cotangent的代表值、逐坐标中点、实际f32存储、锚定连续扩展以及原离散程序必须区分。原f32程序并未被宣称处处有普通梯度。理论共同标量不自动传给每个区间中点和舍入后的候选；实际重载forward与验证正是必要检查。

## 8. 文档句子的确定更正

Root给出的REAL_CAPTURE_ESTIMAND.md句子：

“An interval that cannot select one admitted rounded word remains a failed proposal.”

如果它描述本parameter updater，则过强。task_head_update.rs没有检验整个gradient interval都映到唯一f32。唯一、经区间认证的ties-even准入属于task_head_loss.rs中quarter-Brier terminal到Q32的转换，不能迁移成参数proposal的合同。本次附录仅审所引用句子及已读取生产源码，没有把未重新通读的整篇文档都标成新审通过。

建议替换：

“For a parameter update, the implementation selects the midpoint of each retained gradient interval, applies the fixed step, rounds the proposed parameter to f32, and checks the numeric, trainable-mask, coordinate-delta and squared-L2 conditions. It does not require the entire gradient interval to select a unique f32 word and does not certify robust descent. Unique interval-certified Q32 rounding is separately required for the quarter-Brier terminal assessment.”

源码越界时拒绝，而不是clipping；实际候选的strict经验接受由重载后的validation决定。该文字更正不要求改生产算法、重跑实验或调步长。

## 9. 审阅者自身记录与源范围

local 482 PASS、source/objective 35 PASS 的原exec stdout已按观察原文保存。环境离线后完整local JSON暂不可读，包内明确列出路径，不冒称这些尚未回收文件已经Git封存。

durable V8审计首次523项里有3个false，是审阅程序用JSON.stringify把feature_identity对象键插入次序当成内容身份不同。原Python字典比较已通过。仅将审阅comparator改为对象按键递归相等、数组保序，再核同一保存原件，523/523 PASS。首次false、原源码、单处更正与最终结果全部保留；生产source、输入、参数和科学结果都未改。

local可选group摘要命令遭exec-server disconnected，没有被计为成功。durable audit直接从已封存的相同概率字完成有理group汇总，源码/结果俱在。该记录核验不是新的科学入口。

本包保存actual final14以及13份f796固定依赖全文和pin。重点审阅task_capture入口/构图/解析/报告、task_loss私有dataset/owner/assessment及Head更新、反向接缝；更广泛旧数值模块的资格仍来自原normal gate与既有审稿。本次actual审阅不是全仓形式化证明。

## 10. 允许与不允许的结论

可以说：冻结真实特征字进入了固定task assessor；从同一私有graph生成terminal credit；在同账户中形成固定一步Head候选；实际f32 payload重载后，在4个预定验证图像组上满足原strict empirical/advisory规则，且分类错误仍4/8。

不能说：encoder参数/tape/VJP已闭合；自然物理joint law已识别；多动作generation/evidence/stop策略获得收益；真实计算费用已在总体utility中回收；总体泛化、显著性、BP优势或部署授权成立。哈希证明对应字节身份，本身不证明IID、自然law或authority。
