# Omni sampler locality：实际资格结果

固定的 16 个有限案例全部完成资格判定，实际执行 30 次微型 Spy forward，低于预定上限 40。13 个最终 canvas 为 COMPLETE，3 个预定负例为 INCOMPLETE；后者均由 require_complete 明确拒绝，没有被隐藏或改为成功生成。

## 执行与来源

源码发布为 `fe6b79066f2f194555c9e88a72a2cfba7c394630`，冻结 SHA-256 为 `8b75863e5ff91ad11627d0b02c889930ef8a7928dc774f101c94673e8f56729d`。参见该提交的 [固定执行协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe6b79066f2f194555c9e88a72a2cfba7c394630/research/ndu_completion_20261219/omni_sampler_locality_fix_20261221/EXECUTION_PROTOCOL.md) 与 [完整预设案例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe6b79066f2f194555c9e88a72a2cfba7c394630/research/ndu_completion_20261219/omni_sampler_locality_fix_20261221/CASES.json)。

原任务取得权威 succeeded、真实 OS exit 0、完整且持久的输出收据。stdout 为 97 B，stderr 为 0 B。内部保存了 WNOWAIT 观察、实际 Popen.wait 0、最终 ECHILD 和完整日志关闭记录；不是只凭内部 passed 字段判断成功。39 项绑定身份在原执行首尾相同。

顶层原结果为 44 个 payload、1,109,561 B，内层为 37 个 payload；清单文件另计。全部原件、嵌套清单、源与旧结果通过逐字节回收。独立标准库审计从已保存事件和列表重新核对菜单、提交位置、完成状态及下列计数，实际退出 0，没有重跑科学程序。ACTUAL_EXIT.json、RESULTS.json 与原清单副本给出身份。

## 全部案例

| 案例 | 算法 | forward | 选中提案 | 值变化位置 | 最终状态 |
|---|---|---:|---:|---:|---|
| L01 | entropy | 2 | 2 | 2 | COMPLETE |
| L02 | maskgit_plus | 2 | 2 | 2 | COMPLETE |
| L03 | origin | 1 | 2 | 2 | COMPLETE |
| L04 | entropy | 2 | 4 | 4 | COMPLETE |
| L05 | maskgit_plus | 2 | 4 | 4 | COMPLETE |
| L06 | entropy | 4 | 4 | 4 | COMPLETE |
| L07 | maskgit_plus | 4 | 4 | 4 | COMPLETE |
| L08 | entropy | 2 | 2 | 2 | COMPLETE |
| L09 | entropy | 2 | 2 | 2 | COMPLETE |
| L10 | entropy | 3 | 3 | 3 | COMPLETE |
| L11 | entropy | 2 | 4 | 4 | COMPLETE |
| L12 | maskgit_plus | 2 | 4 | 4 | COMPLETE |
| L13 | entropy | 2 | 3 | 0 | INCOMPLETE |
| L14 | entropy | 0 | 0 | 0 | INCOMPLETE |
| L15 | entropy | 0 | 0 | 0 | INCOMPLETE |
| L16 | entropy | 0 | 0 | 0 | COMPLETE |

完整保存 68 个 token 提案，其中 40 个被选中提交、28 个未提交；另有 8 次位置抽样。L13 的提案仍为 MASK，因此选中 3 次而值变化为 0，不能把选中数当作有效完成数。L14 的 step_ratio=0，L15 的每块整数步数为 0；两者没有 forward，保留 INCOMPLETE。L16 已全预填，0 forward 正确判为 COMPLETE。

每案保存一次显式分类和一次 require_complete 调用，共 16 次 require：13 次返回、3 次预期 IncompleteCanvasError。总计 32 次 classify 是冻结调用结构“显式分类 + require 内部分类”的推导口径，并非新增插桩计数。

前三组与原保存记录的全部 13 个共同字段、共同配置逐项相等，包含完整 RNG 状态、历史、canvas、事件与 helper 计数。origin 保持原全局行为。新增非 origin 分支在保存记录中满足每行当前物理块的合法 MASK 集、逐行 quota 和选中提交；空行和空块不会借用其他行或块的槽位。16 案例均恢复 helper、multinomial 与 trace。

## 结论范围

资格使用真实抽取的四个采样函数和固定微型 Spy，未加载真实权重、未读研究数据、未进行实际大模型 forward 或训练。实际资格进程传递导入了 NumPy；独立保存结果审计没有导入 Torch 或采样器。真实词表质量、完整多模态模型、音频/图像解码与全局 NDU 最优性仍不由这批案例证明。

外层资格计时 3.9404067450668663 s，内部资格计时 2.4695723140612245 s；二者嵌套，不能相加。这是有限资格工作量，未测量实际推理延迟或速度收益。

本批所有负例、原完整结果与私有执行收据均保留。公开投影只包含必要业务身份和汇总，不包含主机私有路径、nonce 或连接参数。
