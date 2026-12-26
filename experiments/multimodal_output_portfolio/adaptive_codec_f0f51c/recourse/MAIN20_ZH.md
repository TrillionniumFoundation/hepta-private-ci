# 对实际写回参数与执行路径的增量核对

从[上一版](MAIN19_ZH.md)至 [e0f15093](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e0f15093e1411aae4421ff3db32a60bd2f550029)，新增 80 条路径，修改 2 条，均在 WSP 研究目录。逐个读回 78 个不同 Git 文件对象，共 1,121,698 字节，核对对象标识。除[发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/MILESTONE_20_PUBLICATION.json)本身，81 项的对象、长度与 SHA256 全部一致。下述主线资料是保存的研究结果。本次没有重跑这些主线作业。

|主线原始记录|得到的结果|对多模态输出过程的意义|
|---|---|---|
|[偏置阈值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/e6_bias_threshold_inverse_v1/RESULTS.zh.md)|按两层舍入区间逆像直接求首次停止的参数字，微型资格通过|只在打分确实由同样两次舍入产生时可用。不能直接套到浮点编码器后全部头|
|[排序保持](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/e6_rank_lock_qualification_v1/RESULTS.zh.md)|两组充分条件检查整个指定区间的继续赢家|没有证明时仍需检查实际赢家。不能假定共同偏置会保持排序|
|[U4 头部捕获](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/e6_head_u4_capture_v1/RESULTS.zh.md)|128 个训练世界、1,386 个占用状态，原完整 4×48 乘法和独立偏置相加后，32 字节均一致|保存真实中间值能核对执行次序。原父输出字不能唯一还原中间值|
|[三偏置距离](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/native_bias3_distance_v1/RESULTS.zh.md)|32 组合成输入，64 次 Core 和 64 次 native，核对实际写回前后偏置的平方距离|适合限定小范围参数更新。缺少更新后效用和独立采纳结果|
|[Colab 传输](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e0f15093e1411aae4421ff3db32a60bd2f550029/research/wsp_continuation_20261225_3b67/hepta77092_colab_contract_v1/RESULTS.zh.md)|固定源包传输和逐文件核验，记录释放资源|没有运行完整模型。与本研究的[实际 T4 梯度试验](transport/PERFORMANCE_ZH.md)分开统计|

本研究采用两种不同的核对。其一，[中断训练](reserve/RESULTS_ZH.md)的三个 Hepta 投影模型与原 E 的权重文件摘要不同，量化评分却逐项相同，不能从参数变动直接推出交付改变。其二，[HIA 抽签](hedge/ticketing.py)把整数选择区间和各区间所指向的完整模型、树标识分开核对。相同机器码可对应不同模型分派，不能只比较编译产物。
