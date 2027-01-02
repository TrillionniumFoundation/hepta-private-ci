# 035 框架窗口身份解析修复

修复 034 Notes N1 在业务创建前的实际启动故障。仅窗口行解析额外承认 `UID=1000 / package=android / showUser=0 / display=0` 的已观察框架身份；通用 `pkg()`、目标 app 许可、owner 许可、物理屏幕输入和跨用户/跨屏幕许可均未扩展。

## 验证

原 034 class 对 N1 创建前及失败 capture 的两份真实快照，都精确返回 `RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE`。候选通过两份完整快照解析及完整 public WM observation，保留框架窗口的原始 UID、显示、任务和标题。之后的新鲜快照本身已无瞬态框架窗口，原版与候选都通过且 observation identity 完全一致。

候选回放共 21 项检查，其中 17 项异常身份按预期拒绝，包括错误 UID、其他单段包名、跨用户/跨屏幕、重复或缺失 UID 行、非规范数字，以及把框架包误用成 target/owner。六个 inner class 与 034 字节完全相同；只修改外层解析 class。详细输入 SHA、编译命令、class 对比和原始输出见 `evidence/HOST-RESULT.json`。

这是启动解析修复的 HOST 证据。手机端候选仍需合并本次 HCSN 未初始化失败的回收分支、签名安装和真实业务验证。此修改不改变模型权重、JNI、计算后端，也没有产生训练结果或通用 RSI 能力结论。
