# g001 → g002：正常 Colab 两臂续训结果

原普通 request ndu-r378-stratified-continue-g001-282018-colab-sunfo-v2 已完整执行和收集，没有重放父模型工作。28 个输出文件无缺失；原始 ZIP 79697438 B / SHA256 9172d160d15923f352f13eac9b206eccd0c0cef11f76859b4b9ae3ce6a3fee8e，134 个成员均经过 CRC、完整 SHA 和源版本前后校验。原 ZIP 与逐成员 JSON 留在正常任务产物目录及只读恢复目录。

## 科学结果

两臂各完成 6 个预先声明候选并接受 trial 1（eta=1/128）为 g002，共 256 次预测、92 次模型 backward，21 次 implicit forward、6 次 implicit backward、1680 次二分迭代、43 次原 integer sqrt。原始第一个候选失败及其余所有候选均保留。

| 指标 | g001 | 两臂相同的 g002 |
| --- | ---: | ---: |
| 原 NDU 数值 | −0.279438663480819 | −0.27911706473132236 |
| 图像训练 MSE | 0.067063838748082 | 0.06641704158923445 |
| 语音训练 MSE | 0.004917954533631309 | 0.004905171662032325 |

QP 五个乘子全为精确零。保存的全局 F/U 梯度、五分层梯度、实际方向、44 Tensor 最终状态 registry、128 个最终 loss leaves 及分组参数变化两臂均相同；本轮没有 QP 额外收益证据。625 项根侧保存记录与精确 binary64 叶值检查已通过，独立读取全部 PT tensor storage 的后继验证仍待完成，不能仅凭 registry 哈希等同于另一次 tensor 读取。

原 finite baseline gate 使用 mean_image_silence，语音阈值 0.004929705529560645；它不是更强的 mean_speech 对照。g002 的语音 MSE 仍高于 mean_speech 的 0.004856520916210687。五个训练分层均较 incumbent 不退步且通过原门，并不能消除这项较强基线不足。

## 能支持的结论

本轮闭合既有接受态的真实续训、完整原参数恢复、匹配计算量和固定机器叶值上的有限步审查。其输入 law 仍是 image64/speech64 各半的任务混合，未成为同一事件的多模态联合生成；本轮未调用 validation/test，先前已消费的 development 记录及负面结果继续保留。原精确门针对已保存机器 MSE/continuation 的有理提升，没有已完成的未舍入波形 MSE 误差桥，也没有全网络全局最优或新分布质量保证。

下一科学工作是独立的构造联合 context 任务：真实两个输出状态、完整确定性 Bellman 对照、全路径/概率导数和 selected-only live 检查。其 source 与执行状态单独冻结；本 g002 两臂不被静默改为 context 架构。
