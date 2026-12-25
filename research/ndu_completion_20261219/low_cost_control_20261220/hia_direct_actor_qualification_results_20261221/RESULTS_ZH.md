# HIA 合成整数核：功能检查完成，外层资格未通过

本轮严格保留唯一执行的两个层级结果：内层 driver **exit 0**，完成声明的两次 build 和全部 **437 次 native 调用**；外层 wrapper **exit 1**，在执行后的进程元数据检查中失败。因此不能将整体资格写成通过。没有修改冻结输入，没有补跑或新增模型调用。[完整公开投影](PUBLIC_RESULT.json) 同时保存两个状态及私有原件的字节数和 SHA。

## 实际完成的检查

| 范围 | 实际结果 |
| --- | --- |
| 96×3 signed i64 合成点积、合法输入与相邻借用范围 | 399 次成功，输出与 Python 任意精度参照逐字节相同 |
| 输入/输出长度、extent、null、自有范围重叠、合成域拒绝 | 26 次返回预定状态，原输入/输出字节保持 |
| signed i64 零、负值、min/max 及可表示乘加 | 8 个独立进程 exit 0 |
| 预先声明的两次乘法溢出、两次加法溢出 | 4 个独立进程 exit −6（SIGABRT），符合协议 |
| 源、freeze、Hepta checkout、linker 前后身份 | 全部一致；固定 checkout 前后 clean |
| 外层执行后的进程子列表读取 | FileNotFoundError；整体 exit 1 |

全部 425 行借用 ABI 案例在 [cases.jsonl.gz](cases.jsonl.gz)，解压后为 1,740,947 字节，SHA256 `b1c1303f17e10738098c60db705aa01b297c103cf960fe84a8957dce2845a8e2`。原始输入、状态和前后字节均保留；这不是另一次实验。12 个标量探针的输入、正常输出和真实退出码见公开投影。

## 产物与身份

科学五源先发布于 `a9ac8b913047d48c5afb22139da99b7266684400`，freeze SHA256 `9b905ea69c4f8e9b6f3af5898c613259bda1670cb3b2a69b37b8770c3a925174`；外层 wrapper 先发布于 `5fe55b4ff2e0d23e3dd56aaca648139c0cf4c8c2`。实际采用固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`、CPython 3.12.16、GNU ld 2.44。

| 原生原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| actor.o | 49,352 | `96c5fdc17b41408ef789809f8a22e1e3d6532b67050f2802653c5332da28c8a9` |
| actor.so | 58,856 | `aff65d434b02b380fe1dd37dc4164e3bb5ecd9ccf6bc2edf56aa04c681909247` |

两次 build 的 object 身份相同；原 `.o/.so`、Core JSON、构建收据、命令日志、13 组 worker stdout/stderr/退出收据均保留在私有完整原件。内层 elapsed 2.586103105 秒，外层 2.705185397 秒；这些是包括构建与验证的总耗时，不是 actor 性能基准或成本收益结论。

## 外层失败与结论边界

唯一非预期失败发生在 driver 已返回 0 后：wrapper 尝试读取由其数值 PID 构造的 procfs 子列表路径，但该路径不存在。原始 traceback 完整保留。此处证明的是元数据检查未完成，不能推断存在遗留子进程，也不能用内层成功改写外层失败。具体进程命名空间/挂载原因尚未在本次执行中确认。

本结果支持固定合成域 `[-32768,32767]^96` 上该声明输入集合的 signed checked 算术与借用 ABI 功能一致性证据。它不覆盖真实量化 actor 的更大整数域，不证明原 F64 softmax 动作保持，不证明全后端 refinement 或全语言 soundness，也不构成自举编译结果。build 原收据的 `native_execution_qualified=false` 保持原文，有限调用结果另行记录。
