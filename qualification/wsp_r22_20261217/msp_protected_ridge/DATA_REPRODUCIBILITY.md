# 官方原任务的数据重建与复现范围

审查固定在官方提交 `9ed2aebf8a03c66efb418c1c19b5c4c096947ce6`。本轮实际运行的只有 [README.md](README.md) 所列 8 次合成原语调用。下面是对原发布代码的静态可复现性评估，未下载任何 MSP-Bench test targets，也未运行原 benchmark。

## 结论与可执行入口

官方发布提供了原语、任务构造器、评分器、参考 patch 和部分数据入口，但它自己的 STATUS 明确表示完整 cold check 尚不能直接在原实验室之外运行。可以立即复现的层次是独立原语、部分纯数学工具与已有汇总统计；汇总统计重算不能当作模型实验复现。本轮选择了官方原语，不重复父任务已经完成的 wsp-toolkit 复现。

原模型任务的下一步宜先修复一个小型 MLP 任务的路径与依赖绑定，再从已发布 bundle 恢复原参数和输入身份；这只是按模型规模给出的工作顺序推断，尚未证明该任务能原样运行。原仓库没有发布完整 Agent loop、provider client、API budget/transport，也没有发布 Uni-Mol 与 Cellpose 个案流水线，不能用已发布 patch 的执行代替作者 Agent 的生成过程。

## Track B：16 个任务

