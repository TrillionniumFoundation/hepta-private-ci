# R353 初态最优值基线：独立源码与证明审阅

## 来源和覆盖

固定源包 Git blob 8b751a0ae2f314c1f2d8dae80ded13b9dd837362，2408242 B / SHA256 593b39e98c492643d8c1c5f839b359e033a52611c80ed8905845c8b644bf83ec。已全文恢复并独立核80个成员原字身份；当前24个source运行模块与LAUNCH.py共25件全部全文阅读及AST，35个成员全文语义阅读。其余成员按SOURCE_READ_LEDGER.json分别标示同blob复用或身份/结构检查，不能扩称80件全部新语义阅读。

本文没有import候选、执行原NN/interval/root/sqrt/solver、重放科学、测试或派H。CHECK_SOURCE_ONLY.py只进行271项保存文件身份、AST、成员接合、固定整数菜单核对。科学结果尚待实际完整原件审计；provider succeeded本身不是本文的独立科学接受结论。

十个父科学模块与f3781414f900c683e45c37f4552b8e8d5af18237逐字相同；budget/evidence/archive_validation与原20a76f24b8f3f6c3c31488d62ed16727ff215017相同。SOURCE_FREEZE包含27件且排除自身，private source含28件；launcher随后保存private JSON原字、launcher原字、bootstrap，完整managed集合预期31件。这里不把冻结范围的27与部署范围的28/31混为一谈。

## 独立数学核对

原始初态为每seed全部8提案共同的80个binary64 words的精确实数解释。源码没有从endpoint差回推初态，也没有以零半径伪造RadialRay。InitialPoint和InitialEncoding有各自token、固定4个公共观察和一次控制消费门。

原实数网络的6参数块顺序、3→6→两组4输出及源浮点常数均保留。c=3602879701896397/2^54，alpha=(c+2c sigmoid)/1.5；不能以精确1/5取代c。参数P160盒只需包含这一个真实theta0，不声称盒内每点都等于theta0；该实数网络也不声称等于Torch所有中间舍入结果。

新初态控制点来自预固定的同seed/context旧joint/r3，而不是新结果中搜索。源明确逐项绑定公开观察、环境的length/price/law/targets/clock、原完整case和solve、q及五个中心。旧center只用于新rhs的残差半径；代码没有把旧root直接当成新root。

固定参数时，质量曲线C满足alpha·L<log2、0<=state<=L、targets>=0。因
C''=-alpha C'，且
C'-alpha(C-T)=alpha(2 exp(-alpha s)-1)/(1-exp(-alpha L))+alpha T>0，
所以 -(C-T)^2 对控制状态严格凹。风险
p·Y-beta·dt(sqrt(1+Var(Y)/dt)-1)
是线性减凸范数，故凹；源码逐事件验证的严格边际门保证坐标单调。H(v)=a v+b logcosh(v)在a>b>=0下递增且凸，逆H递增且凹。费用为原线性项，因此完整两日期F0(q)对固定可行K凹。初态z不从预算扣除。

对K={x,y_j>=0, sum x+sum y_j<=1}，固定s=sum x时，每行late可用预算1-s，支持值为
s max_i gx_i+(1-s) sum_j max(0,max_i gy_ji)。
再对s∈[0,1]取端点最大，得到完整20维支持函数
sigma_K(g)=max(max_i gx_i,sum_j max(0,max_i gy_ji))。
第二项非负，因此无需额外漏补STOP顶点。它与局部方向增益或稀疏活动集残差不同。

源码每次重新核q非负与四个共享carry预算，并用同次forward的完整20维区间梯度构造Gamma。对真实g和可行q，
F0(q*)-F0(q)<=g·(q*-q)<=Gamma(q)。
因而若value∈[l,u]、Gamma∈[gl,gu]且gl>=0，
V0*∈[l,u+gu]。
这不依赖q在初态处接近最优，也不依赖强凹常数。旧joint/r3控制在初态处很差时，较宽gap只能导致未决，不能触发再求解。

