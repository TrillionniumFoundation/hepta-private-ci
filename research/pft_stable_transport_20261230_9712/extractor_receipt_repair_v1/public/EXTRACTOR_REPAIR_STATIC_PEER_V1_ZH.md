# Extractor R1/R2/R3 准备补丁：独立静态审阅 V1

## 结论与身份

完整静态读取四份准备文件，未 import、运行测试、执行模型、求解、云任务或 Git 写入。R2 的三层计数和 R3 的六依赖准入顺序未发现阻断；R1 正常 fallback 路径已改善，但 **stderr 的 write/flush 失败可触发 main 再次终态尝试**。若合同是一次 fallback、进程中 fallback 总量≤64 KiB，需下述最小修补后再以新身份接收。当前只确认每个独立 fallback JSON 的编码长度门。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| extract_features.py | 34942 | c7b0430be5a0497282869849da4722089723b0f1261a31cd49b6c3fb02667e03 |
| EXTRACTOR_RECEIPT_VERSION_REPAIR_V1.diff | 13968 | f797309c841c0c34f0076951a86041f092381786e0d5fe5ad9b7e9da6835c2e9 |
| REPAIR_SCOPE_AND_QUALIFICATION_PLAN_V1_ZH.md | 3738 | bae970db6abcc5130241bc44f1d37c5be6708454b2c2378f79e7566abff0061e |
| PREPARED_MANIFEST_V1.json | 737 | c215db82ee88329b04f827adfa38ec9ece2bcc2e6513434bf79e77cf645dfbc3 |

源目录 /dev/shm/pft971240-extractor-receipt-repair-v1/prepared/。本包保存四份原字节快照。父版本按准备 manifest 为 ffcf216beeeaf0f251a36930e5d9987844fa99d3、父 extract_features.py 28678 B / SHA 730b1aeedcb3467e3c6528e8ce0b8edd28c80fd0aaf6de23b8cb24bac3d74e28。本次没有重新取得父 Git 源；父身份是准备包声明，当前四文件身份已独立读取核对。

## R1：已正确覆盖的路径

Receipt.terminal 在 encoding、总工件预算、exclusive-create、write 短写和上下文 close 抛异常时转到独立 fallback，不截断或覆盖已有/部分终态文件。返回 False 连到成功分支退出 1，正常成功才返回 0。只有终态 JSON 中的 status 字段不够成为实际成功判据；close 失败时磁盘上也可能残留看似完整的 JSON，必须结合外层退出码和 fallback 状态。

fallback 保留六个累计计数；非法/未观察到的成本使用 null，没有用零代替。最多 64 个近期 stage，限制字符串长度，按实际编码字节检查 64 KiB，并在必要时缩减 stage 列表且记录省略数。canonical 默认 ASCII 转义，Unicode 的编码膨胀也经过 len(raw) 门。费用是终态编码/写入前快照，原稿已明确完整子进程成本由父监督器给出。

artifact_scope 明确只列已记录成功写入的工件，允许存在未入账的部分文件；没有将 manifest 数值当完整物理 I/O。上述静态结论不意味着所有系统级资源异常必可写出回执。

## R1 的具体剩余路径：fallback 失败后再次尝试

源中 main 的成功分支调用 receipt.terminal。考虑以下有限异常路径：

1. 终态文件创建/写入失败，进入 terminal_fallback。
2. stderr.write 已接受全部或部分文本，随后短写门或 stderr.flush 抛异常。
3. 此异常穿出 terminal，被 main 的外层 except BaseException 捕获。
4. 外层 except 再调用 receipt.terminal("FAILED", ...)。
5. 若原部分文件仍在，exclusive-create 再失败，产生第二次 fallback 尝试。

因此当前源码可尝试两次 fallback；第一个 requested_status 还会在第二次记录里变成 FAILED。各个 JSON≤64 KiB 不推出总 fallback 输出≤64 KiB。第二次 stderr 再失败则会以异常终止，不能当成成功，故没有发现这一路径错误返回 0；问题是总预算、单次尝试和原始状态保留，而不是科学成功误报。

