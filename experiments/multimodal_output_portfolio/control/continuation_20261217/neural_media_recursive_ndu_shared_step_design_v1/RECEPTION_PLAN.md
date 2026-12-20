# ROOT 独立接收合同：全θ固定双目标实验

本文件是后继接收方案；当前没有actual job/output pins，也没有执行接收器。不得把源码freeze或内部bool当作外部正常接收。ROOT是唯一科学launcher，接收沿原唯一job继续，不重发模型/候选。

## 1. 原始终态与完整产物

先保存实际launch响应、同一job终态、stdout/stderr、cgroup/unit最终停止证据。确认PROCESS的task/unit/INPUT/driver和全部源码pins。exit0、COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR、publication_complete=true，以及完整ARTIFACT_MANIFEST必须同时成立，才能称完整固定实验。exit1且manifest正常则只称正常封装的失败前缀；缺manifest或字节不全则publication未知。

逐件读回manifest全部文件，核bytes/SHA256与文件名集合。正常路径111件：80个tree ZIP、6个assessment、3套checkpoint/layout共6件、两套gradient/layout共4件、15个通用JSON。manifest本身由ROOT另取完整pin，其files不自引用。不得只收summary，不能用Git摘要或table替代媒体/gradient原件。单件8MiB、总256MiB。

## 2. 固定数据与参数

核完整bank原145针、train/eval顺序与16个participant互异；确认模型输入为原embedding/mask，targets只出现在scoring。PAIR_FROZEN和TRAIN_DECISION_FROZEN必须在BANK_EVAL前，INPUT/PROGRESS/TRACE不出现eval参与VJP/step/选臂的路径。读取manifest中实际写出顺序；读盘原件核冻结文件pins在后续不变。

三份完整checkpoint均应为3308492B，16block布局与原SHAPES相同。baseline完整SHA固定677d…；两个candidate的所有827123个F32词必须有限且在box4。完整新policy115词属于同一完整checkpoint，不把policy-only包当全部模型。两份gradient必须各6616984B，沿相同16block次序的F64词均有限。读TRACE中实际norm/scale/grad bytepin和精确每block F32 edit统计；zero edits、mean更强或两checkpoint相同都应保留，不能人为当进步。

完整F64平均梯度文件不能独立证明Torch VJP正确；需要结合已审同θ源码和16次实际调用。不能把它重命名为F32/codec量化目标的精确实数梯度。

## 3. 实际输出与cold

每个ZIP按固定原顺序解包TREE.json、CALLS.json和76个媒体payload。核每个payload长度/SHA及head承诺，核原public root/first key由actual h/mask/action/media bytes组成，不以context ID或hash近似充当实际分组。所有节点policy words、completion、legal菜单、STOP和73路径都保留。实际媒体格式可按原codec规范独立读字节；若ROOT执行解码复核，另记接收器的有限工作菜单，不冒充原producer调用计数。

80棵真树应对应：baseline两split16；mean和NDU各hot两split16、cold两split16。正常实际model计数为initial80、advance640、policy720、head6080；codec四项各6080；数据input/target decode另128。soft图额外initial8、advance64、policy72、head608、soft_quality608；core24图、Torch VJP16。两个目的的步数均1、修复0、line-search0、RNG draw0。

cold32份归档必须和各自hot原件逐字相等，而不只是producer报告同SHA；同时核两侧完整pins。一致性覆盖新模型从完整checkpoint加载后的完整forward/codec/公开分组。没有重用保存h/policy替代真实冷前向。无需再运行模型来接收这一事实。

## 4. 纯有理复核

独立程序应直接解析已保存policy F32词和实际leaf质量，不importproducer、Torch、模型或原数值求根器。可用标准库Fraction：

- 从五个实际正F32值重建pbar；核原Hamilton16及其73叶count1024；核N=2^60 latent largest-remainder、fine64分母2^64和TV界。
- 从实际payload quality重算每叶joint质量、原fee、failure=-1和原Q32 ties-even。所有domain failure必须同位置同原值出现，不能略过坏叶。
- 按literal public keys重建每个cohort的新root类/组；每个root类条件context prior为1/|A|，外prior为|A|/8。检查所有组质量与root STOP质量总和1。
- 重新算每个保存local certificate的mean、central variance、rhs和profile。mean/MV应exact相等；implicit只需核保存lo/hi在[0,1]、h(lo)≤rhs≤h(hi)、grid=2^80及相邻/精确point条件，不需要重新做80步求根。
- 核每个root用child下/上端的单调包围，global按类prior相加；核所有三law×三profile和原32trainκ。原κ必须从原bundle mapping RHS重读，禁止读一个新定义的相似门。
- 核所有差值区间和2^-32的未量化比较margin；原严格CE保留其输入SHA/count/证书独立范围，不把其数值当NDU。独立完整重算旧exp/log若有必要，另冻结工作，不作为这份初始接收的暗中新科学重跑。

## 5. 推荐、质量和能力声明

只根据已冻结train门决定推荐。mean较强须如实体现；两臂区间不可严格排序时保持未选择。heldout每context×modality的32 nonregression行是对同一live baseline/同一law的比较，不是train κ；不得在看到heldout后选择另一臂或新λ。

冷一致性、严格CE、historical uniform-content B和新NDU heldout门逐项核真值并保留负结论。publication_complete并不等于全部科学门通过；deployment_accepted必须false，global_optimality和旧fixed-catalog bound transfer必须false。后续正式ROOT_NORMAL只绑定实际正常完整原件和明确通过范围，不填充尚未发生的训练/部署/最优性。
