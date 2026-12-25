# Scalar-c 单步提案 V2：完整保存的记录失败
## 结论
本次唯一完整工作流实际退出 1，未超时。7103 的 512 个输入已完成两个 actor 端点下的 P* 和 q+ 评分；随后保存接受判定中的精确误差界失败。
这不是 q+ 支持检查失败，也不是某项改善门判定为负。原结果没有 acceptance 字段，不能补写为接受、拒绝或完整成功。8207、9301 只完成预固定提案，未进入模型重放。

## 实际首错
调用链为 `run_scalar.py:58 fit → law_validation.py:110 acceptance → interval_math.py:176 exact_record`。
聚合的有理误差界在 `str(value.numerator)` 处超过 CPython 默认 4300 十进制位上限，抛出 ValueError。
原完整 traceback、外层和科学结果均在原始归档。已有 int 类型修复生效；本次又遇到独立的长整数文本边界。
31 个区间边界案例、71 项检查实际通过，不代表后继完整科学工作流通过。

## 原始提案没有改变
对 7103、8207、9301 的 `PROPOSAL.json` 和 `PROPOSAL_INPUTS.json` 共六文件，已直接比较 V1/V2 完整字节并计算 SHA-256 与 Git blob SHA-1，六项全部相同。
三个唯一 c 的 binary64 hex 仍为 `-0x1.a588bc2868952p-1`、`-0x1.9758540a79b68p-1`、`-0x1.9f23b7b4f91c1p-1`；没有重选参数。
逐文件身份与比较结果见 PROPOSAL_BYTE_COMPARISON.json。

## 已完成工作和费用
7103 共 16 批、512 个输入、2048 个 endpoint/law 评分行、512 个成对记录。
P* / q+ 逻辑节点访问为 133632，实际 compiler 调用与返回均为 124266，缓存命中为 9366。
整个失败任务已读取全部 48 个旧缓存批并构造三个提案；其中 proposal P* node vectors 为 216576，准备阶段 leaf quality values 为 491520。
实际 forward MAC 为 body 313278464、原 actor 35389440、另收费的 actor-logit audit 35389440，合计 **384057344**。
反向、优化器更新、随机采样调用均为 0。这些 MAC 是该失败任务已发生的计算，不是未执行两个 seed 的预算。

| 已保存计时口径 | Wall | CPU |
|---|---:|---:|
| 科学循环至最终结果文件之前 | 38.104509769 s | 36.715635166 s |
| Driver 至最后封存之前 | 40.541550419 s | 38.916333981 s |
| Outer 至最后产物之前 | 43.8371883449 s | 未单列 |
| 本次纯字节归档与逐成员回读 | 2.898193062 s | 2.827866524 s |

MaxRSS 为 794412 KiB。各口径包含范围不同，不能相加成端到端耗时，也不能把计划 900 s 当实际耗时。
完整 WORK、所有有符号逐输入记录、16 批数值原件及未完成范围均保留；没有根据结果删 seed、删负项或改阈值。

## 恢复、来源和真实退出
16 个保存的批次状态都记录 complete=true、original_restored=true、无 restoration error。
7103 全部模型参数和 buffer 的最终身份等于开始身份。Driver/outer 的 source/runtime/input 首末快照相同。
权威 H 作业为 failed / exit 1，stdout 87 B、stderr 0 B，双 EOF；外层真正等待的 child exit 1，最终 ECHILD，observed descendants=[]，无日志 I/O 错误。
上述结论来自既有结果和实际工具回包；归档过程未导入科学模块、未解码 NPZ、未重跑模型。

## 可核对的完整原件
原 run 含 **57 文件、34432322 B**，其两层 manifest 均逐成员核对。
完整私有归档含 94 成员：57 原 run 文件、25 冻结源文件、六个 V1 提案参照、发布/迁移收据和四个保存审计证据文件。
`COMPLETE_PRIVATE_RESULTS.tar.xz` 为 10836500 B，SHA-256 `a11d52e35e12a60b0c70e4c4fe13bc8288c802314245a4d96770d0dc87f64fbf`，Git blob SHA-1 `2bcf08f59cb30568d9c1900f90814b6893692237`。
所有 tar 成员已解压流式散列回读，和打包前原件完全一致；原 run、source 以及 V1 比较原件首末未改。
归档含私有工具身份，公开交付仅列其内容摘要和完整性标识。RUN_FILE_IDENTITIES.json 提供全部 57 原件的相对路径、字节数、SHA-256 和 Git blob SHA-1。

## 范围
这仍是旧 512 训练输入上的冻结模型提案实验，不是新 holdout、没有部署、没有完整三 seed 收益结论。
后继修复只能解决有界可逆记录问题；当前失败、原有提案和完整科学原件必须保持可定位，任何新运行另有版本与身份。
