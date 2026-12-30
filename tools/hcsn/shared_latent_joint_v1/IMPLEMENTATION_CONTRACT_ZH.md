# 实现合同、来源与固定运行菜单

状态：SOURCE_ONLY。源写入/tmp；未运行候选，未创建provider任务，未改变普通Git ref。菜单先封存并全文回读：blob689f1ab6dbbde6f47c65a9c94ffce5c31989e195，5519 B，SHA256 45f5468f589d2f94252852844ef02201298a3505cc47725a96fb796c69fa7017。

## 1. 与R358–360的接续

| 材料 | 已有结论及本次阅读范围 | 精确来源 |
|---|---|---|
| R358 | 已全文读原证明与peer；固定full-scenario covariance、affine portfolio/共同凸law域的saddle和gap。不重发为新定理。 | 原证明3eed9f3a07f1c212aa69f299195291eeff4783c5，11288 B，SHA256 3e8a61ac0a6f06123e68c7446fcd42999256540d3e3af3985de45495e287216d；完整SOURCE11157ae10ca150db4a264d82742b0ac78d666a8f，221602 B，4920fd9f5be09a59621461f873ea1e08e0b9209edffd51b9c75479dccfc82c4b |
| R359 | 已全文读PROTOCOL；两态真实law credit、残差/差分边界与单步例。 | SOURCE bbc82eb0b47e95f8a9cbd89446c510d5187e4bfd，279384 B，0314960dfb9ccfd6ccf026b9bdf78073742c3b0d3b6bf88aa79f040e176733cc |
| R360 | 已全文读采用稿与peer；抽象joint kernel的一阶credit、encoder链及critic边界。新增具体latent实现与完整二阶。 | peer/采用包6709d76ec79b166d34d77e856cd81954f1d56cdc；原证明4a7f2a279f1b08df6cf50e91a129b1a141d1a754，12730 B，5c2eea49c604cf09d9a5dd39c4d786c5688930f5151a0395fd83024cbde5d96b |
| Native | 已全文读Model::forward；以真实Rust为同义对象，不补猜缺失Python oracle。 | hcsn_qvi.rs blob2494aed61430e9b3b712dd669d8b1e8de253cc67，18313 B，dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28 |

本包不包含任何历史private control JSON或真实用户样本。

## 2. 原生接口与新联合头

400-state=8 boundary+8×(40 active+8 age+1 escape)。tail26=8 feature+10 logit+8 event count，不能当26概率。8 cell也不是8模态。现有head的W在native参数76..155，bias156..165；forward本身不被本包修改或调用。

| raw slot | 新语义 |
|---|---|
| 0,1 | K=2 latent gate |
| 2,3 | h0、output0二元decoder |
| 4,5 | h0、output1二元decoder |
| 6,7 | h1、output0二元decoder |
| 8,9 | h1、output1二元decoder |

link固定为(1+raw²)在每对内归一化。它可直接接受10个完整参数Jet，定义4原子新joint model。旧digit分类golden只能确认原前向身份，不验证新语义/质量。真实backbone供给raw jets和全段界仍待接合，当前fixture不是native输出。

一般K、M、categorical sizes C_m的直接head需要K+KΣC_m个raw scalar，概率自由度(K−1)+KΣ(C_m−1)。8二元输出、K=2需34 raw scalars；C08仅资格这个有限代数，不声称原10维头已表达8输出布局。

如果H改变phase body，需要K个条件分支：完整复制约400K+K权重；共享boundary变体可为8+392K+K，但属于新架构，须重证transition。非线性分支不能先平均state再声称等价。persistent H需要H或belief充分状态。

单tuple的factor合成O(KM)，全部N=ΠC_m枚举O(KMN)。条件独立scalar quality的矩可用O(KΣC_m+KM²)，D+低秩存储O(M+KM)，不计算任意非线性continuation。P维full Hessian另有O(P²)原语成本；方向2-jet保持常数通道。真实decoder序列计算不在这些代数成本内。

## 3. 完整fixture公式

参数t=(t0,t1,t2)，region=[−1/2,1/2]³。C06/C07共用基点(1/4,−1/8,1/8)，input x=−1/2或1/2，固定权重1/3、2/3。定义
z0=t0+t1t2+x/4，z1=t1+t0²−xt2/4，
a=t2+z0z1/4+t0z1/8。
raw_j=(j−4)/10+(j mod3+1)z0/8+(−1)^j z1/9
+(j mod2+1)a/12+(j mod4−1)t0z1/16
+(j mod5−2)z0a/20+(j+1)t1/40，j=0..9。

