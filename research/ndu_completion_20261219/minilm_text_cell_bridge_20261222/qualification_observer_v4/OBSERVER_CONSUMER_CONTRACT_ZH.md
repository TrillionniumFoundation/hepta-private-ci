# v4 observer → 原 MiniLM 13 项资格：执行接线合同

本后继父 INDEX 是 3d370fc715ec8c3b34e80e660d33bdf0e197e10e。原科学 INDEX 65b8b62099a644c2040b3a7075100862d0eca23b、全部 Rust/encoder/frontend/checks、Cargo/default features/lock/cache 和 Owner7 不变。新代码只在原 run_minilm.py 中加入 observer_snapshot，并将 integration 的一次孤立 actual=true 检查替换为完整来源准入及收尾二次核验。源码增加 15805 B；没有新增 module，故原 21 flat source 加 5 numeric source 的 26 槽合同仍成立。

## 已知安装和仍待完成的资格

离线安装实际提交 acba85e37d2cb8586640201db761d0da34d57a50 的 RESULT/MF/Root review pin 被固定在新函数中。其 4 个 Owner 安装命令和 0 forward 是前置事实，不计作这里的数值通过。

observer source 固定提交 5197d81f35d2e8c68a3683b350eac77702c4a541，SOURCE_FREEZE 2539 B / 8eb6d07f1d1726bcfca75ceb92dd14295065ea1cdb68841baae6dca424fa80c0，批准 AUTH 12526 B / b8c56f5b3b79856cb57d29c62a80c8fb4de23d61ec2c85305c435ca1945933fa。此包不预填该 observer 的实际接受 publication、RESULT/MF、候选目录或 Owner receipt pin。Root 报告原 H 已返回 H0，但完整原件尚在回收；摘要不替代此合同的完整接受。

只有 Root 收到并接受 observer 原 H0、完整持久终态、双 EOF、完整原始 outputs 及无晚期失败后，才可填 AUTH_integration 的 accepted_observation。沿原 completed_H 字段，terminal_confirmed 是对原实际 H 终态的显式投影；不得由 RESULT.passed 推导。真实 job_id/request_digest 及所有 raw 原件来源必须保留。候选 source 自身不下载、不重新运行 observer。

## 精确输入消费

integration 先保留原 accepted_build 门：同 source freeze、真实 build H0、11 个 closed Owner、8 个原 exact、独立保全 lib-test 完整字节与 metadata。

随后读取 observer 根 /home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4 下的原 SOURCE_FREEZE、批准 AUTH、完整 OUTPUT_MANIFEST。清单必须恰有：

- RESULT.json、PARENT_LOADED_EPOCH.json；
- numeric/RESULT.json、numeric/OUTPUT_MANIFEST.json、numeric/LOADED_EPOCH.json、numeric/NUMERIC_BINDING.candidate.json；
- commands/observe_real_minilm_runtime 的 argv.json、stdin.bin、stdout.bin、stderr.bin、receipt.json 五件。

逐件完整读 bytes/SHA 和稳定 metadata，禁止额外/缺少成员及非普通单链接文件。11 件总和不超过 64 MiB，每件不超过 32 MiB。父 MF 自身单独完整读取并核 Root 所选 pin。原父/子 RESULT 的 schema、一次构造、零 forward/tokenizer encode、空 first_error/cleanup 与输入前后身份必须正确。

父 RESULT 内的 v4 install RESULT/MF/Root review 必须是本包固定实际来源。父记录的 17 source pin 必须与固定 SOURCE_FREEZE 完全相同。子记录的 source/deployment/model 与父前件必须相同。父与子的完整 LOADED_EPOCH 都必须具有两个 complete/error-null 快照、相同 modules/files/mapped files/kernel-executable、每次读取稳定及 Reader cleanup 为空。候选目录必须恰由子 before.files 去除 observer source 文件所得，保留最多 2048−26 个运行库文件。

