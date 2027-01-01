# Integer-odds v1：一次真实 Colab 精确资格

## 实际结果

本目录保存请求 `hcsn-f7fe-integer-odds-colab-v1` 的一次科学执行及完整回收。候选、独立 oracle 和 driver 均使用冻结 manifest 的原字节；派发前没有在本地执行它们的数值计算，没有安装额外依赖，也没有自动数值重试。

实际环境为 Colab CPU、CPython 3.13.18、Linux x86_64，仅用标准库。HeptaRuntime 的已连接主机负责编排，科学代码在 Colab runtime 内执行；manifest 中 `process_local_cpu` 是云端进程的设备标签。提供方实际规格为 accelerator=NONE、STANDARD、DEFAULT。

**750/750 检查通过**，18 个 case 均成功编译并完成独立参考比较。独立参考枚举 21,677 个策略分配、求解 21,673 个非空精确系统，并验证 186,672 条精确残差方程。共有 129 个保存行、543 个 Q 标量。所有保存的 belief、Q、V、action、child 与状态映射按冻结协议精确比较，不使用浮点容差。

科学 wall time 为 39.32333535799995 秒；父进程 CPU time 为 38.541781912000005 秒，该 CPU 计时不包含三个冷恢复子进程。600 秒是本次科学上限，不是实际运行时长。

## 编译、编辑与冷恢复证据

18 个 case 的逐项摘要在 CASE_SUMMARY.json。最大 case 是 expanded_envelope：9 个 interior state、19,683 个策略分配及 177,147 条残差方程。面板还包括多通道、不同先验、原整数网格公因子、效用与通道 tie、空 continuation domain 和已知 hidden state 等情况。

实际 compile 入口共 30 次，其中 18 次是固定 case 的成功编译，另外 12 次是冻结输入与资源拒绝测试。load/edit/query/observe 保护路径将 solver 入口禁用，记录到的 solver_forbidden_attempts 为 0。accepted_cost_edit 和 new_abstain 的已接受编辑保留原 cache；需要新策略或扩大域的旧 cache 被拒绝，并另有事先完成的 fresh compile 与独立参考相符。

baseline、new_policy_required、expanded_envelope 各完成一次真实新 Python 子进程恢复。attempted、started、terminal 均为 3，退出码均为 0，均无 timeout。三个子进程从真实 observe 得到的非初始保存行恢复，比较全部保存行与已计算的独立参考；均未导入 oracle、未调用 solver，源哈希未改变。load 仍执行 cache 的合法性检查与算术验证；零求解次数不表示零算术操作。详见 COLD_PROCESS_SUMMARY.json 和原 cold 文件。

## 完整回收与复核

science_bundle.tar.gz 是提供方返回的原始压缩包，包含 **7 个冻结输入与 111 个实际科学文件**。所有 118 个成员均按 execution_manifest.json 逐一核验长度和 SHA-256，确认无缺项、无额外成员后解包。

Git 中以原始压缩包保留完整执行闭包，并单独展开完整 RESULT 和后续费用验证所需的四个原头。下面列出的其他 frozen_input/scientific_result 路径是压缩包的原成员路径；解包后与原清单相同，未把同一执行的全部文件再重复展开一份。

- `frozen_input/`：实际执行的全部源码、case、协议和输入 manifest。
- `scientific_result/RESULT.json`：未经修改的完整科学结果、750 条检查、计数、耗时与源哈希。
- `scientific_result/heads/`、`references/`、`queries/`、`edits/`、`progress/`、`cold/`：所有实际生成的原文件。
- `stdout.log`、`stderr.log`：driver 的原始输出；stderr 为空。
- `provider_stdout.log`、`provider_stderr.log`：capsule 的原始输出；stderr 为空。
- `execution_manifest.json`、`CAPSULE_INPUT_MANIFEST.json`、`TRANSFER_VERIFICATION.json`：实际环境、输入及输出身份、完整文件清单和传输核验。
- `integer_odds_colab_capsule_v1.py`：实际派发 wrapper 的完整原字节，SHA-256 与计划回执一致。
- `RECEIPT.json`、`VERIFICATION.json`：脱敏的执行归属、释放和本地只读复核。
- `CASE_SUMMARY.json`、`COLD_PROCESS_SUMMARY.json`：逐 case 与逐冷进程摘要。
- `REUSABLE_HEADS.json`：原 baseline、accepted_cost_edit、new_abstain、high_cost_empty 头的字节身份，以及存在时的 cache-edit 版本。生成此清单只读文件和计算哈希，没有再次调用模型。

按冻结 retention 协议，独立参考保存每个 case 的结果摘要、policy stream hash 和残差计数；全部策略矩阵可从冻结源码与 case 重构，并未冗余保存逐策略矩阵。这一说明不减少任何实际生成文件的回收。

## 资源与资格范围

路由状态为 COLLECTED，provider terminal state 为 succeeded。分配、绑定、提交、运行和释放 effect 均 confirmed；release receipt 为 released，并已核对同一原 provision key。只释放本请求自有 runtime，其他会话没有改动。

资格仅覆盖声明的有界、静态、二元隐藏状态 integer-odds 家族及固定面板。它不建立任意 likelihood、自然任务收益、HIA/CoreVM/native-owner 或全应用采用的结论，也不关闭此前任意先验 v3 的未确认云请求。账户、runtime endpoint、凭据和私有主机路径仅留在单独的私有操作回执中。

