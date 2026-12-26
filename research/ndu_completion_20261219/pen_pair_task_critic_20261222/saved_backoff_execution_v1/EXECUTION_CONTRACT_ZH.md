# Saved-backoff 单次执行外层

本包仅给冻结的 `0c19f9c3a84e30f97569278b2974f78991405c36` 增加实际入口。原九件科学 Python 共 90,103 B 原字不变；16 个规则、8 个新例、calibration 先于 test、原错误门与两枚保存 exp160 外包均不变。

## 具体执行

新目录为 `/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/backoff_source_v1` 和 `/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/backoff_run_v1`；AUTH 在固定 `AUTH_backoff_v1.json`。18 个源文件（含 SOURCE_FREEZE）总 171598 B，全部 create-only。入口接受固定 freeze SHA 和 Root 实际批准 AUTH SHA，普通元数据不能自授权。Root 可改 AUTH 的 approved/source_publication 和请求的 AUTH SHA，不能改 37 个输入、runtime、规则或预算。

请求使用系统 Python 3.14 的 `-I -S -B`，固定不存在的 pycache 路径。复用原 15,097 B NumPy profile（SHA e91744100c8ff1f37ebc831cde938972331a534dc9b56d0110a65af93d9f1709），但它并不替代本次检查：原 `pen_numpy_epoch.py` 对全部 critical files 的 bytes/自然 metadata、NumPy 模块、真实 OpenBLAS `int(void)` 线程数、舍入、当前 modules/maps 文件集合进行完整首末准入。任何漂移直接失败，不替换库、不安装、不重做 probe。

全部 12 个本地 helper 以及本次 unittest/traceback helper 在 before 快照之前加载。之后先运行唯一一组 8 个新例；原 8 科学资格、snapshot 六例、原模型和训练不重跑。QUALIFICATION 原始记录完整写出、fsync、全字节读回。只有通过后才调用原 `run_saved_backoff`。

原 consumer 的 FAMILY 和 SELECTION 回调现在分别调用原 `byte_inputs.write_new`，随后原 `read_file` 全 SHA、九字段 metadata 与字节读回。FAMILY 完成在第一次科学输入回调之前；SELECTION 完成在任何 test shard 读取之前。INPUTS 本身列出全部 37 pin，入口却不预先 stat/open 其路径：只按实际回调访问，结束后只复核这些访问过且完成读取的输入。calibration 无规则通过时仍是 29 个输入、0 个 test shard；这并不撤销历史 QUALITY/LABELS 已曝光事实。

## 结果与失败

`execution_passed` 仅表示本次限定计算与 I/O 关闭。calibration 无改善或 exposed-test 拒绝可以是完整的执行结果，不会改写原 H=1、原 QUALITY=false，也不会变成训练收益、实际新策略或完整物理费用通过。

首错保留阶段、异常和全部工作前缀；新输出路径已建立后尽量保存 RESULT/MANIFEST。若 SOURCE/AUTH 准入在 mkdir 前失败，stdout 保存可用前缀。旧输入和旧结果始终只读，没有重试或覆盖。任何晚期 RESULT/MANIFEST 写入/读回失败，H=1 和 late_error 为最终事实；Root 必须核 H 状态、双 EOF、stdout 和完整产物，不能只看早先 RESULT.execution_passed。

RESULT 序列化前，输出账本已经做独立 JSON snapshot；后续写 RESULT 的记账不会倒改保存字节。MANIFEST 纳入已验证 RESULT，最后 stdout 纳入已验证 MANIFEST。这个明确的先后边界避免旧 live Meter list 的混淆，也不声称存在自引用 hash。

## 有界资源

一次 H 300 秒，工作 220 秒、收尾 270 秒，512 MiB、CPU100。这是新请求的硬上界，尚未证明足够、没有按两输入或旧模型耗时外推。

ordinary IO：原 reader returned-byte cap 128 MiB、read-call cap 4096，入口 file-open 尝试 192；原 runtime 另保留 2 GiB/16384 calls/4100 opens/2048 files/8 Reader shards。正常完整分支 119 次 ordinary file read，full-block 请求量上界 46375659 B（含 RESULT 6 MiB 与 AUTH 64 KiB），正常读取调用上界 243。短读情况下，128 MiB 不是所有请求长度之和；原 read-call 上界与每块 1 MiB 给出独立 4 GiB 请求长度上界，actual returned-byte 门仍生效。

5 个固定输出的合计 cap 6455296 B，原 writer 总 cap 8 MiB；RESULT 从原核心建议的 4 MiB 增到 6 MiB，只为完整新 Epoch/来源/失败账，科学运算没有增加。source+输出上界 6626894 B，当前磁盘空间仍未知。8MiB aggregate cap/固定文件名保证不会任意扩输出；失败保留已写部分，不删除后重试。

本包不引入新的 child Owner；唯一进程仍由原 H 机制管理。无 model/fit/exp/log/新 native actor API 调用；Python/NumPy 初始化、身份 hash、控制和 I/O 不声称零物理成本。现有核心工作精确上界、代数门和完整来源见原冻结包与本包 BUDGET.json。

## Root 接受次序

1. 全文审核入口、17 payload 与 SOURCE_FREEZE、原 runtime profile/Root acceptance、已接受 reconciliation；发布新源并 create-only 物化全部 18 件。
2. 填已审 AUTH 两字段并持久保存，固定完整 SHA；按唯一请求 key 发一次 H。
3. 原 H 身份完整终态、双 EOF；完整读取 QUALIFICATION、FAMILY、SELECTION（实际存在时）、RESULT、MANIFEST，核 source/runtime/visited-input 首末与最终 stdout。
4. 分别记录 execution、calibration 与 exposed-test 科学结果。任何负结果保留；不重新调用旧5888 sessions，不自动换阈值或重跑。

本交付为 source-only；源码静态差分不替代实际 8 例、consumer 或当前数值 Epoch。