qualities：
r0(y)=−(1+y)/4+z0/16+t1ay/32；
r1(y)=−(2−y)/5+z1/20+t0ay/40。
b0=1/2+t0/16+z1/32，b1=1−b0。
U=b0r0+b1r1−y0y1/32+t0t1y0y1/64。
c=(t0²+a²+z0²/2)/32。
这显式包含encoder、policy、物理参数直接项、portfolio、joint terminal interaction与费用。r_m仍只依赖自身输出，所以r的协方差分解合法；U的joint项使用全枚举，不能用r的均值/协方差偷偷代替。

整个fixture region上|z0|≤7/8、|z1|≤13/16、|a|≤373/512。b0∈[1/2−1/32−13/512,1/2+1/32+13/512]⊂[0,1]。上述粗界给r0,r1∈[−1,0]并留出joint项余量，U∈[−1,0]，c≥0。候选逐点检查该域，不把点检查称为whole-region证明。

其他C01–C05/C08的显式常数与positive-square因子见MENU与fixtures.py。所有都是authored rational laws，无数据拟合/新oracle训练标签。

## 4. 精确验证和预冻结计数

| 检查类别 | scalar checks |
|---|---:|
| 50个factor的值/3gradient/9Hessian归一 | 650 |
| 284 atom的score/log-Hessian闭式 | 3408 |
| 564 component posterior的3gradient/9Hessian | 6768 |
| 284 posterior归一jet | 3692 |
| 8 joint归一jet及score归一恒等式 | 208 |
| mean和second moment的score路径 | 208 |
| 22质量均值、92 covariance条目的完整jet | 1482 |
| 8 portfolio variance完整jet | 104 |
| 42 conditional variance非负、22 D非负、16固定PSD探针 | 80 |
| 284 payoff域、8费用域 | 292 |
| 8 simplex完整jet、22 weight非负 | 126 |
| 8 NDU gradient的3×2符号系数 | 48 |
| 16负对照、2 input合同、6总计数 | 24 |
| 合计（静态计划，尚非实跑） | 17090 |

PSD依据完整L8恒等式和非负条件项的证明；两个探针不是PSD的完整数值证明。所有ordered Hessian项都保留，不只存对角线。

原始正例8、joint atoms284、component atoms564、归一因子向量50、概率项99；另3个derivative-cut图保持primal相同，仅故意漏掉encoder/policy/cost信用。未来执行会构造11个fixture图、计算296个atom完整jet（284+12）。MENU的model_or_provider_calls=0指native模型/外部provider，不能把实际reference algebra隐瞒为0工作。矩阵逆、数值root、采样和训练步均为0。

NDU用A+B√D精确符号编码；radical没有数值求值。负对照的非零判断考虑D为有理平方的退化，不能只用系数不同。

## 5. 固定运行入口和失败保留

先全文审阅源码/理论、核immutable pins，再经Root正常资源流程运行：

~~~sh
python3 -B run.py --output /absolute/new_output_directory
~~~

output目录必须尚不存在且在源码目录之外；父目录已存在。只用Python标准库，无安装。提出120s、CPU100%、1GiB；这些是待正常profile审核的上限，不可自行抬门。所有输出create-only；每文件≤4MiB，总≤12MiB。runner先核MENU与SOURCE_PINS，再导入候选；源码before/after逐字身份必须一致。

8文件：QUALIFICATION.json、CASES.jsonl、ATOMS.jsonl、CHECKS.jsonl、NEGATIVES.jsonl、INPUT_OBJECTIVES.json、WORK.json、SOURCE_IDENTITY.json。每个完整atom包括q/component/posterior jets、score/Hessian、完整payoff；所有scalar checks与负对照保留。任一不符、未检出、计数改变、异常或资源不足都失败；不得改菜单掩盖原失败。源码写作期只做AST/文本/pin检查，未运行任何候选。

VERIFY_SAVED.py只读取上述saved artifacts，不import候选；它独立核身份/算术并区分guard与derivative-cut原始执行的receipt-only子主张。即使通过，也不能单凭自述source manifest替代正常执行/collection的身份接合。

## 6. 后续真实训练和剩余条件

联合负对数似然梯度−s与Hessian−L可训练encoder/gate/decoders，但通常非凸。条件职责不是future-value oracle。NDU策略更新必须给完整law credit及当前critic残差，旧冻结误差球不能跨law变化复用。有限采样及off-policy必须使用真实joint比例与支持，不得用边缘乘积替代。

HIA可承载有界shape的factor、posterior、moment、score/2-jet内核和成本核算；本批没有审核HIA编译器现成能力，不冒称语言已经提供完整encoder/梯度/二阶/事件证明。

仍未闭合：真实完整输入encoder和全初值边界链；joint数据及模型结构依据；H时间语义；训练参数anchor映射；真实head/wholecurve接合；完整费用、terminal、policy与recursive driver；新law下的非零critic资格；数值/libm误差；训练与推理质量。固定finite代数和条件定理只关闭明确的模型/接口缺口。
