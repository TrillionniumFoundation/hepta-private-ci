# Hepta WSP：2026-12-26 新增研究

本目录与前一轮 `wsp_continuation_20261225_3b67` 分开，记录新增实验和实际成本。

## 本批已完成

- Pocket4 当前 Laya checkpoint 的版本绑定读取、完整文件哈希核对、170 个张量元数据、2,379 个适配器参数数值检查，以及三个实际编辑层的低秩几何诊断。训练调度快照为 RUNNING=0 / ADMITTED=0；候选创建字段为 2026-11-04。
- WSP4VLA 官方固定 commit 的20次机制实验，包含配对错误、软保护冲突、联合求解和正交变换消融。官方源码未复制入本目录。
- E6/Adam/原生HIA后续结果将按独立冻结协议与实际回执补入。本批不提前声称新世界收益通过或生产晋级。

## 文件

- [当前checkpoint去敏诊断](CHECKPOINT_AUDIT.public.json)
- [有界只读 safetensors 检查器](inspect_laya_readonly.py)
- [最新方法与原版solver实验](official_solver/NEW_MECHANISM_AUDIT.zh.md)
- [官方solver冻结协议](official_solver/wsp4vla_solver_protocol.md)
- [全部20次结果](official_solver/wsp4vla_solver_result.json)

检查器只读指定文件，仅读取头部及选定小张量；除非显式传 `--hash-base`，不会重新扫描643MB基座。其 cumulative-base geometry 与训练器的 parent-relative budget 是不同对象。单次F32合并矩阵也不等价于已部署两阶段adapter forward。检查器不推断交易收益、不写参数。

官方solver复现脚本要求调用者准备指定commit源码并通过清单校验。公开结果仅移除了绝对执行路径；完整原结果 SHA256 为 `0d2eb6bbd55a9c9a8c889be5b3cb1ecdecbd2bfe467e5c9826dbdccc5d42184c`。核心新论文是2026年预印本，各项来源标明日期及复现范围。
