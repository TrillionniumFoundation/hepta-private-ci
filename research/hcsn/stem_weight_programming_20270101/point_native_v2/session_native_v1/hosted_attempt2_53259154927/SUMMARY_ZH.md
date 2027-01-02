# 原生 Session 第二次托管工作流：首次实际资格执行通过

## 执行身份

- Run：`53259154927`；run_attempt：`1`；job：`164933933224`。
- 实际 HEAD：`0583697510166c60384088d26f08fd06e7ba1144`。
- 实际 tree：`8e9ed149b3001fa04ea6270328fcad0f9cde0064`。
- 第二次托管工作流由两行环境探针修复后的正常 PR synchronize 触发；没有手动 rerun。
- 上次托管 run `53257942084` 在环境探针失败，0 案例启动；其原件独立保留。
- 此次是冻结十一案例在托管环境中的首次实际执行；与此前本地环境失败也分开记账。

## 实际结果与调用

原始 `qualification/RESULT.json`、外层 `RUN_RESULT.json`、完整 unittest stderr 相符：
11 项通过，0 failures、0 errors、0 skips；唯一冷资格子进程 exit 0。
Program 调用 28 次；point transport 15 次，其中真实原生返回 13 次、故障注入返回 2 次。
18 条原 trace 包含 6 次成功 proposal 的 12 次坐标返回，以及负例中的 1 次真实第一轴返回。
两次注入分别覆盖第二轴拒绝和非零 ABI 高字拒绝，不将其计为真实原生执行。
程序与连续点坐标在原 Session 中接续；结果明确记录 `workflow_integration=false`。
本次没有运行 Workflow、多 stage 组织、设备或应用，也不宣称 foundation 全部 HIA 原生。

## 输入、准入与原件核对

物化沿用原两套 integer 包与已通过 point image，没有新编译。
23 个执行输入记录与独立冻结 SOURCE_LOCK 全等；22 个 point 证据记录与 ROOT_ADMISSION 全等。
SOURCE_LOCK SHA-256：`aa47fc2d14e3ab1cb65c7a52a10714bdcca96c23c617c85f8742d7a5c2104a00`。
ROOT_ADMISSION SHA-256：`1018174b19b2067314ef2da28cab594584bc31669c33a7004b5d0546cf8f945d`。
INPUTS、POINT、AUTHORITY 三组 BEFORE/AFTER 均逐字节相同；原 ARTIFACTS 的 12 项全部验证。
NumPy 为 2.3.5，Python 为 3.12.3，Linux x86-64。
环境探针实际记录 fcntl.__file__ 缺失（null），六个封印常量全部存在；封印实现没有修改。
外层用时 298821860 ns，冷资格进程 265628613 ns，内部十一例计时约 0.051204 s。
这些是单次运行时间，不是吞吐、跨平台或优于其它架构的性能结论。

## 保存方式与范围

`native-session-53259154927-1.zip` 是下载原 ZIP：30465 B，SHA-256
`246f379d15863f1126279a63a6d86b93beafec3e5a76da9386c244e489d8a378`。
15 个 ZIP 成员完整保留；其中 14 个结果/回执另按原字节放在 `original/` 便于审查。
依赖安装报告只在原 ZIP 内保留。原 run/jobs/artifact API 文本与完整日志另存确定性 GITHUB_RECORDS.tar.gz。
原日志也单独保存在 job.log；Node 弃用警告原样保留，无重建或删改 stderr。
READBACK_REVIEW.json 记录的是事后只读归档核验，不是新的独立数值资格。
本次收件、哈希、JSON 与 trace 核验没有执行模型、native 或应用，也没有自动重试。
