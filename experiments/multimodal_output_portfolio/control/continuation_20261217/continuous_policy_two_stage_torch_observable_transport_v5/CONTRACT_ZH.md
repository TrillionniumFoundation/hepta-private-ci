# F32 index3 v5 完整冻结合同

## 结论与范围

本目录是可供 ROOT 逐件审阅后执行一次的完整 v5 包。科学源码与已接受的 39 行失败 traceback 提案逐字相同；本次没有扩大科学菜单、输入、候选选择、后端或预算。作者只做静态审阅、字节/JSON/compression 元数据验证与不可变 Git 对象保全，没有调用 H、云任务、项目导入、AST、编译、科学程序或 Git ref 更新。746 项元数据检查的唯一实际终态为正常 exit 0（a8c8d5）；这不构成模型运行成功或 traceback 功能实测。

v4 的 transport 已经正常通过，后续科学 service 超时失败；v5 保留该已验证的运输方式，仅增加异常路径诊断。v4 carrier 的正常终态 exit 1 与科学 Python 的正常 exit 1 不能混同。v4 已观测 unit stopped，policy 进入/返回均为 0，科学产物为 0。已知区间止于 BEFORE_TORCH_IMPORT 之后、AFTER_TORCH_IMPORT 记录之前，尚无足够证据指定导入死锁、具体 frame 或其他根因。

## 唯一科学正文变化

SOURCE.diff 2488 字节，只在模块级 `if __name__ == "__main__"` 的异常分支、原 failure print 之前插入 2155 字节/39 行。源码由 50621 字节/907 行变为 52776 字节/946 行。移除此唯一插入后，整份源码恢复 v4 原件；所有原函数、成功路径和原失败输出后缀逐字一致。

新记录最多走 128 个 Python traceback 节点，保留最后 12 个 frame；每个 frame 只保存文件名后 256 字符、函数名前 128 字符及行号。记录还包含已完成 stage 序号、原整程 wall/CPU 读数、异常类型和裁剪信息。不收集 locals、参数、环境变量或原生栈；没有新导入、信号、timer、线程、子进程、科学函数、预算重置或模型调用。

单条失败记录最大 8192 字节，且与原 22 个阶段记录共享原 16384 字节 stdout trace 额度。超额时先移除 frame；连无 frame 的元数据也装不下则不写。记录失败仍沿用原异常处理，不改变原 exit 语义。此插入改善可观察性，不能保证在 native 阻塞、TERM 或其他未进入 Python 异常处理的终态中获得栈。

ROOT 曾根据局部 diff 怀疑 `TRACE_BYTES +=` 改变 main() 的变量作用域；完整原文证明赋值位于模块级异常分支。ROOT 补读原 875–907 行后撤回该判断（df99d8）。SCOPE_REVIEW_CORRECTION.json 保留最初判断、独立纠正与撤回。v5 没有为已撤回的判断加入 global，也没有删改计数；它与原 39 行提案是同一 blob。

## 固定身份与主要原件

任务路径：`/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5`。
unit：`hepta-two-stage-index3-torch-observable-v5.service`。
stage key：`ndu-two-stage-index3-torch-observable-stage-v5`。
science key：`ndu-two-stage-index3-torch-observable-science-v5`。
upload_id：`ndu-two-stage-index3-torch-observable-wire-v5`。
wire 单独位于任务目录的同级文件 `...-v5.STAGE_INPUT.json`。

| 文件 | 字节 | SHA256 | Git blob |
| --- | ---: | --- | --- |
| validate_index3.py | 52776 | `0df08f51d8771a50c224045249cdb935894467a1699181dea23b9d9d3d7b2ef9` | `34faa4730e522cd89d53c1b94ced193b1fb7a99f` |
| SOURCE.diff | 2488 | `dc76f63dde21ee022fdbc590d65b3737d3e14d5ff2eae383a0daea2acf5a2084` | `459cdd7ea9aabf47b01e0bcfe9b28ce53bd93cbd` |
| INPUT.json | 5461 | `59e4453da74d3dac178f1b30c7a5b8bc25502762de8fd3039b79d3f3848cdbfb` | `cd04a59701041d6e668b56c5d68a096a567f064f` |
| RUN.json | 3473 | `9546b901a9dee59873abdc38fdae4a162d68af8c43109ad2974439cb34ce7fb7` | `afe68e20f7d63a8d4c2c860a24468d0992a426de` |
| launch.py | 22561 | `0bb0e8746577ceddbe07e59bd285f94f7ef153b0abab4f0133675d251ac47481` | `826ac6ead7aa722e1ac403136b2479f98d2048cc` |
| stage.py | 11248 | `502546694a4296caafd05583e8a1f1e5d83457eb3a1f32b90b0a413fd137ca00` | `c39d05cdf1f52f6398eae7da592355f76d352db5` |
| STAGE_INPUT.json | 1046422 | `65ef760a300a9faf3f4f4583f7d5b12847f33a657e7532428e07a483e6fc2988` | `2a4815753f39a9284eb76dba97279c3700738c13` |
| STAGE_PROCESS.json | 11999 | `d5d02964f1a286e7f397fd0704f62c33f80fe8872a8ec9bf25d8a817e70b2056` | `4ae7335fb7e731ebd7ff97b9ef5b422bc3f5e3c3` |
| SCIENCE_PROCESS.json | 4409 | `75b1def039945e53a07eda8a18814f6321c498098ee09c874e0a22aa1f13db21` | `452448cc81e5cb083c6ab8e8bbbc7f7280b21aef` |
| BINARY_UPLOAD_PLAN.json | 9959 | `1cc2c0ed3d60d9c017bb47944603d4f8bf7b6762c6456c8e2b8fe538989491c4` | `d2b2b5fab9e0db80b152e7446012d9a4b93b56ab` |
| ROOT_UPLOAD_CALL.js | 5740 | `eab481fd4245769a1ea35aa104e3e09210ad1068abd01f74df6ab5f9d8f4b64d` | `9eb17c96aaa82bf0624af265145bb34156b83b0b` |
| ROOT_STAGE_CALL.js | 2099 | `6093557d1ddb6ef1a9198970ef0fd69b86a23a447d2e43a75d33371a3cd0f289` | `1d21a900dbe9591eb1e7d8d2ec7e7113fd41ca0b` |
| ROOT_SCIENCE_CALL.js | 1697 | `4c571eb5836526c684f809e4e119c2f543bff4b3c586fd424dd4a02489139644` | `02aea586461b69c197902938e70db3bbb3e0f174` |

