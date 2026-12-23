# 递归偏好合同：一次小资格的保全控制

本目录只准备一个独立子进程，执行已冻结候选的 11 组、11 个预定拒绝观察；不增加数学样本、外层故障测试套件或模型实验。源级检查时没有导入或执行候选。

## 1. 复用与改动

过程清理由已实际通过的 constrained LP once-control ba6e9364 显式移植：一次 Popen、一次初始 wait、至多一次 SIGKILL 和一次共享 10 秒预算的 cleanup wait。settle_child/process_group_alive 函数保持原字节。只更换本任务 schema 和子进程时限 90→20 秒。成功路径也必须确认 leader 已退出且原 process group 不存在。

完整归档沿用同一 inventory/archive_all 逻辑：所有原始字节先完整列举，create-only ZIP，close 后显式 fsync，CRC、每个成员 SHA、全部原目录回读和最终重新枚举。原 LP 数值资格没有重新运行；它也不能代替本次未来原生进程的真实状态。

新接线只有四源清单加 manifest，共五个科学源字节 44,325 bytes；19 个完整 child 原件的 namespace；11 组 case 名、10 个非法输入与一次共同分母拒绝的原 trace；本任务较小容量。outer completion 不重新调用 classify，不执行 CE、LP、HIA、RNG 或 neural 函数。即使所有原记录字段通过，仍须保留原 native exit/status/stdout/stderr，不能仅根据 JSON 宣称进程真实成功。

完整旧源、移植 diff 和源码身份在独立 review 目录，不放入运行目录，避免污染 exact namespace。当前不进行额外外控资格套件；根审、peer 审与实际一次小资格负责准入。

## 2. 固定预算和首次原件

原生任务 60 秒、256 MiB、100% 一个 CPU 配额。child 最多 20 秒；异常清理总预算最多 10 秒。staging、全部来源读取、完整归档、终态写入也计入 native 60 秒，不宣称任何故障产物必能在余时完整封包。超过时限或资源，保留原 job 与原目录，不使用新 key 自动重试。

成功 child 固定 19 文件：

- 五份 source_ 前缀完整来源副本。
- SOURCE_BEFORE.json 与 SOURCE_AFTER.json。
- CASE_00.json 至 CASE_10.json。
- QUALIFICATION.json。

成功 outer 的 ZIP 包含 48 个原文件；ZIP 自身和 CONTROL_TERMINAL.json 在包外。前者以完整 SHA/CRC/成员门绑定，后者还必须与原 native exit0 和无 FINALIZATION_FAILURE.private.json 共同解释。若后置 receipt/fsync 失败，实际退出非零，原有部分文件不会被删除或标成成功。

保全上限是 child 4 MiB/32 文件、outer 全原件 16 MiB/128 文件；不截断或挑选字段凑容量。固定正例预期远小于上限，但任意异常文本和物理写失败不受成功容量证明保证。突破上限即失败，已有前缀保留。

若 child/process group 仍存活或无法确定，外控不能读取可能继续变化的输出并声称完整归档，必须 HOLD。若终止已确认但某项来源发生改变，仍保留变化原件、失败 trace 和可封存的完整失败原件，最终 passed=false。来源后核失败不会复用先前成功字段。

## 3. 运行前必须绑定的身份

候选 manifest 固定为8067c40a1bf180d9a1403c0ca4fd13e7be21441e3d902416d508d680b98e1d3b。调用时额外传入外控 manifest SHA 与真实的公开 preexecution commit，后者为候选源码的公开锚；外控另外由完整 manifest 和根审/发布回执绑定，不编造尚未发布的 commit。

输出是一个新的 canonical 0700 私有目录，源与输出互不包含、拒绝 symlink。outer 将已核的五来源复制到隔离 stage；child bootstrap 在任何候选导入前再核完整五文件清单，使用 -I -B 且禁止 -O。原目录、stage 和控制器均保留 before/after 字节及 inode 观察，不把 atime 当作不变量。

这次资格支持的结论仅是固定新 profile 的类型/时钟分类、仿射区间手算、符号反例恒等式和精确整数表前提。没有执行新递归效用后端，没有证明实际模型已经实现 recursive NDU，没有替换旧 terminal CE 接受门。
