# 原四 seed 输入恢复（2026-12-30）

本阶段解决原件定位与交付，不是新二次读出成绩。原协议、七份源码、四个 seed、训练窗口、lambda、指标和停止条件均未改动。所有原件来自同一原始 ZIP，没有重新初始化、训练或推测缺失权重。

## 已验证事实

原包位于授权 ROG 的 `/home/qian-qi/ce99-natural-text-zero-bp-20261229-v1/natural-text-zero-bp-evidence.zip`。实测 8,595,331 bytes，SHA256 `08f9763ef352b8782e097a82e6073fc975c79ab9102916e1d13d325b890fbd85`，90 个不同成员，与冻结清单一致。

ROG 白名单提取与当前执行器复核均通过 **28/28** 个大小/SHA pin：7 份原源码，1 份原 corpus，四组各自的 checkpoint、windows、window ledger、affine readout 与 statistics。只发布 `original_inputs/` 中的 21 个数据文件；七份源码复用已有固定 Git 路径。没有提取或发布 test NPZ、BP checkpoint、账户资料或原始云端控制回执。

原 `input_gate.py` 实际返回 `files_ready_for_hidden_preflight`、28/28、`may_fit=false`。保存于 `LOCAL_INPUT_GATE.json`。它仍要求全部四 seed 的 state、train/validation hidden、原矩与旧 affine validation target-loss 身份门，以及完整执行监督。

## 可复核回执

- `REMOTE_RECOVERY.json` 是远端完整提取回执，保留原始文本。其 SHA256 为 `9d01e07391d531552eadd3b4509117da1cbeb616911bb312d068a6a2dfc4b6f4`。
- `LOCAL_RECOVERY.json` 记录本地传输包与逐项原件验证。
- `ORIGINAL_INPUT_BLOBS.json` 列出实际发布文件、原 SHA256、大小与 Git blob；不是从描述生成的替代输入。
- `LOCATOR_OBSERVATIONS.json` 保留已发生搜索、限定范围、未命中与截断。此前 home 搜索的 10,000 entry_limit 不能推出全局不存在；最终由原实验编号的第一层目录定位得到精确路径。
- `CLOUD_READINESS.safe.json` 只保留已配置入口的当前脱敏只读探测，不包含账户值。

## 执行环境与下一阶段

原科学结果的环境记录为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、CPU；原记录没有 executable/venv 路径。当前 ROG 系统 Python 3.14.4 无 Torch，当前执行器默认 Python 3.12.16 无 Torch，另有 Python 3.13.5。它们不能仅凭 seed 或版本近似替代原 hidden 身份门。

原任务使用的现有 `hepta-compute` 入口仍可运行。当前只读探测显示三个 Colab 已配置候选就绪、均无 active runtime；三个 Kaggle 候选因 HTTP_ERROR 未就绪。探测时没有 plan、allocate 或训练。后续优先使用匹配私有源码和本任务自有权重的既有 private profile，不能把 corpus 公有等同于整个包公有。

原 hard900 是完整实验上界，不要求耗满。若既有 provider 额外施加 600 秒终止，则在更紧界限内运行同一个完整四 seed 实验；若终止就保留失败/partial，不拆 seed、不挑选、不改变数学配置、不绕过 provider policy。完整执行器与监督计划将在任何新 quadratic 分数前另行冻结。

本阶段 **0 forward、0 fit、0 新文本指标**。原来 17 个缺失文件已恢复；表示学习优势和二次验证收益仍未建立。
