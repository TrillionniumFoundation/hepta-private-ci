# nonlinear-history 接合固定16规格

SOURCE_ONLY。新菜单是8个正常有限历史模型 N01–N08 和8个精确拒绝 X01–X08；不调用旧affine analyze，不重跑其固定20，也不重跑general-H fixed16资格。这里复用已证明的源与若干人工数据关系，不能称新真实数据。实际资格入口/owner仍待Root审核、冻结；当前不执行recipes。

## 1. 固定调用菜单与独立期待

| id | 模型与桥接目标 | 独立期待 |
|---|---|---|
| N01 | 原H=2u父节点反例；beta1/4，delta1，左child STOP从-1/2到-1/4，右不变 | selected_root=CONT，gain_lower=15/256；真gain=(12-sqrt65)/64，严格低于错误affine传播1/16 |
| N02 | N01的beta=4，故beta D=1 | 合法接纳，density_lower=0，root gain_lower=0；不能宣称真gain必为0 |
| N03 | SOURCE原系数实提升；两个终值均-1，p各[1/4,3/4]且总和1；gamma=1；STOP=-1或continue | F恒-1且风险sqrt0；source负域M=a、m=a-b；新策略C，严格gain_lower>1/128 |
| N04 | a3/2、b-1/4；p盒同N03；两个gamma各[1/2,1]，终值均-1 | 事件payoff[-1,-1/2]，mean同盒、variance[0,1/16]，F包围恰[-1,-1/2]；负域m3/2、M7/4；C严格gain_lower>1/4 |
| N05 | N03加common setup C in[2,3]、E=0、rate0、setup域[-8,0] | 值带保留C不确定度；差中C抵消，net_lower=G_root/a>0；不能把宽C当作两笔不同invoice |
| N06 | N03加common C=2、候选E=1/8，其余同N05 | pre-setup仍有正margin，net_upper<0，proved_worse=true；负d lower用m、upper用M |
| N07 | root只有STOP0；H=2u+logcosh u；共同C0，E2，setup域[-4,0] | pre-setup gain0，net band恰[-2,-1]；实际新根<-1，错误lower=-1被反例排除 |
| N08 | beta0、H=2u、3原子p1/3，Y_i=-1/q_i，q1=2^202-1、q2=2^202+1、q3=2^200+1 | mean分母606bit，actual RHS必须有显式压缩；k128压后[-2^-128,0]，baseline/candidate根带均[-2^-129,0]；gain0、风险sqrt0 |

N03的独立有理充分不等式：对于负域H，m=a-b、M=a，H^{-1}(-1)>=-1/m。候选点逆band宽<=2^-48，故其lower>=-1/m-2^-48；从原word独立解码可核1-1/m-2^-48>1/128。不得用候选original_spec解码来冒充独立常量参考。

N04的RHS是整个[-1,-1/2]。一般H核内部仍用全局m=5/4，因而输出width<=2/5+2^-48。对于b<0，H(-1/3)<-1/2，所以返回upper>=H^{-1}(-1/2)>-1/3，从而lower>-11/15-2^-48，margin>4/15-2^-48>1/4。这条证据只用严格斜率/符号与已封宽度定理，未声称候选端点比真端点精确到2^-48。

N06独立符号：SOURCE负域给H^{-1}(-1)<=-1/a；宽度<=2^-48，所以候选upper+1<=1-1/a+2^-48<1/32。减1/8后的d_hi<-3/32<0，除正M后仍负。成本收益结论仅针对固定声明tariff，不是实际生成收益。

N08互素与606bit证明见主稿C3。独立checker应自己用事件逐项Fraction重建mean和第二矩；不能借候选返回的多项式/mean作为真值。H=2u的压缩后逆是有理除2，可直接核无浮点、无H重算。

## 2. 精确拒绝及前缀

全部预期异常为ValueError，精确message如下；不得用任意异常当通过。

| id | 修改 | message | 预期已完成public H调用 |
|---|---|---|---|
| X01 | N01 beta=17/4 | global monotone payoff span exceeded | 0 |
| X02 | a=b=1 | H strict global positive slope | 0 |
| X03 | SOURCE root域[-1/2,0]，STOP=-1/4但continue RHS=-1 | whole-action H root domain not certified | 2 |
| X04 | rhs_grid_bits=True | rhs_grid_bits: bounded integer precision | 0 |
| X05 | N07 setup域缩到[-1/2,0] | whole-action H root domain not certified | 2 |
| X06 | 左child真实完整prefix改为unseen | full history child identity mismatch | 0 |
| X07 | SOURCE a增加2^-52 | original nonlinear H coefficient mismatch | 0 |
| X08 | 把旧Affine Profile实例传入新Problem | NonlinearProfile required | 0 |

X03/X05必须保留两个实际H端点记录、已完成的coarse exact/压后RHS，以及当前失败action/setup；不能倒算或伪造0H。其它拒绝在public H和风险平方根之前。缺后续字段是未到达，不补造空“完成”记录。

## 3. 预声明工作

若全部预期路径完成：
- 新analyze进入16、正常返回8、精确拒绝8。
- Public H服务调用44次，全应正常返回：正常模型分别4,4,4,4,8,8,4,4，共40；X03/X05各2。
- 其中24次外部域端点评价、20次public inverse。7次inverse是b=0/zero精确路径；13次进入非线性迭代。
- nonlinear内部H点最多685，加24个外部域点，总<=709；中点<=659。这是上界，实际adaptive步数必须保存。
- 风险isqrt共4：N01、N02各1，N04的baseline-continuation与selected-policy各1；其它0。
- RHS压缩记录32：正常30、X03/X05各1。每条保原Fraction、压后Fraction、向外端误差和applied标志；applied并不等于原位宽>512，因为coarse门固定force=True。

这些是源码与输入的静态期待，尚不是实际计数。每个analyze使用独立caller-owned journal；全菜单outer必须累计entered/returned及失败模型索引。不得把每模型的HAccess计数上限当整菜单实测；global outer应明确44/709等本菜单上界。

## 4. 最小独立验收实现要求

建议后继资格器只处理固定16，保留完整原输入的可逆Fraction/数据类投影：
1. 独立逐事件构造N01/N02的mean/variance与sqrt65关系，并核保存整数平方界；不调用旧affine analyze。
2. 独立重建N03/N04概率box的单位质量极点、负gamma乘积和mean/m2/F粗带。需要时可枚举2事件p端点与gamma端点作保存输入检查，但不得将有限角点测试当一般F区间定理。
3. 独立解码原SOURCE a/b word，核N03/N06的上述有理不等式和same-target接合。
4. 核N05/N06/N07的d_lo/d_hi、局部m/M与每个有符号分支；检查common invoice/rate只在差中抵消，值带未删除。
5. 独立构造N08三个q、约分mean、606bit和dyadic floor/ceil；直接除2验证两个根带。
6. 全部H服务nested journal可由general-H既有算术audit做相同输入回放，但若新规格扩大该audit调用范围，必须另freeze；不能据旧16 actual自动称新调用实际通过。
7. 所有negative保完整前缀；正确拒绝不掩盖提前非预期H/风险工作。
8. 不新增model/Torch/provider，不测真实收益，不改旧源、不重放旧科学。

本规格未附物理owner，不能视为执行授权。SOURCE_ONLY后继freeze应锁定新6模块与原5项运行依赖，明确本次新H/风险算术工作与旧实际的分离。
