# HIA Riccati exp40：原生执行与独立实际复核

本目录保留同一个冻结恢复候选的完整 9,840,952 B 实际包，以及 Root 的独立复核。通过的是有限标量数值核：一次 ELF 加载、109 次调用/返回，其中指数入口 29 次、组合端点入口 60 次成功，20 次越域/ABI 拒绝。

## 实际结论

Root 对原始执行身份、全量字节传输、103 件源身份、98 件固定运行时文件及首末一致性、原始调用缓冲区和双 canary、全部返回词完成独立复核，最终 2,763 项通过。89 个成功结果分别用 BigInt 整数递推和精确有理 Taylor/几何尾包围重新核对；60 个组合结果也核对完整交叉端点包含关系。Root 没有再次调用 H、编译器或数值目标。

全部 73 个非零指数返回的 series terms 合计 2,920。12,619 次私有 helper 调用数来自冻结 CFG 推导，没有被运行时逐次插桩；不能把它写成额外实际测量。20 个拒绝保留完整 caller frame，正例保留输入与两侧 canary。

实际共享 ELF 为 120,480 B，SHA256 6f52921343211c3d121b7b2e955f018e13734908a93c7a33a79a3e51f79def1b。三个阶段的原始 H、完整 stdout/stderr、原请求和 34 个完整输出原件都在包内，不以汇总表代替原字。

## 数值域与实现

Q=2^32，S=2^48，D=2^38；指数 u 在 [0,54Q]，x=u/D 不超过 27/32。非零分支执行原 40 项向外取整递推与几何尾界，保留 width≤54 和 upper<5S/2 的运行时检查。指数 frame 为 64 B；完整 Riccati 组合 frame 为 104 B；私有 heap 峰值 752 B 不含 allocator 元数据与 stack。

原 HIA Core 直接 x86-64 emitter 和原 GNU ld 生成 ELF。浮点 exp、Rust 参考、模型训练、encoder、fit、图求解均未参与本次执行。数值域全输入包含关系的解析论证见包内 source/CONTRACT_PROOF_ZH.md；有限 native 结果不构成整个后端的形式精化证明。

## 必须保留的历史和审阅修正

旧 emit 1a2bb25efa5-49c7-432d 的历史执行结果仍是 unknown。官方 retirement 仅禁止未来同旧 key 启动，不证明旧业务效果已经撤销。恢复使用预先冻结的新私有根，原 namespace 的109件文件及旧父94件文件首末保持。

本次取回过程发生三次 binary read 错误和一次后台 read 失败；原文完整保留，随后从同文件、同 pin 取齐。没有因此重跑数值任务。

Root 审阅器的首次异常来自把已保留的 SSH 错误响应当成功 JSON 解析；修正后全量审阅中的三个路径/元数据比较仍报不等。逐项确认：旧 namespace 清单使用相对路径，原 receipt 用 version 元组，GNU ld 已在冻结记录中解析到固定的 ld.bfd 路径。严格保留原内容 hash、目标元数据和首末一致性，按这三个既有表示修正比较，最终通过。

ROOT_REVIEW_INITIAL.json 保存这三个初始不等；ROOT_REVIEW_CORRECTIONS.json 保存定向复核。最终结果是一次完整复核加三处元数据复核，没有重复数值参考计算。三个审阅器源码均保留；ROOT_REVIEW_FINAL.js 是便于后续复现的完整修正版，只做过语法检查，本轮没有再完整执行它。

## 重建与范围

按照 DELIVERY.json 中 parts 的 index 顺序，无分隔连接 ACTUAL.part*.txt，验证每片及 whole 的字节数和 SHA256，得到原始 UTF-8 JSON。原包完整134成员；member content 按各自 encoding 还原，再核对 bytes/SHA256。分片只是满足仓库单 blob 大小限制，未压缩、删减或替换任何内容。

该结果关闭本候选有限数值核的真实执行/原字回收/独立复核环节。counted joint/DAG typed port、合法宿主原生调用、私有 episode 工作账户及自然多模态模型的校准仍是后继工作；未声称其已采用本核，也未声称训练或物理计费有速度收益。
