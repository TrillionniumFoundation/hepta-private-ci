# 两次授权 CPU 执行及完整回收

日期按 America/New_York：2026-12-19。本增量没有安装依赖、修改 router 或权限、释放既有 Colab runtime，也没有启动模型训练。共执行两次明确授权的科学工作；未自动重试。

## 执行与来源

| 工作 | Host / job | 固定提交 | 实际结果 |
|---|---|---|---|
| 完整 episode 校准 | rog / 1a290c10c1c-774e-a29f | ec995054fcc3cdcdcc688d0960f32468be135769 | 程序 complete、exit 0；保留严格单线程执行偏差 |
| Actor V1 独立复核 | desktop / 1a290c0e2b0-774e-a29c | 3514fefbcb70a39af19fe09799ebb30636a2cd86 | PASS、exit 0 |

每项均使用唯一工作目录、git init、针对固定提交的 depth=1/blob:none fetch，并只 checkout 指定文件。校准为 4 件源码/理论/协议加 5 件既有输入，actor 为原 6 件。准备过程逐字节核对 git show；校准程序又在采样前执行自己的冻结来源校验。回收后另行用本地 Git 对象核对全部结果所报告的源码及输入摘要。详细证据在 CPU_EXECUTION_READINESS.json、两个 SOURCE_PREPARATION 文件、EXECUTION_RECEIPTS.json 与 REMOTE_RESULT_VERIFICATION.json。

ROG 使用已有 /usr/bin/python3：Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3。desktop 使用已有 /usr/bin/python3：Python 3.12.3。两个实际科学进程均自行读取并确认 memory.max=2147483648、cpu.max=100000 100000；使用固定线程环境变量 1。校准外层硬超时 300 秒。Actor 原检查器的 cooperative wall gate 仍为 60 秒；外层 supervisor 为 75 秒，用于启动和最终结果写入，没有修改科学程序的门限。

## 校准实际结果

保留 128 个原有限研究 context、150 个预声明候选；累计 4,915,200 个完整 episode，512 次独立 LP 核对。记录到的置信界失准 0，已选组合真实质量违约 0。

| 每候选 episode | 通过校准的 context | 期望下界均值 | 对应人口期望均值 | 风险 CE 下界显示均值 |
|---:|---:|---:|---:|---:|
| 8192 | 7 / 128 | 0.27375234497181544 | 0.3081094455122339 | 0.22007788956583121 |
| 32768 | 8 / 128 | 0.33749617191773357 | 0.3538850236501778 | 0.26516684527511464 |

两行使用的合格 context 集合不同，均值差不能直接解释为相同对象上的收益提升。这是既有有限模型中的模拟校准；不声称媒体训练、新输入泛化、真实外部数据独立性或总体失准概率已获实验证明。

程序墙时 3.421360878 秒、CPU 3.413664423 秒；外层 launcher 墙时 3.717623734 秒，峰值进程 RSS 98,900 KiB。完整原始 JSON 为 905,352 字节，gzip 为 244,773 字节；已按原远端版本逐块回收并核验块摘要、完整压缩摘要与解压摘要。

**严格单原生线程要求没有满足。** 导入数值库后的准备探针为 1 线程，科学 launcher 开始为 1 线程，但结束为 16 线程。环境变量均为 1、单核 CPU quota 与 2 GiB cgroup 限制确实生效；这些不能代替原生线程数保证。原完整结果及资源回执均保留，不能把这次执行写成严格单线程合规通过，也没有修改原源码或立即重跑来掩盖该事实。后继如继续要求严格单线程，须把求解器线程配置纳入新的冻结执行协议并验证。

## Actor V1 实际结果

九个预声明边界通过；16,807 个固定人工权重输入全部核对原分配器与独立参考实现，观察最大 count=10；1,340 个根表、5,360 棵合成完整树通过。程序墙时 3.477073951 秒，CPU 3.468204550 秒；launcher 峰值 RSS 22,372 KiB，前后均观察到 1 线程。

新结果为 actor_realizability/RESULT_DESKTOP_V1.json。原本地 RESULT_V1.json 的 FAIL 记录未修改，SHA256 仍为 7d6edda222776f3f10fc1cc62fa7c5656c68d61e60ef86a211e0074315c32556。新通过是授权的独立远端复核，不把旧失败删除或重写。

该工作是有限合成核对，模型 forward、训练步数和当前真实节点审计仍为 0；定理的普遍性来自证明，有限枚举不替代连续域证明或实际 F32 节点证据。

## 回收摘要

| 文件 | SHA256 |
|---|---|
| episode_calibration/RESULTS.json.gz | d033fd886369f6c3a271d90cee53800891ca6df78e40f19d9ab61e5f12ee5562 |
| 上述解压原始 JSON | 3530f49307ceb2990fcce33bdd6c2780ca7be4d224a5ab433f1e5f400f2dfb3f |
| actor_realizability/RESULT_DESKTOP_V1.json | 4b15a4a883bd91cd0cd4afd183564395c62261ab1ca06a2cdb7fc388b3548384 |

该目录保留正常 host 入口、稳定 key、实际 argv、权威终态、原 stdout/stderr、资源回执及来源验证。Colab 现存 runtime 的工作负载不可观察 blocker 与 Kaggle HTTP_ERROR 没有在本轮被改写为成功。
