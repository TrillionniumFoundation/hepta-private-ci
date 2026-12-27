# V13r3：原生整数预检、fresh 质量门与同一事务 inverse

## 已完成的结果

本次独立生命周期已权威完成，exit 0。两个预先冻结的 Q147 候选都在首次参数写入前通过真实 HIA 原生整数范数门；随后实际读取原生输出组装完整 checkpoint，重新运行原 Actor 与完整 PMF。正例通过质量门，负例在完整质量评价后被拒收并自动调用同一 owner 的原生 inverse。两份完整 E6 父 checkpoint 最终逐字恢复，代码 lease 正常释放。

实验范围是原来已经曝光的 177 个开发世界和 independent、learned 两条固定法则。总计 307,936 次 Actor.predict、1,416 次 complete_pmf；没有新世界、求解器、梯度训练或生产采用。它验证了存储、真实预检、fresh 质量判定及失败恢复的接合，不提供独立确认集上的收益保证。

| 端点 | 两法则质量门 | 实际恢复原因 | fresh 调用 |
|---|---|---|---:|
| guard_rn32_v92 | 均值严格改善、pooled CVaR95 loss 不增加、期望 calls 不增加，全部通过 | QUALITY_PASSED_ISOLATED_TRIAL_RESTORED | 153,968 Actor / 708 PMF |
| naive_rn32_v91 | 两法则均值和 CVaR 门均失败，calls 门通过 | QUALITY_FAILED_AUTOMATIC_INVERSE | 153,968 Actor / 708 PMF |

负例的恢复由完整 fresh 质量拒收触发；正例恢复是隔离实验清理，未被算作负例回滚资格。两次都恢复完整 172,222 字节父工件 SHA256 `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`。正例候选为 162,020 字节 / `a7e7a611a340de372884e12b6225774e0a253b557130bdf9ec590e14fb5173ec`，负例为 162,027 字节 / `9832dfe478c6ea229095a04de79b2257d6f04c22abd36f9f1a0a9ee4910c6236`。公开包发布身份与结果，原 checkpoint 及逐字权重保留私有。

## 原生计算、来源与 owner 的边界

原生预检对真实有限 binary64 原字计算精确整数平方范数，检查固定 Q147 散布写集与 4,177 个保护字。两端点的实际原生结果均与独立 host 整数门相同，发生在任何正向参数页之前。原 E6 中心和半径保持不变；有限数按 `2^-1074` 缩放，66 个 64-bit limb 覆盖固定问题的范围，原半径平方

`501547100544088579179142412049 / 2^100`

对应整数阈值 `501547100544088579179142412049 << 2048`。完整来源、中心身份和授权输入范围仍由 host 绑定，数值范数比较由实际 HIA 核完成。

参数核按原字处理 F64 存储，没有把位复制称为 F64 浮点参数运算。whole owner、费用预留、checkpoint 组装、Actor、PMF 与质量判定仍为 Python。两端点使用同一新的 code authority，各自保留统一事务费用及完整 inverse；没有复制历史 lease，也没有通过新 key 重置正在进行事务的累计预算。

## 调用数、费用预留与实际消耗

| 范围 | VM | native | 说明 |
|---|---:|---:|---|
| 正常代码准入 | 4 | 4 | 原字页和整数门各自两个准入观察 |
| 两次真实整数预检 | 0 | 2 | 首次参数写入前执行 |
| 两次正向参数页和两次 inverse | 0 | 4 | 实际写集及完整父恢复 |
| 本次合计 | 4 | 10 | 不含历史失败和独立 host 资格 |

每个端点预留 109 秒 CPU，两端点合计 218 秒；这是收费上界。完整生命周期实际 wall 为 31.098382238 秒，父进程 CPU 为 3.772283742 秒，观察到全部子进程 user/system CPU 为 25.276131 / 0.370347 秒。六次真实事务 native 调用实际 wall 合计 335,539,051 ns、child CPU 合计 320,425,997 ns。原生子进程消耗已包含在观察到的进程成本内，不能重复相加。正常准入和此前失败费用单列，不能将本表当作整个研究的累计成本。

`COST_AND_NATIVE_RECEIPTS_PUBLIC.json` 保留六次真实返回、buffer 长度及摘要、原 context wall 和逐次成本；原始私有记录保留服务工件与 lease 全部身份。

## 保存的精确质量统计

下表仅将保存的 24 个精确 Fraction 格式化为十进制；完整分数原文在 `EXACT_QUALITY_STATISTICS.json`。公开包生成阶段只核对这些保存分数的 12 个指标比较，不运行 Actor、PMF 或新数据。

