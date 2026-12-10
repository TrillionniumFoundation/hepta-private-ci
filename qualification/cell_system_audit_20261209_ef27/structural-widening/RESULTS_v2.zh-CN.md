# 实际 GRU / diag-SSM / CfC 宽化继承：Colab v2 原件核验

## 结论与边界

冻结的 6 个 kernel case 全部完成；worker 的 654 个 case 内检查全过，独立只读核验器的 4,015 个检查全过。独立核验逐一重建 60 个真实优化器更新，全部归档梯度对应的 loss 与原始 `fit_step` 返回值相同。这里核验的是 kernel 参数、隐藏状态及优化器的结构继承；独立科学任务样本数、软件 cell 分裂、owner adoption、TemporalKernel 状态重绑定均为 0。

实际结果支持三个不同判断：

1. 对三个实际数值核，预先推导的复制/平均映射在首次前向和中途隐藏状态映射上保真至浮点舍入范围。所有初始 logits 的最大绝对差为 `2.220446049250313e-16`。这不等于逐位一致，也不是向任意宽度、任意输入分布的有限样本统计保证。
2. 把宽模型 BPTT 梯度经 `Tᵀ` 回传到共同 narrow 参数，再调用原 narrow 全局裁剪与 Adam，最后映回宽参数，复现 narrow 轨迹至浮点舍入范围。两步续学后共同参数/m/v 最大差为 `1.1102230246251565e-16`，fresh replay logits 最大差为 `3.3306690738754696e-16`。该约束仍在旧参数映射的函数类中。
3. 原宽 Adam 配合直接复制的 m/v 或按同一 T 映射的 m/v，都明显改变续学轨迹。但 6 cases × 2 步 × 2 个普通宽 Adam 臂的 `image(T)` 参数残差全部精确为 0。观察到的是旧可压回的学习轨迹发生变化，没有观察到 clone 对称被打破，更不能据此宣称形成新增智能或新职责。

## 可复核原件

原始压缩包为 `colab-evidence-v2.tar.gz`，737,378 B，SHA256：

`5b97b8ebdd269aa4b9f93c90154c8696891b586ea4c2caa46468eec48868ce7d`

43 个 tar 成员含 6 个目录和 37 个常规文件；全部常规成员与 `colab_collected_v2/structural-widening-attempt/` 对应文件逐字节一致。来源是实际 commit `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 的 8 个原文件及 5 个 Git commit/tree 证明对象，未伪造完整 checkout。

| 绑定对象 | SHA256 |
| --- | --- |
| v2 自包含入口 | `bfe1f865142f97072a5919c9c18535cf44f1638cb9012a378eb9d634f80c56e4` |
| 冻结 payload | `5594f4f25ba31d7bcabe6fb66d9556c792836839886a3ba03470b4fc859ef437` |
| 协议 | `f56ea7c2967b5d41a20ce422f0d0838e33a6f5965feaa2802cdcfa8cdaa9f150` |
| worker | `e9adc87e8d4428e3dd9cc06957e68f36c5b0cd0752e961763219c647e418023e` |
| source manifest | `62bbb1ef1b3dec44233423fc5889430730a536e07936038c5a9f5f12a7100b0e` |
| 冻结独立核验器 | `ef8b03423ecd42adb1238066bb4f4e98002ecb9373075a1447a958193fff57eb` |
| 独立核验报告 | `7cb6210ed9e7fba97a55232626c412e675a571e72bdac7919300ffd49bf67769` |
| 派生机器摘要 | `44d04bceca9e1a1cf901e5c761f29682c747c05021ef94d3e409fa2e661d93c8` |

复核入口：

```bash
python3 structural_widening_research/verify_artifacts.py \
  structural_widening_research/colab_collected_v2/structural-widening-attempt \
  --report structural_widening_research/NEW_READONLY_VERIFICATION.json
