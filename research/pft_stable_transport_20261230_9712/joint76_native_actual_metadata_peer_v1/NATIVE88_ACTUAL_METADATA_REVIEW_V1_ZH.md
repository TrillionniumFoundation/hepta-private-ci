# Joint76 Native88：真实终态的独立元数据与留存审阅 V1

## 结论与范围

固定候选的原生结果通过本审阅范围内的身份、调用谱系、四项既定门槛、恢复记录和成本一致性核对，未发现需修改科学结果或重跑的阻断。科学原件报告 completed_passed，外层报告 accepted_scientific_terminal，运输报告 completed；正常收集公开投影报告 COLLECTED、执行已停止、release confirmed。生命周期结论来自该投影，本审阅没有另行查询服务。

输入固定于 hepta-private-ci 未引用树 `c66237409022b0147512e74f988257ff92cb9dcc`。完整取回 14 个 UTF-8 文件并核字节数/SHA256；另一件 SOURCE_ARCHIVE.zip 复用此前完整核验的同一不可变 blob。原树共 15 文件、634,761 B。完整 JSON/JSONL 结构与跨字段检查保留为 62 组，全部通过。**这是元数据审阅，不是第二次科学执行或独立数组数值审计**：没有模型、NPZ 解码、logit/hidden 重算、求解、RNE、资格重跑、H/云调用或 ref 更新。

四份新的 NPZ 本体未进入此输入树。其完整 bytes/SHA 在 science、outer、transport 和归档索引中互相绑定；完整归档的 Git 字节搬运由 Root 继续。本报告不把元数据闭合表述为已独立读取全部数组。

## 1. 固定原件及终态闭环

| 原件 | 字节 | SHA256 |
|---|---:|---|
| OPERATOR_RESULT.json | 18,607 | 2d431e6563ab4bcf6c16b8c8993935719086a7742ead9c400e0b53f45732d210 |
| archive/native/OUTER_RECEIPT.json | 19,023 | 25ad63d340e740afa1c5933661eda56f113d129064cea6820a9ca96ee684dc27 |
| archive/native/science/JOINT_NATIVE_RESULTS.json | 268,425 | 9668fdf1a07032ece2fe8d4d52d5f1cd00b34eee46ea93cd9a2a059a5a11a0f0 |
| archive/native/science/FORWARD_EVENTS.jsonl | 69,780 | 79aad18c070f6711568895c776b1265203c5f6bf519485cf1d4d77d67c5b8f90 |
| archive/native/science/LOAD_SCHEMA.private.json | 44,090 | f186fffdbfa5167ea90ef934e4a21de301f8a02ddf526db6b4390576ee9d33f1 |

上层引用的下层身份与取回的原件一致。transport.native_terminal 投影逐字段等于 outer；outer.child_result_identity、native stdout 的 result identity 都绑定科学原件。PREPARATION.json 是启动 native 前的快照，所以 native_main_entered=0、completed=false 与最终成功不矛盾；其已完成准备、资产身份与最终 transport 一致。

来源：[科学原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/fc74f09287d703f1fcf0c6a91267073aaeaacc11)、[outer 原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/6e759bddc167f3df5094dc76213b20376fa3e07d)、[transport 原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/bc88d3371494939e58cae7230cea2ebb8031ed37)。

## 2. 88 次调用、680 个提交输入位置

| 阶段 | call_id | 调用数 | 提交输入位置 |
|---|---|---:|---:|
| kl_teacher | 1–12 | 12 | 120 |
| kl_protect | 13–44 | 32 | 210 |
| kl_new32 | 45–76 | 32 | 230 |
| kl_free | 77–88 | 12 | 120 |
| 合计 | 1–88 | 88 | 680 |

88 个 forward_records 的 id 连续唯一，输入长度逐条等于 token 列表长度；invocation/returned/validated/finite/expected_hidden_compared/hidden_bitwise_equal 全 true。四个全局调用计数 attempted/invoked/returned/native_schema_validated 均 88；reserved/invoked/returned/validated 位置均 680。这是模型提交序列长度，不是硬件操作数。

事件日志实际为 **176 行**，每次调用一条 started、一条 returned。逐对检查 returned 去除 event 字段后与对应 forward_record 完全相同；started 保存进入调用前的 false 标记以及相同输入/id/阶段。不能把 176 行记成 176 次模型调用。旧 parent_new32/v3_new32 两阶段全部计数为零，没有重新生成父基线。

四个递归序列各三次真实调用，按前一步 argmax 追加 token，末步 EOS=0。目标依次为 (2502,4797,0)、(4797,2502,0)、(2502,2502,0)、(4797,4797,0)。12 个递归输入与其前一步输出相容，且逐条等于相应 teacher 输入；同输入的 hidden/logits SHA 相同。所有返回记录的 cache/past_key_values 均 false。本审阅只比对保存记录，未重放解码或模型。

