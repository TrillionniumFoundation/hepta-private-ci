# 真实视频状态瓶颈首轮：训练完成，两个独立资格均失败

本轮使用 DAVIS 八个真实 capture 的连续 RGB 帧，完整执行两个 100-step 训练和两次独立进程资格。**HCSN 的 validation 最优 checkpoint 是 step 0；MLP 的已训练 checkpoint 在固定资格窗口上失去可测输入影响。两者均不满足冻结资格，不能将本轮记为 trained video HCSN 接线闭合。** 首跑、负结果与失败门保持原样，没有重训、改阈值或替换选中 checkpoint。

原始 [AGGREGATE.json](results/AGGREGATE.json) 为 138,098 B，SHA256 `e264ae2f986fe37928db17b480482394a44862205b97dff385ded999b3017815`。独立复核 [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json) 保留全部 baseline、validation、逐 capture/逐 horizon、normal/zero/swap、参数、成本和两份完整资格；它核验身份与标量算术一致性，没有重新运行模型或重算像素指标。

## 数据与真实执行

源为官方 `https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip` 的精确中央目录和所选 JPEG members；没有取音轨、YouTube、预览电影或 segmentation annotations。按照源文件许可及项目范围采用 CC-BY-NC-4.0，并保留 Credits 的归属说明差异；八个注明第三方来源的例外 capture 在像素获取前排除。具体来源、排除名单、归属与原 SHA 见上一层 [协议](../VIDEO_PRE_RUN_PROTOCOL.md) 和 [ATTRIBUTION.md](../ATTRIBUTION.md)。

固定 seed 2971 在元数据上选择：train 为 dance-jump、mallard-water、stroller、horsejump-low；validation 为 boat、hockey；test 为 camel、goat。每个 capture 严格取 frame 00000–00023，共 192 张实际 JPEG；全部 SHA/CRC、完整 JPEG decode 和 RGB32 读回通过。RGB subset 为 528,164 B，SHA `411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb`。每段四 context 帧预测随后四帧，每 capture 有 17 个重叠窗口；train/validation/test 为 68/34/34 个窗口。34 个 test 窗口包含 136 个目标帧、417,792 个 RGB channel values，原指标字段 `pixels` 包含三个颜色通道。

两臂按冻结顺序 HCSN、MLP，seed 2973、batch 8、Adam lr 0.001、clip 1、Torch 两线程/interop 一线程，各执行 100 steps。两者训练抽样 SHA 同为 `1dd1896cbd4175451017d09201eab0b0b89c2ef08196cd6045c118051c602ca7`，每臂 800 个 window presentations、3,200 个 target frames、9,830,400 个 RGB target values。所有预测自由运行，不将真实未来帧送入模型。

正常 Colab tomas 私有输入 plan 先遇到一次 CLI 声明错误，原件保留：平台自动追加的两个 attestation 名不应再列作用户 artifact，manifest 文件字段实际为 `name`。依据 installed 源修正后的独立 v2 正常 plan 于 2026-12-29 11:22:45 UTC 返回 `NO_READY_ACCOUNT/ACCOUNT_OR_REQUEST_BUSY`，没有分配或执行云训练。随后依已有授权使用只读 ROG Torch 2.9.1+cpu 环境；原科学源与数据不变，真实 affinity 为 `[0,1]`，实核继承的 RLIMIT_AS 为 2 GiB；H 任务同时请求 CPUQuota 200% 与 cgroup MemoryMax 2 GiB，后两者在回执中按请求字段记录。

实际 job `1a2c18bc6b7-49c7-150cb` 的外层 exit 1；train exit 0，用时 83.821816 s；HCSN qualifier exit 1，用时 2.938390 s；MLP qualifier exit 1，用时 1.576192 s。合计科学 88.342872 s，外层 89.035970 s，未触发 240 s 科学上限。原 stdout/stderr、[RUN_RECEIPT.json](RUN_RECEIPT.json) 与 [ROG_RUN_RECEIPT.json](ROG_RUN_RECEIPT.json) 均保留。

