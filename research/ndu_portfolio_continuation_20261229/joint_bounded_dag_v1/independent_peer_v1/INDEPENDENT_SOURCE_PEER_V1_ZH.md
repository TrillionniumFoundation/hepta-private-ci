# joint_bounded_dag_v1 独立源码与数学审阅

结论：PASS_SOURCE_WITH_DECLARED_SCOPE。未发现必须修改项；不是执行通过、自然校准或完整训练接线通过。审阅者 /root/restart_ledger；候选作者 general_ndu_solver。本报告不把原 ROOT/leaf 数学稿的历史接受或作者检查重新标作本次独审。

绑定完整32件 SOURCE_ONLY packet `062ad502c3ec5eb5c6641abef35cc43286a74816`，225349 B，SHA256 `9ee097726c244b8635b90a3e1acd7ab2c0ad88bf431c1715f91e3d8b4a023a70`；map `587dfbc0a45c71041cb33be07d3e04b88c432c20`；freeze `7b9e80f3e2173548105ab8e360061c8b61541df1`；方法 `c3c5ebe60db5c3e5af784813c629a66f33c454b1`。

本次0 AST/import、0测试、0候选/参考/求根、0模型/native/provider、0 Git ref写入。只做全文阅读、手工推导、字节/行数/JSON清单及文本补丁核验。没有新runner、执行协议或候选改动。

## 1. 阅读和准入

完整阅读6份新生产源453行、独立tests123行、方法111行；以及7份未改运行依赖749行。另完整阅读旧 consumer_contract/evaluation、joint-score理论、leaf方法和root-gradient-error V2，以核对继承的对象与接口；旧接受记录只作身份背景。AGENTS根本此前已全文读取，本轮仅核同一原件身份。

admission.py 的调用顺序成立：两个 Scope、共同设置、全部节点与fee、全部原leaf.Input内容、每条条件概率、context报告一致性、可达性全部检查完成后，evaluation.py 才开始P256单项转换和任何公共leaf求值。leaf._Run仅承担准入辅助；此处没有通过私有助手提前计算score。

Scope严格名义类型，version/score_version/coordinates、task/law/objective/fee/point/report/epoch、完整模型/模态/标签轴逐字段受界。原leaf.Scope又检查场景、context与标签。expected_scope不是一个只核digest的旁路；其本身也先准入。

所有叶的weights/gamma/eta/paid_mask准确相等，公共scope轴和版本一致；同(modality,context)的完整报告表逐项相等，scenario_id不重复。每模态context≤4，不因权重0或偏好0忽略输入行。paid_mask非空，面外权重必须0；面内权重为0仍保留原费用。

图门完整：N≤257、E≤512、每Chance 1..256个严格更早且互异child，拒bool索引；所有节点结构可达。遍历不按概率删边。总stack push≤E+1、每节点最多扩展一次；共享节点和零概率分支均有限。

## 2. 同一原叶和同一个Work

evaluation.py直接调用导入的原 `joint_bounded_score_v1.leaf.evaluate`，原Input名义类型也未替换。每个ScoreLeaf恰一次公共调用，传入同一个caller work与新的原leaf.Progress。全部叶返回后才进入Chance备份循环。

公共leaf返回立即保存Result并增加leaf_calls，再做值/梯度交域；后续交域失败不会丢掉已实际返回的叶。叶自身末检查失败时，外层只记attempt，原leaf.Progress仍保留provisional和首错。两者没有混为成功调用。

Work没有被创建、重置或替换；entry/final snapshot保留调用者原累计支出。TracedArithmetic虽把Trace作为其工作代理，Trace.take/check/atomic全部转给同一原对象。reserved/attempted/library_observed是不同计数，不要求相等。

Work采用声明的take/check/atomic/snapshot协议而非认证名义类型；单线程、原依赖和计数器不重置仍是调用方条件。包中明示此限制，不能据duck typing证明可信执行。

## 3. 固定P0的数学组合

精确原常数为a=5764607523034235，rho=a/2^58，lambda=a/2^60；b=3602879701896397，beta=b/2^55。9b=32425917317067573<2^55=36028797018963968，故0<beta M<1。1/32<9(rho-lambda)等价于2^55<27a=155644403121924345，也严格成立。

对完整非负归一p和v_i∈[-9,0]，r_i=p_i[1-beta(v_i-mu)/sqrt(1+Var)]≥0且sum r_i=1。因此Phi单调、常数保持并落在[-9,0]；负增广欧氏范数给出其凹性。h'(u)≥1+rho-lambda>1、h''≥0，逆函数单调且凹。

c≤1/32和上述严格裕量给h(-9)≤-9-9(rho-lambda)<-9-c≤Phi-c≤0。源码仍保留原inverse对整个数值target区间的域门；纸面闭盒并未用来跳过原检查。

叶为同一点w的凹二次式，完整ambient gradient在[-1,1]。每个Chance的链式导数为 sum_i r_i*g_i / h'(u)，允许负分量；非负系数的和≤C=(1+rho-lambda)^(-1)<1，故有号梯度盒[-1,1]有效。

共享child只复用其同一点结果，再按每个父节点自己的完整概率行组合，没有在父行重复增加总概率质量。不等深DAG采用逐节点递推，不用最大深度冒充所有路径的衰减长度。费用与law在微分中固定；若随w改变，当前导数不覆盖新增项。

原叶多项式与全局严格单调的h给出边界处共同ambient扩展；这里不是对不同坐标约定的梯度拼接。score/report族的乘积结构不把真实P0换成边际乘积。

