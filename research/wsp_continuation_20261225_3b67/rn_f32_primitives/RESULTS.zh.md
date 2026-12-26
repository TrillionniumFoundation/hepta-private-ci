# 整数 HIA RN-F32 原语：q1 失败保留，q2 固定资格通过

## 已获得的结果

在固定 Linux x86-64 / LP64 环境中，使用既有 HIA 整数类型与指令实现的 F32 最近偶数舍入加法、乘法和固定 64 项点积，已经完成一次实际 Core 与 native 资格。三个数值入口分别为 `f32_add_rne`、`f32_mul_rne`、`f32_dot64_rne`。q2 实际任务可信退出码为 0，原 EVALUATION 同时确认计划完成、报告完整和子执行终止，结果为 unchanged，未作 adopt。

固定案例总数为 481；每个案例在 baseline Core、candidate Core、baseline native、candidate native 四组观察中，都与先行构造的独立 Fraction 参考逐字一致。两侧使用同一冻结二进制，作用是验证执行路径及数值合同，不构成两种算法的质量比较。

| 函数 | 固定案例 | Core 两组调用 | Native 两组调用 |
|---|---:|---:|---:|
| F32 add | 234 | 468 | 468 |
| F32 multiply | 234 | 468 | 468 |
| dot64 与长度拒绝 | 13 | 26 | 26 |
| 合计 | 481 | 962 | 962 |

没有模型 forward、梯度、优化器步骤、owned-slot 调用或交易调用。这次结果没有测量模型质量，也没有证明 ACT2 或 Torch BLAS 等价。

## 数值合同与证明边界

标量入口接收 F32 的 u32 原字，返回打包 u64：高 32 位为状态，低 32 位为结果原字。非有限输入返回状态 1，舍入溢出为无穷时返回状态 2，失败低字为 0。支持 signed zero、渐进次正规数和 ties-to-even；没有饱和替代或容差比较。

dot64 接收 512 B 输入（64 个 little-endian 输入字，随后 64 个系数字），输出恰好 4 B，返回既有 borrowed-byte ABI 下的 Core u32 数值状态。顺序严格为从 +0 开始的 64 步左折叠：先 RN32(mul)，再 RN32(add)。没有 FMA、重排或实数点积一次舍入。任何中间数值溢出立即拒绝，即使后续实数消去本可得到有限结果；错误输入或输出长度返回状态 3。所有失败都保持输出 sentinel 原字。

原语使用 u32 / i32 / u64；乘法整数尾数积小于 2^48，扩展加法尾数小于 2^28。既有 checked 左移只检查移位计数，因此证明单独约束值域，不能把指令名当作防截断证明。jam 的 d=0、1..63、d≥64 分支避免移位 64。异号消去、次正规数归一化、半点和溢出中点在证明与固定边界案例中分别处理。

这里有三种证据，范围不同：算法证明论证整数公式；独立 Fraction 参考提供冻结测试的期望；实际 Core/native 观测验证固定 481 例。编码验证使用同实现的重发，不是独立的完整编译器 refinement 证明。该批测试也不是全部 F32 输入空间的穷举。原 native build 仍明确列出 linker、loader、libc 和硬件等信任假设。二进制还导出数值辅助函数，不能称所有 helper 都是私有符号。

## q1 为什么失败，q2 改了什么

q1 已实际构造 481 个参考案例，随后在 workload 工件进入服务前被客户端 schema 拒绝。原因是官方 Session.artifact 默认的 UTF-8 分支最多接受 65,536 字符，而该固定 workload 的 canonical JSON 为 71,662 字符。

完整 q1 journal 只有 describe、read 和 cost artifact 三个完成调用。原 SQLite 中 contexts、execution_budgets、slots、leases 均为 0，requests 为 1、costs 为 3。因此 q1 的 Core/native/build 为 0 有原始证据支撑，不能仅按耗时推断，也不能把服务成本写成 0。

