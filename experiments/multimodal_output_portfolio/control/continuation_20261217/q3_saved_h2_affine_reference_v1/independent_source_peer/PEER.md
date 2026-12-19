# Q3 保存 H2 affine reference：独立静态复核

结论：在固定有限保存数据 reference、只读原件和既有资源范围内，未发现本次适配的静态阻断。新 source 未由本审阅执行；此结论不是 Q3 新 reference 的实际通过结果。

## 固定原件与阅读范围

- 准备包 7b5c5aa633af2c8c7ebe11340b23b7a5d27ab215 的八件全文原字已正常 Git 取回，独算 bytes/SHA256/Git 身份一致。
- 新源 be7d0f7dd451d4f37dfe63275e0b4a6bcf5e7294，533 行 / 29,968 B / SHA256 cf27116e2a4283dc5f4fb60aa8886d52b4168b9dc9469cb67598a571d76e9555，已分段全文语义阅读；合同 42 行、I/O、PROCESS、CREATE 全文已读。
- 原 Q1 source 2f1d5c7bd1ab5ad7ade12bc63d456abfb09eacc5 本次重新全文取字，沿此前完整数值审阅，不冒称重新运行旧 reference。原 PROCESS a283560594b6d2ce4ea5f1b4e79afab1e6ce921e 已重新完整取回。
- 21 组差分 f0734707f76987a55d9048512a64964b28d5661d 按各中间态位置正向及逆向逐字恢复，含一个空 after 删除。24 个原定义保持字节一致，包括所有 Fraction/U/Z/Q32、actor mix、evaluate、Sink、hash/read_member。
- 本次另取完整实际 Q3 manifest62b4b171、decision0e169eb5、verificationd4f5fb85、functional_models77f0837a、preservation receipt2652baaf；完整原字身份已核，相关身份/门字段逐项核对。源 W/T 当前读取使用我已完成的 Q3 全文审阅和保存 schema；不重新冒领模型数学广审。

## 真正适配语义

- 32 树 JSON 各自固定 size/SHA 共 2,749,229 B；连 verification/decision/functional_models/outer 共读取 2,855,970 B JSON。32 项 source pins 与实际 outer 字典逐一相同。
- 外层原 123 entries+self=124、原字总量 28,652,308 B，完整 STORED ZIP 28,672,408 B / SHA256 2a06e048ebf102e8e2687eff79dee5c80e7cab041aff2fa475ff2b02b4c9f4ac 与真实 receipt 相同。124 个 receipt member 的 bytes/SHA/stat/单链接与 outer 对应一致。这些是原收件元数据交叉核，不称我已接齐该 ZIP。
- 前16个 reference 树是原 Q1 train/eval metadata；其 bundle 保留原 generator_joint_gated/train_initial 或 eval_initial 路径，在 Q3 ZIP 中没有相应旧 bundle。新源码明确区别并拒绝虚构该成员；本程序不重哈希旧媒体 body。
- 新16树按 memory schema 校验 c 与 root h 原词/SHA、node memory hash、public h 和 pre-innovation head 参数。text 取 c，其他模态取当前 h。新 bundle 的完整身份必须出现在固定 Q3 outer 表；本程序仍不解码/重评分媒体。
- 正常原 Q3 COMMIT 的旧 ef11/current-h 和新保留95899/text-memory、两 functional IDs、完整五 source SHA 与实际三原件相符。去掉旧 Q1 HOLD-eval 相等断言是必要的数据角色变化；现保存 train 和 dev 各四差及全部原 dev metadata，未从 dev 选择 profile。

## 数学与数值边界

- 四 profile 仍为 beta∈{0,1}、kappa∈{0,1/4}，固定 dt=1/64、二 chance 各1/2、W=±1/8。正 tilt 1+kappa*W 保持非负；U=[E xi+dt*kappa*Z]/(1+beta*dt)，Z=4(xi_plus−xi_minus)，xi扣相应右端 generation fee。
- 原向外 Q32 将 U 的正系数端点同向组合；Z 的负系数交换端点。actor counts/16 的混合另行向外取整；每步真有理被区间包含的门保持。beta=kappa=0 的根值须精确等于保存完整 law 的未量化 E[G−fee]。
- 10/64 root 费用只在左端扣一次；第一 generation5/64和末 generation4/64仍在右端。STOP为即时终止，不增加固定 dt。它是动作条件的有限 semi-Markov reference，不能解释为全部分支具有同一总时长、一般连续 BSDE 或测得的硬件费用。
- 同 public-history 的 actor 一致性只在每个固定 cohort 内维护，不错误要求不同 checkpoint/cohort 共享一个策略。原73条合法路径、STOP、count质量与费用、完整1024质量门未放松。程序限定实际完整树；遇到不满足固定完成/费用/记录条件会失败保前缀，不修改 FAIL 奖励。
- 32*4*36=4608 generation rows；再加128根、32输入、16均值、8差、1保存判决、header/final，成功共4795行。原 checked-Fraction2M、4096bit、成员4MiB、行65536、输出8MiB及失败尾8192仍相同；临时整数可能更宽，不把 work counter 称实际指令或CPU测量。

## 正常工具与生命周期

- PROCESS89eeee3f9debfc825e9bd7945e29977592b3a473 保留 desktop /usr/bin/python3.12 -I -S -B -u、120s/256MiB/CPU100/nice15；仅源路径、三字段 stdin 和唯一 key 更换。源自身没有新的内部时钟或资源调用；实际完成时间/内存和结果仍未填。
- CREATEa5a42d5f0899350f07d903a7b03726a41c2af404 的 host/path/data_base64/expected_version 四键与当前正常 binary_write 元数据一致；完整解码严格等于新源29968 B且absent=create-only。本次只核接口元数据，没有调用写入工具。
- 完整ZIP在同一只读句柄前后全SHA；固定成员名/大小及32+3个JSON独立SHA、source自SHA、create-only输出和最后全输出hash保持。其余成员由固定完整ZIP身份约束，不能冒称全部媒体逐体重评分。
- 结构/算术/容量异常保存真实已写前缀及可写失败final；外部硬中断、I/O或出版失败可以没有完整final。静态结论不提前填写新的 passed、wall、RSS，也不改变旧 Q3科学接受。

独立记录含 239 个纯字节/JSON/请求/计数谓词和21组双向重放。未调用候选、AST、模型、codec、Rust、CI或ref。另有 ROOT 单独授权的 Q3 XZ 只读传输正在进行，结果与本静态 peer 分账。
