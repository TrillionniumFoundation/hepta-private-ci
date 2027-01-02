# 共享静态漂移 V1：源码布局与复现入口

本目录保存固定 V1 的原始 Colab 结果和科学源。受测对象为 17 份固定输入；源归档还包含原冻结表，共 18 个文件。源码前后归档字节完全相同，SHA256 为 `abb18601bc9f6a8dc4fa86f68e056be75ed08f7a480f58695a0bdfd0ecc11483`。

## 三种材料的用途

| 材料 | 用途 |
| --- | --- |
| `FROZEN_SOURCE_INPUT.zip` | 完整可执行源快照，保留所有受测依赖及目录关系 |
| `RUN_FROZEN_V1.py` | 原 Colab 包装，包含同一源快照、版本检查、受控子进程和原件收集逻辑 |
| `source_view/partial_observation/` | 五份新增源／协议／冻结表的逐文件审阅副本；执行入口使用完整归档中的原布局 |

源归档的任务根包含 `partial_observation/`、`implementation/` 和唯一的 `count_potential.py`。`partial_observation/qualify_static_drift.py` 是科学程序入口。它从相邻 `implementation/` 读取固定数值依赖；冻结表中的 `../implementation/../count_potential.py` 解析到任务根的原文件。全部 18 个归档成员是预先列举的规范相对路径，无绝对路径、父目录成员或重复解析目标。

将归档提取到新的空目录即可保持这个关系。科学程序接受 `--output` 指定一个尚不存在的结果目录；它在导入候选前核 17 源身份，并要求 mpmath 1.3.0。原云执行还通过包装保留 CPU／地址空间／单文件大小和墙钟限制。后续复现会有新的运行身份，不能覆盖这里的原结果或当作新增独立任务样本。

仓库已有有界风险、梯度和常值优化源保持原位置及原字节。本次不在活动源码目录再复制整套旧算子，也没有为改变目录位置而改写受测导入。完整冻结依赖保存在源归档内，新增文本在 `source_view` 供审阅；生产接口接线须另行验收。

[原运行报告](RESULT_ZH.md)、[科学摘要](SUMMARY.json)、[保存记录独立核验](READBACK_VERIFICATION.json)与[原资源终态](PUBLIC_RESOURCE_CLOSURE.json)分别说明有限资格、数值参考边界和实际资源回收。两个预先声明的 `[0,1]` 数值未决结果保留。
