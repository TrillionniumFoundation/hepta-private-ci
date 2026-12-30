# 程序执行和故障记录

主协议与执行代码首次正式运行前锁定，LOCK.json 的 SHA-256 为 `1e448cab7f85dfb79f52e6abf0412f1b38da174df4d8667faa3b8172685b54e5`。补充权限与恢复试验在单独的 RECOVERY_LOCK.json 中预锁，SHA-256 为 `1cc74c249ac50c5237f189c2143d6009845e44543c811eb2f883c2816d540785`。补充项沿用主试验的一条成功记录，单独开库并重编号，无新手机样本。

## 环境

读取相邻 action_mobile_state 及其前置 action_mobile_read、action_semantic_v2、action_history、action_native 的代码、依赖清单和已固定表格样本。本机 LibreOffice 的公开构建标识为 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`。需要 Linux、JDK 21 含编译模块、Python 3.12、SQLite（本机 3.55.0）、本机原生 HIA 的既有 75 件依赖与对应 Python 环境，以及可由 soffice 调起的 LibreOffice Calc 和可用的 unshare -Urn。GUI 现场只在 Robolectric 下的私有 Android 控件中，Calc 在无头进程运行。Calc 的网络与用户命名空间隔离须成功，不允许降级到现有桌面会话。原生成程序设置临时 HOME 与 profile，不启动可见窗口、宏或外部链接。

测试时使用相邻 action_mobile_read/.scratch/lib 中预先验证的 34 个 Java 依赖，未重新下载。全新环境可先运行前述目录的 fetch.py，它只取得 SOURCES.json 所列的公共依赖。代码不修改同级模块。以下命令在本目录执行，临时目录用于接收单次输出。为减少资源争用，应逐一运行各次 JVM 与 Calc 作业。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
work=$(mktemp -d)
jars="$work/jars"
python3 -B ../action_mobile_read/fetch.py "$jars"
python3 -B freeze.py
python3 -B flow.py "$jars" ../../deps >"$work/first.json"
python3 -B flow.py "$jars" ../../deps >"$work/second.json"
python3 -B repeat.py "$work/first.json" "$work/second.json" | cmp - SEALS.json
cmp "$work/first.json" RESULTS.json
python3 -B recovery.py | cmp - RECOVERY.json
python3 -B check.py
~~~

repeat.py 验证两件不同文件及完整回放记录逐字节一致，不能凭此判断文件的产生过程。主运行结果包含全部轨迹的摘要和首项样例，没有原始数据库、文档或应用配置。check.py 只复核封存数据和统计，不能替代前述两次真实回放。

## 未完成的尝试

1. 预试由 xlsxwriter 3.3.5 写出 B2−A2 公式，两个输入为 49、120。单独运行 Calc 对 XLSX 的 CSV 导出读回了设置的缓存 −321 与默认缓存 0，而非 71。这个导入路径不能证明公式真的重算。可选命令 `python3 -B cache_probe.py` 仅复查该失败，依赖 xlsxwriter。随后在同等隔离条件下试用 ODS，对无数值缓存、无类型缓存和错误数值缓存三个版本都读回 71。正式程序只用数值类型且无数值缓存的 ODS。
2. 首次主程序走到 869 条草稿时，Calc 转换返回非零，主程序立即失败，未生成完整收件结果。相近时间独立的 XLSX 复验探针也返回了退出码 137。首次主程序只留有非零检查，无法确认该次的具体退出码或原因。程序未依据半批输出计分，后续改为错开资源密集步骤，原锁不变。
