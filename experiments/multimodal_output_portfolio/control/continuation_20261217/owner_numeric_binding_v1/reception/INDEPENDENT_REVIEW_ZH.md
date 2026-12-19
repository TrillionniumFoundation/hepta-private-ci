# Rust owner 数值观测与严格区间接线：独立静审

结论：PASS_STATIC_WITH_ACTUAL_RUST_AND_RECEIVER_PENDING。
本审阅未发现固定六例的字节框架、目标同一性或参照调用阻断；没有执行 receiver、区间算法、Rust、AST、训练或 H。
本结论不是本轮工程成功、数值误差已测或生产 NDU 已验收的声明。

## 1. 冻结对象及实际阅读

| 对象 | Git blob | 本次范围 |
| --- | --- | --- |
| owner_numeric_frames.py | 7824946c05ae28b6266912e9a161fa2820704037 | 242 行全文 |
| verify_owner_numeric.py | dd623a182e257c31b0e30fd1eaee2b2ba22ed6c0 | 207 行全文 |
| 接收协议 | ea6bca72b56461fc2d77c05263a66adce7fed2c2 | 81 行全文 |
| empirical_entropic_interval.py | e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 | 242 行全文再读，沿用先前独审；未运行 |
| owner_terminal_numeric.rs | 6fbb99d15b598dc0b2e7045628622c2976b8c25c | 112 行全文 |
| owner_terminal_numeric_tests.rs | 4941e01af3ef080566b2b66b13853098853bde8e | 126 行全文 |

framing SHA256 为 b34e7e12e4d4e11b6de4784e7697407ff40c7d8d597fa3ae350a9274156f9d45，receiver 为 5db4c835f5af7b468adeacc77b41ed11bef151270afeec69542d3e749bfeecd8。
它们的原字节已从 Git 取回；receiver 的依赖 SHA 与实际 framing、原 e51a 参照相同。
实际 Rust source 固定 2bc2d45fb1d138c76a51160e2e8d8b911242f66b / tree47eaea665f2917afa2353f642ddc8a6366f343d9，不能换成本轮 B1 stage2 源。

另外实读了 joint_world_model a4b7e67d330c5b0c62de3119c84c524de6514177 的估计/完整模型摘要与最大余数段；
joint_entropic c674248f084d67d5691dde8d0e8f4042ca377ee7 的冻结 target、point 输出框架；
owner_terminal_joint 9cf0458b0140c658d4b003a7ebb441c61506aaf3 的 owner contract/binding/pair/output 段；
owner_terminal 781936fba3ca7503c7307cc9bb932719f53e6e7a 的 profile 框架，以及 lib5f8c924 的 u32 push_id。
Digest32 c85e530f710878c4e0bcaaf58b3e0908a19e5b06 的 of_parts 原文是逐片 SHA256 连接，没有隐含长度。
这些是按用途阅读的精确段落，本报告不将其扩大成对整个最新仓库或整个工程门的重新全文审计。

## 2. 数学对象与独立框架一致

- 五个原 episode 与两动作逐一固定；pair 列表的五个唯一 outcome、对应 episode/decision ID 和十个非零不同 event 摘要均检查。selected pairs 必须是实际 action 的完整子集。
- 每个 atom 同时保持 next-state、signed Q32 outcome 和原 source membership；每个 source 恰一次，count 为源数量且两动作分别总计 3 与 2。
- model 摘要由两个动作的完整 estimate 按规范顺序组成；跨三个 eta 的相同 action source 必须逐字段相等，不能只核当前一条 prediction。
- 通用 StableId 用 u32 长度；profile 的 ID 长度、pair 数量、generation/time/target entry 数用各自源中的 u64。signed Q32 与 probability 的 8-byte 字分别正确保留。
- 最大余数 Q32 用 count 重建并验证总和 2^32；严格 CE 仍使用 count/N，未用 Q32 近似 law 替换经验 law。
- 0.7 使用原 F64 位字 3fe6666666666666 的精确有理数，不改为 7/10；原 Rust value/weight/sum 全部保持 16hex 字并进入原输出摘要。
- 独立构造的 numeric-only JSON 必须逐字等 input_json_hex 原件，同时匹配 input_sha 和 owner numeric observation 摘要。
- 所有局部 continuation 为固定正零，源 reward 为真实该 fixture 的单位观测值。没有额外净费用、动态后继或 STOP 完成含义。

