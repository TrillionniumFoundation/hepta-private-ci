# 冻结主线增量复核：自然视频 V2 的实际学习与边界

**此增量新增了真实自然 RGB 视频训练、有效的早期帧输入路径、有限测试集上的
复制基线优势及同进程状态续演。它没有完成普通 Agentd/Cell owner 接线、
typed split、跨进程事务恢复或递归改进器的未来净收益验证。**

## 1. 固定范围与验证来源

本报告只覆盖起点 `ececf3c599e54097f38d7534880b8d00f95c1782` 到终点
**`f778b75abdfa0d370d7958394f1b8ece5211d77e`** 的 [固定差异][compare]。
共 12 个提交、85 个新增路径，全部位于
`research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/`；
构成为 16 个 Python、3 个 Markdown、55 个 JSON、4 个 JSONL、7 个日志文件。
没有该目录之外的修改，也没有 Rust、Agentd、owner 或迁移实现变更。

本次以固定 Git 对象读取，核对 [PUBLICATION_MANIFEST][manifest] 绑定的全部
84 份文件：共 2,129,244 bytes，每份字节数、SHA256、Git blob SHA1 均匹配；
加上 manifest 本身即全部 85 路径。细读模型、训练、评分/恢复、固定配置与协议，
并在新增 Python 中定点检索生产 owner/update/split API，未发现对应调用。
这不等于逐行评审全部采集和运输辅助脚本，也不扩展为重新审计全仓。

对已保留的 20 套 validation 矩阵、6 套 test 矩阵及 1,600 条训练 journal 作
只读重聚合：step 连续、每步 batch8、同 seed 两模型的逐步索引相同，选择与 seal
一致，最大聚合差约 `6.94e-18`，与 [已有独立审查][review] 一致。
没有运行上游脚本、模型、训练或测试，没有再次取回私有媒体、权重和状态原件。
以下训练数量、成功状态及时间均来自 [冻结原始结果][full] 和 [运行回执][run]，
不计为本次新增执行。未追随固定终点之后的任何提交。

## 2. 实际学习链及模型配置

[训练入口][train] 的实际链是 `train_one` → `model_factory` → 模型四帧预测 →
像素 MSE → `loss.backward()` → 梯度裁剪 → `AdamW.step()`；随后保存真实
checkpoint，以 validation 选择并重新加载，再作独立模型对象及 snapshot 资格。
这已经是参数学习，不能再用“只有状态标志或静态模型”概括当前视频进度。

[HCSNPatches][models] 将每帧拆成 64 个 4×4 RGB patch，参数共享，空间位置
各自保留两层 `(b,ready)`。4 帧 context 形成4个时间事件；首个预测后仅以自己
的预测推进3次，不再接收 context，也不输入未来标签。输出均采用
`clip(last + 0.1*tanh(delta), 0, 1)`，零初始化末层 head 精确包含复制末帧。

| 模型 | 固定结构 | allocated / task-active 参数 | 每单样本四帧预测 dense MAC | logical state bytes |
| --- | --- | ---: | ---: | ---: |
| HCSN | 输入50维；width16、2层、parallel scan；状态head 64→32→48，GELU | 6,656 / 6,112 | 2,193,408 | 28,672 |
| MLP | context编码194→20；递推70→20；head20→48，GELU | 6,328 / 6,328 | 762,880 | 17,408 |

HCSN 复用哈希固定的 [stem][stem] 和 [config][config]，没有改写解析动力学。
默认 latent duration 范围为 `[0.05,1]`，两层初始 boundary/ready 均0.5，
参数无关 RMS 的 epsilon 为 `1e-6`。latent 时间没有校准成视频物理秒。
64 个 patch 没有相邻状态通信；它们不是已经装入生产框架的七类分化 Cell。
末层 gate/out 的544个参数不连接该任务 head，但相关计算实际执行并计费。

## 3. D / V / H、逐臂选择与400步口径

34 个新 DAVIS capture 在读取新像素前选择并冻结；排除8个 V1 capture 和
8个既定第三方 capture。D/V/H 按 capture 划分且两两无交；每个取前24帧，
32×32 RGB，以4帧输入预测后4帧，起点0至16，共17个重叠窗口。[protocol]、[data]

