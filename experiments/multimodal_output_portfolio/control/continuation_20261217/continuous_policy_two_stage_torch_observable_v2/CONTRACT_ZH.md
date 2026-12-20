# F32 index3 observable-v2：完整冻结执行包

## 目的和状态

本包把 ROOT 已接受的 22 条阶段日志修订装配为可直接审阅、分阶段调用的完整请求。科学源码精确等于 accepted proposal 的 Git blob `249b50503347323d5dc9c4c194ac735fbe55c694`，50,621 B，SHA-256 `9d1f838d73aef6b8fe6626ac2b343c0b90dc0da8b0a8cab197cc39c596fbd51d`。本作者只执行了标准库字节装配和身份检查；没有运行 source、Torch、AST、compile、项目 import、H 或云任务，也没有更新 Git ref。

`METADATA_NORMAL.json` 保存元数据 helper 的正常终态：`263fb5`，exit 0。它不是科学终态，也不证明候选实际收益。旧 c1b8 失败与新 import-only 记录分别原样保存在 `history/`，都没有被新的 prepared 状态覆盖。

## 独立执行身份

| 项目 | 完整固定值 |
|---|---|
| Desktop task | /home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v2 |
| Science unit | hepta-two-stage-index3-torch-observable-v2.service |
| Stage key | ndu-two-stage-index3-torch-observable-stage-v2 |
| Science key | ndu-two-stage-index3-torch-observable-science-v2 |
| Python | /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python |
| Python identity | 8,014,048 B；SHA-256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a |
| Original checkpoint source | /home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1/run_01/checkpoints/incumbent.f32le |
| Full checkpoint identity | 3,308,492 B；SHA-256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 |

这些值来自已接受的 `VERSION_SCOPE` 及原件。旧 task、旧 unit、旧 run_01 均不复用。新的 staging 仍要求 task 不存在并 create-only；launcher 仍要求新 unit 不存在且新 run_01 不存在。Python 是已观察的 regular copy，不把路径替换成另一个解释器，也不下载环境、依赖或 checkpoint。所有检查仍在实际新 stage/launch 中重新进行；历史 file_info 不被冒充为当前新执行观察。

## 精确差异

`SOURCE.diff` 与 accepted proposal 全字相同；逆向 20 组文本插入能全字恢复 48,773 B 原 source。既有 28 个科学函数、菜单、NDU 定义、检查计数、源计时与全部限制保持原样。阶段 stdout 最多 32 条、单条 1 KiB、合计 16 KiB；成功路径实际 22 条。日志成本计入原 CPU/wall，未重置 START/BIRTH，未新增 timer、采样或 model query。

`LAUNCH.diff` 只修改 TASK、UNIT 两个字面量。`STAGE.diff` 只修改 TASK 一个字面量。二者都可精确逆向恢复旧全文件；HOME、home、CODEX_HOME 未被重设。`INPUT.diff` 只修改 caller SHA 和 16 个输入角色的目标路径。原 runtime profile、candidate origin、全部输入字节数与 SHA 保持相同。`RUN.diff` 只重新绑定 task/unit 和 source/input/launcher 的完整身份，properties、carrier caps、scientific resources 与 evaluation schedule 全部相同。

21 个 staging payload 中，科学 source、INPUT、RUN、launch 四件按上述固定差异更新；其余 17 件输入/历史构造记录全字不变。`DEPENDENCIES.json` 和 `TRANSPORT_ORIGINS.json` 列出全部 21 件原/新 pin、16 个科学输入角色、checkpoint 复制来源及 runtime。checkpoint 原件由 stage 全字读取、复制并在结束前核对 postimage。

## 完整调用和先后关系

`STAGE_PROCESS.json` 是可直接传给 `mcp__codex_apps__h_process_start` 的完整原始参数对象。它包含完整 inline stage 源和完整 stdin；Git blob 为 `2b49b3133faccf4de3e5624d69da43c28924e319`。新 stage 源为 `8302f05cc86227b97fa5aba37d33fe3971c10e1c`，SHA-256 `3856a5bc39ccd9de670f77069108c955d24dca0acb9a1049f580156c65a9120d`。装配后的 wire 为 1,045,638 B，仍低于原 1,048,576 B 上限；没有放宽压缩或展开边界。

