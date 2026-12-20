# 静态审阅记录

源码由旧 Phase II v2 的已冻结 local_value 解析参考定义（本件前5562字符）及新的共享参数链式、原目录只读解析、精确lift/RNE、有限proposal导出组成。新主程序未运行、未 import、未AST/compile，不能把这份记录当作正常终态或科学验收。

逐项读核：

- 固定原16成员ZIP、所有member原SHA、72个完整feature rows、584叶、56public groups及32κ；既有generator/backbone不参与训练。
- 每动作18系数，原box4的六边形六行全部保留；从三个S区间交点lift到115个原参数，反向投影准确等于原90系数。训练域不被旧P15缩小。
- 叶mass完整root×child×chance；root与child共享state权重，public group sensitivity同时保留outer weight与inner conditional value。33/32 tanh-softmax链式与90维Jacobian位置逐项核对。
- 24原δ/γ guard与30domain rows同时有解析Jacobian；mean和implicit共用完整结构、初值、80iter、ftol与总预算。8条方向记录同时覆盖全部54行，实际是否通过等ROOT执行。
- 参数域修复只处理domain越界，不伪称恢复quality。13endpoint各目标对称；没有把参数路径当q二次射线，也没有用任意node-q混合代替shared head。
- 原index3与当前v3 lower、Hamilton16是三个不同参考。初值读取constructor已保存的binary64 preactivation，并核该constructor原q/tau与index3记录一致。
- F32采用exact rational ties-even，含normal/subnormal/carry；全部3105词重新解码核box4。后续数值评分从最终115个F32参数和原22feature重新进行，而非未舍入theta。真实Torch与实数包围仍未执行。
- 所有27head、26endpoint、每个head三profile与全部quality记录保留。mean如果更强输出明确。数值success、provisional index与严格lower均分开。
- 正常结束核两次solver、27head、3105词、135lift、18gradient cohorts和81导出cohorts，并要求local_float=64*cohorts、head_forward=cohorts−54、node_eval=72*head_forward。总预算25CPU/40wall及512MiB/单文件1MiB/总4MiB不变。

静态审中发现并修正 prior root RESULT 的字段名：其真实字段为 original_NDU_global_optimum_proved，不能读取不存在的 original_shared_NDU_global_optimum_proved。源码固化前修正；无旧科学产物被更改。数值菜单尚未执行。

限制：当前程序仅生成候选，不提供新的严格law/NDU证书。完整checkpoint、真实Torch72节点输出、real-law包围、三种执行概率法则及whole-parameter-prefix如有要求，仍须按合同分别验收。旧已证lower/upper保持。
