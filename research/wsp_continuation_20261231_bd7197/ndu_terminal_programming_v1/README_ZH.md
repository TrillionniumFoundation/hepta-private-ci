# 联合二阶矩、固定 kernel 终值编辑与精确 NDU 比较

本包包括原理论独立审查、精确终值编辑实现、实际28项新增检查、一次Core源构造，以及待Root执行的16例原生资格完整源码/请求。原Root12项检查没有重跑；新v1失败源码与原记录完整保留。

## 数学与接口

原递推 v=N(c+Bg)、u=N(d+2Kv+2Lg+B(g²)) 在固定策略、有限充分Markov状态、所有状态proper、一步奖励二阶矩有限及边上未来条件独立等假设下成立。联合跨项不能从均值/方差/转移概率单独恢复。循环reset须进状态与终止定义；初始混合要先汇总二阶原点矩再求方差。原反例的两law具有相同均值而方差分别9/4和1/4。详见 INDEPENDENT_REVIEW_ZH.md。

新 terminal_edit.py 用 Z=N(KNB+L) 保留累计奖励C与终端通道T的联合信息。固定g(h)=g0+Fh时，μ(h)=μ0+aᵀh，V(h)=V0+2bᵀh+hᵀQh。完整联合协方差PSD与仿射随机向量的范数表示给出J的凹性；仅Q为PSD不够。代码核终端质量、联合矩可实现性必要条件、双侧逆残差、缓存摘要及十类law/语义/单位版本。policy或reward定义变了就不能复用旧缓存。

增益比较不求sqrt：先分别处理beta=0、ell=0和ell正负，再仅在两侧均非负时平方，精确保留等号。原生120B输入清分母到U/V/W及P/N；每项至多16个u64因子、系数和至多12，整数小于2^1028，2432位容器足够。完整证明、凸可行域一阶最优性条件和有限F32范围见 FIXED_KERNEL_TERMINAL_EDIT_THEOREM_ZH.md 与 native16/source_package/NATIVE_ABI_AND_BOUNDS.md。

## 已完成实际

original/ACTUAL_RESULT.json 是Root原12例保存结果，本任务仅核读。new28_r2/actual 保存新增28例的一次exit0，55显式API入口＝43返回＋12预期异常；包括13符号/等号例、3合成law编辑和12拒绝。history保留v1的局部identity名称遮蔽失败；r2只修局部矩阵名称。没有重跑原12，没有模型或优化器。

source-author已在授权V8中构造一次：Core746320B、10函数、9个旧helper对象相同、27入口块，无exports。源级tick模型上界903906并非实际VM测量。Node生成driver未执行。

## 待Root实际原生资格

native16/source_package30件与delivery10件全部Git逐字读回。完整stage请求含固定压缩stdin；随后须真实derived review/generation binding、metadata外层成功和fresh admission，才能调用标准SDK。模板仍false。标准baseline/candidate两角色对应16输入、2compile、32VM、32native、四完整runner返回、八streams和64原始nativebacking共134910B。保留原240/244/H245秒及10M fuel，失败与UNKNOWN不自动重放。

原生成功只验证输入端点的整数比较，不自动验证金融kernel、完整矩缓存构造或payoff可控性。可控终值变化与仅改记账标尺明确分开；经济改善声称仍false。CURRENT_STATUS.json为作者交付阶段快照，后续Root实际记录另存，不覆盖旧状态。