固定 Python 仍是 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`，8014048 字节，SHA256 `665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`；版本合同 Python 3.12.3 / Torch 2.14.1+cpu。不安装包或下载模型。

原 checkpoint 仍从 `/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1/run_01/checkpoints/incumbent.f32le` 拷贝完整 3308492 字节，SHA256 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`。所有 827008 个非 policy 浮点词的逐字保持门仍在原源码内。固定 candidate index 3 的 460 字节 policy SHA256 为 `88102b197b1c66dcb20115e082d87700817f101eaa3978a1b7ef6ddee0d75990`；7553 字节 CANDIDATE 记录 SHA256 为 `4ca899ca19e1b60262e8ae6a46c2cb5cbcc6654412566fb0e08a57622bf9025c`。

## v4 到 v5 全部执行差异

| 层 | 精确变化 | 不变性核对 |
| --- | --- | --- |
| 科学 source | 39 行异常路径插入 | 原前缀/后缀和整个删回结果逐字比较 |
| launcher | TASK、UNIT 两个字符串 | 正反替换恢复完整 22561 字节 v4 原文 |
| INPUT | 16 个输入路径、source SHA | 17 个叶字段的封闭集合核对 |
| RUN | task/unit、runner 三针、launcher 两针、input 两针 | 仅 9 个叶字段；科学/外层预算、属性、菜单和环境列表相等 |
| stage | TASK、WIRE_PATH、WIRE_PIN 三条常量 | 反向替换恢复完整 11248 字节 v4 stage |
| stage request | args[5] source、args[7] source SHA、args[9] wire SHA、key | stdin 仍空，其他请求字段不变 |
| science request | launcher 路径/SHA、RUN SHA/完整 stdin、cwd、key | 其他请求字段与外层预算不变 |
| wire | 新 source、INPUT、RUN、launcher 四个 payload 及派生索引 | 其余 17 个输入/来源 payload 对 v4 与最初原件均逐字相等 |
| ROOT 调用文件 | v4→v5 身份与相应 plan/request/blob/size/SHA 字面量 | 每个替换次数与全部反向恢复结果均记录 |

21 个 payload 的全量解码、逐件 size/SHA/Git、重新编码、压缩和解压回读已经过字节检查。新 wire 1046422 字节，距原 1048576 字节上限尚余 2154；expanded 1410601 字节，保持原 2097152 上限。仍是 16 个每块最多 65536 字节的上传 chunk。新增科学正文没有导致扩大 wire 或 stage 请求上限。EXACT_EXECUTION_DELTA.json 给出全部字段变化；SOURCE/LAUNCH/STAGE/INPUT/RUN/STAGE_PROCESS/SCIENCE_PROCESS.diff 保留精确文本差异。

## ROOT 的实际调用顺序

三个 ROOT_*.js 文件均为完整、无占位符的 functions.exec 调用正文；它们不由作者执行，也不会互相自动串起下一阶段。ROOT 须先审阅源码、合同与 pins，再按以下顺序各调用一次。

