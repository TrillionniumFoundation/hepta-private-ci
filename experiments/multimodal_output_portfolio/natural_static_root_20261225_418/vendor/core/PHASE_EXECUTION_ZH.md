# 三阶段 private CPU600 执行合同

这是执行前容量修订；候选、全部 8+8 development cohort、目标、步长、价格与选择门保持 PROTOCOL_ZH.md 的定义。三个阶段各运行一次，不以候选结果决定是否跳过其他候选。完整单进程入口仅适用于可保留≤256 MiB 原件的环境；`private-ml-cpu600-as16g-art96m-v1` 必须用以下三阶段入口。

## 为什么不能依赖压缩

128 棵 actual 树包含 9,728 个 payload。仅按原 canonical container 大小计算，其 payload 约 116.5 MB；另有七套完整参数 23,163,532 bytes 和两套梯度 6,602,408 bytes，尚未加入树、质量、费用、输入读取、选择和运行收据。单个 96 MiB artifact 合同不能靠未知压缩率保证完整保存。

| 阶段 | 固定科学工作 | 原件上限 | 下游所需身份 |
|---|---|---:|---|
| `prepare` | 完整八 train context 的一张 soft 图/两套完整目标梯度；六个从同 anchor 出发的单步候选；保存七套参数 | 40 MiB，最多 6,000 文件 | FILE_MANIFEST SHA、固定 source/environment、bank/head8 SHA、全部候选完整 22-block words SHA |
| `train` | 从 prepare 原件恢复全部八候选；每候选八 train actual 树及评分；七 memory 模式 soft 报告；固定选择 seal；copy-only | 72 MiB，最多 6,000 文件 | prepare manifest SHA、全候选身份、完整八候选面板、TRAIN_SELECTION SHA、train FILE_MANIFEST SHA |
| `eval` | 同样从 prepare 原件恢复；先验证 train 完整状态与 seal，再读取全部八 eval；全候选 actual/soft/copy-only 报告 | 72 MiB，最多 6,000 文件 | prepare/train manifests、TRAIN_SELECTION SHA、相同 source/environment 与全部参数身份 |

阶段②③不计算任何新梯度，不重建优化方向，不重新采样或重新初始化参数。`memory_restore.restore` 核对 22 个 block 的名字、shape、dtype、offset、bytes 和 SHA；构造后再次逐字核对完整 checkpoint。原 inactive flow blocks 也保留。每棵 TREE.json 显式绑定全部 22-block 参数 SHA 与 decoder profile。

`admit_stage` 要求前阶段完整 FILE_MANIFEST、COMPLETE、ADMISSION，拒绝任何带 FAILURE 的 prefix。它逐文件校验后才接受 source commit、source manifest、environment lock、实际环境、物理 profile/signature 相同的前阶段。`eval` 还要求完整八 train 候选、64 棵 actual 树、零新梯度，明确校验 TRAIN_SELECTION 的外部 SHA，并验证它确实等于原 train panels 的冻结选择算法；此处是验证原决定，不利用任何 eval 数据重选。所有 eval observation 读取在该验证之后。

## 增量原件保全与 96 MiB 边界

为避免原件只在任务结束才进入最终 ZIP，每次完整科学记录写入时，同时追加到独立、无压缩的 **USTAR journal**。20 个 `.part01`..`.part20` 在第一份科学记录之前创建，每个最多 4 MiB。每个 record 及每个 parts append 都 flush/fsync。整个 journal 的上限为 80 MiB，不依赖 payload、weight 或 gradient 的压缩率。

固定限制给出直接字节界：`72 MiB raw + 6000 × (512-byte header + 最多511-byte padding) + 1024-byte end = 81,636,496 bytes < 80 MiB`。名称限 ASCII≤160 bytes，格式固定 USTAR，无 PAX/GNU 长名扩展。最终 `.index.json` 保留 20 部分逐一 bytes/SHA、完整串联 SHA 和原 FILE_MANIFEST 身份。80 MiB 数据加小 index 为资源合同的 96 MiB 留出 native stdout/stderr 与自动元数据空间；native wrapper 仍必须检查全部 artifact 声明总限额。

每阶段预留 2 MiB 和四个文件名给 COMPLETE/FAILURE/运行信息/manifest。正常结束和 cooperative failure 都将 prefix seal 并生成最终 index；FAILURE prefix 永远不能作为下一阶段的完成输入。若 native 600 秒硬限制在解释器处理异常之前终止进程，已 fsync 的完整 USTAR records 可从已声明 parts 恢复；未完成尾 record 只保留为截断原件，不冒充完整结果。没有最终 manifest/index 时禁止自动接受阶段，不自动重新执行科学任务。`verify_memory_archive.py` 预先固定跨 4 MiB 边界、标准 tar reader 全字节核对及无最终 index 的完整 prefix 恢复检查。