来源：[176 行事件原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/85fe0aa6a976a21c3f40e87db9cc69a65e0e8736)，科学原件 forward_records、legacy_evaluator_counts、free。

## 3. 四门仍用原阈值；64 项均为开发保护

四项 gate 的键、布尔值及状态与原冻结合同一致：

- teacher12_margin_at_least_one：12/12，已记录最小 margin 为 target_03_step_2 的 **1048783/1048576 ≈ 1.000197410583496**，逐项满足原门 margin≥1。
- old32_protection：32/32、argmax 32/32 保持；最大绝对 logit 改变量为 protect_25 的 **9/2097152 ≈ 0.000004291534423828125**，逐项满足原门 1/5000。
- exposed32_development_protection：32/32、argmax 32/32 保持；最大值为 new27 的同一 **9/2097152**。parent_call_id=1–32 与既存父数组接口相容。
- four_recursive_sequences_including_eos：4/4，12 个递归步骤 margin≥1，完整 token 序列匹配且 EOS 停止。

指标投影的极值 id、精确有理数和计数均等于科学原件。本审阅仅选择/比较已记录的有理数，不从 logits 重算 margin、差值或 KL。

冻结实现对 teacher 使用非编辑坐标 SHA 门，对 old32 使用既存完整 outside SHA，对 exposed32 使用已存真实父 logits 的完整 outside 字节比较；原结果保留相应方法标签。已记录 pointwise KL 上界是在完整非编辑坐标相等门之后的结论，本审阅未重算该上界。

old32 是 development protection；另外 32 项已参与共同约束构造，明确是 **exposed development protection**，fresh_holdout=false。本次 64/64 不能扩成全分布知识保持，也不能把已暴露的 32 项再称为独立新测试集或抹去别的旧候选 0/32 历史结果。

来源：[已记录指标投影](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/eec48518452f13c5be9b8ff862ae719151218de5)，科学原件 teacher / old32_protection / exposed32_protection / free / input_role。

## 4. 候选、父状态和实际软件

候选仍是既有 3×128 F32 行，1,536 B / **3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7**，编辑词行仍为 0、2502、4797。本次没有新构造、取整或候选搜索。

原源码 freeze 为 **d3ae179f84a937f5254d9ac7fcb1c630294ca61269b886b199421af687cd87d5**。20 个非自引用源的 before/after、outer、intent 全相同且等于原冻结清单；5 个实际导入模块前后 SHA 也相同。运输 entry 前后仍为 248,289 B / 297c50a9d08cc2c9dae98011f57b4605a5483f524f25be422f2cb88cdb5cd298；源 ZIP 仍为此前逐成员核验的 177,853 B / 35eea42bd335353ad705781b33e495dd8142b8f89bd9fc58273674fc0a6a1a08。九项输入 before/after、冻结 protocol 和 acquisition 身份全部相同。

模型 init、CPU/F32 转换、safetensors load、strict load 等十个 attempted/completed 计数均为 1；候选安装和父恢复也各 1。完整 loader schema 76 项，实际仅 embed_out.weight→lm_head.weight，其他 75 项 key 不变；shape 逐项一致，源全 F16、目标 CPU/F32，实际唯一输出参数名 lm_head.weight，注册模块为 lm_head。最终 strict missing/unexpected 为空。schema 中预映射的 unmapped_missing/unexpected 仅为这对旧新头名，不是 strict 加载失败。

76 个参数记录 parent 与 installed 只在 lm_head.weight 变化；restored_parent_state 全 76 项等于 parent_parameter_state。四次参数观察都完成，各记录 76 项、56,270,848 B 被哈希。冻结 driver 真正执行了“父整头仅替换三行”的 expected-head SHA 门；本 peer 未读全头张量，因此不将全状态哈希接线说成逐张量独立数值复核。

实际软件为 Python 3.13.18、NumPy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0，与 SOFTWARE_LOCK 相同；官方 GPTNeoX 源 SHA 仍绑定。loader 辅助明确不做全张量 finite 扫描或 raw-header duplicate-key 检查，不能由 schema 通过扩大保证。88 次模型输出 finite=true 是单独记录的实际门。

来源：[完整 loader schema](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/f3b5aa8d8eddf483869c94198dadb0809ab8e794)，科学原件的三份 76 字段状态、software、module/source/input before/after。

## 5. 资源及成本范围

| 观察口径 | 墙钟 | CPU | 峰值 RSS |
|---|---:|---:|---:|
| wait4 完整科学 child | 25.183856252 s | user 17.912417 + system 1.331938 = 19.244355 s | 593,412 KiB |
| child 内、最终输出前 | 23.600000747 s | process_time 区间 17.771292916 s | 593,412 KiB |
| 同 PID native outer、最终 receipt 前 | 25.326309233 s | 累计 user 0.991518 + system 0.218457 s | 116,936 KiB |
| transport 准备 | 2.972205257 s | 区间 0.668229088 s | 未单列 |
| transport 至打包、最终 receipt 前 | 28.604140250 s | 累计 user 1.212327 + system 0.250240 s | 116,936 KiB |

