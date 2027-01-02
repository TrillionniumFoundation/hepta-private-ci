# Natural46 依赖恢复：定位原件与独立安装合同

本目录汇集原 Natural46 的历史授权链、一次新的只读依赖预检、后续只读 bootstrap 的 UNKNOWN 记录，以及 ROOT 已接受的独立环境恢复合同。

## 已观察到的边界

新只读预检的权威结果是 failed/1，stdout 完整持久。它核对了原 65 件来源和私有输入 / 负授权身份；10 个被绑定的旧依赖文件报告 ENOENT，因此没有创建版本导入子进程、安装环境或执行 Natural46。完整原件和安全状态投影分别保留，原始私有控制记录留在 Library。

旧正 AUTH 安装 UNKNOWN 仅涉及 O_EXCL 创建授权文件。后续明确安装并读回的负科学 AUTH 保持原样；旧调用不能覆盖该文件。其历史 UNKNOWN 保留，未被本次本地目录缺失解释为零效果。

后续只读 bootstrap 请求返回接口错误且没有 job ID，记录为 METADATA_LAUNCH_UNKNOWN_NO_JOB_ID；该源没有写入、子进程或模型入口。其原调用和错误保存在 `bootstrap_unknown_v1`，没有重提。

## 恢复合同

合同冻结 NumPy 2.3.5、SciPy 1.17.0、Torch 2.9.1+cpu 与必要依赖共 12 个分发，使用新的任务独占环境和官方来源、固定容量 / 时间门及完整保留要求。ROOT 合同接受是 `feb3ee12c80e35066028b07c9f955c11ffdde261`。本目录的合同及只读观察不构成安装结果；安装实现、当次权威结果及后续 Natural46 科学授权各有独立版本和原件。

原 Natural46 46 件科学源码、固定 pool、checkpoint、两 fit / 526 特征计划均保持原身份。自然模型科学全路由次数仍为 0，后续须经新具体 RUN 和正科学 AUTH。