因此严格区间是原 source/count/Q32/F64 输入所定义的同一个经验目标的参考，point-minus-reference 是原 Rust 点误差区间。
普通 F64 点未落入极窄参考区间并不等于误差不可接受；receiver 正确保留 inside 字段而不将其作为成功条件。
原 tilted weights 的准确误差未被求解，只保存位字与精确机器字和差诊断；其 numeric_error_bound 仍 None。

## 3. 实际工程产物接线

ROOT 最终 helper 1c230e8b0834375f8c9a309b003b90e2ea329cf5（25,186 B / SHA256 0a1276628763b8492238ed7e7ad75bf1e3f93e23bb6ec55314572b267f23d33a）已从共享实体原字核身份。
实读其 receipt/phase、snapshot 原 source 保存、JUnit、numeric extraction 及 test/fix/fmt 顺序相关段；与 RUN 中 engineering pin 相同。
WF cc37b8854c586aa5d426f894b01f1f78f768a9f8、RUN1f70e8bded68dddcb587cbb8f496a8fbfaa4cf51 为 ROOT 提供的最终身份；本 peer 不冒领这两件的整套生命周期重审。

receiver 要求外部正常接收固定的原 receipt SHA，检查同一 source/tree、真实 just_test 完成/exit0/无timeout/组消失与 test_source_unchanged。
原 JUnit 为完整 64 个非失败/非跳过 testcase，五个新 leaf 各唯一；工程 helper 实际要求相同数量，并以 --success-output immediate 留出原 numeric stdout。
二者均按 stdout 再 stderr 遍历，marker 后的原 JSON、line、绝对 byte offset、raw_line/extracted_json 身份与六行原 jsonl 完全对应。
十件相关 Rust 原 source 的 Git blob 直接核定；原 locations 独立重提，不能只信 retained jsonl。
fix/fmt 的 gate_passed 只原样报告，不能遮蔽格式门失败，也不能把 after-fix/fmt 字节声称已重新测试。
六行和摘要本身不能认证 ledger 签名或伪造实际运行来源；可信入口仍是 ROOT 正常取得并固定的实际工程 receipt。

## 4. 失败、资源与未闭合项

全部六例与完整模型先通过，随后对同六份原 numeric bytes 调用 enclose 恰六次，不执行旧 verifier 或采样。
固定三次 read 仅各一次非零指数，合120个 Taylor 非零项、8次平方；三个 abstain 只用每次96项 log2，三个 read 各最多288项，故总 log 项上界1152成立。
这些是固定参照的结构工作量，不是 CPU/内存实测。
只读路径、O_NOFOLLOW 最后组件、read前后stat及结束时重读身份可以发现普通输入变化；不冒充抵抗恶意父目录替换的隔离。
112 KiB 报告上限、完整前缀、异常字段、原子 preparing/replace 与外部退出码必须一起判断；OS强杀/I/O失败可能只保留上次完整报告。
单核/CPU5/6/wall10/AS128MiB/文件256KiB仍是 ROOT 待实际实施的父限制；receiver 本身不冒称设置了这些限制。
本 peer 未运行任何算法，也没有实际六行结果。未来失败必须保留首次源码/argv/输出，不能调宽输入域或重跑 Rust 来替换旧原件。
经验点误差界不等于总体误差、policy improvement、全局 NDU 或生产采用；原 None 与 DENY_ALL 保持。
