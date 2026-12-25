# 原生恢复观察：v4 OOM、资源选择与 main 快照

## v4 的基础设施终止已查明

固定源码 `b25aa6303de9c871d9fb9de797ed78251c08cede` 的原任务 `1a296fbbc92-d253-2596` 在 **2026-12-21 05:12:29 UTC** 被 systemd-oomd 终止。[JOURNAL_EXCERPT.jsonl](JOURNAL_EXCERPT.jsonl) 保留五条必要原文；[OOM_PROJECTION.json](OOM_PROJECTION.json) 绑定原unit／invocation、进程身份观察及资源数据。

直接日志记录8个unit内进程被杀、主进程 `status=9/KILL`、`result=oom-kill`。原因是上层用户slice内存压力 **77.74% > 50%**，持续 **超过20秒**并有reclaim活动。该unit运行539.184秒，CPU使用440.221347秒，内存峰值12,183,588,864 bytes（约11.35 GiB），swap峰值351,629,312 bytes。

05:20:18 UTC的同boot检查中，原supervisor和child均不存在，原unit可见cgroup成员为零。判断依赖精确journal及进程身份，并非仅凭unit消失。

## 原 unknown 历史保留

[ORIGINAL_RUNTIME_STATUS.json](ORIGINAL_RUNTIME_STATUS.json) 保留原接口回执：`finalizing`、`outcome=unknown`、`status_authoritative=false`、`terminal_publication_confirmed=false`。

supervisor正常流程在真实child退出、输出排空和fsync后才发布exit及witness。SIGKILL阻断该流程：现在已知基础设施终止原因，仍没有正常测试结束回执。不能据此补造测试退出码、完整输出或通过结果；已有日志也不能证明原任务从未执行。

只读观察helper `1a2970b1c84-d253-2633` 的exit0属于检查本身，不是原测试成绩。原请求没有重试，没有写status／exit文件或发送信号。已有工作负载工件的任务不适用仅接纳空白launch_unknown身份的退休流程。

## 后续全包 gate：ROG首选，desktop备用

五个Linux operator各完成一次有界元数据检查，均exit0且完整输出已核对。观察时间为 **2026-12-21 05:26–05:27 UTC**，见 [RESOURCE_SELECTION.json](RESOURCE_SELECTION.json)。检查没有运行编译、测试或模型，没有调用rustup shim、安装工具或修改系统策略。

| Host | 可用RAM | load 1m／CPU | Rust 1.96.0 | 选择 |
|---|---:|---:|---|---|
| ROG | 36.35 GiB | 0.96／32 | 实际版本读取通过 | 首选 |
| desktop | 41.88 GiB | 10.93／48 | 实际版本读取通过 | 备用 |
| ai395 | 11.51 GiB | 5.90／32 | 受限路径未找到完整安装 | 余量不足 |
| pocket4 | 10.97 GiB | 17.02／24 | 存在 | 余量不足，仍有swapin |
| x230 | 5.71 GiB | 0.20／4 | 存在 | 内存及磁盘不足 |

ROG的memory PSI avg10／60／300均为零，约一秒窗口内swapin/out未增长；home磁盘可用约279.72 GiB，just为1.58.0。保留原观测峰值后仍约25 GiB快照余量。受限的本任务路径集合未发现现成checkout／target，后继执行需新隔离目录及身份核对。

ROG和desktop的swap均接近用满。低当前压力不是资源预留，原峰值也不是未来全包构建的上界；实际启动前需复核容量。累计memory.events不能当作当前OOM。不得关闭oomd、修改保护阈值或终止其他任务来替代正常资源准备。

原v4已使用单build job和单test thread。后继四项精确unit gate可另行考虑`--lib`构建范围；它不能替代完整受影响package gate，本次未执行。后继gate须使用新的身份并保留真实终态。

## main移动的只读补审

最新审阅main固定为 `7e6060e2290d126527565933ba74a50836990ed0`，tree为 `42d3db53e861a474e8b88e3d5eefa117b302c5e2`。相对旧 `dd25ea192c1be82044066706d38d894f74865ee6` 仅4个既有测试文件修改，15行增加、1行删除，无新增／删除路径。逐文件身份及范围见 [MAIN_SNAPSHOT.json](MAIN_SNAPSHOT.json)。

三个native terminal capture测试用LocalSet运行原fixture，共享host改为spawn_local。已搜索确认该support文件只有这三个引用者，三者均新增LocalSet入口。生产src、Cargo／依赖、NDU、encoder、Cell和HIA均未改动，原NDU／main结构结论不因该差异改变。

原全树字节统计和旧CI观察仍属于dd25快照，不能标成新main的重新全量验收。本次未merge，也没有把研究分支发布等同于合并main或required checks通过。

## 原件身份与发布范围

[PRIVATE_SOURCE_MANIFESTS.json](PRIVATE_SOURCE_MANIFESTS.json) 绑定两份完整私有证据清单：

- supervisor定位：18文件、125,344 bytes；SHA256 `cc7c98bab84edc0de4ab73b097e9cf2a0f4f1d80eec1b367a72b90b8bf630626`。
- 五主机容量检查：36文件、158,501 bytes；SHA256 `bc46bb8f7962e7655c879abde4b0bd75527f471427249b86f66671ca64a9f3da`。

公开投影仅保留本任务必要字段，省略账号路径、SSH参数、launch nonce、机器标识及非任务metadata。原私有清单与失败历史未被修改，后继结果另行记录。
