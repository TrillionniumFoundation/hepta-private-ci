# E96保存的逐输入导数覆盖

## 1. 结论

现有27件结果不是只有aggregate B/gradient。
每seed的E96_REFERENCE_VALUES.npz保存完整512×3×96的gradients及512×3的moments。
三项顺序严格为moment、quality、pixel_error；96坐标顺序为image_refiner.2.bias的64字，再image_refiner.0.bias的32字。
但是没有第四个逐输入MAC梯度数组；E96_COST_EXTENSION.json保存的是aggregate old/new MAC导数及aggregate cross_dyadic。

按目前已经声明的锚定MAC参考定义，可以用现有保存字值补齐每输入96维MAC导数：
新增模型forward=0，新增AD/reverse=0。
需要的是一次独立有界的读取与精确代数阶段，并验证全部逐输入导数的均值回到旧完整aggregate；
本稿没有运行该阶段，也没有把它算作已成功构造约束或已存在非零可行方向。

## 2. 本次实际读取范围

仅读完整science/RESULT.json（101944B，SHA d075d4ff77416a65e41ee988600e33b11c8b6b005675fb3744f2f4a37bdcef9c）、
根MANIFEST（3332B，SHA604c3212c97a86a1def0eca7e4783c3fb66ce7be8cca31fd559d944a99a442ab）、
driver元数据与实际生成源码。
没有打开、解压或重新校验新旧NPZ payload，没有解压gzip、import、运行AD或模型。
以下保存覆盖结论来自完整成功记录、不可变文件清单及实际写出路径的源级追踪；
不冒充本次已经对NPZ成员执行了一次新的读回核验。

RESULT三seed均complete/returned_rows=completed_rows=old_64_replayed_rows=512。
旧实际工作记录为1536图、23040次Dense、4608次reverse、992919552 forward MAC；
这些是旧E96实际费用，本审没有追加或重做它们。

## 3. 已保存的确切字段

e96_fit.py创建并写出如下十个NPZ数组：

| 字段 | shape | 含义 |
|---|---|---|
| ids | (512,) | 原有序输入ID |
| moments | (512,3) | moment、quality、pixel_error |
| gradients | (512,3,96) | 上述三个标量分别对两个bias块的AD返回字 |
| hidden | (512,10,32) | I路径image_refiner.2的真实输入tanh字值 |
| returned、qualified | 各(512,) | 全行返回/旧64及依赖核对完成 |
| probability、quality、pixel、reward | 各(512,320) | 原参考完整叶数组 |

fit在写出前要求所有returned/qualified为true、全部数组有限、512行旧回放闭合。
每行旧64导数、3标量和4个叶数组均与原旧reference逐字一致。
hidden同时绑定原15次forward中的第7号调用input_sha256；不是根据别的forward猜出的hidden。
E96_REFERENCE_TRACE.jsonl.gz还逐行保存gradient_values_hex、moment_values_hex、hidden_hex及完成记录，
因此三项导数存在NPZ与原hex trace两条保存来源。

注意gradients[:,0,:]是moment导数，不是条件CE或root CE导数。
uniform root梯度为−Σ∇moment_i/[5Σmoment_i]；
顶点μ的root梯度为−Σμ_i∇moment_i/[5Σμ_i moment_i]。
quality坏方向要取负号，pixel_error坏方向保持正号。

## 4. 三组新NPZ的固定身份

| seed | 文件bytes | SHA256 |
|---|---:|---|
| 7103 | 3863553 | d61fa6be165098f7473b718427281616cffe6037e051a502dcba6e7c05a35c30 |
| 8207 | 3863327 | 8e0582fc71f159637179d97756139138e8bbe38bc87bb85a8796ef7c4c390292 |
| 9301 | 3863797 | ce0161ae5207a99f88934becee651c44940dec5915dc34d3de220fa0d21d413a |

三件完整路径均为
/home/qian-qi/.cache/ndu-e96-reference-projection-result-282018167c22-v1/science/<seed>/E96_REFERENCE_VALUES.npz。
它们的pin来自完整实际MANIFEST；本审未读取NPZ二进制内容。

## 5. 第四项MAC为什么尚未逐输入保存

CostExpansion.__init__仅设置全局self.old[64]和self.cross[64][32]。
add对每输入的10个I前缀直接累计这些全局量，没有输出或存放该输入独立cost-gradient行。
finish统一乘3200/512，得到old_cost_gradient[64]、new_cost_gradient[32]，并写全局cross_dyadic。
所以不能把E96_COST_EXTENSION的cross_dyadic误当成512个逐行Jacobian，也不能只由aggregate反推出各行。

