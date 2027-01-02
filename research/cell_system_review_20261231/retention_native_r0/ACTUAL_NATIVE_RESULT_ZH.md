# Retention HIA 原生 R0：实际执行与独立原件复核

本结果把上一阶段已证明、已在参考算术中核验的窄域 Bernoulli 保持投影，推进到固定官方 HIA 编译器的真实 x86-64 执行。源程序没有因参考结果改变。执行封套在开始前已保存；原进程退出码为 0，完整原始调用记录和原生镜像均保留。

## 实际关闭的缺口

| 项目 | 原始结果 |
| --- | --- |
| HIA 源码 | 9,051 字节，SHA256 `e560ffbe1842106f3b5ee8eb0683f2642050e83095f6eb99b0238065704e6d9b` |
| 官方编译器 | Hepta `dc7c2d68440cc030426054e19665b6f20a85290a` 的 245 个 Python 源、4 个 ABI 资源及 pyproject；250 件逐个核 Git 对象和完整字节 |
| 编译路径 | 官方 hosted direct x86-64 emitter；GNU ld 只链接原机器对象 |
| 实际调用 | assemble 1、build 1、emit 2、compile 1、verify 6；第二次 emit 是官方 compile 内部的独立重导出核对 |
| Core | 2 个函数、14 个 block、141 个操作/终结项，18,762 字节 |
| 原生镜像 | 21,984 字节，SHA256 `0633c567df2308880aace69e398214fa924c8bc1ed710af5569a0e70e384356d` |
| 原始向量 | 5,011 个：4,984 个数值成功、27 个预期 Core 拒绝 |
| 幂等性 | 对全部 4,984 个成功向量，把所选值作为新 candidate 再调用；所选概率和两端点保持，candidate 回显按新输入改变 |
| 额外 ABI | 12 个拒绝：三个 loan 各自的超长、非空 null、地址加法溢出，以及三对 live-range 重叠 |
| 相邻区间 | 两个共享分配内的相邻、不重叠区间均成功；零长 workspace 可与其它区间起点同址 |
| 总原生调用 | **10,009 entered / 10,009 completed**；9,970 success、27 Core refusal、12 ABI refusal |
| 独立读取 | **139,873 项检查**；读取阶段 compiler/native/model 调用均为 0 |

5,011 条 BASE_RECORDS 共 3,055,356 字节，SHA256 为 `c1e94ff265ecf517c204e501f6bd7eff2c4eb4e892a5841db61ec61114cc40e6`，与执行前冻结的完整参考记录逐字节一致。不是只比较一个 score 或摘要。

独立读取还用精确 Fraction 解码全部 4,984 个原生成功输出，检查两个标签的保持不等式、binary64 内向端点的紧性、原 parent/candidate/divisor 回显、两个闭式整数端点，以及每次最多 110 步的搜索读数。全部 CALL_INTENTS 与 CALL_RETURNS 的 10,009 个连续身份、owned-buffer 前后完整字节、返回码和 ABI 分类分别核验。独立读取没有再次运行候选。

## 算子合同及数学作用

输入为 40 字节，输出为 96 字节，workspace 为零字节。正式使用的是同步 borrowed-buffer ABI；导出上限取 97，使 Core 可以明确拒绝 97 字节输出，再由 ABI 拒绝更大的 loan。正常返回为 96，输入错误为 `0xffffffff`；ABI 高位状态另行区分。

在 p∈[1/128,127/128]、整数 d∈[2,2^32−1] 的范围内，β=(d−1)/d。两个标签同时满足

- q ≥ βp；
- 1−q ≥ β(1−p)。

因此，同一给定历史下任一标签的单步 excess log-loss 不超过 −log β。与前阶段证明相同，这个结论可以保护已接受的输出分布，并允许在约束内部继续优化；它不产生正收益下界。父模型若已是真实条件律，任何改变都不能保证严格改善期望对数损失。跨代和跨时刻还需累积保持预算，不能每代重置。

单字整数计算使用 D=2^59 和精确 P=Dp，求得 L=P−floor(P/d)、U=P+floor((D−P)/d)，再向内定位可表示 binary64 值。没有用宿主浮点计算代替 HIA 原生算子，也没有因浮点近似而放宽保持条件。

## 原始执行边界

原始父进程 RESULT 写入前 wall 为 4.955560952992528 秒、父进程 CPU 为 3.9654399350000005 秒；子进程 CPU 为 0.797922759 秒、wall 为 0.8016029389982577 秒，最大 RSS 为 41,764 KiB。不同计时范围分别保存，不能相加冒充包含编译、链接、传输和研究准备的全成本，更不能据此宣称端到端性能优越。

实际镜像通过官方 sealed-image loader 装载，校验实际符号映射；子进程使用原 parent-death 与 CPU/地址空间/文件大小边界。父进程以原 child 的 pidfd 管理异常收尾。正常返回先保存全部 owned buffer，再检查内容。259 个冻结输入在执行前、构建后、执行后保持同一字节身份。16 MiB 的原结果总量上限保持，实际受 CLOSED 索引覆盖的负载为 13,650,715 字节。

原 build receipt 的 `native_emitted_not_executed` 保留其生成时的原义；后继 RESULT 和原件才说明这次有限原生批次成功。没有把原编译回执事后改成更强的结论。

## 完整复核材料

- [RESULT_R0.json](RESULT_R0.json) 和 [NATIVE_RESULT_R0.json](NATIVE_RESULT_R0.json)：原始结果。
- [独立读取结果](readback/INDEPENDENT_READBACK_R0.json)与[当时实际执行的读取器](readback/readback_original_r0.py)。
- [COMPLETE_RECORDS_TRANSPORT_R0.json](COMPLETE_RECORDS_TRANSPORT_R0.json)：UTF-8 JSON 中的完整 ZIP base64，解码后为 579,910 字节，SHA256 `d44f6b9e1a290d78902cfed56ee13b03ac37745724f14622e1ae80bee15729a6`。ZIP 含六个完整负载与内部索引：BASE、IDEMPOTENCE、ABI、每次 intent、每次正常 return、原 retention.so。
- [完整记录索引](COMPLETE_RECORDS_INDEX_R0.json)、[上游250件源码身份](UPSTREAM_SOURCE_IDENTITIES_R0.json)、[公开范围与原封套身份](PUBLIC_SCOPE_R0.json)。
- [上一阶段的 HIA 源码](../../../tools/hcsn/retention_projection_r0/narrow_hia_r0/bernoulli_retention_narrow.hepta)及[数学证明](../../../tools/hcsn/retention_projection_r0/narrow_hia_r0/THEORY_AND_BYTE_CONTRACT_ZH.md)。

原私密归档另含宿主环境、原命令、精确协议、完整链接输出、源前后清单、终态和预执行归档；没有把账户或路径信息放入本公开记录包。公开 ZIP 原件本身可直接独立核验；原读取器同时校验原私密封套，因此复跑该原读取器还需恢复其协议所绑定的参考记录。重新执行同一候选应登记新的 attempt，不能把新跑结果替换这个原 R0。

## 开放项

这次关闭了这个窄域算子的固定原生调用面板。Core-to-machine 的通用精化、整个 worker 自举、任意概率域、多类别生产实现、模型参数编辑后的状态迁移、原学习 owner 的真实采用、下一任务净收益和自主 RSI 仍各有独立验收条件。整个批次没有 VM 调用、新业务样本、模型训练或 owner 采用；这些 0 均保留。