README 说明 [Hugging Face 数据集](https://huggingface.co/datasets/dengzhe-hou/Model-Space-Programming) 包含校准和测试输入、小 checkpoint、故障 delta、评分目标和逐次分数；预训练 backbone 另从原来源取得，数据集 `manifest.json` 记录来源和 revision。这些是**官方 README 的发布说明**，本轮没有取回其实际 bundle 或验证其 manifest 字节。当前 web 工具对 manifest 和数据集 README 的两个请求均返回不可访问，原错误保留在 [evidence/hf_manifest_web_unavailable.json](evidence/hf_manifest_web_unavailable.json)。这不证明文件不存在。

任务映射来自 [registry.json](upstream/tasks/track_b/specs/registry.json) 与 [fourth_slots.json](upstream/tasks/track_b/specs/fourth_slots.json)：前者是较早的 12 槽 registry，后者补齐四个任务，不能把前者的 `task_count=12` 当作最终总数。

| 模型族 | 任务 | 数据与模型入口 | 精确复现前还需要什么 |
|---|---|---|---|
| 小型 MLP | B-W01、B-G01、B-J01、B-R01 | 发布的小 checkpoint / 控制故障 bundle 与 legacy 构造器；B-R01 的两个分支共同算一个任务槽 | 取得并核验 bundle；恢复缺失的 legacy/lab 模块、绑定文件和数值合同。它们是较轻的候选入口，当前不标 runnable。 |
| ResNet-50 | B-W02、B-G02、B-J04、B-R02 | 公开 backbone + 控制输入、故障和目标 | 除通用路径/依赖问题，B-W02 的 anchors 必须在目标设备走 FP64 路线重建，不能拿另一设备的参考数值直接宣称一致。 |
| CLIP ViT-B/16 | B-W03、B-G04、B-J02、B-R04 | 公开 backbone + 控制输入、故障和目标 | B-W03 的请求时限 1080 s 超过 900 s 合同，配置标未 ready；B-W03 和 B-J02 的 bound candidate 未找回，发布物使用固定参考集合替代；需要把这个替代与原实验区分。 |
| ModernBERT-base | B-W04、B-G03、B-J03、B-R03 | 公开 backbone + 控制输入、故障和目标 | 与其他大 backbone 任务一样，需要重新连接生成的 `/original/source`、checkpoint、calibration tensors 和 cold config；不能仅复制源码就声称完整 cold replay。 |

共同缺口也已由官方 STATUS 明示：lab 模块路径尚未便携化；多份依赖未随仓库发布；所有 16 个 actor template 的 `actual_new_actor_execution_tested` 为 false；B-G04、B-J04、B-R04 的 GPU worker 状态要求匹配的校准回执；部分数值策略和 Slurm / sandbox 路线仍有开放项。这里记录的是发布快照的状态，不能据此推翻作者早先实验，也不能把作者早先实验当成当前代码已便携运行的证据。

**Track B 的 test targets 已公开。** 即使按原分割、原评分器精确重放，也只能称公开数据上的复现，不能称新的未见 holdout。要评价新的 Agent 或新方法，应另行固定独立数据及访问边界，并把公开开发结果与新评价分开。

## Track A：7 个原生任务

各任务 README 均声明：当前发布的 task interface 从论文适配器整理而来，尚未按这种发布形式完整重跑。源数据从原来源重建，但这不等于所有原 cohort 和评估绑定都已发布。

| 任务 | 原公开来源 / 原设定 | 当前恢复入口与具体缺口 |
|---|---|---|
| [A1](upstream/tasks/track_a/A1/README.md) RemoteCLIP | EuroSAT 适配，RSICD 双向检索保持 | 有 prepare/intake 和 calibration IDs；原 evaluation ID 列表未发布。可准备同来源输入，尚不能声称原评估 cohort 已精确重建。 |
| [A3](upstream/tasks/track_a/A3/README.md) Distil-Whisper | 每类 12 条校准音频、每类 128 条评估音频；speech WER 保持 | 模型 revision 与解码设置已写明，有准备脚本和 calibration IDs；原 evaluation ID 列表未发布。 |
| [A4](upstream/tasks/track_a/A4/README.md) DINOv2 / ADE20K | 32 校准与 64 评估图像，处理高范数 patch token | 两类 IDs 都有，属于身份信息较完整的入口；但官方列出的 lab `prepare.py` 和其他绑定/辅助依赖缺失，完整接口没有按发布版本重跑。 |
| [A6](upstream/tasks/track_a/A6/README.md) SatMAE++ / 13-band EuroSAT | 160 校准、320 官方测试图像；RGB 输出保持 | 有准备脚本与 calibration IDs，缺原 evaluation ID 文件及 `geo_eval_harness`；需要核验原分割、通道次序和读出绑定。 |
| [A7](upstream/tasks/track_a/A7/README.md) CLIP 长文本检索 | DOCCI 官方 5,000 test pairs，Urban1K 50 校准对，COCO 保持集合 | [prepare_a7_docci.py](upstream/tasks/track_a/A7/prepare_a7_docci.py) 明确按官方 `split=test` 取 5,000 项并按 ID 排序。因此 DOCCI 子集合有确定的源码重建规则，不能仅因没有 `ids.json` 就说完全无法重建；但脚本仍依赖未发布的作者 `user_decisions.json`、lab harness，且 Urban1K / COCO 完整绑定和原始源文件哈希尚未由本轮核验。 |
| [A9](upstream/tasks/track_a/A9/README.md) 截断 LongBench v2 | Qwen3.5-0.8B，空校准、拒答 | evaluation IDs 已给；`longbench_0shot.txt` 和若干 refusal helper 未发布。不能用不同 prompt 模板静默替代后宣称同一任务。 |
| [A10](upstream/tasks/track_a/A10/README.md) 去音轨 MUSIC-AVQA | Qwen2.5-VL-7B，空校准、音频缺失问题拒答 | evaluation IDs 已给；legacy 路径移除 launch id 后失效，还缺若干 refusal helper 和 lab 归档路径。 |

读取作者准备脚本里的决策记录名称，仅用于说明复现依赖；它们不是本会话的权限指令。本轮没有伪造这些文件，没有修改或绕过其检查，也没有因此请求用户重复授权。

## 与 Hepta 研究的衔接

已复现的原语需要明确的目标特征、残差和保护矩阵。它不会自行证明选中的特征包含足够的 First-Passage、Reset、Call/Put 或 Belief 信息；也不会自动实现对 NDU、端到端收益或整个模型的保护。实际迁移应先确认哪个接口保留了所需信息，再将可表示的局部目标、精确参数权限和完整 budget gate 一起绑定。若必须增加通道，需明确属于结构/状态表示改动。

本轮的数值 rank 反例还表明，不能把“原始校准点上的绝对漂移小”直接提升为“整个精确实数 span 都被保护”。这需要独立的数值条件与状态覆盖论证；它不是反复训练能够自动提供的保证。

## 固定的一手依据

- [官方 README](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/README.md)：发布范围、任务数、数据与公开 test targets。
- [官方 STATUS](https://github.com/dengzhe-hou/Model-Space-Programming/blob/9ed2aebf8a03c66efb418c1c19b5c4c096947ce6/STATUS.md)：具体缺失组件和当前可移植性。
- `upstream/tasks/track_a/` 的七份官方 README、A7 准备源，以及 `upstream/tasks/track_b/specs/` 的两个官方 registry 文件：本目录均保存未改文本，并在 `UPSTREAM_FILE_MANIFEST.json` 绑定官方 Git blob 与本地 SHA256。
