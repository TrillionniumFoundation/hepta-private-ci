# 新编辑族第一次执行的独立失败与恢复边界核查

本核查读取冻结原件，不调用求解器、不生成候选字段、不调用原 guard，也不生成任何状态或新验证行。科学执行失败原件保留；本核查通过不代表科学任务通过。

## 原件与执行状态

新编辑族源文件 `joint_positive.py` SHA-256 为 `0ca073a23a949c22668949a1618a23003142a6bb714c949498d7c6182de347ad`，冻结清单为 `51213c4efc30f1b6c186977646ebbba17405434fd32396014d46f8c7ffe96f3f`。

原 `science/RESULT.json` 为 `8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d`；`ROG_EXECUTION.json` 为 `f47c288f47c4cc25360ec6de4672b2db5ccca73a312182b45916052b8c17b45b`。后者明确记录 worker 退出码 **1**、终态 child_terminal。supervisor 完成封存不能改写为 worker 成功。

原 stderr 为 76 字节，SHA-256 `3a62245e44692949bb3f5abbfb43b2340c8b07d6d88758937e45480622dcb256`，记录 OpenBLAS 内存分配失败。失败前保存点是 HCSN `solver_returned`；冻结源码在该保存点后的首个 BLAS 运算为残差诊断 `A @ values`。这提供定位依据，stderr 本身不含栈跟踪。

## 已独立检查的内容

用 Python 标准库和 Fraction 直接从三个原 ZIP 的 IEEE 数值恢复所有原合同对象。检查了七份 focused input 与完整原包成员相同、源码/输入 SHA、HCSN 全 354 行的旧特征符号、posterior 两列精确差、原两行 F32 parent、原 μ、RMS 与缓冲 RHS，并逐字比对实际 F64 LP_ARRAYS。

保存解包含 60 个有限非负数。row1−row0 约定下，SciPy 约束为 `[+sH,-sH,-Mq]`，与 row0 加 δ/2、row1 减 δ/2 的写回方向一致。旧变量成本为 S·(u+v)，q 成本为 (S+ + S−)·a；历史内部 norm cap 仍为 None，实际字段准入预算仍为 4。

原 HiGHS 返回 status 0 / success true，仅说明数值提案程序状态。保存解的分裂变量精确成本为

```text
5883817553051648945476240972458735
/10384593717069655257060992658440192
```

向上包围为 0.5665910206366703。其对精确缓冲 LP 的最小 slack 约为 −1.2162943052163577e−16，因此不能把数值 optimal 标签当作精确可行性或精确最优性证明；这不替代后续对原未缓冲 μ 的实际 F32 guard。

## 未执行与可恢复范围

原 RESULT 只有 HCSN、attempts=1、head_readout_rows_completed=0；FIELDS 仅含原 `hcsn_prior`，没有 candidate。EWMA 的 LP_INPUT 与 LP_ARRAYS 均不存在。冻结程序在每次 LP 前持久化该表示的调用意图，结合 worker 已退出的记录，当前原单元的调用数为 HCSN 1、EWMA 0。

因此本次失败不能报告为“两个 LP 完成”，也没有任何 F32 或 guard 合格结果。已授权 continuation 须另行冻结并绑定上述原 RESULT：

- HCSN 只读保存 x，求解器重算次数为 0。
- EWMA 最多执行其尚未调用的 1 次原合同求解。
- 实际 F32 的 96 个字、两输出行逐字绝对变化成本、全部 354 行原 μ/γ99 guard、预算 4 与 q 非负/反对称必须重新从实际产物核验。
- 原失败文件不得覆盖；原 1 CPU/1 GiB 及原 guard 不放宽，旧四次 LP 与本族最多两次 LP 分别计数。
- 保存字段通过原合同，只形成旧 TRAIN 行的资格；独立新 seed 质量和生产采纳仍未获得。

独立程序及 JSON 在同目录：`independent_partial_review.py`、`INDEPENDENT_PARTIAL_REVIEW.json`。JSON SHA-256 为 `27d824a386e5f731d9ea2f2d23dd6c3e87f26dcd9eb27e6bfb5d94993f36a8f0`。本核查新 LP、候选 materialization、guard 调用、状态重放、新 seed 均为 0。