## 4. 向外区间与signed传播

每条准确概率单项先转原P256 Interval；其端点不另行归一成另一条law。下/上child端点分别送Phi，利用同一个真实p下的坐标单调性得到父目标外包围。

_moments的mean与真实child hull相交，variance与[0,81/4]相交，均有精确概率行归一和Popoviciu界支持。交集失败直接拒绝，不取一个浮点方差点估计，也不补任意0。

factor仅与已证[0,2]相交，probability非负且slope严格正；随后原四角mul将这些系数乘有号child gradient。新路径只使用SIGNED_GRADIENT_BOX，未调用/改写旧[0,4096] GRADIENT_BOX来截负数。

下/上Phi、inverse、slope、所有gradient均来自同一个Problem、同一P0、同一w和paid face。没有逐节点重选law、把不同点的梯度混合或把一个robust下界当同点P0值。

## 5. 失败、期限与可审前缀

Trace.step先保存原参数，执行后先保存已完成值，再做同一Work后置check。Trace.atomic的capture把函数返回值放进last_atomic，之后才由继承Work执行观察计数和后置期限检查；因此这一窗口失败也保留已算出的值。

原Problem/expected_scope/Work、所有准入Progress、每叶原Progress/Result、完成节点、当前coefficients/partial gradient、最近原语及atomic都保留。未完成项保持其原partial/null含义，没有重算补齐。

最终Evaluation先放入provisional，Trace.step的末check通过后才设returned=True。最后检查失败时外层捕获原异常对象和traceback并bare raise；provisional不等于成功返回。该路径无cleanup、自动重试或时钟重建。

继承Work内部尚未更新的观察计数不等于实际机器工作0；原方法已经限定其作用范围。合作期限不能抢占一个Python/GCD/原inverse调用，本审阅不把它升级为硬实时保证。

## 6. 精确归一与有限工作上界

32bit law单项不保证32bit前缀和。第j项前后，规范分母整除分母乘积，≤32j bit；前缀≤j≤256，使规范分子≤32j+8 bit。标准cross-add未约分分子保守≤32j+9≤8201 bit，分母≤32j≤8192 bit。_sum32在做该加法前核这些上界；最后准确sum==1才准入。

该较大整数只停留在exact Fraction准入；P256.exact仅接各32bit单项，其numerator*2^256≤288bit。没有把8201bit部分和传入旧4096bit P256门。叶的128bit共同LCM及原2834bit临时界保留，未将不同叶的LCM相乘。

新固定网格结果为260bit值端点和257bit有号梯度端点；未交域mean/second、factor、最多256项gradient总和均有方法中的有限外界。544bit新原语临时保守界足够；原超越函数和inverse内部仍沿既有M9界与拒绝规则。

独立按源码计数：_leaf的准入部分在K4/d4/S1024最多13416 reservation units，节点外侧fee/type/leaf_fee另4，低于作者13515及采用的20000L宽界。两次全Scope、设置、图/可达性与逐项law转换均被64N/128E/20000常数余量覆盖。

备份逐边：三次moments为21单位，两次Phi的point为2，child交盒1，factor/coefficients7，K≤4的有号乘加8，共≤39。每Chance的固定部分含一次inverse200000、两次cosh共1024和其它56，≤201080；作者采用201128J+64E是向上余量。

原单叶公共求值≤43714，连同准入、交盒和返回，所给 U=63720L+201128J+128E+64N+20000成立。利用L≥1、L+J=N≤257、E≤512，最大取L1/J256/N257/E512，得U≤51654472。不能把互不相容的L257与J256同时放大；原方法没有这样做。

这是本调用新增的逻辑reservation上界，不是CPU指令、全部宿主费用或300秒成功保证；已有work支出不被此U清零，额度不足仍合法拒绝。

## 7. 普通测试与身份

8个普通unittest方法静态展开为10次公共evaluate：4次成功计划、6次拒绝/注入失败；总原leaf调用计划6、backup4、Phi8、moments12、inverse4。cosh与根内部迭代只按未来真实观察记录。这里没有运行这些计划。

手算锚为两one-hot报告、w=(1/4,3/4)、观测0：score=-9/16，ambient gradient=(3/4,-3/4)。另覆盖共享子节点/零质量完整分支/不等深、gamma=eta=0、paid零权重仍收费，以及坏law/context/fee/bool/已有预算和最终provisional异常。最终期限案是预声明合成异常，不是观测到真实墙钟超时。

32项嵌入内容bytes/SHA/lines全部吻合；32项map、30项freeze、16项未改来源身份一致。32个独立Git blob逐字读回。3份add-only patch重建7个新Python原文完全相同；7项物理/非空行数相符。新生产453行，tests123行，逻辑组253/200/123分别<500；没有把总576行藏成一个<500声明。

## 8. 接受范围

本peer接受：固定完整声明P0、固定报告/点/paid face/费用上的有限DAG值和signed ambient gradient外包围，以及上列准入、保留和逻辑工作界。原候选字节未修改。

数值输出仍是numerical_enclosure_only；representation_error、calibration_coverage、physical_cost、robust_lower_bound均保持None。无TV104、Gap22实际调用、MP1/Q32、robust selector、自然producer、神经训练或默认dispatch接入。P0真实可行、未来覆盖与原件来源不能由scope标签证明。

源码接受不代替Runtime原普通测试、解释器/依赖绑定和实际资源收据；也不主张所有上限输入在期限内返回。无需为本peer另造资格runner或扩大候选。
