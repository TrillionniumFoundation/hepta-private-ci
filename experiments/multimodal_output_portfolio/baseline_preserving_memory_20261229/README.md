# 保留完整基线的可关闭 HCSN memory 分支：实际功能资格 V2

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../research/source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot baseline-preserving-memory-v1 --destination /tmp/baseline-preserving-memory-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `baseline-preserving-memory-v1` | `source_history/v1/science_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

## 完成范围

冻结源 `89683d3d39fb7e99e3d840a3dec49000ea91f31a89db2d0e89ef3bc2e426c0a4` 已在正常 Colab / sunfo 私有输入流程执行。52 个预声明个案全部通过：46 条记录，其中 admission 一条包含 7 个案。三个旧 fast checkpoint 全部保留，0 次训练、0 次优化、0 次自然质量评估。本阶段闭合原路径保留、真实 recurrent cache 接线及失败尝试计费的功能问题。

`actual_colab_v2/RESULT_SUMMARY.json` 是聚合记录，`RUN_RECEIPT.json` 是科学 transport 原始回执，`ARTIFACT_REVIEW.json` 核对完整 ZIP、13 个源码输入和原输出身份。独立聚合重新检查了 450 条账本事件。完整 414184 字节 `QUALIFICATION.json`、PARTIAL 和 ZIP 保留在回执所列 ROG 路径：资格 SHA `0a7d0a32cd9f8016e067f978147f95a52dd6cde98e3d57aefd05542eb7357b06`，ZIP SHA `cc27b065b9e995e0c94c25ee39228fbd0bdfa57db5c63364357174c3cd34671f`。

## 模型与接口

基线是种子 2963、2965、2967 的既有 32-wide、2-layer fast HCSN，每个 25088 参数；权重冻结且前后身份一致。显式 BASE 直接调用原 fast 路径并返回原结果 dict，不求值可选 memory 分支。实际 upstream model 固定 commit `1466940fc26191200410096cf40a2a9f9c02e963` / SHA `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，config SHA `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。原 parallel scan 和 config 时间步范围保持原样。

调用使用真实逐层 recurrent state；预填充后只输入上一步生成的 token，记录实际输入数。可选分支为独立 16-wide、2-layer HCSN，懒初始化，额外 10624 参数，实例化后共 35712 参数，controller 0 参数。fast recurrent tensor 512 字节，memory 256 字节；不包含权重、Python 对象或工作区。memory 只观察选中 MEMORY 的位置，未声明保存了全部 inactive 历史。

## 实际结果

| 组别 | 记录数 | 检查 |
|---|---:|---|
| 短序列 | 9 | 108 流式步与原基线 logits/cache 完全一致；BASE 保留原对象，memory 构造/调用均 0 |
| 自由生成 | 12 | 两提示、greedy/采样、三 checkpoint；192 生成步 token、logits/cache SHA、RNG 和实际输入数一致 |
| 分支切换 | 9 | 108 步与独立手工双模型参照一致；cache 存储分离，inactive memory 和全局 RNG 不变 |
| 可选异常 | 12 | 预算不足、构造异常、NaN、实际 forward 异常；已尝试成本保留并明确回退 |
| 基线异常 | 3 | 原 forward 已执行后注入异常；终止并拒绝免费重试 |
| 准入 | 1 / 7 个案 | 非法 horizon/budget、u32 越界、预算不足、输入数量/token 越界 |

相同分块的 BASE 与原路径误差为 0。一次性 parallel 与单步流式分块存在浮点差异：最大 logits `2.86102294921875e-6`，cache `1.7881393432617188e-7`，预声明门 `2e-5`，不能称这两种分块逐位相同。真实激活 memory 的最大 logits 变化在各配置为 0.0881056786 至 0.1199302673；这证明实际参与运算，没有质量方向解释。

## 版本化修正与成本

V1 在 fast 返回后扣账，root 静态审查发现昂贵调用失败可能免费重试。V1 尚未执行科学资格即被阻断，完整 11 源和 freeze 逐字保存于 `source_history/v1/science_repo/`；历史 freeze 为 `9a58307d3e3fc5b79d2244d77634a4d4ba64959775f947055da687f1d250b068`。历史不会改写为通过。

V2 在调用前对准入的真实尝试扣费：BASE 每输入 4、可选 forward 每尝试输入 2、可选构造每尝试 3 逻辑单位。这些单位不是硬件 FLOPs 或墙钟时间。未尝试 forward 不收费；构造失败只扣实际构造成本，最后保留 2 单位闲置。

三种子基线失败均实际观察到：两次真实 forward、一次接受的输出，初始 17 剩余 9，尚有一个未来输入；两份 cache 失效，状态终止。随后 BASE 与 MEMORY 重试均在调用前拒绝，6 次重试不增加任何调用，也不虚构 fallback 输出。

## 执行与原件

实际 Python 3.13.18、Torch 2.14.1+cpu。科学子进程 readback 为单 CPU affinity、四个线程变量均 1、RLIMIT_AS 2 GiB、60 秒截止；科学主体 7.753129 秒、transport 12.100187 秒、峰值 325476 KiB。Colab 平台 private CPU600 外层合同另存，未把子进程地址空间限制称为整个 runtime 的 cgroup 限制。

正式 plan/execute/collect 记录 runtime 分配、kernel、run、release 各提交一次，终态 COLLECTED/released。初次过长 request ID 与初次 execute 多余 `--json` 参数均在 CLI 解析层拒绝，未执行科学代码；失败及修订依据保留。最终 request 为 `ndu-portfolio-ca8ebade3ce1-base-20261229-v2`。六个 checkpoint/metadata 私有字节由正式协议前后核验；公开文件只含其身份。

`actual_colab_v2/transport_template.py` 为已审模板；`source.py` 为实际执行的完整 transport，SHA `a515b1f3af69543cad8b89007862d5df63ce4b7557cd73088463627312be365f`，内嵌的是冻结科学源。原 ZIP 的 `source/` 可重建实际 repo；三份冻结依赖也保留在 V1 源历史中。模块入口为 `python -m experiments.multimodal_output_portfolio.baseline_preserving_memory_20261229.qualify --baseline-dir PRIVATE_BASELINE_DIR --output-dir NEW_OUTPUT_DIR`。实际资源门由 transport 在科学 imports 前施加；重跑须使用冻结依赖与已授权私有输入，另记新环境、回执和失败。

## 后续距离

基线嵌套使原 BASE 策略在声明的历史、预算和 RNG 条件下仍然可行，不代表训练已经获得更优策略。真实分支动作、生成质量、成本还需进入同一个控制模型，并验证世界模型/encoder 误差，在新冻结协议和确认数据上检验收益。此前 useful-memory 三个 hybrid 目标失败仍然有效，本次功能通过未改写其负结果。HIA 原生预算串接是独立阶段，本目录的 Python 账本未调用 HIA。
