# 阶段 A：四个真实 CURRENT 的 TRAIN 语音末层捕获

**唯一科学执行已完成，四臂均满足后续捕获 z 标量族研究的输入资格。** 四个 CURRENT 各加载一次，32 个原 batch8 Predictor 完成；实际语音 Yi 和 MSE 与原训练记录逐位相同，878,892 个有效 z 全部通过精确 A64 域门。没有求解 k、训练、参数编辑或新增模型能力结果。

## 固定来源与准入

来源是固定 upstream `82655405824dbd8bd56d55fd86ae0d11ae35d849` 的 `global_ndu_training_round_v1` 四个原最终 checkpoint。这是原自然输入 NDU 训练实验，不能混称 Pocket4 Laya 的七候选 PRICE 权重实验。

原四臂顺序、6 accepted 更新与最终 generation、完整 CURRENT 的 44/48 个参数张量、全部 33 个原冻结源文件、原目标及长度均被固定。执行前后共 50 个原文件身份相同，五个自写执行源也未改变。实际导入九个原模块；只构造 speech 模型，复用同 checkpoint 原 TRAIN image Yi。

协议 SHA：`c6055b79fff56cf5afbe214bb8620dff2baab5e1a91ae09197cd04445119dd1e`。原执行请求 SHA：`466af8c10eb6cffa07feafe8bb739901de3d4d4fba1a04d90ca2d875283ec95c`。源审和实际结果独审均在本目录，源与科学输出按原字节保留。

## 实际结果

| 臂 | 完整参数张量 | TRAIN Yi / MSE 最大误差 | 有效 z | 最大绝对 z，十进制仅用于显示 |
|---|---:|---:|---:|---:|
| original_mean | 44 | 0，逐位相同 | 219,723 | 0.09482965701217447 |
| original_ndu | 44 | 0，逐位相同 | 219,723 | 0.09483002401529587 |
| context_mean | 48 | 0，逐位相同 | 219,723 | 0.20306411355540588 |
| context_ndu | 48 | 0，逐位相同 | 219,723 | 0.20304310473958526 |

每臂 64 个已见 TRAIN 样本，合计 256 个配置样本记录，唯一输入数仍为 64。每臂排除 42,421 个 padding 坐标，总计 169,684。两个拒绝分区——超过 A64 但未超尾上界、超过严格 atanh 上界——均为零。

域判断把捕获的有限 binary64 z 当作精确有理数，用整数交叉乘核

\[
|z|\le A_{64}=\sum_{n=0}^{63}\frac{1}{(2n+1)3^{2n+1}}<\operatorname{atanh}(1/3).
\]

报告保留每行原 hex 极值及精确有理数，未用十进制显示值做准入。此门使固定捕获 z 的实函数族在 k∈[0,1] 内进入已声明解析域；实际写回 round(kW)、round(kb) 后的原 Linear 仍需另行回放。

32 个批次中，Linear 输入 h、输出 z 与原 Tanh 的引用/字节接线均通过检查；hook 只观察并返回 None。没有额外 Tanh 计算。原参数内容、引用及运行中 version、输入与 RNG 的检查也通过；本次没有参数编辑，因此这里是未修改检查，不是候选回滚。

## 私有缓存与下游合同

四个 binary 各 2,655,360 字节；四个 binary 加四个小 manifest 共 10,633,168 字节。原工件留在 ROG 的任务私有目录，mode 均为 0600，八件大小/SHA 另经 H file_info 核对。只回收了小 manifest 元数据，未传输 raw binary。

| 字段 | dtype / shape | offset | bytes |
|---|---|---:|---:|
| h | f64le [64,64] | 0 | 32,768 |
| z | f64le [64,4096] | 32,768 | 2,097,152 |
| targets | i16le [64,4096] | 2,129,920 | 524,288 |
| lengths | u16le [64] | 2,654,208 | 128 |
| image_y | f64le [64] | 2,654,336 | 512 |
| speech_y | f64le [64] | 2,654,848 | 512 |

targets 是原 int16 源字节；原 F32 除 32768 后升 F64 的归一化已核。lengths 是原 u32 长度经范围检查后无损编码的 u16。image_y 绑定原同代 TRAIN 记录，speech_y 来自本次原 Predictor 和原 terminal。

下游须同时绑定完整成功 RESULT、generation、原来源、每个字段与完整 binary 的 SHA。private manifest 写出时全局后置检查尚未结束，不能单独据其早期标记取得资格。Git 外的 `NEXT_STAGE_INPUTS.json` 提供精确远端路径与字段合同；它不授权阶段 B 执行。

## 执行与保留的传输失败

原科学 job 为 `1a2c6484cba-49c7-2003c`，仅一次 dispatch，`reused=false`；实际终态 succeeded、exit 0、输出完整且耐久发布。stderr 为零。wall 3.263588737 秒，CPU 2.553733364 秒；实际单 CPU、affinity [0]、nice 15、2 GiB cgroup，peak 320,028,672 字节，0 OOM。环境为原 Python 3.12.3、Torch 2.9.1+cpu、单线程、no_grad，未启用 inference_mode。

在模型派发之前，首件源码暂存因文件工具使用的 SSH alias 超时；原失败和两次精确路径不存在的只读观察均保留。随后只修正文件传输到 configured rog 实际对应的同机 alias，八件以 create-only 完成并经 configured rog 逐 SHA 复核。科学请求、协议、输入及资源不变。这次传输修复不是第二次模型实验。

## 核心原件

| 文件 | bytes | SHA-256 |
|---|---:|---|
| RESULT.public.json | 121,833 | `a495b127486447294b396d9652980a505ec16accf114ad92c727a58a9cd69eeb` |
| PROGRESS.public.ndjson | 25,558 | `9f6ac90470d10c900088fbaa74d879a1227867e077fc9b65cdc853f829396e12` |
| EXECUTION.public.json | 5,064 | `325aeea2c12177d512be339f370166b00d0c0ffd9de7b5344b18f89f8b0fde5a` |
| SUMMARY.public.json | 8,426 | `98e081f3fda7eb9e93c58725d39ba0496b87e109ed08cc27f11af58ff7b2bf63` |

本包不包含私有模型、raw h/z/targets、原 H nonce 或原生命周期回执。后续严格一维求解、实际参数写回、同族梯度对照及恢复均需各自冻结协议，不能由阶段 A 成功自动继承。
