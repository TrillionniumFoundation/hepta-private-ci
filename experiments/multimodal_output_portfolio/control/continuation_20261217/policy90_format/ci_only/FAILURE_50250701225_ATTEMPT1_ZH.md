# Run 50250701225 attempt 1：格式检查前 Git 索引线程失败

## 实际失败证据

原事件 SHA 为 3fc00eec30838ddff415cb8ed4e1e8c99484f5ce，attempt 为 1。
完整 ZIP 为 83,959 B、42 成员，SHA-256 为
f97fd087699abc06489cd6331c687dab2f5d402a3d57614afc701f1041090820。
已逐个读取 ZIP 成员并与 extracted 原字节相等；完整 manifest 的 38 条 size/SHA/Git 身份均匹配。
manifest 的范围明确排除自身及后来写入的 workflow 三件元数据，不把 38 与 42 混为一数。
7 个命令回执与 execution_receipt.commands 一致；14 份 stdout/stderr 均核对各自原 size/SHA。

Git 版本为 2.56.1。此前 rev-parse、真实 base 祖先检查、rev-list、
16 份事件 tree 身份及完整 NUL diff 均成功；原 base 距离为 123。
NUL diff 完整包含 1,076 个路径，原 guard 报告 formatter-owned 路径为 0。
失败发生于命令 06：
git status --porcelain=v1 --untracked-files=all
它返回 exit 128；原 stderr 为：
fatal: unable to create threaded lstat: Resource temporarily unavailable

该命令未超时，group_absent=true，日志完整；父 receipt passed=false。
actual_just_fmt_invoked=false，因此这不是 formatter 已运行后的格式失败。
原实际限制包含单 CPU affinity、RLIMIT_AS 268435456 B、CPU soft/hard 20/21 秒。
现有日志证明线程创建失败，没有单独判定底层究竟是哪一种系统线程资源耗尽；
不能把 RLIMIT_AS 的存在写成已经证明的唯一原因。

## 官方配置依据与最小修复

Git 官方 git-config 文档分别说明：
core.preloadIndex 控制索引与工作树比较的并行预加载；
index.threads=1 关闭索引加载的多线程；
GIT_CONFIG_COUNT 与零起始 KEY_n/VALUE_n 将这些值加入进程运行时配置，
优先于配置文件，仍可被显式 git -c 覆盖。
来源：https://git-scm.com/docs/git-config ，对应三节 core.preloadIndex、
index.threads、ENVIRONMENT（本次读取的文档版本为 2.56.1）。

helper 仅把下面固定配置加入原 supervised-command environment：
GIT_CONFIG_COUNT=2
GIT_CONFIG_KEY_0=core.preloadIndex
GIT_CONFIG_VALUE_0=false
GIT_CONFIG_KEY_1=index.threads
GIT_CONFIG_VALUE_1=1

原 inherited Git override 检查仍在赋值之前，未被移除或放宽。
原 run_phase 把同一 env 传给每个命令；实际 just fmt 也经相同 command()。
原 justfile 调用 scripts/just-shell.py；Linux 分支通过 os.execvp 保留环境；
format.py 的 Git subprocess 没有替换 env，也没有以 -c 覆盖上述两键。
因此配置覆盖直接 Git 和真实 formatter 内部 Git，而不只作用于第一次 status。
helper 同时将两键值记录到 execution receipt，便于后续核对实际源和声明。
这只关闭两处索引并行；不声称 Git 所有其他功能都不可能创建线程。

## 未改变的验收条件

256 MiB 地址空间、单核、CPU20/21、command60、phase116、cleanup2、whole120 均保留。
原 base、depth128、真实 event SHA、完整 NUL diff 与 ownership guard 均保留。
原 8 code pins、5 formatter pins 和未改 workflow 保留，只更新 helper 的工程身份针。
status 前后检查、真实 just fmt 命令、最后 diff/status clean 和原字节复核均保留。
没有更改全局、用户或仓库 Git 配置文件，没有改凭据、路由、source 文件或旧结果。
原失败目录 results_50250701225_attempt1/ 没有被本修复写入。

## 当前状态

这里只准备了最小源修订、contract 身份更新及静态传播说明。
没有执行测试、helper、真实 fmt、模型或训练；没有 H 调用或 Git 写入。
旧 run 继续记 failure；旧 desktop fmt job 的 unknown 历史也未改变。
ROOT 将发布新的源事件并执行一次独立实际 gate；本修订尚无通过结论。
