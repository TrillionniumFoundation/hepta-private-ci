# 固定 HIA MM 原生 CI：首次实际与第五项证明超时

原提交 7acd12eb1fb6bf79006c82d32e7ab67665e915f4 通过 push 触发 run 53252498090，attempt 1，job 164912777307。作业最终 failure，验证步骤实际 exit 1；产物上传步骤 success。没有重跑该 run。

## 已发生的实际

原字节 Core 已准入；固定 Hepta 5685e385c87f603c2c4459b4642c40b9243ffe36 已生成并真实链接对象与共享库。对象 SHA256 为 8f251a4648436591a41447577dcdf3ceb4c793f1353b04713a948468e06afcf4；ELF 为 55489f44f5113c7773940dd04d14dcb012897114aaf06cba894f175c1c9d6590。仅留存这些字节，不在证明失败后执行它们。

原验证器实际返回的四个完成义务为：caller 合同非空 SAT；内存访问界 UNSAT；SysV 栈对齐与保持 UNSAT；所有输入到达模型终态 UNSAT。其原计时分别约 0.00545、0.000105、0.000520、0.000459 秒。

第五项 Core-to-final-image return/abort/caller-bytes 的结果为 unknown，reason_unknown=timeout，solver_timeout_ms=44948，实际约 44.95284 秒。外层验证器总 deadline 随即耗尽并抛 SafeCoreRejected。owner 总 elapsed_ns=45528383283。不能将 unknown 当成 UNSAT，也不能称全部证明已完成。

因此 native_runner_entries=0、native_children_started_confirmed=0、cases_completed=0。这次没有运行原 12 个 native 案例。没有模型调用、策略激活、原 x230 恢复或原 UNKNOWN 请求重放。

## 完整原件

artifact 18447606262，共 27 件，解压后总 247,503 B；原 ZIP 60,230 B，SHA256 为 7e55775d873dba467347fb387cc1ac80b855398fad03c082a5ab2743e4985807。原 ZIP 与完整成员已保存 Library；全件 packet 为 ca8295100dd497eaf9f630a666f072bce7d1a1a0，273,784 B，SHA256 ce34ad361e6493b3a80da5cd5d09b3be0698a9c17a7ff49a592d72081b8c2f86。

完整五份 SMT、五份 solver 结果、部分证明报告、目标码/ELF、构建日志、输入及前后源快照均保留。原 GitHub job 日志也随提交保存。367 件源及资源的前后文件列表/散列完全一致；after HEAD 与固定 Hepta 提交相同，tracked status 为空。

原模型记录：18 个 Core 终态路径、18 个机器终态路径、135 条解码指令、150 个符号机器步骤、最大观察栈 368 B。Z3 版本 4.15.4，binding SHA256 47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61，library SHA256 56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3。

## 下一项具体修复的依据

超时集中在第五项。其原 SMT 包含检查乘加结果相等的位向量表达式及较大的常数展开；这提示比较指令的表示可能影响求解难度。此处只是从原查询得到的诊断假设，没有把耗时归因冒充已证定理。

正在独立审查末项 compare.gt(left,right) 改为 compare.lt(right,left) 的等价改写。五个 u64 输入、17 项 checked addition、严格不等号、原 12 个案例和原 solver 预算均保持。是否能改善求解，须由新固定源码及新实际验证证明；原失败、原 Core 与原回执保持不变。
