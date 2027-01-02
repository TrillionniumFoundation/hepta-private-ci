# 034 Notes N1 原始失败

2027-01-02，已安装 568766034 的 razr 在原后台控制页仅点击一次开始。任务 `172b8cd90b3f45079a4ee307a19b426f` 在创建业务虚拟屏幕之前退出。原 RESULT 保持 `goal_verified=false`、`cleanup_known=false`，模型轮次、动作尝试、路由请求均为 0。

## 原因与实际影响

broker 原始完整输出记录 `RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE`，阶段 `NOT_STARTED`，操作 `broker_main`。当时真实 WindowManager 快照包含 UID 1000、showUser 0、display 0、包名 `android` 的框架 ResolverActivity 窗口。旧通用包名形状要求至少一个点号，窗口解析因此拒绝了合法框架身份。

`LEASED-HTP-CLEANUP.json` 明确记录 `initialization_attempted=false`、`ready_observed=false`、`hia316_loaded=false`、runtime binding 为空；因此这次任务没有启动 NPU 推理。模型清理 tuple 已知并不等于整个业务资源清理完成。当前任务的原失败、未完成回收和未验证业务目标分别保留，不能用旧任务的成功回执替代。

## 原件与读取范围

六份较小原件按原始 UTF-8 字节保存，另有完整只读采集结果及其源程序。采集期间执行 19 次只读 Phone 命令，没有写文件、启动组件或输入事件，安装 APK、UID 与 boot 前后相同。原 active journal 的 SHA 和文件存在性在采集结果中记录；不存在的 task-owner、final-journal、CREATE-FAILURE 与 routing 文件也保持缺失事实。完整 broker-output-stream 与 broker-output 同 SHA，仓内保存一份。

诊断程序 r1、r2 因 Android 属性读取权限及子进程描述符继承分别中止；最终 r3 使用已打开文件的标准输入描述符读取并核验前后文件身份。此前失败原件仍在 HOST 保留。本目录里的采集 `passed` 仅指只读采集完整，绝不表示业务成功或资源已回收。

## 接续修复

035 的窗口修复在相邻目录 `../../035/framework-window-identity/`。目前仅完成 HOST 实际快照回放；同任务恢复、签名安装、手机端再次业务验收独立推进。旧业务 owner 已过期，不续期、不重复点击开始，不通过删除 journal 改成成功。
