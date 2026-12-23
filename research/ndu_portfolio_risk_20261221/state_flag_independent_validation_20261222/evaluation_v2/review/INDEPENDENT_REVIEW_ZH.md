# 新域完整树导出与评分：限定独立静态复核
## 结论与已读范围
当前已读源码范围未见需要修改数值算法的确定错误。标准 actor 的保存→JointLowCost 全参数/buffer 字节身份门可实现，不经过 raw↔standard 浮点逆转换；这不是实际 NPZ 重载或新域评测通过。
本轮仅文本、AST、字节身份：没有解码 NPZ/目标数组，没有导入候选/NumPy/Torch，没有模型、评分、采样、训练或数据操作。
完整读新 export_core.py（202行）、score_math.py（154）、score_core.py（77）、score_tables.py（59）、INPUT_BINDINGS/PROTOCOL/INTERFACES；完整读原 model.py（179）、state_flag_io.py（103）；原 kernel 仅读 edit_from_original/actual_actions/quantize/exact_q_total 四函数及 AST。
不扩大为全部11件入口/执行门独审。实际只读/AST：f49eba/0、eeeb82/0、04ad6a/0；确切源身份见 SOURCE_IDENTITIES.json。
## 1．标准 actor roundtrip
save_standard_actor 直接保存 model.alpha、beta、mean、scale，键为 standard_weight、standard_bias、mean、scale。detach→cpu→numpy 与 NPZ 压缩不执行标准化算术；固定 CPU/F64 下为无损存取。
JointLowCost.__init__ 的45–48行直接复制这四数组；same-dtype F64 copy 保留已编辑数值字及 signed zero。alpha/scale 与 beta−mean@weight 只在另一个 exported() 的 raw 字段中，此处没有调用。
edit_from_original 先 copy_ 原 alpha/beta；仅 c≠0 执行两元素编辑，保存的是已经舍入后的参数，不是反解旧参数。c=0 不做加零且核 int64 位；finally 恢复也走原 copy_。
generator 从同一原文件重载，costs 为相同小整数的固定 F64 表；全模型身份覆盖 generator、mean/scale/costs。故 c=-10/-8 不在逻辑上强迫首个 actor 重载拒绝。
必要实际验收就是已有三 seed×两 arm 的六次保存/重载门和 finally 恢复，不需新 forward 或放宽逐字条件。实际失败必须留对应四数组和身份差，不能因静态分析而忽略。
编辑舍入及 actor logit 漂移仍须独立保存；它们不是本条未走的 raw 逆变换误差。
## 2．320叶映射
记初始概率 p_i、T后token核 t_ij、I后text核 r_ij；根动作 a_i、post-T动作 b_ij、post-I动作 c_i。
| 组/宽度 | 概率 | token | image |
|---|---|---|---|
| STOP/10 | p_i a_i(STOP) | i | draft |
| T/100 | p_i a_i(T)t_ij b_ij(STOP) | j | draft |
| TI/100 | p_i a_i(T)t_ij b_ij(I) | j | image_ti[j] |
| I/10 | p_i a_i(I)c_i(STOP) | i | image_i[i] |
| IT/100 | p_i a_i(I)c_i(T)r_ij | j | image_i[i] |
与原 terminal_mass/flat_rewards 的行主序一致；post-T T列与post-I I列有零概率守卫。
tree.image_ti 为[N,old_i,new_j,64]，先核 old_i 轴逐位重复再取 c[:,0,:,:]；评分 eti[:,None,:] 恢复该轴。IT使用 ei[:,:,None]，保留旧i依赖。
确定的标签误导：TI_new_token_independence 实际核旧 i 轴独立，不是新 j 无关；代码切片正确。建议后继版本仅改标签为 TI_old_token_independence。
## 3．q52精确质量与缺失
below 对实际保存 F64 CDF 用 as_integer_ratio，以整数式求 ceil(QF−1/2)，不另用 NumPy 重算 Torch CDF。每节点counts和严格为Q，零P计数为零；正P仍可有零q，不floor。
Q^4共同分母：STOP两因子补Q²；I三因子补Q；T/TI/IT四因子直接乘。score逐叶整数和与导出按子树合并式相对照；这是同一保存节点树的不同加总，不是独立物理模型。
F64叶律重组只用既定2e-13容差；counts/概率/负号未改变。整数闭合不意味着F64乘法或CE精确实数。
失败节点保存P/CDF；score核失败P位身份及原区间守卫确实失败。shared physical失败影响两臂；仅某arm的actor失败，只该arm整batch的q缺失，另一arm有效q仍保留。
score_core保留NaN/valid=false，P独立保留并要求全有效。group仅所选预定行全部有效才给mean；paired须两臂全部有效，否则count/available/complete=false/null，不按交集补主表。
pooled先对同input/arm/law的三seed指标均值且要求三seed有效，再配对；类别同理。某类别完整不意味总体完整。
建议协议/接口明确“失败arm的整批缺失；共享physical失败影响两臂；有效对照保留而配对不择交集”。当前算法已经这样做；不要把含糊措辞解释为必须删除另一有效arm。
## 4．质量、费用和CE
逐叶 G=correct·(1−weighted_MSE)，像素权重1+3·target；R=G−5e-6·C，未把文本/图像分别期望后相乘。
五路线C=6080/9568/14496/11296/14496，与原model一致且包含actor；每输入 J=−log(Σ mass exp(−5R))/5，再平均输入和seed的已算指标。
这不是 CE(平均R)，也不是三seed混合律的CE。独立F64 fsum/exp/log不声称Torch logsumexp位同；此终端CE不等于一般递归NDU。
每输入body611872；每arm120×288的actor实际调用，另付相同audit；两个arm×三seed×10000符合22503360000 returned MAC。重载/哈希/评分/记录仍计wall，不免费。
## 5．未覆盖与后继
未读取实际新域数组或产生任何forward/指标；不报告泛化效果。入口/真实退出/全manifest/目标解码顺序仍由根及相应门负责，本报告未逐行审eval_gate/eval_evidence/run_once。
旧99的c_accept=0不变；新域固定事后候选不是自动采用、再选c或新的UCI IID holdout。无需为本次静态复核增加模型运行或重复旧科学。