R350旧提案也保留其完整[旧value下端,旧value上端+旧Gamma上端]。新比较端点是[l_p-u_0,u_p-l_0]，所以它确实比较固定theta_p与theta0各自的最优控制值，而不是把两个已存q点的值差当最优值差。

split两context权重固定1/2：P160整数端点相加，分母改成2^161。依赖关系不会破坏确定性区间相减/相加；这里没有增加统计独立性或新holdout。下端>0、上端<0、两端恰0与包含0未决分别保留。

## 调用和原件接合

固定菜单为2个seed、各4context，共8 initial NN、8 saved-forward、40 residual-centered根包围；旧64case只读接合，输出64 context和32 split比较。old radial NN/forward、build_radial、sqrt_grid归一化、控制求解、root search和训练/采样均不在新driver路径。原interval forward本身仍包含必要的sqrt/exp/log级数操作，由Work计费；“0 root search”不能改写成“没有新的非线性区间工作”。

NN显式线性乘积8×66=528、bias8×14=112、trunk tanh节点48、sigmoid节点64。sigmoid内部也调用tanh包围，48不是全部底层tanh调用次数。

初态前置检查消费全部16提案与endpoint原字，并逐seed检查80words一致；正式admission仍在对应原Work中再次执行。旧RESULT的64摘要、64完整case、输入pins、same-forward IDs和value+Gamma公式逐件接合。旧梯度与新theta0梯度的保存差异字段正确称reference difference，不冒数值误差证书。

两块保持原Work类型、每块2M、合计4M、整数4096bit、P160；共用从launcher开始的480秒绝对science期限。前seed证据/比较/block完成并finish之后才能开第二块，任何失败污染全局，不换Work补跑。父wall600、alarm590、收口580、CPU550/560、AS1GiB边界在协议中区分。

## IO和失败范围

两个固定归档按原完整索引接纳，合计294成员；source freeze/private source/whole archive/成员大小SHA及前后metadata均有接合。源只有normal route提供的唯一受限child，不再创建科学subprocess，不安装依赖。原两归档不重复塞入新结果archive。

Evidence保持首异常对象；write/fsync/close、source/input postcheck与archive错误分开追加。RESULT在最终归档和stdout之前保存，所以必须联合最终stdout及archive roundtrip判断实际complete；RESULT本身不是独立最终发布收据。core异常未返回的局部root_records不补造，scope已有明文限制。硬杀或文件系统失败可能使最终receipt缺失，不能把缺文件解释成没有科学入口。

当前未发现足以阻断此固定菜单的数学或实际调用接合缺陷。此结论不是通用恶意Python反射/账户隔离资格，也没有实际注入新故障或重测继承父模块。

## 待实际保存数据审计

完整actual到达后，只做以下有界保存分析：

1. archive整pin、gzip EOF/CRC、常规唯一成员与独立index；source/私有输入/bootstrap及实际normal plan/execute/collect接合。
2. 8个初态case、2admission、64旧case reuse、40根记录、64/32比较与真实Work/期限/错误前缀。
3. 从保存80words独立解码精确有理数，核初态grid/绑定；逐一核8个固定anchor policy/center pins。
4. 从保存q和已保存20维梯度端点独立计算有限支持函数与点积外包，核value+Gamma最优区间；不调用任何曲线或root。
5. 从保存端点逐项重算64个有符号差和32个P161平均，保留所有负、零、未决；不增加半径、控制或筛选。
6. 核五个保存root的center、残差半径算术、正斜率及接合，但不重新计算H/log/exp/sqrt或搜索root。

R350原两归档已从已封同行包108434d89885a104c7c1c2cea5a4d4d23d0e5772只读恢复，并各自整SHA核验。实际R353新归档已知364939 B / a1ef391d349334736f3dc7220d0fba2c301253f55bf3754e030a62e30f265c51，尚未在本审阅中读取；本文不预先填入其结果。
