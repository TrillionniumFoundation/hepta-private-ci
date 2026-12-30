# 独立补充：已完成完整 CPU 矩阵，原生质量接入仍缺失

本补充只读取已完成的完整 CPU 实验结果、协议与执行回执。本目录原 RESULT.json 保持 SHA `69fcde657f4f7da8df244dd5e0a63865d7c3d4730cdb6379a120b5d4fed6d285`；没有重跑模型、追加训练、调用质量门或恢复。用户已授权持续开发；缺口是实际接口与可信执行关联。

## 关联的原始证据

源包：Hepta private-ci 的 `research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2/`。精确本地路径和逐文件身份另在 FULL_CPU_RESULT_LINK.json；这些固定 SHA 用于在主研究 Git 发布后关联同一份材料。

| 文件 | 完整 SHA-256 |
|---|---|
| RESULT.public.json，127,859 B | `ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf` |
| EXECUTION.public.json | `b6d58356fa22b312a1029f679f7d13c5a43a9367eaaf83049cc3a51dd70996ca` |
| PROTOCOL.declared.public.json | `2f13472b9dfe2212b3e8519e8ee3b09fbf93c84f3a3de27a29a24b9c2e96c9a1` |
| run_full_forward_cpu_v2.py | `a8bead3cd913f0d5b3ae2fe02babcd8270f5a15f28b06aab3d74d19c36792cd2` |

实际 job 为 ai395 的 `1a2c532754d-49c7-1d01f`，单次科学运行，成功 exit 0，日志完整持久化，自动科学重试 0。Torch 2.13.0+cpu；wall 17.193313631 秒、CPU 15.210053232 秒；cgroup 内存峰值 2,734,645,248 B，限制 8,589,934,592 B，未发生 OOM。原回执保留了一次前向开始前的源码传输中断及固定字节恢复，不是隐藏的第二次科学执行。

## 实际范围和结果

三个既有历史样本，各用原顺序和一个固定循环左移。每个当前输入执行一次 encoder 和完整原 child，另外五组参数复用同次真实上游表示；没有拿旧历史 h1 或 pooled 代替新输入表示。总数为 **6 encoder、6 完整原 child、30 当前缓存下游、36 PRICE、36 ACT**。

六配置 × 两顺序共 12 个三样本聚合，全部分类命中均为 **0/3**。编辑改变 raw CE/Brier，但没有命中改善。在 24 个编辑相对同次 child 的比较中，**24 个改变 ACT 四标量输入，8 个改变实际 ACT-logit 字节，全部 36 次 ACT 选择仍为 index 0**。这些 ACT 对照复用已经执行的记录，额外 ACT 调用为 0。

这说明 ACT 已实际重算，不能把选择保持解释为用了旧 ACT 输出；缺少同源 ACT 真值时，也不能直接把该现象定为标签错误或金融执行许可错误。三个样本仍是历史 TRAIN 且选择暴露；新市场观测、候选创建和拟合步骤均为 0。没有 holdout 泛化、训练优越、NDU/收益或生产激活结论。

## 对原生质量接入的影响

这次矩阵增加了有限三个样本的 encoder→type_emb/head→PRICE→fresh ACT 实际 PyTorch 执行证据。它没有更改已安装 Runtime schema：weight_guarded_linear_patch 仍然仅从一个 tensor 内部生成线性预测，没有接收并认证外部 Torch 图、原始 logits 和执行回执的入口。

不能把“分类无改善”在 Python 中判断后调用 restore，写成正式 Rust native gate 自动恢复；不能用单个 A3 factor 的 MSE 代替 PRICE/ACT 全图质量。这些新结果也不继承或替代原生路由资格。本次补充仅静态读取及聚合已保存 JSON，新增模型、native quality gate、patch、restore 调用全部为 0。