1. 执行 ROOT_UPLOAD_CALL.js。它从固定 Git blob 读取完整计划与 16 个 chunk 请求，核对字段，使用新 upload_id/path、expected_version=absent 顺序上传，然后 commit。最终必须收到正常 file_info，核对完整 path/size/SHA、link_count=1 和 version 后才置 upload verified。原始响应保留在 `ndu_index3_observable_transport_v5_upload`。任何异常停止；没有自动重试或自动 abort。
2. 执行 ROOT_STAGE_CALL.js。它要求第一步的正常完整文件验证状态，读取固定 STAGE_PROCESS blob 并只发一次。请求 stdin 为空。stage 固定 pin、有界读取单独 wire 文件，正常 JSON 解码、解压、复制原 checkpoint 和 payload；不启动科学程序。stage 原预算不变，初始和最终 wire 都使用原完整文件验证 helper。
3. ROOT 回收同一 job 的正常 terminal、完整 STAGING 与 environment；核对 25 个文件 map、输入/checkpoint/source/wire postimage、任务 namespace 与环境。正常 exit 0 和全量原件检查完成后，ROOT 才执行 ROOT_SCIENCE_CALL.js。这个 stage gate 由 ROOT 审阅流程落实，science caller 的注释不替代实际终态证据。
4. science caller 固定读取 SCIENCE_PROCESS blob，核对 task/key/launcher SHA/外层限制并发出唯一调用。收集原 job 终态、RECEIPT、COLLECTION、stdout/stderr、同一 unit stopped 以及实际科学产物；如失败或未知，保留原响应并沿原身份对账，不进行自动重放。

每个 caller 在 dispatch 前写自己的 attempt key，已有 key 会阻止再次自动开始；失败不改写为已成功或已停机。upload 的 optional abort 请求仅作为独立审阅原件保留，不被任一 caller 自动调用。

## 原菜单和所有预算

先用原 checkpoint 跑完整 72 个原 baseline policy 节点，实际概率词与原 counts 必须逐字符合原件，之后才能进入唯一候选的 72 个 policy 节点。后续 continuous 与 fine64 的 32 个质量 κ 门、原 Hamilton16 对照及 3 个 NDU profile 维持原科学脚本菜单。没有 encoder/head/advance/codec 调用，没有重建树、训练反传、optimizer update、随机初始化或候选重选；本任务是已保存节点与固定候选的 F32 验证。fine64 entropy/source 的部署假设仍未通过此验证自动关闭，候选仍未自动采用。

| 层 | 固定预算 |
| --- | --- |
| 科学工作/发布 CPU | 26 / 29 秒 |
| 科学工作/发布 wall | 75 / 80 秒 |
| 科学自闹钟与 RLIMIT_CPU | 85 秒；30 / 31 秒 |
| 科学 cgroup / service | 1 GiB、swap 0、CPU 100%、CPU 0 单核、nice 15；90 秒 RuntimeMaxSec |
| 外层 carrier | 128 MiB、CPU 20 / 21、alarm 115、H timeout 120 秒 |
| stage | 128 MiB memory/AS、CPU 20 / 21、工作 CPU 18、wall 90、alarm 100、H timeout 110 秒 |
| transport | wire 1 MiB、expanded 2 MiB、16×至多 64 KiB chunk |
| 科学 source / 产物 | source 64 KiB；7 类产物，总 guard 3 MiB |
| carrier 捕获 | stdout 与 stderr 各 2 MiB |
| 诊断日志 | 原 22 次 stage call、总 16 KiB；新失败记录最多 8 KiB且共享此总额 |

没有重设 HOME、home、CODEX_HOME。仍保留原环境清理、实际 cgroup/可执行文件/checkpoint 观察、资源继承核查；不把 launcher 与 unit 的分开限制写成共同 1 GiB 总限制。

## 完整历史与交付解释

v4 的 ROOT_STAGE_NORMAL、ROOT_FAILURE_RECEPTION、ROOT_FAILURE_SCOPE_ADDENDUM、ROOT_SCIENCE_FULL_READ_AFTER_FAILURE、ROOT_SCIENCE_ORIGINAL_REQUEST 五份原件逐字保全。ROOT_FAILURE_RECEPTION 绑定全部 18 件 carrier 共 41186 字节的原始 pins；作者独立全文读取四件关键 carrier（stdout/stderr/RECEIPT/COLLECTION）并在本目录复制，另外 14 件由 ROOT 已完成的完整接收清单关联，不能声称作者本次独立读取了全部 18 件。

v2/v3 的原 launch_unknown、超时、same-key reused:false 与正式 future fence 原文不变。future_original_launch_fenced=true 和 retirement_publication_confirmed=true 只阻止原 launch 将来开始；历史执行结果仍未知，current_process_quiescence_verified=false 不变，原请求禁止重放。v4 的已知停止与新 v5 namespace 不能反向证明 v2/v3 未执行。c1b8、import-only、旧 metadata attempt1/fingerprint 复制精度差异均保留。

原 76 件 v4 冻结文件、5 件 ROOT 历史与已接受提案在元数据准备后再次逐字检查，未覆盖。准备中最初 Git 读取历史原件的失败及从明确本地原件恢复的过程留在 HISTORY/PREPARATION_INPUTS；不能把失败隐藏为成功。

最终 DELIVERY 的 files 列出正式不可变 Git payload。17 个原始输入/来源文件和 expanded JSON 同时在本地保留；它们的全部字节已在完整 wire 及 16 个 chunk 请求中，避免在本轮发布清单重复拷贝，来源和每件 pins 仍在 TRANSPORT_ORIGINS/DEPENDENCIES。上传、staging、科学正常终态和全部验收结果须由 ROOT 后续另立原件记录，不能将本准备包的 FROZEN 状态当作科学成功。