## Validation 选择不能事后更改

| 候选 | step 0 validation MSE | step 50 | step 100 | 冻结规则选中 |
|---|---:|---:|---:|---:|
| HCSN | 0.034580741890 | 0.040148018618 | 0.039181264000 | **0** |
| MLP | 0.035479652558 | 0.034869881655 | 0.036084622992 | **50** |

原规则含 step 0，按最小 validation MSE、同值取较早 step。HCSN 确实执行了 100 个 optimizer steps，首个 update 的三组梯度均非零；但最终保存的是选中 step 0 的原始参数，三组相对初始化变化均为零。不能把“100 steps 执行过”写成“选中 checkpoint 已训练”。原驱动只保存选中权重，**没有保存 step 50/100 的全部候选权重**；它们的 validation 标量记录仍完整保留，不能事后声称找到了未写出的 step 100 checkpoint。

## 持出质量与强 baseline

| 输出 | test MSE | MAE | PSNR dB | temporal-delta MSE |
|---|---:|---:|---:|---:|
| 原最后 context 帧重复四次 | **0.003147468819** | **0.036017341769** | **25.020386** | **0.000718996010** |
| train-only mean future frames | 0.044886986144 | 0.170006702674 | 13.478796 | 0.000741332573 |
| HCSN，选中未训练 step 0 | 0.044803937067 | 0.171437011800 | 13.486838 | 0.000723751237 |
| MLP，选中已训练 step 50 | 0.044527966729 | 0.170034379851 | 13.513671 | 0.001096201125 |

HCSN 与 MLP 的 MSE 分别是 last-frame baseline 的 14.2349 与 14.1472 倍。HCSN 相对 train mean 的微小 MSE 差为 −0.0000830491，但该选中模型未训练，MAE 还略差；不能拿这一项称 learned HCSN 优势。last-frame 在两个 test capture 和每个 horizon 上都胜过两候选。

| test capture | last-frame MSE | train mean | HCSN step 0 | MLP step 50 |
|---|---:|---:|---:|---:|
| camel | 0.002735796453 | 0.065571269515 | 0.070915391646 | 0.069621149248 |
| goat | 0.003559141185 | 0.024202702773 | 0.018692482488 | 0.019434784210 |

| horizon | last-frame MSE | train mean | HCSN step 0 | MLP step 50 |
|---|---:|---:|---:|---:|
| 1 | 0.000776524892 | 0.045052355777 | 0.045053954864 | 0.045724632204 |
| 2 | 0.002251571282 | 0.044929164894 | 0.044834213572 | 0.044470101878 |
| 3 | 0.003892111552 | 0.044824819625 | 0.044712269548 | 0.044016169168 |
| 4 | 0.005669667550 | 0.044741604282 | 0.044615310284 | 0.043900963665 |

目标帧平均绝对变化为 0.0175377263。HCSN 输出只有 0.00101722564；MLP 为 0.0138222828。MLP 变化幅度较接近目标，却具有更差的 temporal-delta MSE，说明“输出会动”不等于运动预测正确。原 p90 window error、每个 horizon PSNR 和全部 validation baseline 同样保留。

## 两个资格为何失败

[hcsn_state.qualification.json](results/hcsn_state.qualification.json) 仅失败 `selected_checkpoint_trained`。其 state-only readout、实际反馈、独立 reload、chunked context、future-target 隔离、zero/swap/input 干预和实际导数均过原门。四个 context 帧梯度平方 L2 为 `[4.2354e-24, 7.2382e-21, 5.2667e-17, 4.8964e-10]`，早帧虽非零但极小；单独重排前三帧造成输出最大变化约 `5.3644e-6`，不能据此宣称有用长期运动编码。

