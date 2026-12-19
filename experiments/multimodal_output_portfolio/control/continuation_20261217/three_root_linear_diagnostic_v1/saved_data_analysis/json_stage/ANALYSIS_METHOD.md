# 三视图线性诊断：冻结的纯数据分析方法
状态：PREPARED_DATA_ANALYSIS_METHOD。阈值、分析顺序和分类按固定39aba约定，不据新结果调参。本方法不执行候选、模型、投影器、SVD或H。
固定诊断包39aba789249c26e47653709344cf09df62c2314b；源d2db303fbf2bdc110d13a2f47b3bf86eaf6720da（38,338B，SHA28058690430286611d50f2b0b96bfd681a3d635bfccb45656a31c985d7227968）。
输入7352830b2ac722618beb082ad4c3447a38b5e3d0、PROCESS37f34182c7e7e14ae51a4737b2e547a355c32852不变。本方法不改R8、盒、gamma、CE∧B、轮数或预算。
## 1. 入场及保存事实
1. 正常H终态须绑定原PROCESS/source/stdin；磁盘RESULT.complete不单独认证正常成功。先核全部completed_files加RESULT，成功准确33文件，总≤8MiB、单件≤4MiB。
2. 原source/input、10份original、训练合并输入与原proposal/decision逐字核身份；核原输入全postcheck及reconstructed_trial_matches_original_commitments=true。
3. 一次重建须匹配历史F32 combined-text SHA、24 before/after全部字段、原精确编辑平方和及固定solver计数。任何不匹配保失败前缀，不把新F64轨迹称历史轨迹。
4. 原run未保存F64生成参数。即使新F32全部匹配，新F64词只属于这次重建；不能从舍入后的SHA推回唯一旧F64词。
5. 核shape、little-endian与finite；哈希保signed-zero原字，数值上±0同值。24视图严格为8train×(0,−1,+1)，目标仅原08..15；无eval payload。
6. initial参数只配initial_Z；soft、generated、rounded-trial只配soft_Z。不得把initial参数作用于soft_Z的反事实值冒称原initial输出。
7. 前25槽覆盖所有固定目标及EOS。非目标greedy输出仅当此前缀内有EOS才可完整重放，否则标unfinished；全64头SHA不能补造后39槽。
## 2. 精确字算术与各阶段
finite F32 word以2^-149计整数I32：subnormal取mantissa；normal取(2^23+mantissa)<<(exponent−1)，再取sign。F64同理以2^-1074计，normal用(2^52+mantissa)<<(exponent−1)。
z_i=(private_h_i,1)，B[p,a,:]为16weights加bias。只重算保存数的有限线性和：
- G=generated B64·saved soft Z32的精确实线性值。
- C=rounded trial B32·saved soft Z32的精确实线性值。
- A=保存的实际F32 head logits。
- Dg/Dc=保存的generated/cast-parameters F64点积结果。其word代表精确数，但不是精确实点积。
统一单位2^-1223：G=ΣI64(B)I32(z)；C=(ΣI32(B)I32(z))<<925；A=I32(logit)<<1074；Dg/Dc=I64(logit)<<149。
逐token恒等A−G=(C−G)+(A−C)。前者为参数cast已观察效应；后者为固定head/kernel的总算术偏差，含累加/融合/bias舍入，不能仅凭此分辨内部实现。
另算Dg−G、Dc−C，分离F64点积自身偏差。全差及大小比较可精确整数完成，不依赖普通double相减。
initial B32/Z32和soft B32/Z32分别重算与各自保存F32 logits比较，不混feature。
gamma_accept=1/256对应2^1215整数单位；generation=1/128对应2^1216。双阈值固定报告，不互换。
普通十进制只作展示，原word/整数为复核依据。
## 3. 每槽、每view和最坏违约
8. 复核369组/66,027 rival。ASCII target前缀在UTF8边界；25槽内合法集合0..127与194..244，p>0加EOS256，再排除target。p=0禁EOS。
9. 每stage独立选最大合法rival，平手最小token；不能沿用另一stage argmax。逐组输出target、rival、最小margin、两个阈值的deficit/通过位。
10. 保369逐组并汇总25槽/24view最坏组及计数；负、零、正、恰等阈值分别记录。缺失数据不填0。
11. 对实际A的rival另作固定rival链G→C→A，才可逐差相加；各stage最坏margin可能换rival。
12. Ecast=max_legal|C−G|、Ekernel=max_legal|A−C|，包含target；核g_A≥g_G−2(Ecast+Ekernel)及逆向差界。
13. 精确G已违约说明生成残差存在；G通过而C/A翻转才分解cast/kernel。固定trial的E不当未来任意候选统一误差界。只读取Dg/Dc尚未精确点积时，必须称F64点诊断。
## 4. bias、feature几何和顺序干扰
14. initial/soft分别核最后一列恒等1。算精确||z||²、||private_h||²、bias比例1/||z||²、Gram及pair距离平方；同packet异innovation/异packet同innovation/异packet异innovation分开。
15. 已存52个SVD结果仅F64数值诊断：阈值max(m,n)·2^-52·smax。24×17最多17个独立列，condition有限不意味24行独立；低数值rank不推出margin不等式不可行。
16. 如需精确rank，可对保存F32整数矩阵做有界fraction-free消元；只证明这些dyadic词的rank，不是无限精度tanh/adapter的rank。位长/工作中断标unknown。此阶段不重新SVD。
17. 每组最坏竞争者的精确gap分解为(weight_t−weight_r)·private_h+(bias_t−bias_r)。报告符号/大小和编辑bias能量比例，不用“bias主导”代替数字。
18. 固定约束法向n_i=(e_target−e_rival)⊗z_i，其内积n_i·n_j=s_ij(z_i·z_j)；s_ij由四个token相等指示数组成，取−2..2。
19. 无clip/ball修正的孤立实线性投影，修复i正deficit δ令j的gap改变δ(n_j·n_i)/(2||z_i||²)。负耦合证明此类更新可破坏j；算其符号、比例及每组最负的同槽partner。
20. 原程序每pair都调用box clamp；box_projection_calls只数调用，不证明触边次数。ball_rescales=0不证明无box干扰。最终B/Z不能恢复每步rival/deficit/clip/轨迹，不能冒称重放原64扫因果日志。
21. 每槽列冻结访问顺序及最后active view/target。历史all-open-fridge可与最后active约束关联，不能据一致性证明唯一原因，更不能据eval调整顺序。
## 5. 原空间必要半径及盒界
以下只针对固定Z的精确实线性系统；没有任意未来TF.linear统一误差包络，故不称实际F32总体不可行。
同槽i,k的目标a≠b且互为合法rival，d=z_i−z_k，S为soft中心，q=[2gamma−(S_a−S_b)·d]_+。
两约束相加要求(B_a−B_b)·d≥2gamma。d≠0时，原空间必要编辑平方下界：
  L_pair(p,i,k)=q²/(2||d||²)。
