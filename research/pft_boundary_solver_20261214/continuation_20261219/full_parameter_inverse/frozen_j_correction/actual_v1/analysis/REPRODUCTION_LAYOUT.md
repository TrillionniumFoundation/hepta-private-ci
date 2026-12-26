# 原始分析脚本与工作区布局

这里发布的核验和绘图脚本保留实际执行版本原字节，没有为 Git 目录重新改写科学输入、固定 SHA 或相对路径。发布时没有重跑模型、测试或图表。原目录中的绝对路径属于执行来源记录，不表示读者当前机器必须使用相同账户或主机。

## 数据和源码依赖

- 固定 J 的 95 成员 ZIP，解压到新工作区 `audit/frozen_j_actual/`。
- 归因的 46 成员 ZIP，解压到 `audit/attribution_complete_actual/`。
- 两实验的 main/outer 原字节放在该工作区 `audit/`；保持本页目录树中所用文件名。
- 固定 J manifest 使用 `FROZEN_J_COMPLETE_JSON_EVIDENCE_MANIFEST_RECOVERED.json`；归因 manifest 使用 `FORWARD_ROUNDING_ATTRIBUTION_JSON_EVIDENCE_MANIFEST.json`。
- 原始全参数结果 `FULL_PARAMETER_INVERSE_RESULT.json` 是两类后处理的固定祖先输入，SHA `ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d`。发布索引另保存该原文至共享 `analysis/publication_inputs/`。
- 独立归因核验还要求工作区 `repo/` 中存在固定执行源码闭包，并将两份固定安装版 Transformers 原文放到 `audit/promoted_forward_source/`。这两份原文也在共享 `analysis/publication_inputs/`；它们只供摘要核对，核验脚本不执行它们。

固定源码 commit 为 `556109ee0ffad69aa42214c09d06145ba5b1dcc8`，归因 SOURCE_FREEZE 为 `ff49f83180df7f8d60365b931f8511558c31ff90ed8ca322f64df71fce67fe2c`。脚本逐一校验清单内 24 个源文件及两份安装版源副本。

## 后处理入口

把 `review_attribution_actual.py` 放在新工作区 `audit/` 下，它以自身位置定位该工作区；随后指定新输出文件与归档目录。其余脚本接受 `--audit` 或 `--audit-dir` 指定同一输入集合。完整归因核验使用 NumPy，固定 J 补充核验只用标准库，绘图另用 Matplotlib。这些是后处理依赖，不授予模型运行资格。

```bash
python -B audit/review_attribution_actual.py --archive-directory audit/attribution_complete_actual --output audit/new_attribution_review.json
python -B verify_frozen_j_json_addendum.py --audit /path/to/workspace/audit --output /path/to/new_addendum.json
python -B plot_frozen_j_trajectories.py --audit-dir /path/to/workspace/audit --out-dir /path/to/new_figure_directory
python -B make_attribution_figure.py --audit /path/to/workspace/audit --output /path/to/new_figure_directory
```

固定 J 补充核验还按原布局读取 `deliverables/Hepta_PFT_Frozen_J_Complete_JSON_Evidence_20261219.zip`，应在新工作区同位置放置对应固定 ZIP。选择不存在的新输出，保留既有报告及图像；不要把后处理重算当作新的科学执行。

这份说明没有重新执行上述命令，也没有把未归档的 NPZ、原始 J 或参数数组列为已发布。95 和 46 成员归档分别排除 38 和 16 个原观察 NPZ。涉及完整 logits 和实时 tensor 词值的运行记录仍以其原始回执及限定为准。
