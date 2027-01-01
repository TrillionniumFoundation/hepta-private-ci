# HIA saved8：V3 已保存实际审计的保全

## 实际结果

根节点按已冻结 `ndu-r394-hia-saved-byte-audit-v3-once` 只执行一次 V3 离线审计。原工具响应 chunk `8963dc`，exit 0；外层记录 launch_attempts=1、popen_returned=true、termination_confirmed=true、child exit 0、主错为空、次错为空。此次保全过程只读取现有原件，不再次运行 auditor、HIA、VM、native、solver、模型或 H。

原 AUDIT_RESULT.json 为 474167 B / 85408348fab985a2339cb2e474a80877c49f0b3b5d22be28bdbf68b3f920bde9，状态 `PASS_SAVED_BYTE_AND_SCOPED_SEMANTIC_JOIN`，2112/2112 保存谓词通过，input_before/input_after 各 280 件。原 outer RESULT 为 4768 B / c3e212e4e6f06b4ae660be13f0a8e9b511b382dc8d698ddaf2df34f2c44b842b。child 原 stdout 159 B、stderr 0；outer-tool 原 stdout 195 B、stderr 0，逐件保全。

预先根审为 ROOT_V3_REVIEW.json，1151 B / 64702855d0ec7f1d0a9aa2c7daee485eb4cb25d513e6f0d9cb69fc8b90f899a7。V3 原源码包 `6130da3136c68d9405186e3a7449739865b0abe1`（1858667 B / 24813185e392b3db096c1be5f56c34652be775e601a75c64b6243207b36bc9af）完整保留。

## 已接受的范围

接受的是已保留字节、精确 u64 判定、指定 context/workload/编译产物/receipt 的接合，以及规范非负整数计时字段。原 context 为 `ctx-535f9ead1fb0487582e43dff4bf38ac6` / `830d2d8bfdbd466bf967fc071f3568a6bef7f3d10cd17cf0d859ff0764323473`。

原 measurements 中两臂各 8 native 与 8 VM，0 warmup、1 repetition，各 4 true/4 false；共 16 native 与 16 VM 观察，8 项输入中 6 项不同。两臂绑定同一 native ELF，不据此主张优化收益。原独立 refinement receipt 的 all-input 结论仍仅是该 unsigned scalar acyclic Core/x86/ELF 模型范围，依赖已列 caller/loader、Python checker 与 Z3 受信前件，不是完整语言或硬件定理。

计时源闭包仍未绑定。保存 reference_wall=936462730 ns，两个 reference subprocess wall 之和=935365808 ns，差=1096922 ns 仅是观察到的算术差，不是接受条件，不证明同一时钟包围关系，也不归因为 overhead 或费用。没有把原等式改成不等式以获得 PASS。

全局账本完整为 1910668 B / 512dada0b74ac66330927e91a8a918f8da7401d8c6e91c45a7ca9ddb771ae5e5。公共 Git 只保该 context 的四条记录、原限定汇总与全账本身份/元数据；全局原字和原分页收取记录仅放完整私有 Library ZIP。原 null external/adoption 字段、external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false 均不补零或升级。`economic_fee_admitted`、`physical_generator_law_fee_admitted`、`installed_worker_clock_source_bound`、`same_clock_enclosure_relation_proved` 均保持 false。

## 失败历史不覆盖

V1 把共同费用 Band 错读成必须 lo==hi，原失败实际仍为 430420 B / e77030ff5f2ada578c502178870a7d5c174787ecf01042909c410f43bc372bb5，1875 项中 1874 通过。V2 修正该误读后，原失败实际为 460406 B / 3a28bb95ce0882c23d69f2db35c8431c247e9280902bf5d134cb263da0a94c76，2085 项中 2084 通过；首错是没有对应原 worker 源合同支持的 reference wall 精确求和假设。

V3 删除该无来源等式并分别验证/保留原规范整数，修正 ledger 字段读取名；没有删有来源的约束、没有填未知值、没有更改原 HIA 数据，也没有重放 HIA。V1/V2 的原源、差分、失败输出、退出码、双流及源审记录全部留在原目录与完整私有归档中。旧丢失 read receipt、ENOSPC 前缀和新只读补取的身份边界继续由原 audit 的 capture-gap/provenance 记录表达，未伪造补回。

## 本次保全方式

保全脚本只使用 stdlib 读取保存文件，核完整长度/SHA 与稳定 fd/name metadata，检查保存结果的状态/计数/前后身份和原输出 pin，再封存原目录与 280 个已记录输入。解释器也作为原输入字节保全；其后续归档读取不等于再次执行审计。完整输入映射记录原路径、实际归档成员与原 pin，当前归档读取 metadata 与原执行 metadata 分列。

公共包含 V3 原 actual、根审/派发/双流、该 context 的产物、完整 V3 source-review 包和保全清单。私有 ZIP 另含全局账本、分页原响应、所有保留历史、完整当前目录及缺省目录外的原输入。完整原件未重新序列化；JSON 解析只用于独立检查和索引生成。所有归档成员均全读回并核 pin/CRC。没有原普通 ref 更新。
