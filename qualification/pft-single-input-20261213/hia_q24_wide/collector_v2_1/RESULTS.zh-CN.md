# v2.1 单项补充回归

预先冻结三份新文件后，只执行一次目录创建故障回归。使用同一个 ENOSPC 注入时序比较保留的 v2 与 v2.1：v2 抛出 OSError 后仍允许生成 all_expected_outcomes=true 的空 campaign；v2.1 设置 storage_failed、抛出 EvidenceStorageError，并拒绝 finish。固定源码前后哈希一致。

真实子进程启动数、HIA 原生镜像加载数、模型调用数均为 0。v2 的五个原始子进程回归和旧 HIA 的全部数值结果没有重跑。此结果只修复和验证 case.mkdir 这一具体遗漏，不将其他未执行的存储时序写成通过。原始对照的错误成功汇总也保存在本次新回归目录中，用于说明缺口。