但生成这些导数所需的完整因子已经保存：
原SOURCE_ROWS.jsonl.gz的p0/actor0 counts、image_i_hex；
原PROBABILITY_ANCHORS.jsonl.gz的normalized_pi、anchor_hex、signed_anchor_error及prefix/ID；
新NPZ/trace的hidden；
同一STEP600的image_refiner.2.weight及E96_COST_EXTENSION中的exact output_weight/coefficients。
固定路径和每件输入pin见driver_review_v2/INPUT_PLAN.json，不需要重新抽样或推理。

## 6. 零新增AD的逐输入补齐公式

对输入x和I前缀i，Q=2^52，
w_xi=count_p0[x,i] count_actor0[x,i,I]/Q²；
π_xi是原保存anchor_hex对应的精确binary64有理数，不重新选择锚点；
y_xij是原image_i_hex，h_xik是新E96 hidden。
A_j是原保存coefficients[j]，W_jk是同一STEP600的固定输出权重。
定义t_xij=w_xi π_xi(1−π_xi) y_xij(1−y_xij)。

则每输入锚定成本导数为
c_x,j=3200 A_j Σ_i t_xij，j<64；
c_x,64+k=3200 Σ_j A_j W_jk Σ_i t_xij(1−h_xik²)，k<32。

这些只是CostExpansion既有式子在求全输入和之前的分组。
以精确有理数计算并对x平均，必须逐坐标等于已保存old_cost_gradient/new_cost_gradient。
同时保留512个ID、每行10个prefix、原normalization/anchor误差及全部旧64一致门。
h=±1处沿原声明的饱和常值延拓，其导数因子1−h²为0；不能临时改成atanh(±1)。

这是现有锚定MAC参考的导数，不是整数q+阶梯函数的导数。
其与真实逐路径MAC变化之间的paired bridge仍须单独界定，并由真实MAC/robust门验收。
新代数的Fraction/dyadic/展开/I/O费用须预先冻结并实测；此处没有把它记作免费。

## 7. 固定96图的可微范围

reference_row调用model.tree，固定三个legal masks，形成320叶mass并作positive mass归一化；
三个标量分别为Σp exp(−5reward)、Σp quality、Σp pixel。
reward=quality−5e−6*固定叶MAC，未调用整数positive_midpoint量化，也未进行greedy argmax。

在这两个image_refiner bias块内，encoder、draft、p0、pt、x0和xt均不变。
I/ TI图像、依赖I图像的pit和xi actor可以变。
features里的sort只作用在与这两个bias无关的p0或pt上；
token==label也是固定枚举叶标签的常量判断，不是对可变输出argmax。
因此在实数参考、固定菜单/输入、固定正scale及正归一化分母下，
活跃图由affine、tanh、sigmoid、softmax、exp和平方/正分母运算构成。
若将来改encoder/text参数，sort/tie和其他依赖需重新审查，不能继承本限定结论。

实际Torch AD返回的是浮点图的保存数值。
把这些字值转Fraction可保持其精确身份，但不自动得到实数理想函数的误差界，
也不把离散F64程序、q+量化或真实端点变成可微函数。

## 8. 如果改用同一归一化概率图的MAC导数

若下一方法决定把MAC参考改成Σp*costs且p严格取同一reference_row的归一化mass，
这是新的参考定义；不能静默替换原锚定c。
旧结果没有保存它的完整逐输入Jacobian，三个标量的Jacobian不能一般恢复第四个。

在机械复用现有完整图、禁止另造解析导数实现的条件下，可用每输入一次相同15-Dense重放，
仅增加一个96输出的reverse，提取该成本标量导数。
三seed总计1536图、23040 Dense、992919552 forward MAC和1536 reverse；
只是一种明确有限的补算方案，不宣称它是所有可能算法中的计算下界。
旧graph已释放，没有可免费追加的保留autograd tape。
此方案本次未执行；若保持当前锚定MAC定义，则完全没有必要为补齐逐行c而作这次重放。

## 9. 下一步最小闭合

首选保持现有参考定义：
有界读取三新NPZ及旧锚点/来源行，形成c_x的96列，核全512行与均值身份；
再按固定ε构造全部有限顶点行或完整分离oracle。
这可复用保存三项导数，新增forward与AD均为0。
LP资源、非零可行性、实际F64候选形成、paired余项和真实五门/robust门仍是后续独立事项，
没有因源级可构造就提前宣布闭合。