| 集合 | capture 数 | JPEG 帧数 | 窗口数 | 使用规则 |
| --- | ---: | ---: | ---: | --- |
| D / train | 21 | 504 | 357 | 梯度更新 |
| V / validation | 7 | 168 | 119 | 各臂自己的 checkpoint 选择 |
| H / test | 6 | 144 | 102 | 四臂选择全部 seal 后首次加载并评价 |

V 为 `blackswan, car-roundabout, cows, dog, kite-surf, paragliding-launch, soapbox`。
H 为 `bmx-trees, car-shadow, dance-twirl, horsejump-high, libby, scooter-black`。
完整 D 列表与数据身份见 [DATA_MANIFEST][data]。V/H 来自剩余官方 val captures
按名称排序后的偶/奇索引划分；不同 capture 不自动等于独立实体或场景。

这是**一个视频任务、四个独立初始化模型**：HCSN/MLP × seed2993/2995。
每臂均完成400次更新，batch8，合计1,600次；AdamW lr0.001、betas(0.9,0.999)、
epsilon `1e-8`、weight decay0、gradient clip1，同 seed 两臂共享抽样顺序。
结构选择使用过 V1 失败这一历史开发信息；V2 自身架构、超参、seed、训练长度
和候选 checkpoint 0/50/100/200/400 已预先固定，没有在此运行中搜索它们。

每臂按七个 V capture 的等权 MSE 选自身 checkpoint，精确同分取最早 step；
允许选 step0。四个选择全部写入 [SEALED_SELECTION][seal] 后，代码才调用
`windows(...,"test",...)`。没有按 H capture 分别调参或挑模型，也没有把四臂
合成一个全模态全局选择器。此结论来自代码顺序及封存记录，不包含新OS级文件访问审计。
HCSN seed2995 虽选中 step200，仍实际训练完400步；不能将其搜索成本减半。

## 4. 已保存的结果、成本和反向比较

| 模型 | seed | V选择step | validation MSE | test MSE | 全400步梯度更新累计秒数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| HCSN | 2993 | 400 | 0.003199025693 | 0.009725623137 | 9.567086 |
| HCSN | 2995 | 200 | 0.003240536907 | 0.009829453986 | 8.410609 |
| MLP | 2993 | 400 | 0.003025775030 | 0.009559629193 | 0.945423 |
| MLP | 2995 | 400 | 0.002999149510 | 0.009513757852 | 0.957320 |

复制末帧 test MSE 为 `0.010498451035`，截断常速度为 `0.026363229798`。
两个 seed 在 capture 内平均后，HCSN/MLP 的 MSE 分别为
`0.009777538561` / `0.009536693522`，相对 copy 分别改善约6.867% / 9.161%。
两模型各在六个测试 capture 都优于 copy；MLP 在五个 capture 优于 HCSN，
HCSN 仅在 libby 更好。重叠窗口或同 capture 的两个 seed 不当作新增独立 capture。
没有由此推导总体显著性、语义理解或基础模型规模优势。[summary]、[full]

成本来自 [train_one][train] 的每次实际更新计时及 [Meter hooks][metrics]。
梯度秒数包含取 batch、forward/backward、裁剪、optimizer step 和有限性检查，
不包含 checkpoint/validation、独立资格及运输归档。HCSN/MLP 的同 seed 更新
时间比约10.119/8.786；两臂并不匹配 MAC、状态容量或实际算力成本。
dense MAC 也不包含非线性、scan、I/O及全部管理开销。

实际在 ROG 的 Python3.12.3/Torch2.9.1+cpu 执行，affinity[2,6]、Torch线程2、
interop1，进程树内存上限2GiB、峰值405,450,752 bytes。science 子进程24.437229秒，
内部报告22.336470秒，完整 transport 24.716656秒，三者覆盖范围不同。
当次已安装CPU600合同只有1 CPU，与已冻结2 CPU要求不匹配；实际未记录为Colab成功。[resource]
经过训练的模型的 MSE 改善尚未转成统一任务效用及完整成本后的 NDU。[run]、[summary]

