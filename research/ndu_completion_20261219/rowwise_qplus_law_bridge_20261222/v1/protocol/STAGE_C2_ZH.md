# C2：实际终点评分、精确误差和每 seed 转移
SOURCE ONLY；三 Python 源只做 AST/身份，0新评分/编表/exp/枚举/forward。interval_math 按原7826B/d676ccf4…机械复用，不改原算法。
row_metrics 对每行320历史均按固定 NumPy float64 单图像次序评分。图像重复只复用已计费的返回值，评分调用仍逐历史计数；保存新/旧 quality 与 reward，实际 path MAC 与独立 canonical token/cost 布局匹配。
eps=max|Fraction(new_binary64_R)-Fraction(old_binary64_R)|，明确包含模型图像变化和评分舍入；不先浮点相减。逐行精确核原 reward 的5倍span<6，再用CE sup-norm 1-Lipschitz与728/5倍TV转移。共享reward只算一次差，baseline/edited分别扣端点误差。
旧/new 两域各两端完整 P*历史 Fraction 和 q+ 2^208分子保存。逐端点 TV 与零质量留存；P*仅跨行汇总时向外160位包络，q+ TV和最终扣除仍精确Fraction。
新当前输出 measure 在所有前向完成后，以(token,image字节,path_spent)精确合并，保存320历史→atom与代表索引、两端P*/q+ atom质量；零质量atom也保留。相同atom的所有实际评分字值须一致。旧图像不存在，因此old_output_atom_TV=null，不能据历史TV声称图像字节measure的TV。
3072次新 q+ CE区间复用固定160位exp/log。reward exp只在已经实际评分后按精确binary64值去重；每个非负整数 q 权重对exp上下界累加，再向外除2^208。主门不用host exp/log或显示浮点。
row_evidence 另外核每个实际编表的原值hex、整数类型、reserved剩余counts、两套完整累积boundaries及支持。它不调用compiler或再做Fraction节点参考，不能额外增加预声明编表数。
transfer_bounds 对每seed全部512条件CE差求均值。旧严格LB的向下floor减两端平均error形成新lower；旧保存均值区间±同一error独立与新直接均值区间相交核。新上端若低于有效lower，或两个区间不相交，视为真实矛盾失败。
lower<=0、单行CE非正/质量下降/费用上升是完整保留的科学阴性，不提前跳过剩余seed。summary保存每类全部输入索引和精确期望差；每seed独立strict_bridge_positive，不用pooled代替，不部署/重选 c。
Dense MAC、编表/参考、评分/区间和输出时间分别在D汇总；0原model.tree、0旧批量重放、0新RNG、0Hepta FFI，但PyTorch实际CPU算子及其开销仍在总耗时内。