bias在d中严格为0；不能把常数1计入pair距离。d=0且q>0给实线性矛盾；q=0给0。
单约束L_single=[gamma−(S_t−S_r)·z]_+²/(2||z||²)。
每槽取全部single/pair的最大值L_p；25个槽的参数互不相交，所以||D||F²≥Σ_p L_p。不得把同槽重叠约束直接相加。
R8的必要条件为Σ_p L_p≤64，非充分。全部精确有理比较，无需开方；accept gamma与generation gamma分开。
绝对盒[-4,4]还给必要pair条件2gamma≤8||d||1。违反它只否定上述实线性盒内可行性，不替代实际F32接口。
实际F32半径另从109,225个soft/trial词核ΣΔI32²≤64·2^298并匹配历史字符串；不能与必要下界冒名。
两锚式经control独立手推确认：Cauchy与||Da−Db||²≤2(||Da||²+||Db||²)；槽内max、槽间sum、d=0和盒界条件成立，F32结论仍需显式误差余量。
## 6. 解释及交付
22. 按“已验证字节/精确等式”“固定浮点点诊断”“有条件几何推论”“未知”分类。partial或commitment不符先保失败，不从不足证据发布归因。
派生表为inventory、25槽/369组residual、24view/pair geometry、固定rival coupling、25槽必要半径见证及简明诊断；保source/INPUT/RESULT/正常H原件身份。
所有实际秩、误差、比例和下界在完整数据到达前为空；JSON先到仅报告它保存的点诊断。绝不预填新方案成功，不改旧B/门/候选次数或运行时间。