## 5. 资格成立的层级与尚未关闭的问题

四臂选中 checkpoint 都大于0；实际参数组改变，四帧输入梯度均超过预声明
`1e-12`，保持末帧不变的前三帧 reverse/swap 输出变化超过 `1e-8`。
这些 probe 位于固定四个 **train** capture 的起点0窗口；state-zero 也只报告
输出变化。它们证明有限输入/状态作用，不是测试集消融的预测质量优势。
本范围没有训练后冻结 stem 或独立 last-frame-only 训练的完整对照。[metrics]、[full]

四臂 reload/state-only resume 的实际最大误差均0；恢复不重新传入 context。
资格使用同一OS进程内的新模型对象与真实序列化 snapshot，仍未验证新进程、owner
epoch、崩溃点恢复或跨generation交接。zero-head/copy 控制也不是冻结 improver
的 RSI 对照；固定 AdamW 和 checkpoint 筛选没有展示递归改进器的继承收益。

| 退出条件 | 本窗口判断 | 依据及剩余范围 |
| --- | --- | --- |
| 自然视频中的真实 HCSN 学习、早期帧路径 | **有实质新增，V2有限资格通过** | 四臂400步、非零选中step、真实梯度/参数变化/干预与测试结果 |
| 后续生成与状态续演 | **模型对象层面通过** | 自己的预测继续更新；snapshot新对象恢复；生产事务/新进程资格仍缺 |
| 普通 Agentd 使用 learner/候选并持续消费 | 未关闭 | 新入口仅研究脚本；无生产 owner、Cell update API 或采用接线变更 |
| HCSN成为持久 typed Cell kernel | 未关闭 | 浮点Torch状态与私有snapshot未接入既有owner/journal合同 |
| 精确Q61 split/migration | 未关闭 | 没有迁移实现变更；视频snapshot不证明Temporal低位或cutover正确 |
| 七类分化及真实异步图增益 | 未关闭 | 64个共享参数patch状态无七类角色接线、跨patch通信或实测或推导的增益界 |
| RSI未来、完整成本后的净收益 | 未关闭 | 无改进器递归/跨任务保持，MLP更优对照保留；报告显式不主张全局NDU |

## 6. 对此前表述的精确修正

“当前仅有有限 count-model 进展”“没有自然视频训练”“视频仍全部选 step0”
或“没有早期帧路径”不能继续作为冻结终点的全仓概括。V2 已有上述新证据。
“尚未接通生产 learner→采用→普通后继请求”“尚无一般 RSI 净收益证据”仍成立。
同进程恢复也应获得相应进度，不应与跨进程事务恢复混称。

[MAIN_INCREMENT.md](MAIN_INCREMENT.md) 的 `training_steps=0`、54案/66状态等
只属于其明确冻结的旧 NDU 区间；旧结果不改写。新视频结果也不回填成 V1 成功。
当前可把已训练视频候选作为真实 owner/采用适配的下一份输入；若 H 结果反馈给
后继架构或训练选择，该 H 应转为历史开发材料，下一项未来收益主张需要新的检验材料。

[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/ececf3c599e54097f38d7534880b8d00f95c1782...f778b75abdfa0d370d7958394f1b8ece5211d77e
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/PUBLICATION_MANIFEST.json
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/PROTOCOL_V2_ZH.md
[data]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/data/DATA_MANIFEST.json
[models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/patch_models.py
[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/pinned_upstream/model.py
[config]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/pinned_upstream/config.py
[train]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/train_video_v2.py
[metrics]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/video_metrics.py
[seal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/results/SEALED_SELECTION.json
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/QUALIFICATION_SUMMARY.json
[full]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/results/QUALIFICATION.json
[run]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/ROG_RUN_RECEIPT.json
[resource]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/transport/RESOURCE_COMPATIBILITY_REVIEW.json
[review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f778b75abdfa0d370d7958394f1b8ece5211d77e/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/review/INDEPENDENT_REVIEW.json
