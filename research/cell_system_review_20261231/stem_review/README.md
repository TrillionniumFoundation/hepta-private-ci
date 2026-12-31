# 已公布 Stem 恢复材料的只读复核

`recheck_saved_stem_recovery.py` 为实际审查使用的原始标准库程序，SHA256 `db113e7374e0c41c92de4d95f83d11fb27c6924c0b27d67575f73454bca18391`。本目录不重复存放已经在仓库发布的 137 份输入文件。

## 固定输入布局

将本目录复制到独立工作目录。依据 `FIXED_INPUT_MANIFEST.json` 的固定提交与每条路径，把 35 份原始字节放到 `inputs/<path>`；依据 `HISTORICAL_SOURCE_MANIFEST.json`，把指定历史提交的 102 份字节放到 `historical_source/<path>`。不要使用当前 main 替代固定提交，不将 gzip 解压内容替代其原压缩文件。程序再次核验 Git blob、SHA256 与相应大小，再读取保存记录。两个原地空 import marker 的缺失记录在 `HISTORICAL_IMPORT_MARKER_ABSENCE.json`；无需为了本次只读复核创建或导入它们。

运行 `python3 recheck_saved_stem_recovery.py`。程序只使用标准库，读取 JSON、gzip 和 NPZ 的已保存字节，输出到工作目录中的 `research/cell_system_review_20261231/STEM_RECOVERY_PUBLISHED_RECHECK.json`。实际已发布结果位于本目录的上一级；完整历史交付清单保留在 `REVIEW_DELIVERY_MANIFEST.json`，其中的相对路径描述当时工作目录布局。

## 核验对象

实际原审查完成 38 项保存记录检查：1,536 条轨迹、768 对镜像样本、102 个 actor×family 汇总、两组实际 F32 模型、12 字参数编辑和声明数值门。数值恢复的两个任务保持门仍然失败；核验通过意味着保存材料一致，不能改写原任务结论。

程序不导入项目科学模块，不执行 forward、训练、HIA 或 provider。native 的 95 次调用继续引用固定原公开摘要，原 image/call logs 未在该公开目录获得。独立发现的 semantic 展示上界差异单独保留，按精确端点重算仍低于原预算。完整解释见 [STEM_RECOVERY_PUBLISHED_RECHECK_ZH.md](../STEM_RECOVERY_PUBLISHED_RECHECK_ZH.md)。
