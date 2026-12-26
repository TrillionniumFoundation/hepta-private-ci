# 第二次主线增量

从 [a7c1c3e0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a7c1c3e01c1ed54afd3af60600190e291b610d8c) 到 [855ebf31](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/855ebf3181ba939eaaaecc7ef2339570c647a05d)，新增 80、修改 3 个路径，取回变更后 80 个不同对象共 788,171 字节，均属于 research/wsp_continuation_20261225_e044。没有改动本实验的神经元或服务组件。

[原头 147 参数写回](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/855ebf3181ba939eaaaecc7ef2339570c647a05d/research/wsp_continuation_20261225_e044/HEAD147_V3_RESULTS.zh.md)报告固定二次代理的保存后目标差约在 1e-14 量级，相同代理的 4096 步 Adam 仍差约 0.002。独立的 64 个模拟世界中，直接写回候选均值略升，风险和调用增加，原目标下降。两种候选均恢复原始文件。[编辑范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/855ebf3181ba939eaaaecc7ef2339570c647a05d/research/wsp_continuation_20261225_e044/NDU_EDITING_CONTRACT.zh.md)只覆盖三个继续动作的行和偏置，固定了编码、信念和终止解码器。这里引用原实验记录，没有重新执行其独立测试。该实验的总体 CVaR 目标与本分支的指数确定性等价不同，数值不能合并。

对多模态生成，拟合器应当受同一交付评价约束。即便最后一层正规方程求解准确，也可能因费用、离散动作和内容库的可达性在部署时失效。下一阶段保留原文件、模型和费用，在真实输出上[另行验证条件购买值](content/CALIBRATION_ZH.md)。
