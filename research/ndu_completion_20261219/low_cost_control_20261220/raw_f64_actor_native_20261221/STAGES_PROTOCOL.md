# Raw96：E 组逐目标真实退出与固定串行计划

本组只写 source／AST／身份，不 import 本候选、Owner、不生成 fixture/Core，不编译、加载或调用 native。依赖已封存 A/B/C2/D；F 最外层、Git blob 发布验证、完整 source freeze、ROG 迁移及唯一实际资格仍为后继门。不得把本源的成功分支当作已实际成功。

## 固定次序与三层回执

driver 按 `target_ids()` 固定六个 diagnostic（confidence/state/blind，各 s20/s24），再 raw/pre × 1103/2207/3301 × 三 arm 的十八 actor。每个 target 顺序 build→worker，前一整个 target 成功才进入下一个，共 48 个 fresh owned-stage；构建 API 总数48，不新增旧 scalar 或十八 actor 重测。

每个 stage 是独立 Python 进程，封存目录 `qualification/stages/<role>_<target>/`，其中 `inner/` 存科学原件，child stdout/stderr 与事件日志在 stage 内。外部 driver 的 wrapper stdout/stderr 在 `qualification/logs/`；真正 `Popen.wait()` 返回后，driver 才创建 `qualification/completions/<role>_<target>.json`。caller 回执不会在已封存 stage 内追加文件。

stage 复用原字节固定的 Owner：fresh one-thread/default SIGCHLD、初始 ECHILD、Linux/glibc/subreaper门，创建自己的 child session，等待该实际 Popen leader。无论正常还是失败，先在有未回收 leader 身份与同 PID namespace 的条件下只清理自身 group，再真实 reap，再 drain 到 ECHILD。任一失败、timeout、额外 adopted terminal 或未完成清理均整体失败。没有推断或信号其它任务 PID；既有 Owner 的能力边界保留，不保证所有逃离 group 的后代都被终止。

只有 stage child exit0、最后 ECHILD/observed=[]、前后身份与 inner 完整成员／result／manifest都相符，stage 才写 passed。driver 还要求这个 stage 进程真实 exit0、对应完整命令、target/profile、source freeze和原始 wrapper 日志身份，才写 passed caller。worker 的 D loader重新独立校验这三层连接，再加载该 target 的新 `.so`。因此没有“仍运行的外层 inner pass”被当成已闭合前置。

stage 最后 ECHILD 后只做当前进程文件读取／哈希／写结果，不再起 subprocess。`output_complete` 描述已收尾的写入者；科学完整性另外要求 exit/pass、target counts 和 complete membership，不能单独用 output_complete 接受部分失败。

## 终态与计数

driver 每阶段保留真实命令、OS 返回 PID、实际 wait exit、耗时、完整日志和失败 traceback。首失败即停止，未开始的固定阶段列入 `not_started`；不自动重试、换 compiler 或修改 fixture。总计数只累加完全接受的 stage，部分原件及调用留在失败目录，不能把未汇总的调用当作未发生。

全部成功要求24 builds/48 build API、24 workers、32236 attempted=returned=verified、64472完整 gzip 行；其中 diag8050、actor24186、8496成功、23740预声明拒绝，各 full-u64 status 必须等于共同 PLAN。6372 actor成功的已核 Linear MAC为1835136。每目标实际 group/status、profile 和 source身份均保留，无数据／训练／质量评估。

解码范围补充：C2 的“正式 target 构建才解析”描述构建器本身，不是整个后继流水线的排他性界限。实际 driver 为 actor 调用 target_spec 时也完整解析 profile JSON；worker 的 target_spec 和 reference 准备同样如此，包含未使用的原参数 hex 字符串。collect 仍只哈希 profile；本组没有把这些原 hex 转成 F64 数值、读原 NPZ、data 或 targets。

build/worker各180s是 Owner 的 child wait；driver 对 stage 的实际 Popen.wait 没有额外超时，避免抢在 stage 自有收尾之前终止它。F 的3600s只限制其拥有的整体 driver wait；preflight、最终哈希/I/O和cleanup另外记录，不能称完整 wall绝对上限。全局超时若遇到逃离 group 的后代，必须报告 ECHILD 未闭合，不自动新任务重试。

空间检查在 driver 开始、每 stage、worker每64调用及结束进行，含所有科学stage/child/driver日志与压缩trace；F 另检查整个外层目录。512/128/256 MiB是预声明检查点，非共享文件系统配额，不能保证其它任务不在检查间耗尽磁盘。写失败原样失败，不截断原件换取 passed。

stage、driver、每target FFI／reference／buffer窗口均按原scope分别记录，包含关系不求和。本组件只做合成字段与原整数profile接线资格，不声称模型路径、fallback、质量或速度通过；576预留/6368 admission仍由后继 caller保持。
