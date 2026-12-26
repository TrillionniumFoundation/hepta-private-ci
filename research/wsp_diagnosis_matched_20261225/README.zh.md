# 同条件 Weight-Space 编辑对照

本目录保存三个固定公开 checkpoint 的共同特征、目标、参数域、半径和验证菜单实验。已执行一次 Colab 科学任务，6,144 次真实 Adam 更新，全部原始结果保留。结果说明、成本与投影 Adam 几何局限见 [完整报告](diagnosis_matched_cloud_v2/README.zh.md)。

- 冻结科学源码：`diagnosis_matched_recovered_v2/`。其中 README 是执行前的原始冻结说明，不应覆盖为事后文本。
- 结果、独立审计与图：`diagnosis_matched_cloud_v2/`。
- 完整公开输入衍生结果 zip：`diagnosis_matched_cloud_v2/collected/MATCHED_EVIDENCE.zip`，含本轮公开 head 参数、固定 hidden 和逐例预测；不含原 MNIST/Fashion 图片、私有 Hepta 权重或原始 broker 数据。
- 解压至 `diagnosis_matched_cloud_v2/collected/extracted/` 后，可只读运行 `review_results.py --science collected/extracted/science --program ../diagnosis_matched_recovered_v2 --out NEW_AUDIT.json`，无需新模型或训练调用。
- 官方作者代码与许可证按已固定 commit 保留。旧 test 已暴露，不能作为新独立泛化结论。

后续稳定球投影梯度基线作为独立版本冻结，本目录不得事后删除或改写失败结果。
