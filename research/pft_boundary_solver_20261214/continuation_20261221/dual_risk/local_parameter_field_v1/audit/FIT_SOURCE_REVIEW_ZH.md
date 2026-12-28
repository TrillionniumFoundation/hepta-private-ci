# 局部参数场 fit 源码独立审阅

结论：**未发现阻止当前冻结源码进行一次限定缓存拟合的实错。** 审阅没有运行fit、模型或第三面板，也未修改源码。实际执行器和完整科学验收仍需另审。

## 身份及读入范围

|文件|SHA256|
|---|---|
|SOURCE_MANIFEST.json|118e4014a0d96d51007aab43ed102ee9e7e319fe228af03e118159ecb996c4da|
|field.py|38b235a5dff9c8620a5af6628eefca4f4d75f0804d9739264a3be58a6c6efa91|
|fit.py|49524a75b37c54deb4fc442482a0b061ae20379298035b04d3fc9d25dcc5a8e1|
|PROTOCOL.json|3aae65287ebd2c515e342c11b1085a556ba6aa536498e013a556815d73f920f3|

fit外部绑定manifest、逐源码SHA及父统计cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc。只读取8个成员：teacher_hidden、protection_hidden、teacher_selected_logits、teacher_frozen_logmass、teacher_labels、writable、prompt、targets。即时消息中“9个”为笔误，以这里列举为准。软件版本字段不改算法；半径只用teacher和P16，没有读两组暴露64或第三段。

## 公式核对

F32精确提升至F64再as_integer_ratio，乘2^149可得无截断Python整数；距离平方以2^298为分母。原型碰撞或与保护点重合立即拒绝。半径平方取最近原型距离/9及最近保护距离/4的最小值再向下舍入。保存常量的实数几何中，两球半径之和至多中心距离的2/3，保护点至少距中心两倍半径；实际F64 coordinates另拒绝多支持活跃。后者与fit的零门检查不是所有未来输入的区间误差证明。

full_rival_margins去除当前目标可写列，再把其余可写列与完整冻结词表log质量做logsumexp，保留完整词表竞争质量。teacher标签可重复，均须位于有序唯一writable内。

固定问题为min Σa_i²/(2q_i)，a_i≥0，Σsoftplus(s_i−a_i)≤α；q_i是保存的正F64常量，α=−log(0.951)−1e-8。给定λ≥0，导数a_i/q_i−λ·sigmoid(s_i−a_i)严格递增，在[0,λq_i]有唯一根。局部80步、公共乘子倍增后80步二分的方向和可行上端选择正确，a=0本已可行时返回零也正确。

令L=E+λ(F−α)，其Hessian至少diag(1/q_i)。因此精确算术中的L(a)−0.5Σq_i r_i²是有效对偶下界，源码驻点残差扣项与符号正确。实际报告是普通F64诊断，未进行区间误差包围。这里的系数代价与旧共享head Frobenius目标不同，也不是全模型能量。

## 舍入及零旁路

fit仅在拟合时把中心理想目标logit向上舍入F32，保存与父目标logit之差作为F64幅度；检查中心门1、中心修正等于幅度、保护门零、设计路径0.951及残差／浮点对偶差距。原实际路径门仍为0.95。

apply先使用原完整batch父logits；全零门直接返回该数组，混合batch仅写唯一活跃单元目标列并核对零行F32位型，没有拆batch重算父head。注意coordinates在零门返回前已计算全部距离、ratios和correction，不能把全零调用记作没有残差算术或零成本。

## 实际冻结前接口

- 原风险R=||ΔZ96||²/(2×96)门为2.5e-5；无1/2的均方门5e-5仅为等价辅助，不能在原risk96字段上放宽。预测风险按逐行field残差计算。保护max|ΔNLL|≤2e-5及top1零改变也须显式保留。根已接受这些门。
- fit.py自身不实现120秒截止／异常终端RESULTS，冻结云监督器须保留超时和失败回执。只有完整RESULTS、相同候选SHA和all_cached_checks=true才可进入实际seal。
- apply写入F32后缺少非有限检查，通用函数域中的有限大幅度可溢出F32。实际组合observation在apply后拒绝非有限即可，不必重冻本次fit源；根已采纳。
- 第三数据隔离、真正free-running生成、逐步prefix／edited-logit证据、完整词表质量、父状态及额外计算／网络回调成本须由新实际执行器验证。

因此可以执行一次冻结数值fit，公开范围限定为新状态依赖局部编辑族、有限缓存可行性和F64系数目标；不把全模型逆解、总体质量、物理去中心化或HIA完整训练记为闭合。
