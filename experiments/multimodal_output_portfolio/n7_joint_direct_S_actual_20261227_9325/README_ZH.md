# 新七窗口 Joint／独立 Direct：实际评分

唯一 S 科学作业 `1a2b9143004-49c7-e91` 已实际成功，exit0、stderr0、无自动重试或归档错误。冻结源在 [7bbcc1f22b5b7362139991c8ee6973a8ee32971e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7bbcc1f22b5b7362139991c8ee6973a8ee32971e/experiments/multimodal_output_portfolio/n7_joint_direct_scoring_source_v2_20261227_9325)；源清单 SHA 为 b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395。

| 冻结主指标 | 实际结果 |
|---|---:|
| Joint external CE | 0.7092975779241191 |
| 新独立 Direct 固定 static15 external CE | 0.7167445333863063 |
| Joint − Direct | −0.00744695546218721 |
| Joint recursive NDU，单列 | 0.6600817943065472 |

七窗口来自两个参与者簇；前四行各1/8、后三行各1/6。主指标保持 raw-log F64 external CE，η=4；内部 NDU 单独报告。Direct 是从同起点独立更新 16,120 参数的新候选，和原四臂中的旧 Direct／mask9 不同。16 个静态菜单均保留为诊断，未在目标开放后改选、训练或采用模型。

## 原件与独立核验

[public_originals_v1.zip](public_originals_v1.zip) 为完整公共导出原件，648,798 B，SHA256 f2d2e24906558c36bbe9fc9a79928e9bb347af63c873c11514d26d337640fb6b。43成员展开5,104,596 B，完整 RESULT、SCORING_RETURN、PUBLIC_METRICS、161个native callback原件、源、normal和双档准入均在 ZIP 内。逐成员身份与原位置见 [PUBLICATION_MANIFEST.json](PUBLICATION_MANIFEST.json)。

[PRIMARY_RESULTS.json](PRIMARY_RESULTS.json) 为从保存原件按原字提取的七行和汇总值，另有调用矩阵、时耗与完整大档身份；不替代原始评分返回。[root_public_readback.py](root_public_readback.py) 实际验证全部43成员SHA/CRC/EOF、和本地展开字节相等、10份源文件与评分前发布源相等、原RESULT与SCORING_RETURN相同、完整准入引用和14行主值一致。[ROOT_PUBLIC_READBACK.json](ROOT_PUBLIC_READBACK.json) 保存结果，[ROOT_EXTERNAL_CONFIRMATION.json](ROOT_EXTERNAL_CONFIRMATION.json) 保留root独立读取的科学终态与完整日志。

`selected_originals/` 额外保留少量易读原件；其余原件完整位于ZIP，不在此目录重复展开。`EXPORT_DELIVERY_NOTES.original.md` 是源导出目录的原说明，其中 `originals/` 指该ZIP原展开目录。`complete_admission_normal/` 和 `readonly_export_normal/` 分别保留完整双档准入与导出的真实作业记录。独立高精度数值复算另有小包，不把本目录的身份核验称为完整算术重算。

科学阶段wall594.1675583920442秒、Python CPU480.492467413秒；16阶段、2673具名调用、28 LINEARIZE、0 VJP、7 native会话、42 wire对、161 callback、1120个既有硬payload评分。本阶段无新encoder、生成模型、优化器、FD或DP；实际读取和完整性I/O均有成本。

## 原始大档与适用范围

完整科学原档306,202,091 B，SHA25655a081e1ac8c7550a6c83c2ab079ef9d5eac47051ca793eab7fc5b5d9a03371e；完整控制原档1,087,971 B，SHA256a11629206d48092e1af3c88a5a9fe27530b25b7b8db06c0bc02a3e71fe270724。两档完整核验后保存在ROG的 `/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2/first_scoring_v1/`，公共ZIP不包含整个私有科学档。

评分是固定长度ASCII与固定缺失几何的硬补全，数值质量包含可见部分；[量尺和codec范围](../n7_metric_scope_20261227_9325/README_ZH.md)给出精确说明。结果为两个参与者的七个窗口描述性结果，未建立人群泛化、一般语义生成或动态策略优势。内部目标与外部质量分别报告。原负结果和全部失败历史保留。