唯一 observer Owner 必须与完整原 argv/cwd/空 stdin 相接，原 receipt 需 started、returncode0、passed、wait、ECHILD、双 EOF、group absent、无 first/cleanup error、subreaper restored 和 natural close。两个完整原流 pin 必须与 receipt 的 observed/retained 字节和 SHA 相等；子终端 stdout 的 late_output_error 必须为 null。父 late failure 仍由 Root 选定的真实 H0及完整 MF门排除，不把父 RESULT 单独当终态。

## Candidate 到实际 binding

Root 从已核原候选完整 JSON 派生 NUMERIC_BINDING.actual.json。只允许四处变化：

| 字段 | 唯一允许的值 |
|---|---|
| actual | true |
| runtime.actual | true |
| observation_H | AUTH.accepted_observation.H 原对象 |
| observation_record_pin | AUTH.accepted_observation.result 原 pin |

剩余全部字段必须逐结构相等，包括版本、源模型七件、CPU、Python version/path、sites、完整 files、critical、aliases、providers、module_origins、allowed_roots 和 scope。原 candidate 仍保持 actual=false；不覆盖 observer 输出。

该实际 binding 的 pin 填入原 AUTH.numeric_binding。候选投影不是新的数值 epoch 通过；numeric child 仍先逐字验证这些运行库，在真正四次 forward 前后做原完整 Epoch。

## 路径与输出

原资格路径继续是 /home/qian-qi/.cache/ndu-mm384-282018-v2，正好与 observer candidate 已声明的 source_v1/checkout_v1 根一致。此包不推断该根当前是否存在。Root 的原 create-only 物化需确认目标无冲突，固定完整 10505-file workspace 和 2268-file independent cache 后才可派发。若此前有冲突目录，须停止；不能覆盖旧源/运行目录或擅改 observer candidate 根来通过。

build_run_v1 与 integration_run_v1 必须在各自首次执行前不存在。原失败/历史 Native/旧安装目录不写。请求 key 改为本后继的显式 observer-v4 身份；它们不重放任何已终态 H。源码与 AUTH 发布、实际 compiler profile、cache/source 的现存身份及 build 成功槽仍由 Root 基于原件填写。

integration 收尾再读取全部同一 observer 原件及实际 binding。两次完整 pin/metadata 必须完全相等；首错保留，晚期错误令阶段失败并保留已产生的输出前缀。最终资格仍需原 H0和最终完整 MANIFEST，不能只引用中途 RESULT 或已通过的 Rust assertion。

## 有界费用

Owner 次数仍是 build11 + integration2；Cargo1、两个 list、八个 pure exact、一个 numeric 四-forward进程、一个 ignored Cell exact。不增加模型构造、forward、tokenizer调用、模型下载、训练或 observer 重放。

新增两次 observer 证据读取的正常上界为 142767538 B、30 个显式文件打开、192 次 read。该字节已包含每次 64 MiB 原件、65536 B MF、2539 B source freeze、12526 B AUTH 和 4 MiB 实际 binding；EOF 请求不返回额外内容。全部从原 8 GiB byte-reader 计量扣除，不另开未计量读通道。原嵌套读保留 4606787589 B、两次 Owner 输出保留及 1 GiB writer/原磁盘帽不变；在这些保留及本新增上界后，父层剩余上界为 3838282313 B，继续受原动态前置门约束。

H/build1800、work1680、final1760；H/integration600、work540、final580；8 GiB/CPU200；numeric180、Rust120均不变。时间帽是失败停止条件，不是冷构建或最终读回一定能完成的性能承诺。目录 walk 是采样，import/动态 loader 的 OS 隐式读也不冒称被逐 syscall 完整计费。物理能耗/费用、实际峰值 RSS、compiler 当前身份、目录可用空间、懒加载覆盖和最终数值结果均未补造。

## 审查界限

纯 JavaScript 只进行字节/SHA、JSON 字段、来源集合与精确补丁正反复原。未执行任何 Python/Rust/H/模型、未导入 ORT、未作网络下载、未写普通 ref。完整科学覆盖和 NDU 学习接口缺口另见 SCIENTIFIC_SCOPE_ZH.md；本次不增加未经请求的新训练或验收框架。