```

报告路径必须为尚不存在、且位于原件 attempt 之外的新路径。核验器只读归档，使用独立 gather/scatter 重建映射及 70 位 Decimal 重建原裁剪/Adam 方程；不导入或执行 Hepta 模型。本轮核验环境为 Python 3.12.16 / NumPy 2.3.5。它不包含一套独立重写的 forward/BPTT 数值求导，因此不把对归档梯度的验证夸大成独立验证整个梯度实现。

## 各 case 的可辨别结果

输入维 3，动作维 2，输出维 3；recurrent hidden 和实际 head 内宽均从 4 扩为 8。每个 case 先做 2 个真实 narrow Adam 更新，再分别运行 4 臂各 2 步。固定 seed 为 41、67；学习率 `0.003`，全局梯度裁剪 `0.25`。预注册比较门为 `atol=2e-11, rtol=2e-9`，负控差阈值为 `1e-8`，均未修改。

下表的普通 Adam 差取两步中最大 logits 绝对差；本次均由第二步给出。它们与共同 narrow 参考比较，不是训练任务收益。

| kernel | seed | 参数数 narrow→wide | 初始 logits 差 | raw copied m/v 续学差 | same-T m/v 续学差 | 两普通臂最大 image(T) 残差 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GRU | 41 | 139→403 | 2.77556e-17 | 0.00492355673 | 0.00576469073 | 0 |
| GRU | 67 | 139→403 | 1.11022e-16 | 0.00655172554 | 0.00455040027 | 0 |
| diag-SSM | 41 | 63→155 | 1.11022e-16 | 0.01008587550 | 0.00789780160 | 0 |
| diag-SSM | 67 | 63→155 | 1.11022e-16 | 0.01317120046 | 0.01233949448 | 0 |
| CfC | 41 | 171→499 | 2.22045e-16 | 0.00847788963 | 0.00668222670 | 0 |
| CfC | 67 | 171→499 | 1.11022e-16 | 0.01162176760 | 0.00890043268 | 0 |

另外两项负控都能被检测：遗漏 `Wy` 平均补偿造成 `0.4958031518–1.0958313670` 的 logits 差；把新增 hidden 坐标错误置零造成 `0.0489254754–0.1459482636` 的中途 logits 差。三个 kernel 的四类负控门全部通过，且本次两 seed 均出现明显差异。

共同 narrow pullback 的独立 scatter 重算与归档拉回梯度完全相等；其与 narrow BPTT 梯度最大差为 `5.551115123125783e-17`。独立 Decimal Adam 重算与归档后态最大差为 `2.220446049250313e-16`。全部原 warm parent 参数、m/v、step 未变。TemporalKernel 保持原身份检查：旧宽度状态输入宽 kernel 被拒绝，原状态在调用前后完全一致。

## 完整计算记账

| 项目 | 数量 | 说明 |
| --- | ---: | --- |
| 物理 Adam 更新 | 60 | 12 warm + 四个续学臂各 12 |
| narrow 参数上的 Adam | 36 | warm 12、narrow reference 12、共同参数 carrier 12 |
| wide 参数上的 Adam | 24 | 两普通宽 Adam 臂各 12 |
| 实际 source BPTT | 108 | narrow 48，wide 60 |
| 直接归档的 source BPTT | 60 | `calls.json` 只记录显式入口 |
| `fit_step` 内部重复 source BPTT | 48 | 非 carrier 步再次求原梯度 |
| 直接 `observe` / `predict_from_state` | 876 / 954 | 不声称涵盖这些函数内部的所有嵌套运算 |
| `saved_loss_matches_fit` 真且 loss 精确相等 | 60 / 60 | 已列入独立核验硬门 |
| 独立科学任务样本 / owner adoption | 0 / 0 | 六 case 是机制验证，不是六个任务总体样本 |

每个非 carrier 步先显式运行 source BPTT 存档，再进入原 `fit_step` 重算一次。共同臂每步运行一次实际 wide BPTT，拉回梯度后由 carrier 交给原 narrow Adam；carrier 的 `fit_step` 调用不计为 narrow BPTT。由此 108 的完整计数与 `calls.json` 的 60 次显式 BPTT 并不矛盾。

实际云环境为 **Python 3.13.18 / NumPy 2.4.6**，单 CPU affinity `[0]`，未下载或安装依赖。NumPy 不满足仓库 `2.3.5` 固定依赖；本协议预先允许记录现有环境来做数值研究观测，因此本结果不产生原仓库 CI、merge、adoption 资格。

| 计时范围 | 秒 |
| --- | ---: |
| worker wall | 0.627957575 |
| worker `process_time` | 0.622679288 |
| launcher 至子进程回收 wall | 0.826881711 |
| launcher process CPU | 0.114399222 |
| 回收 worker user CPU | 0.641080000 |
| 回收 worker system CPU | 0.046900000 |
| launcher + 回收 worker CPU 合计 | **0.802379222** |

内层 worker process CPU 不再次加入最后一行。范围不含最终外层 tar 打包及远端传输，也不据此声称整个 HeptaRuntime 租约只有这些费用。

## 对下一 blocker 的约束

本轮已经闭合“对实际三个 kernel 的函数保持宽化是否有正确映射，以及简单复制 optimizer 是否保持续学轨迹”的小范围验证缺口。未闭合 head clone 分化、可辨识新增功能、任务收益、持续保留、在线 owner 状态迁移或软件 cell 分裂。

单独冻结的 `head_symmetry_release_research` 以 `JE=0` outgoing perturbation 为下一候选：初始 embedded logits 保持，随后检查实际梯度及 Adam 是否打破 head clone 对称；公共 softmax 方向和 batch 相消提供可辨别负控。其判断对象与本轮不同，值得单独评估执行收益。参数离开 `image(T)` 也仍不足以证明更大的可辨识函数族或任务收益。是否改造产品的独立 `head_hidden_dim`，还必须先完成现有源码、序列化、config SHA 与开放 PR 的兼容审查。

## v1 失败与 v2 修改边界

v1 在云入口 `argparse` 收到运行器附加的自身脚本路径后退出，未创建 attempt、未 dispatch worker、模型更新为 0。v2 仅在第一个参数确为自身 source 路径时移除该参数，保留显式 CLI 参数和未知参数拒绝；其 14 个静态入口契约已单独核验。v1 原件保存在 `frozen_v1/`。v2 取回的 payload、worker、protocol、数值源与 v1 冻结值相同，没有借入口修复改模型、seed、阈值或步数。
