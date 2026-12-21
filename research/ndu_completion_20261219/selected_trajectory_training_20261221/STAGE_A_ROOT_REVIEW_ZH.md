# Selected-only A组root静态审阅

root完整阅读path_math.py、selected_paths.py、estimators.py及PATH_API.md，共372行。三Python源仅AST核对，没有import、Torch图构造、数组读取、强制历史、随机采样、梯度或训练执行。结论是候选源码可以进入实际资格的独立审阅，不能据此报告模型结果。

路径API不接收target；score只在完成后读取训练标签。两个副本共享确定性live draft图，使用不同Generator实例，浮点payload以index_copy/index_add返回新张量，保留encoder、image、confidence到actor的θ链。仅所选T/I行进入对应refiner；显式STOP保留原载荷，两个refiner用完后不追加第三个actor。

pi_logp包含真实token与actor的live log-prob。zero和LOO均保留F direct，只停止score系数梯度；event臂使用F+D I_A的交叉baseline，仍只保留F的路径项。greedy-overlap资格surrogate包含live W和sg(W) token_logp；须在完整旧树的另一个参数实例／图上独立核对，不能把自身输出当参照。

每路径的6080／9568／14496／11296／14496费用与shared-draft实际训练forward工作分开。forced_menu保持旧320列的STOP/T/TI/I/IT顺序，未使用字段要求−1；forced资格不能替代随机流重放或实际greedy覆盖。记录的已访问排序间隔也不证明全支持局部不变。

canonical p=exp(log_softmax)，非法项不进入被选score；合法零概率、非有限、完整路径下溢显式拒绝，不改成floor。与旧softmax及multinomial内部权重再归一化存在F64差异，必须按预声明容差分别报告概率、目标、逐张量梯度和实际RNG重放。解析无偏命题没有被扩大成有限精度PRNG的字面恒等式。

后继资格需覆盖三个seed与全部18张量、路径／token／actor分项、两个LOO反例，以及事件梯度的旧完整树、π事件score、g的W路径三式。正式训练还需完整输入／源码／工具链freeze、真实退出、全部负结果和成本记录；当前三臂与5400步均只是候选预算。