不将整个 artifact 文件限制改大，也不省略失败 candidate 或媒体。原始 input bank 与权重仍在 private inputs，公开 Git 只放程序、协议与脱敏收据。

## 600 秒不是靠体积推断

在同 source、同 environment lock 下先完成一次统一合成资格 `verify_memory.py`。它先运行 pooled 完整梯度资格，然后运行 decoder/真实 carry/actual tree/恢复/归档资格，完整记录 source、环境、stdout/stderr。它记录以下真实时长：legacy actual tree、memory actual tree、actual score、soft tree+reward、一个完整 backward、两棵 actual 树的持久化写入。合成模型与自然任务使用相同 tensor/head/carry 尺寸；input 内容不同，时长仍只能用于资源估计。

`plan_memory_time.py` 只读完整资格收据，不载模型或媒体。令 `A=max(两个actual-tree时长)`，`Q=actual-score时长`，`S=soft-tree+reward时长`，`B=full-backward时长`，`W=两棵actual树写入时长`，固定估算为：

- prepare：`2*(8*S + 16*B) + 90` 秒。
- train 与 eval 各：`2*(64*(A+Q) + 56*S + 32*W) + 90` 秒。

系数 2 与 90 秒保留量是预先声明的调度假设，用于环境加载、参数/manifest I/O、增量 journal、日志、score/text 长度差异与尾部封存，不是假装证明最坏 wall time。三个估计都≤500 秒才产生允许进入 private 科学阶段的 time-admission 文件；阶段入口要求其明确 SHA 及相同 source/environment。若资格已显示不足，保留拒绝记录，只修执行分段并重新发布，不能少跑 context、减少候选或扩张既有 native 600 秒限制。

每阶段从入口开始最多使用 570 秒 cooperative work window，为封存留余量；环境 admission 已用≥60秒则在模型运行前拒绝。每 context 生成前、每 context 评分前、每个完整 gradient 前、每个独立 proposal 前和每个 soft report 前检查截止时间。一个原子计算的墙钟上界仍由 native 600 秒限制控制；没有宣称 Python 检查能打断正在执行的数值库。actual 每 context 生成后立刻保存全部 payload/tree，再读取 reward targets；每 context score 单独保存。soft context 先保存 target-free state/policy/head identities；两次 backward 与每候选实际/soft时长分别记录。无自动 retry。

## 调用顺序

以下为 owner 冻结并核对所有真实 SHA 后的接口示例。所有输出目录与 artifact prefix 必须为本任务新路径。`COMMON` 表示相同的 `--upstream-root`、`--environment-lock`、`--environment-lock-sha256`、`--source-manifest-sha256`、`--freeze-commit` 五组参数，不是脚本自动获取的默认值。

```bash
python verify_memory.py COMMON --output /PRIVATE/NEW_QUALIFICATION
python plan_memory_time.py --qualification-root /PRIVATE/NEW_QUALIFICATION --qualification-manifest-sha256 QUALIFICATION_MANIFEST_SHA --output /PRIVATE/TIME_ADMISSION.json
python run_memory_phase.py COMMON --phase prepare --bank-root /PRIVATE/BANK --head8 /PRIVATE/head8.f32le --head8-layout /PRIVATE/head8.layout.json --time-admission /PRIVATE/TIME_ADMISSION.json --time-admission-sha256 TIME_SHA --output /PRIVATE/NEW_PREPARE --archive-prefix /PRIVATE/prepare_originals
python run_memory_phase.py COMMON --phase train --bank-root /PRIVATE/BANK --preparation-root /PRIVATE/NEW_PREPARE --preparation-manifest-sha256 PREPARE_MANIFEST_SHA --time-admission /PRIVATE/TIME_ADMISSION.json --time-admission-sha256 TIME_SHA --output /PRIVATE/NEW_TRAIN --archive-prefix /PRIVATE/train_originals
python run_memory_phase.py COMMON --phase eval --bank-root /PRIVATE/BANK --preparation-root /PRIVATE/NEW_PREPARE --preparation-manifest-sha256 PREPARE_MANIFEST_SHA --training-root /PRIVATE/NEW_TRAIN --training-manifest-sha256 TRAIN_MANIFEST_SHA --selection-sha256 SELECTION_SHA --time-admission /PRIVATE/TIME_ADMISSION.json --time-admission-sha256 TIME_SHA --output /PRIVATE/NEW_EVAL --archive-prefix /PRIVATE/eval_originals
```

此文没有宣布任何阶段或合成资格已经执行。资源账户忙而不能 allocation 时，保留真实拒绝；不更换已有公共任务 profile、不进入别人的 kernel、不伪造 private manifest。