准备 CPU 包含在同 PID outer/transport self CPU 中，不能重复加；child 内部与 wait4 是同一 child 的不同截点，不能相加。outer/transport 墙钟重叠。provider service CPU/RSS、货币成本、含 TLS/DNS/header 的物理网络字节仍 null。

实际 1 CPU、nice 15、child CPU 450/460 s、AS 8 GiB、FSIZE 32 MiB、CORE 0、NOFILE 128 与合同一致；AS 不等于 RSS 限额。正常 wait4 取得终态，495 次 poll attempted=returned，无 kill，cleanup 完成、unknown=false。记录资源低于原门，未扩大预算。

九项公开资产 acquisition 各一次、完成校验，body 共 **35,276,036 B**，其中 checkpoint **28,143,920 B**。模型两次 HTTP-open attempted 对应一次已记录 302 到 CDN；不是自动科学重试。旧 UNKNOWN fetch 字段明确保持不变，本次获取成本独立列出。

tokenizer/construction/rounding/solver/optimizer/backprop/old-model replay 均 0。本次科学执行读取 1 个既有 parent NPZ、返回 3 数组，另作 5 个既有 F32 view，setup 成本已列；本 peer 的这些操作全为 0。

## 6. 原件留存和四份待补 Git 的数组

RESULTS_ARCHIVE.zip 为 **18,361,014 B / 28c006b7db0b86a5626ea650523d2166f28c7b92bbca66a203860e6669185a8a**。15 成员都记录为 ZIP_STORED；正文 18,359,068 B，local headers 842 B、central directory 1,082 B、EOCD 22 B，偏移连续且总量一致。此处只检查索引算术与记录绑定，没有再次读取完整 ZIP。

| NPZ 成员 | 字节 | SHA256 |
|---|---:|---|
| KL_TEACHER.npz | 2,421,386 | 0be528f1711ed181b666602b31adef0a026df6e69adac1f16e39d9f038fe9224 |
| KL_PROTECT.npz | 6,456,106 | a4b5172e9e196e1d476d241c82233d5ac6846587c564b59d1af195414b85c4a1 |
| KL_NEW32.npz | 6,456,106 | 821f85c7f095df11d91721050d1c685621de636ebe09d3012bf3a9f8b2b14e0f |
| KL_FREE.npz | 2,421,386 | 20343babc42eab1bc04a0509cf0e0b86f0df234fea11f3410267441a90695fe7 |

science、outer、transport、archive index 名称/大小/SHA 相同。12 个 NPY 数组记录的 shape/dtype/raw bytes 与阶段行数一致；总 payload 17,752,768 B，总 NPZ 17,754,984 B，每档 header/ZIP 开销 554 B，等于已记录写入成本。本 peer 未打开 NPZ，因此不能把这些元数据核对代替数组字节搬运及其 hash 回读。

本树 11 个非 NPZ archive 成员由取回的原件或此前核验的同一 source ZIP blob 支持；四个 NPZ 尚不在此树。正常收集投影记载原 archive 已完整收取、expected artifacts 无缺项，stdout 37,631 B、stderr 0 B，日志 complete=true；本 peer 没有另取 provider 原日志。两个留存层次应分别陈述。

native.stderr 的 **85 B** 不为空：保存了 Transformers 关于 past_key_values/cache_params 已被 cache 替代的 deprecation 提示。它属于科学 child 的独立 stderr 文件；正常 provider 顶层 stderr 为 0 属于另一流，两者不矛盾。

来源：[字节索引](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/81713dcc4cacea321b6de2c36511382af62e3683)、[正常 collection 投影](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/106d5f1ffd7c9f7032c5e103e7ae42b17e904b90)，transport.archive_entries、science.stage_artifacts。

## 7. 准确适用范围

固定 CPU/F32/eager 条件下，同一 384 个 F32 数值候选的 12 teacher、64 开发保护、4 递归 EOS 门现在有真实原生记录支持。它与“任意树误差上界不充分”或“h=8 条件界成立”是不同证据：不能反向声称 Torch 使用了已验证的深度 8 算术树，也不能改写旧 0/192 充分界失败。

本结果不恢复历史参数唯一性，不证明全球知识保持，不提供新独立留出成绩，不覆盖全部平台/精度/算子，且不省略模型加载、数据获取或 forward 成本。此前 execute --json parser 拒绝以及其他失败/UNKNOWN 属于独立历史记录，不在本 15 文件树中，本次成功不关闭或覆盖它们。

审阅只新增报告、原件身份清单及 62 组元数据一致性记录，不修改科学源或原始结果。原结果中的哈希门来自固定实现；本审阅在其上做完整记录交叉核对，不冒称又完成一次独立数组数学审计。
