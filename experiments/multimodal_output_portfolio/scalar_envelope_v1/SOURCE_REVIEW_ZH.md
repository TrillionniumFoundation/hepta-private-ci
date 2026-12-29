# 七参数 envelope 实现：源码阶段审阅与交接

本件实现了 stdlib 七参数 evaluator 和 CPU float64 的 Torch 一阶 custom value VJP，并冻结单独的小型梯度资格。当前只有源码、身份、AST 与静态整数计数；没有 import 候选/Torch，没有执行 solver、参考 FD、模型、训练或 H。原 80-case forward qualifier 未被改动。

## 实现核对

envelope 的 tuple 顺序严格对应 B、δ、Δ、ρ、λ、β、service_cost。按已采用的 envelope 证明逐项核对：B 包含归一化曲线分子和分母及费用；δ 包含均值和方差；Δ 同时包含两个 H 以及风险前乘时钟和 variance/Δ；ρ、λ 包含 late 与 root；β 包含完整风险；价格由 −B(4u+w_L v/H'_late)/H'_root 给出。根值与 controls 来自同一 profile 的同一原结果，逐字复用 adopted core。

Torch forward 显式逐行调用 stdlib evaluator，各行 driver 各自计算。返回单个 value tensor，保存七坐标梯度用于 backward；非 Tensor observer 的梯度返回 None，输入梯度按上游 cotangent 逐行相乘，再由 autograd 累加到共享上游参数。支持单 profile、任意非空 batch shape 和非连续输入；范围限定 CPU float64、一阶 reverse VJP。没有声称 controls 导数、double backward 或编译/向量化转换资格。

source review draft 已先交 immutable blob 0e69c63fcb50fce1e663480c66ac5f536708bb20。随后增加的首错记账小修：将 torch_value_forward_begin 事件移到 forward 函数首部、输入 guard 之前，以便错误 dtype/shape 时也保留实际 forward 尝试。数学公式、正常调用数、菜单和容差均不变。原 draft Torch 文件、精确 DRAFT_TO_FINAL.patch 和 draft 工具回执均保留。

按 Root 完整阅读后的要求，最终修复 evidence.error：先登记 type/message/diagnostics=None，再处理 diagnostics；处理失败作为带位置的 cleanup 留存。write_json 已有 primary 时发生的 close 错误也强制列为 cleanup，避免原主异常尚未向外传播时被抢占。qualify 的主流程、source_after、finish_result 以及 trace 的 fsync/close 均标明位置。这些修改不改变 solver、数学、固定菜单或容差。before_root_error_fix 的原件和精确 ROOT_ERROR_FIX.patch 保留。

## 固定资格的有效覆盖

五个 profile 不是运行后挑选。第 5 件用 β=λ=0 的解析方程构造真实最优 carry 接缝；正/负价格扰动跨越两侧，不能用非最优 helper 接缝冒称最优 envelope 已覆盖。left_boundary 的 4d>M(0) 给出独立解析端点保证。零费用、λ=0、β=0 用预定域内二阶单侧 FD，其余用中心 FD。35 个七参数方向共 70 次新重优化。

Torch batch 刻意使用不同 driver 与非连续输入，并使用正负非零 cotangent。标量 case 检查零维 shape 和广播。三参数共享 encoder 同时影响三个 profile 的七字段，有独立 stdlib 映射、显式参数链、三个 θ 方向的完整重优化 FD；因此验证的是实际共享累加，而不是只比较同一 VJP 的两份拷贝。校准 loss 的梯度单独核对，value sensitivity probe 不作为训练目标。

静态展开为 102 core solves、14 七参数 envelope、custom value 3F/3B、encoder functional.linear 1F/2B、4 autograd 请求、0 更新。正常完成须有 102 项资格检查；已完成本地静态检查的精确数量及原件见 STATIC_AST.actual.json；它们只核身份、AST 和静态计数，不是上述数值资格。

## 证据与资源

所有 102 个 core 结果保留完整 trace/counts；差分和 VJP 的正负结果均保存，不只存最大误差。数值比较失败仍继续消费固定菜单并留负结果；真正异常/预算拒绝则停止，保留 primary error、diagnostics、当前 case、未完成事件和实际前缀。

TRACE 上界 8 MiB、单事件 64 KiB、RESULT 1 MiB、PLAN 64 KiB。120 秒仅是合作门。Root 已授权基于 Colab busy 与 Kaggle HTTP_ERROR 的 ROG fallback：现有 Torch venv，600 秒、CPU100、2 GiB，独占 ndu-scalar-envelope-282018-v1。紧凑 launcher 从启动 -I -B，部署并全文核身份后仅一次 in-process runpy；无子进程、安装或 warmup。本 agent 不调用派发工具。运行源 10 件加 SOURCE_FREEZE 共 11 件部署原字；完整 payload 和完整请求分别≤256 KiB。

launcher 记录真实已创建文件、源码前后 metadata/hash、实际 runpy 尝试、真实 Python/Torch init 身份以及全部产物 index。成功必须接合 102 checks/23 项精确工作计数及三份科学产物；失败保留首因和完整已观察前缀。LAUNCH_RESULT 的自身 bytes/SHA 由最后 stdout 给出，硬帽导致未收口时以 H 原日志/状态为事实，不推断完成。目录已存在时不覆盖或向旧目录写结果。原云失败仅为 Root 报告的路线依据，不冒充本 agent 独立取得的原件；运行身份也不冒充历史 runtime pin。

## 训练语义与局限

七参数梯度是 reported profile 的问题敏感性。已知价格、预算、偏好和 clock 是真实任务配置，不应为提高模型自报 NDU 而任意学习；未知环境估计需独立校准/观测约束，真实评价仍按实际外生量计算。当前 encoder 是纯数值 fixture，全部七字段的移动仅用于覆盖链式法则；没有一次优化更新，也不报告任何生成优势。

当前层没有新增独立的质量生成参数；不能把 B 的归一化曲线导数冒称生成器改进。将来训练真实 decoder 时必须保留其直接质量 partial，并在固定真实效用/计费规则下评估。改变同质性、law 或控制可行域后，原二维全局性需要重新证明。

F64 solver 的观测 argmax 和根残差意味着这里只提供近似 envelope；formal_gradient_certificate 仍 False。下一次资格即使通过，也只是固定有限样例的数值和接口证据，不是舍入区间证书、全神经参数最优或自然任务优势。
