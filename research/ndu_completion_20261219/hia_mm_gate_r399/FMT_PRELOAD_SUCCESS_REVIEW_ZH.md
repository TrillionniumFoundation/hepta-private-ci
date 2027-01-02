# 原始 just fmt 完整验证闭合

## 已完成的原始运行

- GitHub run: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53259815409
- Job 164936019669；attempt 1；workflow commit 30253b3c1ef0fafb1ccc0c902c23418edbe32920。
- 原命令 `just fmt` 进入一次，返回 0；owner 8.369702247 秒。
- 固定范围仍是 a70bfbcf835f1d94d5bf6cd5845e4a5d57b28aa8 到 7acd12eb1fb6bf79006c82d32e7ab67665e915f4 的八文件变更。
- 完整 26829 个 tracked paths；staged patch 1859086 B；前后身份、控制文件、索引、原始 diff 完全一致。
- 原规则对此冻结范围的 formatter groups 为空。没有全仓或后续提交的格式化通过声明。

## 修复及原失败保留

此前 run 53255084297 的 `just fmt` 已返回 0，但事后 `git diff` 返回 128，原 stderr 是无法创建 threaded lstat。
新源码仅在 Git 进程配置中添加 `core.preloadIndex=false`；保留完整索引/差异检查及原资源预算。
新运行的全部 27 个原始命令完成，只有“未设置 sparse config”的查询按原合同返回 1，其余返回 0。原失败未改写为成功。

## 完整归档与独立核对

原 ZIP：5592933 B，SHA256 b858f5476f312220fb1cff0e1db84d26bcd6360224cb745aab7335010b407e87。
121 个唯一成员，解压原文 28898047 B；完整 ZIP 已保存于 Library：
https://chatgpt.com/library?file_id=libfile_fde3_f-02a980e2f74881918cd541de29e18929_8da960a3c0b48191a74898256d846263&account_id=personal

随附 packet 完整保存原 census、原 job log、独立 saved-join 结果、reader 第一版错误及修正、reader 第二版源码、所有 Library 身份。
独立 reader 仅读取已保存字节，217 项核对通过：27 个命令的 intent/result/双流、完整前后 diff、reviewed owner、源码和终端日志均接合。没有重跑 formatter、模型或候选。
第一版 reader 错将执行前 returncode=null 与完成后的0比较，原失败 9d976a 保留；第二版分别检查执行前状态与 argv/cwd/label，bdc8a8 exit0。
同一个原始 CI 结果支持上述两次读档；两次读档不是两次格式化实验。
