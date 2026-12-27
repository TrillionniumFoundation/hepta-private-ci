# 可复用模型、自然 bank 与当前计算入口核对

核对日期：2026-12-26，America/New_York。固定研究快照为 `7d005e3801343c6b154477c6ffb9909d0a495109`；当前注册能力另作当次观察，不能沿用历史认证或分配状态。

**现在能直接从 Git 恢复的是三份真实 joint-digits 冻结 checkpoint、其原数据切分、V2 控制政策与完整确认归档。自然 E64 的 64 次 forward 已有完成及独立核验回执，但本轮尚未恢复其私有 bank 原件。当前 h 工具表列出七个 operator host，没有直接命名的 Colab/Kaggle readiness 或分配入口；这不等于平台永久不可用。**

本轮公开证据分为 [`resource_model_evidence.json`](resource_model_evidence.json) 的实际归档字节检查，和 [`resource_runtime_observation.json`](resource_runtime_observation.json) 的脱敏能力／元数据观察。前者可用 [`resource_artifact_inventory.py`](resource_artifact_inventory.py) 重新执行；它不运行模型或读取自然媒体。

## 1. 实际可恢复的 joint-digits 模型

本轮直接读取了固定 Git 对象中的 `research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip`，大小 **9,221,712 B**，完整 SHA256 为 `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`。它包含 36 个成员；除 manifest 自身外，其余 **35 个成员的集合、字节数和 SHA256 全部重新核对通过**。[来源 1]

| 可直接复用项 | 实际检查与边界 |
|---|---|
| 三份 `old_bundle/run/training/seed_*/joint.npz` | seed 1103／2207／3301；分别 63,135／63,092／63,069 B；每份 20 个有限 F32 tensor、15,735 个标量 |
| `source/numpy_model.py` | 10,589 B，SHA `fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921`；解析其 shape 字典并逐一核对 checkpoint，未执行源代码 |
| 原始训练／验证／测试输入 | 1078／359／360 行，ID 互斥且并集恰为原 1797 行；输入与 target 分开保存 |
| V2 continuation 训练切分 | child 539、root 539，互斥且覆盖原 train；重新核对 `training_split.json` 和封存身份 |
| 原 risk-neutral 政策 | `v2_selection/policies.json`，1,575,509 B；SHA `a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b`，与选择封存一致 |
| 确认输入及实际输出 | 同归档含 3823 行确认输入、`exact_per_input.npz`、`actual_paths.npz`、原官方 ZIP、结果与源码 |

模型输入为 `[N,128]`：64 个损坏／遮挡的灰度像素加 64 个可见性位。encoder 为 `128→32→16` 的两层 tanh；输出是十类 digit token 和 64 个 sigmoid 像素（8×8 图像）。text 与 image refiner 使用当前可见 hidden、已采样 token 和当前图像，actor 参数也保留在 checkpoint 中。[来源 1 的 `old_bundle/src/data.py`、`source/numpy_model.py`]

这是真实数据上的两个输出过程。这里的 “text” 是十个数字类别，不是自然语言；没有音频或视频 decoder，也不能把它们计为全四模态生成。当前有字节级可恢复权重与可执行源码，并不等于已在本轮重新训练或推理成功。

归档内生成器的完整有限树有 STOP／T／TI／I／IT 五种路线，共 320 个终端叶。`build_tree` 用于离线枚举；`rollout` 只读取可见输入、冻结权重、政策和随机流，按所选路线真正执行 refiner；`quality` 单独读取标签和 clean target 评分。这个分离可以继续用于严格的 target-blind 控制实验。[来源 1]

## 2. 旧目标与新 entropic 控制不能直接混用

旧联合质量为

\[
G=\mathbf 1\{\text{token 正确}\}\left(1-\mathrm{foreground\ weighted\ pixel\ MSE}\right),
\qquad R=G-5\times10^{-6}\,\mathrm{MAC}.
\]

旧 V2／确认实验比较的是有限分布下的 **expected net utility**。其 baseline MAC 为 5792，T 为 3200，I 为 4928，硬预算为 18000；width100 root 的两个控制 head 共 200 MAC，后继单 head 为 100 MAC。激活、采样、内存与 I/O 未计入这个线性 MAC 口径，因此 wall time 需另外测量。[来源 2]

三份旧 checkpoint 在该 continuation 阶段保持冻结，V2 只拟合／选择控制 heads，协议明确 `generator_weights_updated=false`。新 \(\eta>0\) 的 CE 必须从同一完整相关终端分布重新算