| 端点 | 法则 | 指标 | E6 父 | 候选 | 候选减父 |
|---|---|---|---:|---:|---:|
| guard_rn32_v92 | independent | mean | 0.212457411494 | 0.218585689913 | 0.00612827841901 |
| guard_rn32_v92 | independent | pooled_CVaR95_loss | 1.21700043438 | 1.21411752847 | -0.0028829059041 |
| guard_rn32_v92 | independent | calls | 4.43578327769 | 4.38648297687 | -0.0493003008216 |
| guard_rn32_v92 | learned | mean | 0.204138300136 | 0.210308836253 | 0.00617053611645 |
| guard_rn32_v92 | learned | pooled_CVaR95_loss | 1.21771121855 | 1.21477309152 | -0.00293812702858 |
| guard_rn32_v92 | learned | calls | 4.43587396107 | 4.38654943181 | -0.0493245292614 |
| naive_rn32_v91 | independent | mean | 0.212457411494 | 0.20707769169 | -0.00537971980364 |
| naive_rn32_v91 | independent | pooled_CVaR95_loss | 1.21700043438 | 1.23152756816 | 0.0145271337825 |
| naive_rn32_v91 | independent | calls | 4.43578327769 | 4.31718902775 | -0.11859424994 |
| naive_rn32_v91 | learned | mean | 0.204138300136 | 0.19831033994 | -0.00582796019623 |
| naive_rn32_v91 | learned | pooled_CVaR95_loss | 1.21771121855 | 1.2331614442 | 0.0154502256505 |
| naive_rn32_v91 | learned | calls | 4.43587396107 | 4.31702732213 | -0.118846638946 |

三个门分别约束收益均值、尾部损失和 calls，不以教师动作一致性代替 NDU 收益。它们与原 live RESULT 的全部判断一致。

## 原接口失败和最小修订

原 V13 在 synthetic code-admission 输入构造阶段触发既有 E6 中心门；第一次修订仅修复合成资格输入构造，生产中心门保持。r2 随后暴露真实接口错配：workload 为 141,225 字节，Core 为 70,153 字节，均超过既有 inline UTF8 的 65,536 字节上限。

r3 只让这两份精确冻结文档走已经存在的 `kind=path` 入口，仍在原授权 inputs 根内，不扩大 schema 上限。未注册的大文档继续拒绝；返回 artifact 的 SHA、十进制 byte_length 及不授予执行权限标志全部检查。正常 verify、emit、evaluate 与 adopt 保留。stage 在首次派发前补建唯一所需子目录 `inputs/preflight_admission`；旧未执行 proposal 保留，协议、科学输入和预算未变。

六项 host 接口资格实际通过：旧 inline 超长拒绝、真实 Session 路径分派、错误 SHA、错误长度、未注册大文档和扩大授权根拒绝。host validator 为 4.26.0，实际远端正式 validator 为 4.19.2；未把这项 host 资格冒称为相同二进制的 live 证明。最终 helper 原字 13,256 字节，SHA256 `397150913b5585935b9750acf8f086f4bac62076335e8988e427e0dcaead9c3e`。

两次历史失败的原 RESULT、完整 trace 身份、原控制任务和费用保留于 `HISTORICAL_FAILURES_PUBLIC.json`。原 V13 有 16 对 HIA 请求/响应，r2 有 19 对；每次已实际发生的两个 word-admission VM 和两个 native 观察均保留。请求/响应对数不等于 VM/native 次数。r3 是新的独立 namespace，未重放或覆盖原失败。

## 原件闭合与发布范围

原目录共有 622 个文件、24,184,639 字节。只读 after-only exporter 生成 623-member ZIP：11,069,355 字节 / `9363dd894215ccfab263667448eb63f586d85a69c67443af8f71acdcc949ce3f`。完整原件清单 157,769 字节 / `ecda48538a8cb4b8fb7ce0ba194f8f535eb95e8b174c791b8a6197944dcfbd80`。远端逐成员 CRC/SHA、原目录元数据和内容前后检查全部通过。169 个固定版本区间已全返回，并在独立 V8 会话内逐块及整包重新计算 SHA256，一致；没有新增科学调用。

原 live RESULT 为 81,647 字节 / `396fbed9d79e199b235099abc784fa2c3f6a387c9c565a045a68243134a49f16`。工作区当时 offline，完整回执和取回字节保留在 functions store，原远端归档继续存在。公开包由固定远端原件直接生成，不以记忆重建模型或科学结果。

公开清单包含完整本报告、安全结果/成本/质量投影、精确统计、完整父恢复身份、lease 释放结论、最终 helper 原字、路径修订 diff 和六项 host 资格原结果。完整 checkpoint、逐字权重、机器配置、认证数据和私有服务 endpoint 不在此包。此轮关闭固定 Q147 两端点的首写前整数门与质量失败自动 inverse 接合缺口；独立确认、联合 Q/B 策略、更多 HIA 原生算术以及生产采用仍须各自证据。
