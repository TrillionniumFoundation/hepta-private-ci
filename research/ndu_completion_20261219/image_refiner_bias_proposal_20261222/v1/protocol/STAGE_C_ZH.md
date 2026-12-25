# Stage C：直接新旧律验收与所选路径证据
两端都使用新的真实row-wise physical/actor返回；score_row/expectation/interval_score复用原固定字节，不调用原V3 evaluate/transfer逻辑。
任何counts转int之前先检查np.int64与完整shape；probability严格np.float64，所有非法动作槽均为0；实际编译表与独立ReferenceNode、保存数组逐项绑定。
逐端点完整320叶q+分母2^208，全部质量/回报/正确性/像素误差/路径MAC独立按精确Fraction加权；CE使用原160-bit外向区间。
参数只有输出bias改动，因此h/draft logits、p0/pt、root/post-T actor及其feature、leaf标签/费用/槽映射必须逐字相同。post-I actor与pit全部重新计算。
两端输出图像都真实存在，可报告历史q+TV及(token,image bytes,path MAC)输出TV，二者分开；字节原子TV不是像素距离，不作为质量改善证据。
新旧质量阈值=0，不用费用抵消；逐seed平均像素误差<=0与平均条件净CE增益严格下界>0同时成立才接受该训练域提案。
科学结构/完整性passed与提案accepted分离：任何质量/收益负结果保留，不能为让提案通过改成数值容差，也不能改下一次候选。
每个seed的512行、全部负项/未决和ID保持；平均门不代表每样本门，pooled不覆盖任一seed拒绝。
30个固定路径见证先于label解码；fit阶段允许已声明training target，live算子无teacher参数。完整三seed/两role/五route集合逐项核。
旧定向路径模块不改，角色切换外层从最早前置开始计时并finally恢复；完整endpoint再逐字比实际返回terminal/actor字段。
不重新声明旧V3下界、真实未曝光holdout、GPU/Hepta/四模态、自然随机采样或生产部署收益。
当前SOURCE ONLY；这些函数均未import/执行，所有计数为计划。
