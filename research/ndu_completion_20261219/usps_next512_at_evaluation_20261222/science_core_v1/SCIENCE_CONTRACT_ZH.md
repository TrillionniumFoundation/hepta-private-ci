# 固定 USPS [512,1024) 三臂评分：科学核心合同

## 固定对象与证据范围

本包是 source-only。独立 data-only prep v2 索引 f026fd237e530ac484f7cc2478601d3628df08cc；新 COHORT/receipt/H、云运行库和本包16例结果均未填。原27+1080两训练输入 actual 已发表7027e17ec3c89d86031f768c3d637e20c13f743d；只复用冻结算子和配置，不重跑原资格、LP或训练。本轮完整读了其ROOT_REVIEW和TRANSPORT，未重复接收10.8MB全输出。原8.4898357秒不推作新512行硬时限。

固定原USPS行[512,1024)、ID4000512..4001023、原顺序，无换行/重抽/按分数选样。所有7291行曾解码；已知旧模型评分为首512，未知预训练与其他选择史没有全域证明，因此real_holdout_qualified=false。原P1078/C512仅作权重祖先核验；原八NPZ627983B仍由原prepare完整核ID、18参数和3buffer，三个原模型可加载，但本次只运行mean600。

## 实际law与支持并集

每context固定old_mean→keep_at→omit_at，调用原single_path_generate.generate；不跑batched tree后抽叶，不拼别的模型on-policy输出。按完整已观察prefix展开Q52正前沿，最多141节点/461前沿项/320叶位置。叶质量统一为N/2^208；短路径乘Q剩余幂。完整门核所有正边、正叶/返回一一对应、零叶image/call=None、总N=2^208。

keep_at仍付原at forward，soft概率/旧compiler仅作diagnostic；实际action用固定计数。omit_at不造feature/probability/compiler记录。两者仍消耗原第四票，j<5的I计数3473414407891，高桶Emit，无新root coin。所有上游p0/a0/pt、非T分支、ctx_t和相同终端输出逐字核。外票条件均匀性仍是部署前提；本次用确定中点票枚举，无RNG。

准入先核三臂质量/实际输出/工作差，再接target、label。一个叶三臂都零则无anchor、无exp；old正则用old实际返回，否则用keep实际返回。由此覆盖旧零、新正的支持并集，不借用不存在的old输出或exp。每个anchor存实际arm/call/word/old-positive/完整argument；并集最多320。

沿原精确saved-word公式：pixel为权重(1+3target_j)的归一平方差；quality=1[token=label]*(1-pixel)；reward=quality-fee*实际linear_MAC；fee=5902958103587057/2^70、eta=5。每个并集正叶只认证一次exp(-5reward)到160格。keep沿用anchor成本。omit在T/TI输出逐字和完整work差核同后少288 MAC，故
exp(-5reward_omit)=exp(-5reward_keep)*exp(-1440fee)。
共同因子全系列认证一次并保存原interval工作图；区间乘法向外floor/ceil。每context至多150次乘因子，合计至多163840 anchor exp+1 factor exp，76800乘法。不调用宿主exp/log；失败保留started/returned及active，不把attempt当返回。

## 同mu与结论边界

每臂存moment外包、精确-quality/pixel/rawMAC/rawMAC÷18000；两MAC列单独保留并核有理等式。epsilon=1/512，u为新512均匀分布，顶点mu_i=(511/512)u+(1/512)e_i。对d_x=f_new,x-f_old,x：
sup_mu mu·d=max_i(511*sum_x d_x+512*d_i)/512^2。
原compare_contexts逐行向外包后核全部512顶点。四门moment/-quality/pixel/normalizedMAC均要求上界<=0；rawMAC另核。Primary omit，mechanistic secondary keep，同一old_mean/ID/target；不选最好context或结果。

比值为相同mu的候选/参考moment，不能取两个worst值之差。r_L<=Mnew/Mold<=r_U时，CE gain=-log(r)/5可用(1-r_U)/5与(1-r_L)/(5r_L)包围，不新增log。只覆盖当前saved-word精确公式和linear-MAC profile；未知selector/ticket、加载驻留、非线性标价、decoder/delivery成本仍null，不能称物理可行或总体泛化。失败或未决的科学门照实保存，不使程序为了好结果改样本。

## 预约、保存和恢复

begin_context在首次model前一次预约960个原PATH_CAPS、3个AUX_CAPS、完整reward envelope。正常实际最多320+270+270=860路径、10596480 MAC/context；全512最多440320路径、5425397760 MAC；保守预模型MAC预约7125073920。原七个Account局部门不变；合计每context1928blocks/104992record/6918144integer-expression/20544word/20480pixel/320exp/520输入hash。它们是有界块单位，不是CPU指令或时间。

原Aux word cap160000未改；完整old上界157620、固定模式146120。ctx_t export及固定记录增加独立预约。原一条路径全部算子仍逐call原Ledger计，不能只记MAC。

顺序：独占INTENT→三实际law→reward和工作核→AUDIT写/fsync/完整读回→SCORE同样保存→COMMIT同样保存→下个context。原Owner提供文件操作，本core没有文件API。callback的namespace字符串本身不是权限或互斥证明。AUDIT仅在严格相等后共享图像，保存三原group序列化SHA；可把anchor.image_hex填回并删image_anchor无损重构，零叶仍None。只驻留单context完整图，最后仅读512份SCORE折叠，不再model/quantizer/exp。

restore_complete_prefix只读已认证factor与原commit链，核canonical JSON（重复键拒）、SHA、ID/group/源/输入/epoch、预约守恒与单调累计已返账。只恢复完整前缀；active/首错或已有下一INTENT禁止自动重放。Root须先核原H、source/input/epoch收尾与实际partial费用，才能授权未启动范围。COMMIT不替代原Owner最终准入。不得在新云目录删去旧claim后重跑或仅因权重同SHA混合不同数字epoch。

失败保留首错、active law/reward、已完成pin和真实费用；不能保证任意异常下大对象必落盘。partial16MiB与独立小首错报告都是硬帽，落盘失败须保留真实H/partial状态。额外尝试须另列旧费用/空间，不能自动清零。

## 分组与当前未完成项

固定64×8。每context AUDIT8MiB/SCORE32KiB/INTENT16KiB/COMMIT64KiB，共8503296B。单组加factor64KiB、checkpoint256KiB、comparison4MiB、partial16MiB、outer8MiB，共97714176B<96MiB(100663296B)。剩余2949120B必须容纳实际容器/manifest/transport开销，不可额外塞入任意输入副本。

正常checkpoint最多512条pin；每条346B，加binding8192、原builder factor保守8192、vectors3014和其余4096，界201158B<262144。这个界不适用于任意外部JSON。精确加法见STATIC_CAP_ARITHMETIC。

一份outer报告的系列上界4399890432B；若64独立H各保留8MiB报告，上界4928372736B（含一次partial）。额外failedH/旧文件不可删除抵帽或归零，须原Owner库存另计。不继承旧1GiB帽，也不声称未来磁盘足够。

本包9个新/修订Python＋23个原字依赖，16新例待执行；data-only8资格独立。H/work/final时间、云source/output/private-input真实路径、云current loaded objects/数值字对照/H均null。ROG旧14critical、权重SHA、账号readiness不能替代云数字资格；其余接线见OWNER_CLOUD_CONTRACT。