建议最小修补：在首次 fallback 编码/输出前设明确的 attempted 状态；主 except 遇到已经尝试终态 fallback 的失败不再次调用终态输出，保持原观察并返回 1，交外层收集退出与未知字段。或以等价幂等、只尝试一次的 Receipt 状态机处理；不得通过覆盖部分文件恢复。此建议不要求改变数值路径、98 次 forward 目标或任何原模型调用。

在已有故障组内加入一次“write 返回完整长度但 flush 抛错”的标准库注入，即可核对此路径，且应检查只尝试一次、总输出界和退出 1。不要为此重跑旧科学任务。

## R2：attempted / returned / validated 分界

模型 load attempt 在原 load_verified_laya 调用前增加，旧 model_loads 在函数返回后增加，validated_model_loads 在 BASE_ID、CPU/F32 参数及安装 Laya 源码身份核验后增加。因此返回了模型但后续验证失败时，三者可以不同，累计观察保留。

validated_model_loads 表示基座加载及对应检查完成，不等于稍后 resident parent adapter 已恢复成功；fresh_resident_parent_restore 自有 stage。这个语义需要保留，不能把新字段泛称整个父模型执行完成数。

forward attempt 在 cell(**batch) 前增加，旧 full_forwards 在 API 返回后增加；新 validated_full_forwards 在 captures 集合/shape、输出 dtype/finite、action confidence 输入一致性、numpy copy 与 records.append 完成后增加。后面的面板 stack、工件序列化或末端身份复核失败不会反向抹掉已经观察到的单次验证计数，也不能因计数到 98 就跳过这些末端门。

完整成功条件同时要求三个 forward 计数各为 98，三个 model 计数各为 2。complete_snapshot_checks_inside_original_loader 改引用 validated_model_loads，与新定义一致。静态确认位置不等于已经跑过真实前向或被测 loader。

## R3：六项精确锁与导入范围

required_package_versions 要求恰好 torch/laya/transformers/tokenizers/safetensors/numpy 六键，字符串非空且≤128 字符，拒绝 ASCII 空白/控制字符。admit_package_versions 在本模块 numpy/torch 及 laya_cell 导入之前读取 distribution metadata，完整比较后才设置 ADMITTED 和 dependency_versions_validated=True。

metadata 读取中途失败时，observed 字典已挂到 receipt，保留已观察前缀并记 METADATA_UNAVAILABLE；版本不等时列出 mismatched 并拒绝。不猜真实六版本。外部 verifier 的执行发生在该门之前，但其源码/行为仍属于另外冻结的 admission 合同，当前补丁不是所有可能导入路径的形式化隔离证明。

--validate-only 只经过版本锁形状门和其他文件 metadata preflight，没有调用实际六包 metadata 比较。当前 dependency_versions_validated=False 与此一致；其结果不能被写成“真实依赖已准入”。

小范围说明：当前版本格式谓词拒绝 ASCII 空白，不是完整 PEP 440 解析器，也不是所有 Unicode 空白的拒绝器。实际 exact metadata 比较仍存在；文档宜保持这一精确范围。完整传递依赖、BLAS、Python 路径与真实环境准入不由这六个版本字符串单独证明，原计划已有此限定。

## 当前执行状态与接收建议

本轮新测试、模型、前向、数据读取和云派发均为 0；只读四份源码并保存快照。没有修改 prepared 源。

建议 root 保留当前 c7b0430… 版本和此 peer，以新版本最小修补 R1 单次 fallback 路径，再冻结新资格源/解释器/资源合同。既有方案可以继续复用，R2/R3 无需因为这处尾部修复而改动或重跑模型。新源码完成后只需定点静态核验相关差异，再由 root 决定有限标准库资格。
