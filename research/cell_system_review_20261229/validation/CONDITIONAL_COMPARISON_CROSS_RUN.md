# 条件 NDU 两轮运行交叉核对

固定远端 `43064858298b04b2644797b9188c37d4a08941bf` 在本任务发布过程中增加了另一轮较早执行的 conditional compare。本次逐项读回13个发布文件并核对其字节数、SHA256与Git blob；完整身份见 [CONDITIONAL_COMPARISON_CROSS_RUN.json](CONDITIONAL_COMPARISON_CROSS_RUN.json)。本核对没有启动科学计算。

两轮共享19项原科学源码冻结、296条已有实际HCSN回放报告及原资格报告；输入仍是24个旧训练场景、36个已观察开发场景和1个已知回归点。每轮cold61、warm148、强制SLSQP148。`CONTINUOUS_SOLUTIONS.npz`、`GRID_SCORES.npz`和连续解封存文件在两轮中逐字节相同。

|记录|Python／SciPy|compare内部秒|子进程秒|完整COMPARISON原件SHA前缀|
|---|---|---:|---:|---|
|远端先前运行 `1a2c147095e-49c7-146b9`|3.14.4／1.16.3|1.388044832|1.816990632|9a616c66b029|
|本任务实际运行 `1a2c179d17c-49c7-14e1a`|3.12.3／1.18.1|1.583972422|2.422920045|561d54ce2835|

计时和环境差别必须保留，不能把两份报告混成一次运行；同一数据的重复比较也不能增加独立任务数。cold37个观察场景与warm148个种子场景的调用口径不同，既不能直接比较总耗时，也不能由本次单顺序测量推出普遍暖启动优势。新比较使用解析PolicyBatch评价新解；引用原296条实际回放只说明前置材料身份，不能转记为新解全部获得了新的Torch轨迹回放。

原36个开发场景×4种子的K12整数平均遗憾，原按门触发修正为0.0005512787422902987，新完整求解后量化为0.0006034485014074413，后者更差；K24则从约0.000211714294698改善到0.00018330152274947866。连续最优经既定largest-remainder量化后不保证离散最优。这些负比较与四种子原actor主门失败均保留。

本任务原件、环境、失败预检、成本及无损打包见 [conditional_replay_v1](../conditional_replay_v1/)。并发主线的另一轮结果见 [固定版本原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/43064858298b04b2644797b9188c37d4a08941bf/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/README_COMPARISON_ZH.md)。这两轮闭合了有限模型比较的执行与可复核性，不构成新自然任务泛化、整个Cell框架NDU接线或RSI证明。