[mlp.qualification.json](results/mlp.qualification.json) 失败 `active_gradients`、`actual_input_intervention`、`nonzero_actual_path_derivatives`、`swap_intervention`。选中参数各组确已更新，但固定首八个训练窗口的四帧 input gradients 全零，reverse/earlier-frame reorder/swap 都不改变输出。state/decoder 的若干导数仍非零，不能替代真实 input-path 资格。这个观察限于固定资格窗口，不声称所有可能输入的数学导数恒零。

| 分支 | normal test MSE | zero-state MSE | swap-state MSE | swap−normal |
|---|---:|---:|---:|---:|
| HCSN step 0 | 0.044803937067 | 0.045794333784 | 0.044803935723 | −1.3437e−9 |
| MLP step 50 | 0.044527966729 | 0.044174636835 | 0.044527966733 | +3.8600e−12 |

HCSN swap 略好、MLP swap 近乎无差，MLP zero-state 反而更好。不能仅以某次 zero-state 输出变化较大证明编码有用。所有干预结果保留，不挑胜项。

## 成本、私有原件与审计修正

HCSN allocated/active 参数为 219,488/217,376，MLP 为 218,336/218,336。每个四-context/四-output forward 的 dense MAC 为 3,342,336 与 344,848，比例 9.6922；HCSN 仍执行但冻结的末层 gate/out 占 458,752 MAC。训练加 validation 实测为 76.877708 s 与 2.262175 s，比例 33.98397。参数接近不代表等计算；MAC 不包含 scan、非线性、反向或 runtime overhead。baseline 的独立墙钟留待共同接口完整成本计量。

public ZIP 为 103,244 B，SHA `c6ee705cef2263b2a033045d0dea42dd0be42b2e2f7debf5255fe1d88f350b47`，28 个公开成员和 15 个冻结输入全部字节核验。原 JPEG、RGB、checkpoint、reference 和输出张量都未入 Git。

原 `.test_outputs.pt` 虽然以 `[:8]` 切片组织，Torch 序列化保留其完整 34-window backing storage：context 与 target 共用一个 3,342,336 B storage，三个生成结果各为 1,671,168 B。两文件实际分别为 8,358,589 与 8,358,455 B。预测 ZIP 10,686,061 B 已按冻结规则机械分成六个不超过 2 MiB 的 private byte parts，并核对重组 SHA；原 ZIP 未改。**这些原始 tensor 文件超过当前 private cloud 的单文件 4 MiB cap**，因此后续云复现还需明确的序列化版本修订，不能用压缩/分包成功冒充运行时文件限制已满足。ROG 首跑没有因包装重新训练。

首次独立复核脚本错误地假定五个独立 storages，实际为四个共享/独立 storages；其原脚本、1338 B stderr 和失败回执保留在 `audit_failure_v1/`。修正版只校正这项 archive 元数据断言，所有原科学结果、源、资格门和指标都不变。最终复核为 [review_saved_results_v2.py](review_saved_results_v2.py)，SHA `c67f533a7e435dfcf32607ef361ee58240248d1fbe995bb5209211aeec8bb3e9`。

## 对共同 NDU 过程接口的影响

已有训练文本可真实自回归，image/speech 为各自真实一次 readout 后 terminal。当前选中 video HCSN step 0 只能作为明确未训练的动力学诊断或不可用分支，不能占据“第四个已训练 adapter”的位置。八个 capture、单 seed 和重叠窗口也不支持全模态 foundation model 或全局 NDU portfolio 已完成的说法。

下一方法应保持真实 last frame 的显式状态和 copy action，研究按 patch 保留空间位置的时间状态与预测残差，并让 HCSN 的增量贡献与 copy 路径分别计量。新确认 capture、模型结构、状态/参数/MAC、损失、全部候选 checkpoint 留存及预算需在新阶段先冻结；本轮 test 不再用于重选 checkpoint 或重复确认。
