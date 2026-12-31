# 保存状态复核的源包与阅读入口

完整运行输入在 `SAVED_AUDITOR_SOURCE.original.json` 的25个members中，以原文和原始bytes/SHA256保存。提取时逐件核对身份；`SOURCE_FREEZE.json`绑定五件运行源。`readable/`中的四件Python供逐行审阅，原BINDINGS、历史源与静态材料均保留在完整源包。不要把readable目录当成独立安装包运行。

本包保留运行前SOURCE_ONLY标记；实际执行另以ACTUAL报告和私有完整回执记录。源包未因运行成功而改写。控制程序只设定单进程资源上限，再exec一次保存审计入口。它不会启动原native/model或风险求解器。

原动态运行中的24项瞬时比较缺少双端保存，详细原因保留在UNREPLAYED_TEMPORAL材料中。新增跨路径关系不能替代这些瞬时证据。
