# 最新 HCSN 直接权重证据对照

日期：2026-12-31（America/New_York）。本轮读取 Library 的 HCSN_Stem_Direct_Weights_20261231_56618.zip 和 HCSN_Belief_Recovery_Results_20261231_56618.zip，并检查 compiler.py、model.py、CHECKPOINT.json、PROTOCOL.json、RESULT.json。以下数值来自该既有工作流，未计作本轮新模型实验。

## 工件与范围

编译器将三个 observation reliability 与四个 hazard 的组合构造成十二个二状态假设，共168个FP32参数，包含prior、transition、emission、readout。参数由显式概率规则编写，拟合样本、gradient steps、optimizer steps均为0。候选直接替换指定transition元素，状态迁移要求genesis或完整observation replay。

DividedBelief在单个actor内部划分假设组，再执行全局posterior归一化。它支持本地分组一致性；跨运营商存储、通信、训练、验证和实际收益尚需独立证明。

## 六类观测结果

每类分母256；协议声明128个independent pairs，不能把成对成员当作256次独立抽样。

| 场景 | hcsn_fast | numeric_base | numeric_h25 | base差值/百分点 | h25差值/百分点 |
|---|---:|---:|---:|---:|---:|
| double_switch | 246 | 250 | 250 | +1.56250 | +1.56250 |
| forced_iid | 240 | 236 | 238 | -1.56250 | -0.78125 |
| markov_high_hazard | 204 | 200 | 194 | -1.56250 | -3.90625 |
| markov_iid | 210 | 198 | 198 | -4.68750 | -4.68750 |
| static_iid | 186 | 244 | 244 | +22.65625 | +22.65625 |
| static_long_shift | 166 | 234 | 238 | +26.56250 | +28.12500 |

预声明质量门为静态提升至少5个百分点，其他每类退化不超过2个百分点；两个候选均失败。不能只取静态改善而省去Markov退化。记录明确production_adoption=false、new_independent_samples=0、recovery_validation=true。恢复重跑复现了旧正确数，没有新增独立验证样本。

恢复运行记录 historical forward 248,832 次、numeric forward 247,680 次、wall 300.874901 秒；其中旧基线部分 275.277742 秒。这些成本不能移作本轮真实Laya checkpoint的编辑或训练成本。

## 对参数场路线的结论

已知概率动力学编译为数值权重有具体工件；从未知大模型的一对输入输出唯一恢复整个parameter field仍缺少可辨识信息。直接写权重与稳定改善质量必须分别验证。

当前真实checkpoint链在相同冻结输入上处理两个父模型、32个构造样本、16个保护输入和实际action后缀；一个历史开发输入已曝光，独立holdout为0。这条证据不能与168参数规则网络的合成结果互相替代。

## 来源身份

- HCSN_Stem_Direct_Weights_20261231_56618.zip: SHA256 `fe7ec2b69964e927956ca93e890aa5648ce968d1e6fd538738f8edb30a4d8e8e`
- HCSN_Belief_Recovery_Results_20261231_56618.zip: SHA256 `5434ad7c4f6b852644d66f1bbec03212f275d369e7fbb28f8c83f2ffd08cda54`