q2 只在本地资格入口派生 Session，将同一个 workload 对象通过官方已有 path 工件分支提交，显式指定 own output root、文件 SHA 和精确 max_bytes=125523。其他 Session 方法和官方服务源不变。q2 再次构造 481 个 oracle 后，先要求 ORACLE.json 与 WORKLOAD.json 的全部字节分别与 q1 相同，再允许进入 HIA。它没有删除例子、改期望、增加容差、改 provider 或放宽原入口上限。

q1 和 q2 的 oracle 构造总数因此为 962；这是参考构造计数，与 q2 的 962 个 Core 和 962 个 native 调用分开记录。原始 q1 文件前后不变。归档过程中一次 costs=0 的错误断言，以及恢复准备阶段一次 .sqlite / .sqlite3 路径拼写失败，都以原日志保留；二者没有新增数值执行。

## 实际时间与成本口径

| 项目 | q2 实际值 |
|---|---:|
| coordinator wall，包含清理 | 12.793561487 s |
| coordinator CPU | 2.320583554 s |
| 初始化 | 0.144484364 s |
| 481 个 Fraction 参考构造 | 0.020764358 s |
| 官方 ledger 的 native child wall | 0.195364544 s |
| 官方 ledger 的 evaluation-through-report | 10.206941954 s |
| 清理 | 0.002142113 s |

这些时钟覆盖的阶段不同，不能简单相加。coordinator CPU 不冒称包含所有子进程 CPU。原主 alarm 的 300 秒范围只覆盖主体，取消 alarm 后的清理单列；外层 600 秒 supervisor 才覆盖整个任务。

实际有 1 次 candidate import、1 次 Core admission 请求、1 次 emit、1 次 encoding rederivation、0 次零工作负载评价和 0 次额外数值 probe。完整 journal 有 45 个 intent/response 对：4 artifact、1 context、1 candidate、2 verify、1 emit、1 evaluate、1 describe、34 read。最终 SQLite 有 45 条完成成本记录、10 条完成的 mutating request、1 个 execution budget、0 leases。

名为 FULL_COST_LEDGER 的官方产物本身明确是 observed request prefix，含 12 条前缀记录。最终 SQLite 的 45 条成本与它分别保存，不能将该前缀当作完整搜索成本。原 ledger 也保留 external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false。本报告不从单次原语资格推导训练加速比或模型收益。

## 精确身份与复核

实际 native image 为 30,456 B，SHA256：
`adbe1f4cbb6ef8336a38163d6b7cfbd3d6ba738952de88d9e7fe6074c88d640d`。

q2 RESULT 为 2,963 B：
`961e97597fa920d6c7e253044eb83b8afb1cf3f1bb88c16b0f5b3b08712c76d1`。

完整私有原包为 1,420,883 B：
`38626fd610606221a94a9efe5474ee63dcd88ddd81b59a9c3c13867f87225cfa`。
它包含 166 个 payload，另有完整逐成员 manifest；q1 原包以原字嵌套保存。全部官方 journal、1.90 MB 观察、SQLite、native binary、源、审批、失败和可信终态均在私有包中。

公开代码与原 QUALIFY/PRIMITIVES/REFERENCE/CASES/证明保持原字。公开 protocol 只提供明确标注的路径去敏派生表示，保留原协议 SHA，不把派生文件当作执行协议。VERIFY_RECORDED_EVIDENCE.py 只检查现有归档、四观察、journal、数据库副本和退出见证，不重算 Fraction、不载入 HIA、也不运行模型或 native。该 helper 在发布准备时仅做 AST 检查，实际独立审计结果由执行者另行记录。

## 下一步可以做什么

这一步闭合了有界 RN-F32 原语的实际执行资格。下一切片可固定现有 base256→2 与 A64→1，单独捕获原 eager Torch 的 base 和 inner-A 输出，然后让 HIA 只评价 RN32(B*t) 后 RN32(base+product)。它仍需独立冻结真实缓存捕获、顺序和字节比较协议。当前没有执行该捕获，也没有将候选 B 的评价、完整 encoder 或 v2 F64 softmax 宣称为原生完成。
