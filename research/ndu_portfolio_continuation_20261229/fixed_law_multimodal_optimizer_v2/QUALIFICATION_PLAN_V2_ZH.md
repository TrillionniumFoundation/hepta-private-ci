# 多模态 V2 固定辨别方案：20个public调用

状态：SOURCE_ONLY_DESIGN_WITH_FIXED_FIXTURE_SOURCE。尚未构造cases，尚无完整资格runner或RUN；本稿不授权实际执行。
新fixture只调用本V2的optimize/evaluate_at；不调用旧quantizer、旧M9候选、模型、autograd、有限差分、自然数据或训练。

## 1. 固定调用与封存

qualification_design/multimodal_fixtures_v2.py 包含10个正向合同、10个拒绝；invoke每例至多调用一个public入口。
一共17次evaluate_at、3次optimize。P02最多1完成点、P09最多3完成点、P10预留拒绝0完成点；7个其余正例各1点。
因此成功路径至多11个不同完成点；两组paired场景各一次内部backup、P09每点一次，共最多5次内部backup。
selected或point在结果中的重复记录不新增候选/参考调用；按case/point序号去重。
每个public操作默认沿原80,000,000预留/最长未来300秒；P10仅128预留。最终whole-phase/文件/环境帽需在具体runner审阅前一次冻结，不能把本稿当运输门。
全部20候选的原始typed输入/返回或异常、共享计数快照应先持久seal；之后才导入独立参考。非法对象不得先走Problem.record。
如果出现预算外异常、期限、写入/关闭失败，保留原primary和所有已取得原件，不重试、不以此选择替代输入。
旧M9的20例不自动充当本方案，旧单LogLeaf参考不兼容JointLogLeaf；本次没有运行旧参考。

## 2. 正向病例及独立预期

P01_single_modality：一个模态η=1，目标概率向量(3/4,1/4)，w=(1/2,1/2)。
叶值为log(1/2)，完整梯度为(3/2,1/2)。用此解析式核结果，不额外运行旧候选。

P02_joint_interior：两模态各η=1/2，目标向量分别(3/4,1/4)与(1/4,3/4)，仅闭支持面mask3。
令x=w0，则Y(x)=1/2 log[(1/4+x/2)(3/4−x/2)]；乘积=1/4−(x−1/2)^2/4。
所以x=1/2是唯一最大点，值log(1/2)，梯度(1,1)，真signed-cut gap为0。optimize初值即此点，最多1次完成点。
候选返回应包含此值的向外区间与非负已证gap；数值帽未闭合须保留未闭合，不改输入。

P03_joint_boundary：两个模态目标向量均(3/4,1/4)，η各1/2。
指定w=(1,0)，Y=log(3/4)，梯度(1,1/3)，模型0是闭面最优边界；不能仅凭全梯度为正错误选内点。

P04_four_modality_tie：四模态η各1/4，所有模型/标签概率都1/2。
任意w值log(1/2)、梯度(1,1)；使用w=(1/3,2/3)。退化面仍保留完整轴与收费语义。

P05_opposite_paired_law 与 P06_same_paired_law：
K=2，两模态η各1/2；每个模态的模型0预测(3/4,1/4)、模型1预测(1/4,3/4)，固定w=(1,0)。law为两个等概率paired情景。
P05情景(0,1)/(1,0)的叶都 a=1/2 log(3/16)，Var=0，根h^{-1}(a)。
P06情景(0,0)/(1,1)的叶分别log(3/4)、log(1/4)，均值同a，Var=(log3)^2/4>0。
相同边缘、相同fee0、相同η，但P05根严格大于P06；不能用边缘概率乘积替代两个冻结joint law。
两个根的模型0梯度都为1/h'(u)。P05模型1梯度为5/[3h'(u)]；P06为[5/3+2βlog3/(3sqrt(1+(log3)^2/4))]/h'(u)。因此也检查风险项的非平移方向导数，不只检查K=1的平移退化情形。
检查完整paired索引和联合叶后再算风险；不把此合成反例称真实自然收益。

P07_zero_eta_complete_inputs：η=(1,0)，两个模态的轴/预测仍完整；值与梯度等于P01。
只有零权重项的数值工作可跳过；不声称本例覆盖“零η同时缺失输入”的实际拒绝。

P08_four_by256_floor：K=1，四模态各256类，前255类为1/4096、最后为3841/4096；η各1/4，目标均第0类。
行和为1且每类>=floor；联合叶为log(1/4096)，梯度唯一分量为1。它在[-9,0]，不是四倍负值，也不是M4输入。

P09_paid_support_choice：两模型在两模态预测都(3/4,1/4)，三个非空支持面；单模型fee0，双模型在唯一内部节点收费1/64。
质量相同，h^{-1}严格单调，所以两个单模型支持支配双模型。最多3完成点，完整目录和未访问面不能省略。
同一双模型面即便某weight为0仍保留该面的fee；不把预测取得免费化。

P10_reservation_stop：使用P02输入、operation_limit=128。
完整准入27单位后，128单位point_bound_reserved必超过余额；在evaluation前返回RESERVATION_LIMIT、completed=0、selected/L/gap=null、唯一面U=0。
这是预留边界，不声称覆盖中途deadline或所有cleanup故障。

## 3. 拒绝病例和实际首拒

| ID | 变异 | 首拒 |
|---|---|---|
| R01 | 负η | modality utility范围，ValueError |
| R02 | 两η均3/4 | utility sum，ValueError |
| R03 | 一η为float0.5 | exact Fraction，TypeError |
| R04 | 一模态predictions=None | complete prediction table，ValueError |
| R05 | paired outcome轴缺一个模态 | complete context/outcome tuple，TypeError |
| R06 | 某表缺一个model bundle | complete model axis，ValueError |
| R07 | 某概率为1/8192 | probability floor，ValueError |
| R08 | 某完整行(3/4,3/4) | row sum，ValueError |
| R09 | 条件law含−1/2、3/2 | conditional probability范围，ValueError |
| R10 | 叶fee=1/64 | explicit charging node，ValueError |

十个拒绝均应在首个evaluation_attempt之前，不能把后续未达到的门算作覆盖。
R04/R05使用非零η输入，验证一般缺失路径；P07验证零η完整输入可用。额外“零η且缺失”必须另版本预声明，当前不暗增例数。

## 4. 独立检查与范围

模型/模态/上下文/标签/η/fee/point轴与封存输入逐项对应；每个P256分母2^256、端点有序、width准确。
对保存点独立按数学式展开Q与联合叶；只读candidate原件，不调用候选Arithmetic/inverse/log。
P01/P02/P03/P04/P07/P08用上述解析式及严格有理梯度锚；P05/P06用同均值及独立方差式；P09用严格单调fee关系。
未来Decimal参考仅作第二实现交叉观察，其容差不是向外证明；向外有效性仍依库/数学独审与有符号区间运算。
逐点独立核signed cut，确认同点gradient与w；逐面核min历史U/max点L及全局U−L，未访问面上界仍0。
原20输入不因结果改变；不借test/自然数据选择η、floor、偏好、费率或目录。
真实encoder、配对数据真实性、模型成本、条件law校准、整个神经参数训练全局最优均未覆盖。