\[
\mathcal C_\eta=-\eta^{-1}\log\sum_\ell p_\ell e^{-\eta R_\ell}.
\]

不能把旧 risk-neutral head 的预测值直接改名为 CE；也不能把运行时不可见的真标签、clean target 或 oracle 后继值塞进政策输入。若将真实有限概率转换成原生经验 count-law，还需登记采样／概率量化误差，不能声称两种 law 自动相同。

原 360 行 test 已用于先前 V1/V2 方法开发。3823 行官方 `tra` 在旧确认时确为先前未用分区，原 1797 行则对应官方 `tes`；本轮再分析它们时，两者均是已公开历史数据，不能把 3823 行重新称为本轮全新未见 holdout。原确认 bootstrap 以图像行而非 writer 聚类重采样；不确定性口径不能升级。[来源 3]

## 3. P16 已完成，E64 也已完成；原件访问是另一项状态

早期 `README_ZH.md`、P16/E64 protocol 中的 pending 描述是执行前冻结记录。该快照后面的 `P16_STATUS_SUMMARY.json` 和 E64 `EXECUTION_SUMMARY.json`／`AUDIT_SUMMARY.json` 已记载成功，不能拿旧 pending 文本否定后来的完成证据。[来源 4、5]

| 阶段 | 已有历史实证 | 本轮直接访问情况 |
|---|---|---|
| 原视频组装 | 16 份视频，共 1,956,384,776 B；历史完整 SHA 核对 | 只核对公开 manifest 与身份；未重读原视频 |
| P16 | 16 上下文，128 clean/damaged 媒体，152 件输出、2,115,973 B；encoder forward 为 0 | 只有公开聚合回执，未恢复原 P ZIP |
| E64 | 文字／图像／音频／视频各 16 次真实 forward；共 64 次 | 只有公开协议、审计代码和聚合回执，未恢复原 E ZIP |
| E64 bank | 每次 raw/unit 各 768 F32LE；每上下文 4×768，合计 16×4×768 | 原向量未随 Git 公开，本轮不能直接训练 adapter |

E64 完整 ZIP 的身份为 **1,747,280 B**、SHA `bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd`；295 个原成员，未压缩 2,766,359 B。原独审核对 98,304 个有限 F32 word、64 个 raw/unit 方向关系、16 个精确拼接和前后资产身份；没有重新实现神经模型内部 forward。[来源 5]

固定自然 cohort 为 train 8／eval 8；本轮重读公开 `NATURAL_INPUTS.json`，确认 16 个不同 participant ID，train/eval participant 交集为 0。它仍只有 16 个上下文，不能支持自然总体质量或一般大模型最优性的结论。E64 模态顺序是 **text/image/audio/video**；MP1 则是 **text/audio/image/video**，复用时必须按名称显式映射。[来源 4、5；当前 `INTEGRATION_ZH.md`]

历史 encoder 合同记录 `google/embeddinggemma-2` revision `f9972ac22e696a105c482202646979e33e4b5a1e`，15 件模型资产共 1,525,810,627 B，实际参数计数 744,371,488。Python 3.12.3、Torch 2.14.1+cpu、Transformers 5.19.0、CPU F32、单线程 eager、inference mode。输入只使用 damaged 媒体；clean target 被复制留存但不进入 processor。该 frozen bank 没有 encoder 的 autograd 图，后续只能先训练 adapter/body/head。[来源 6]

E64 全程历史 wall time 为 501.274517 s，RSS 高水位 4,990,132,224 B；原请求为单 CPU、12 GiB MemoryMax、600 s 外层期限。它支持该固定历史运行的成本事实，不是以后任意输入的资源上界。[来源 5]

## 4. 当前资源发现与历史云证据

本轮重新调用 h `host_list` 和 `effective_config`，观察到七个已注册 operator 条目（五 Linux、两 macOS），均允许执行。没有以 Colab/Kaggle 命名的 host；当前 callable catalog 也没有相应直接命名的 readiness／分配 API。配置投影只说明能力开关，不保证具体路径、环境、余量或任务权限；这些条目也不代表七个独立物理设备或云实例。

一个已连接 Linux host 的只读 SSH 健康检查成功。其三个明确相关 NDU 目录分别遍历 4772／4471／61 个条目，限定 E64/P16/BANK_MANIFEST/MEDIA_MANIFEST 文件名的搜索未命中；其中一处跳过了 758 个 hard link 和 12 个 symlink。没有绕过这些读取限制。另一些脚本定位因目录权限或 SSH session refusal 未完成，因此不能宣称已经穷尽所有存储位置。[本轮 `resource_runtime_observation.json`]

