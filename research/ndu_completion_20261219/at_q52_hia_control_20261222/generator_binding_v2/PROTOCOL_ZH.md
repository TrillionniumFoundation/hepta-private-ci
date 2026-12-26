# HIA 生成接线 v2：消除 Python 模块与标量 ELF 的同名冲突

本包是原科学执行的最小源码后继，尚未物化或执行。原失败保留在 commit `6ce20e7d0df2483f4fa47b5708a57f3e5d58d616`，原源为 `444c9cfed0c261c3a0f28e62a5388e2872bfa14d`。本包不重新构建 ELF。

## 已核原失败

已完整取回 RESULT 159142 B，SHA256 `fddbb5aa7ce45e7e1fa9f5b268ea5fb81c615072e2422e6b8489521c53c46b71`，并读原 MANIFEST、H_STATUS、H_LOG、ROOT_REVIEW、TRANSPORT。H `1a2b020e2b5-d253-2b40b` exit 1，持久终态及双 EOF 闭合。run_at_hia.py 第 254 行的 Python import 报缺少 `PyInit_at_q52_control`；标量 C ABI 共享库不是 Python 扩展。

42 源与 15 输入的首末 pins 逐项等于原冻结源和计划。preflight 完成；完整数值 before 快照尚未形成，preparation、study、reward、hia_native、hia_checks 均为 null。模型及该标量导出调用为 0。Python 已尝试动态模块加载，因此不声称 ELF 从未映射。V1_FAILURE_REVIEW.json 保存本次独立消费范围；原失败不重标为通过。

## 精确更改

1. 原 13720 B ELF 以 `libat_q52_control.so` 部署；其完整 SHA、原 base64、导出名 `at_q52_control`、u64/u64→u64 ABI 完全不变。
2. at_hia_native.py 只改 ELF_NAME；run_at_hia.py 只改 SOURCE、OUTPUT、AUTH 三个固定路径、当前 source_revision=2 和查验源文件的 ELF key。历史 prior 的 source_revision=1 门不动。
3. EXECUTION_PLAN 只改本轮 source/output 路径及该 ELF 当前文件名。freeze、manifest、map、AUTH 和 request 重新绑定这些精确字节。历史 HIA_BUILD_RECEIPT/HIA_MACHINE_EVIDENCE 的旧文件名及原内容保持不变。
4. bootstrap 与其余 38 个同名 payload 全部原字；再加 1 个改名但字节不变的 ELF。42 payload / 44 native files；完整 source map 给出所有原件来源。

## 复用原加载回归门

原 runner 第 265–266 行的 `actual_frozen_module_paths` 原文保留：所有 loaded_local_modules 的实际 __file__.resolve() 必须等于固定 SOURCE/(name+'.py')，其中包含 at_q52_control。本次只消除造成 import 在到达该门之前失败的同名 ELF。该门在 native.open、模型准备和所有 FFI 之前；材料化器的完整目录白名单保证新的 source 不含旧 basename。没有额外 import、重复测试或新 FFI/model 调用。新运行仍须实际通过此门，源码分析不代替通过记录。

## 单次科学执行合同

使用新根 `at_hia_binding_source_v2`、`at_hia_binding_run_v2` 和 `AUTH_at_hia_binding_v2.json`，共同父根为 `/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1`。科学 key 固定为 `ndu-at-HIA-keep-omit-282018167c22-v2`。请求仍 600 s / work 480 s / final 540 s、2 GiB、CPU 100；15 科学输入的真实路径/bytes/SHA 全部不变。

仍仅原 8 个纯参数拒例、27 个生成资格调用加 1080 个完整正叶调用；正常 1107 attempted / 1102 returned / 5 指定拒绝，13392288 linear MAC，618 个实际标量导出返回逐次对照。旧 80 次 HIA 测试不充当本次通过。新 reward 仍 1 个认证 exp 和 300 次 factor products。所有算术、Q52、票、顺序、失败费用、before/after Epoch 及输出门不变。

源总量从 559107 增为 560547 B，仅声明和 pins 变大。named read 仍 120 次；AUTH 按原 65536 B 上限计，named+独立 3 次 ELF reads 的有限总预约上界为 30929447 B，距 32 MiB 还余 2624985 B。所有原 IO、内存、时间与科学帽不提高；这不是当前时间或物理开销估计。

## Root 绑定与材料化

AUTH.template 中 source_review_complete、previous_results_review_complete 为 false，source_publication 为 null，request 的实际 AUTH SHA 仍是固定占位符。Root 完成普通 ref 发布和真实审阅后只填这三个字段并提供实际 AUTH pin；随后将原已审 337 行固定 stdin 材料化器按本 map 的 44 文件和这个真实 AUTH 形成精确 45-payload 后继。不得把未批准 AUTH 先写成 create-only 文件，也不得将 v1 AUTH 或 v1 输出复用为 v2。

材料化器不 parse/import/execute 科学 payload；原固定父目录、O_EXCL、单链接/权限、15 输入前后全哈希和失败 prefix 保存保持。材料化请求与科学请求分别授权、分别记账，无自动重派。任何 actual H、加载、FFI、资格、收益、运行时间、峰值内存及总物理预算在本包中均保持未知。

本补丁不声称整个生成器或 decoder 已编译到 HIA，也不把两个已知训练输入上的门扩展为外域、全模态或全局最优结论。
