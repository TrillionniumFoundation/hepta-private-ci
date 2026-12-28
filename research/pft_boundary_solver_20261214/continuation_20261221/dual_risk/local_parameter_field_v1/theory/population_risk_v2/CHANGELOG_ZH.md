# v1 → v2：运行时归一化分母修正

v1 的实数参考算子及概率推导不变；原始 v1 源码、协议和 RESULTS 全部保留。旧版原生上界把 FIELD 中保存的 qbar 作为精确分母，而冻结 field.py 的 LocalParameterField.__init__ 会重新以 F64 求中心平方和。仅声明“标准 F64”并不能推出不同归约顺序的结果逐位等于保存量，这是原生证明的一项实质遗漏。

v2 使用 rho=sum(c_j²) 的精确有理值。F32 中心的平方在 F64 中精确，128 项普通正数求和至多有 127 次加法；用 gamma128 保守得到 q_runtime≥rho(1−gamma128)>0。原生幅度上界以此作为分母下界，不再依赖运行时与保存 qbar 相同。保存 qbar 继续用于旧实数参考算子和文件相容性记录。

点积明确使用绝对误差 gamma128·sum|h_j c_j|。门、除法及两次乘法的 (1+u)^6 因子保留；源码没有隐含 clip/epsilon 分母。np.where 未选分支的距离除法和平方也考虑了有限范围。无偏置输出头来自已有加载合同和头扫描记录，v2 不重新扫描模型。

源准备尚未执行 v2 checker。33 项更保守的 F32 有效增量界仍须严格小于 17、528 对扩大球须分离，才可沿用 G=17 和前瞻 IID 零命中样本量 5092。失败须保留，不得代用 v1 通过回执。原模型、候选、实际评估和两 owner 结果均未修改。

没有新增模型调用、语料读取、样本抽取或候选拟合。目标后端算术合同仍是条件；现有 304 条确定性/已曝光记录不能充当 5092 个独立样本。

## 保留的 v1 身份

- PROOF_ZH.md：6454c8dfd5cfbb718bb283910d4e8da0db123ac9dd5dbba4b795f094beb4bcbf
- check_bound.py：20f46301e2d24b5ec948416e41104babdd6db6aabff5de157979cb1136b1d467
- PROTOCOL.json：f420c0232f5ccb5f067af4f700003be40006a4a4844c56fc44eca916be166c44
- run_v1/RESULTS.json：1fad03c711af10d6bee2dc0bbe0cd1242766c8fa830848c1e75dabe60ad662db