Library 的相关标题元数据检索没有取得可明确绑定上述 SHA 的 E64/P16 原包；模糊命中的其他研究文件不作同一 artifact。本轮读取已有归档与资源元数据，尚未分配云科学任务。随后按插件管理技能查询 `HeptaRuntime Colab Kaggle`，返回零匹配；观察见 [resource_plugin_search.json](resource_plugin_search.json)。该检索只反映当前连接的目录结果。

历史云状态必须分开看：

| 已核对的历史记录 | 能支持的结论 |
|---|---|
| 2026-12-23 V2／confirmation Colab 回执 | `public-ml-600s-work1g-art32m-v1` 下曾成功执行、收取并释放；确认 ZIP 的当前实读 SHA 与回执吻合 |
| 2026-12-23 E64 preflight | 当时 Colab 认证可用但其资源／源码／环境合同不满足 E64；Kaggle 三个候选为 HTTP_ERROR |
| 当前仓内另一任务 2026-12-26 02:13 UTC 记录 | 当次 Colab AUTH_KEYRING_LOCKED、Kaggle HTTP_ERROR/ready=false；属于该记录时刻，不是本轮重新认证结果 |

E64 当时不能直接使用普通 public work1g profile，因为模型资产本身超过 1 GiB。private CPU600 的 8 MiB 总输入和 4 MiB 文件限制也不能供应该 1.526 GB 模型。另一个 owned-encoder preparation profile 固定了不同 source SHA 和六个输入名，本 E64 worker 未取得相容资格；没有更改 allowlist 来绕过合同。[来源 6、7]

因此当前结论是：**未建立本任务的现时 Colab/Kaggle readiness，也未分配其资源**。旧成功说明云路线曾可工作，旧错误说明各次具体阻塞；二者都不能代替当前正式入口、具体 profile、真实输入与环境绑定。

## 5. 可以继续推进的具体步骤

1. 从已核对的 9.22 MB 确认归档恢复三份小 checkpoint、原 train/validation/test、封存 risk-neutral 政策和必要源文件；不用重新下载大 encoder，也不用重新执行 P16/E64。
2. 在原 train 内冻结 risk-sensitive continuation 拟合与 child/root 切分，val 选择只看预先固定候选；以新的固定 eta 对全部策略计算同一 CE。保留等硬预算的固定路线、原 risk-neutral 控制和实际 token/pixel 输出。
3. 把旧 360／3823 分区的结果明确标成历史数据再分析；真实权重与全 finite law 可以验证方法实现，不能制造新的数据独立性。
4. 自然四模态桥接的下一项具体输入是上文 SHA 绑定的 E/P 原 ZIP，或明确授权、可读取的原始目录。拿到后先核原件、顺序、split 与 clean/damaged 分离，再训练 adapter；不能用四个合成数槽替代它。
5. 长训练前需要当前 HeptaRuntime 正式云入口及相容资源合同。后续小型受限 CPU 方法实验由本轮任务继续推进；其执行来源单列，不能登记为 Colab/Kaggle 成功。

这些步骤不改原实验、数据划分或历史回执。当前仍缺自然四种 decoder 的联合终端质量、足量独立自然数据、端到端梯度和真实全成本比较；小模型实验与 E64 特征 bank 分别推进不同部分。

## 来源

[来源 1] 固定快照确认归档及本轮 35 成员检查：[`resource_model_evidence.json`](resource_model_evidence.json)；[Git 路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip)。

[来源 2] [旧 continuation 协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/PROTOCOL.json)；归档内 `source/numpy_model.py`、`source/runner.py`。

[来源 3] [旧确认协议与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/confirmation/README_ZH.md)及其 `evidence/confirmation/public_execution_receipt.json`。

[来源 4] [P16 完成聚合记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_natural_p16_20261223/evidence/P16_STATUS_SUMMARY.json)及同目录上级 `NATURAL_INPUTS.json`。

[来源 5] [E64 实际执行与独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_natural_p16_20261223/e64_verification/README_ZH.md)及其 `evidence/first_run/EXECUTION_SUMMARY.json`、`AUDIT_SUMMARY.json`。

[来源 6] [E64 精确模型／输入／环境合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_natural_p16_20261223/E64_READINESS_ZH.md)与 `E64_PROTOCOL.json`。

[来源 7] [E64 历史云 preflight](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_natural_p16_20261223/evidence/E64_CLOUD_RESOURCE_PREFLIGHT.json)；当前 main 的 `research/wsp_continuation_20261225_e044/head147_v3/EXECUTION_ORIGIN.json`。