`SCIENCE_PROCESS.json` 同样是完整 H 参数对象，Git blob `be2525e55b13f25865183440d18b27ae9793b5e7`。它运行已经 stage 的新 `launch.py`，stdin 精确为本包 `RUN.json`，不要求 ROOT 补写命令或填 placeholder。`PROCESS.json` 是这两个请求的合同与 pin 汇总，不是要单独执行的第三个 job。

`ROOT_STAGE_CALL.js`、`ROOT_SCIENCE_CALL.js` 分别给出从精确 immutable blob 取回请求后的一次实际工具调用。它们是待 ROOT 审阅的源码，本作者未执行。两份调用分开：stage 必须正常 exit 0、完整 STAGING 和 environment 及所有原件读取合格后，ROOT 才调用 science。不会在 stage 失败或状态未知时自动向下运行，也不会自动重试。ROOT 已报告 actual T operation `1a293377fff-774e-c30e` 正常 exit 0/stopped；本作者仅记录该报告，没有发起独立 H 检查。

## 资源合同保持原值

| 层级 | CPU / wall | 内存与其他限制 |
|---|---|---|
| Stage source | 工作 CPU 18 s / wall 90 s；RLIMIT_CPU 20/21 s；alarm 100 s；H 110 s | AS/H memory 128 MiB；单核额度 100%；nice 15；原文件与展开界 |
| Carrier | RLIMIT_CPU 20/21 s；alarm 115 s；H 120 s | AS/H memory 128 MiB；FSIZE 2 MiB；NOFILE 64；原 stdout/stderr 各 2 MiB |
| Science | 工作 CPU 26 s / wall 75 s；publication CPU 29 s / wall 80 s；alarm 85 s；RLIMIT_CPU 30/31 s；service 90 s | cgroup 1 GiB、swap 0、CPU 100%；CPU0、nice 15；AS 原继承且须 [-1,-1]；FSIZE 4 MiB；NOFILE 128 |

这是分离的 carrier 与 science cgroup，未声称两者合计只有 1 GiB。systemd 的 stop/start/kill 规则全部沿用，必须实际观察新 unit/cgroup 已停止；client 退出不能代替该观察。

## 科学菜单与完成门

仍只验证固定 index3 候选，原 policy 115 个 F32 word 与完整 827,123-word checkpoint 绑定。先用固定 checkpoint 完成 72 个 baseline policy query，并要求 actual F32 概率 word 和 Hamilton counts 全字相等；若不相等，保持原 fail-closed，候选 query 不发生。只有这道门通过，才安装固定候选 115 words，再做 72 个候选 query。全部 827,008 个非 policy word 在前后完整核对。

连续 q、fine64 q、legacy Hamilton16 三种 law、三种 NDU profile、全部 32 个原 κ 不变。这里不重新执行 encoder/head/完整生成树，不训练，不采样，不估计新的随机源代价，也不做自动 adoption。fine64 新鲜独立均匀隐藏 u64 的条件与未验证成本保留。

正常完成仍要求原七个科学文件、manifest 精确身份、原输入 postimage、144 个 policy entered/returned、正常 exit 0 和同一新 unit 已停止。阶段前缀只用于判断已完整收取的边界；缺少 AFTER 不足以单独证明卡在某行。完整诊断可以报告候选不改善或不满足某个质量门；它不等于全局最优证明或候选被采用。

## 原件与失败保全

原完整执行合同 Git `fda87d2c7467c8fc2c36e7423ecd8c2d0769d857`、原 SCIENCE_PROCESS Git `a3fb8e4112a6ea244565a95b6e370ed2e38747b4`、原 STAGE_PROCESS Git `d2fb9b9704dcf6d51477cf7ab57d518b3e1eb54a`、原 DELIVERY Git `1ade773c2c2525bd721aafeabb7e904d41fcaca9` 均恢复为精确原件。`RECOVERY/` 保存这些合同与原预算、观察；历史载体 pin 在交付清单中列明。

c1b8 原 science stdout 为 Git `b1e6e1ec0392be9db1cb0c3760925cdc7417e6e1`，carrier receipt 为 `d2c55adff1eb106d801e9c8469cca54ee8d9b88c`。import-only 成功只属于它自己的操作，不能证明原失败根因，也不能代替本次 actual F32 policy 结果。元数据阶段的截断与 dispatch 前中断记录在 `HISTORY.json`；没有给这些失败的读取增加源码覆盖。
