# 原 MiniLM integration 实际接合复核

## 结论与范围

唯一原 integration H 已成功：`rog/1a2b8656441-49c7-c0`，request digest `4dd01fdc1b444d1162930bf3e6417daa2023233e5700dea86df71a7097eb79be`。H exit 0、complete、durable、terminal confirmed、stdout/stderr 双 EOF、无 timeout/cancel。141 B stdout 报 `passed=true`、`first_error=null`；stderr 为 0 B。

本报告作者已完整读取并独立接合全部 19 个原件，合计 **7,205,626 B**，包括 6,653,016 B 的主 RESULT。末次 file_info 的完整 SHA、版本、模式、UID/GID、链接数与原清单逐件一致。可复算的只读核验程序完成 **12,289 项断言**；不是新增模型执行或新增资格套件。Root 的最终验收与普通引用发布仍由 Root 负责。

原工作量为 4 次真实 ORT forward（2 legacy + 2 observed）以及原 ELF 中 1 个 ignored/exact Cell 测试，该测试消费两份真实 MiniLM packet、产生两条 Cell 记录。本次没有重编译、重传 ELF、重跑 desktop 的 8 个纯 Rust 测试或任何原研究数值试验。与先前已接受 desktop build 的接合依赖原 AUTH 中的 H/RESULT/MF/ELF pins；本报告没有重新执行或重新审定全部旧 desktop 资格。

## 起点与不可变身份

原 transfer receipt 已存在并与 prepared 原文完全相同，2268 B / `a5d2afe2a0fe84199857d5068ae8cb52e3984379c91d868e614be093fee0da1a`，没有重写。AUTH fresh file_info 确认 absent 后，使用 create-only 写入并完整读回。只把原 4982 B 模板中的两个 expiry null 替换为真实 ROG 时钟推导的 `1798391623195`；其余字节，包括两台机器的原始纳秒整数，完全不改。新 AUTH 为 5000 B / `e5da9311b8e6ab68d06f38661ab141a4946df1080c86c180d87cbee30e172f09`。

时钟是单独的原只读 H `rog/1a2b862f4e4-49c7-91`，stdout 原字 `1798389823195902287\n`。有效期为 floor(time_ns / 1,000,000) + 1,800,000 ms。该 scope 在实际科学 H 起点尚有效。integration_run_v1 在启动前 fresh absent；科学调用使用原固定 key `ndu-mm384-original4ort1cell-integration-rog-282018-v1`，返回 reused=false。

| 项目 | 保留的身份 |
|---|---|
| source_v6 freeze | 3500 B / 56dde08a49c37eb27acc34efd0972b2cd9e86df8fa55949196c08f48859b4976 |
| 已转移原 ELF | 481229480 B / e7e2a054ffa6012589ac09b406e1ad6cf96cb881d47e6ee20d88831940f25f4c |
| 主 RESULT | 6653016 B / 664179edacd7f4af421caacc501276edfc9b119f374a516bf396e6b6ca3d44ff |
| 主 MANIFEST | 3947 B / 27acdcd93799584b8b7ad929ddd6c9177c27fa447f2fd78add3568b5963ef514 |
| numeric RESULT | 479829 B / 9b22c35712953541ba35493a30ca4beab61770e44cb49c277990db7b64cae758 |
| REAL_CHECKS | 19489 B / 851b264dcd1f71f949accd4726e7b5f0acd249c15e86e798dacb02854cdad5af |

跨主机 ELF 的字节身份一致，metadata 身份明确不共享；实际记录 `ROG_original_Cell_executed=true`。ROG 当前 host epoch 绑定原 15 roles 与 97 compiler 路径；compiler snapshot 不执行 compiler。

## 原始输出与两个 Owner

清单的 18 个成员是主 RESULT、两条 Owner 的 argv/receipt/stdin/stdout/stderr（各五件）、以及 numeric 下两个 invocation、两个 packet、REAL_CHECKS、RESULT、MANIFEST 七件；再加主 MANIFEST 构成完整 19 件。主 RESULT 作为单独 immutable blob 原字保存，其余 18 件原文在本自然包中；每份原件均可按原长度/SHA 重建。没有把 JSON 重新序列化成原件。

两个 Owner 均有 returncode 0、passed、complete、无 owner_exception/validation_error、双 EOF、直接 wait、ECHILD、原进程组 absent。Linux subreaper 的 natural 与 cleanup 两阶段均 complete，原标志 restored，无 cleanup_error。完整 stdout/stderr hashes 与独立读取的原流、外层 RESULT、Owner receipt 三向一致。

原 Cell 测试完整名称：

`sequence_reader_provider_v1::tests::host_tests::integration::async_host::cell_bridge::generation::minilm_real::minilm_two_real_packets_use_original_cell_and_single_completion`

实际 argv 保留 `--ignored --exact --nocapture --test-threads=1`；libtest 报 1 passed、0 failed、0 ignored、230 filtered。两条记录各有 reader attempt/return 1、completion attempt 1、validator call 1、fixture driver load/call/unload 各 1、四次 pre-dispatch rejection，以及 duplicate/reset-cell/wrong-head rejection。

## 数值与输入接合

两个原输入仍为固定短文本与重复 alpha 长文本。真实 token 数分别 11 和 128，token output shape 分别为 [1,11,384] 与 [1,128,384]。两个 packet 各有 384 个 F64 原词和 384 个 Q24 值；legacy 与 observed 的 768 个 F64 原词逐字相同。本报告另从保存的 binary64 原词以整数 ties-even 独立核 768 个 Q24 值，全等。这是已有输出的数值核验，不增加 forward。

两个 invocation 的七字段 scope 与新 AUTH 全等，selection/runtime pin 与 packet 全等。raw text 与 normalized text 的 SHA、numeric 保存文件 pins、Cell 使用的 packet SHA、scope_request、expires、[1,384] shape 全部相接。Cell fixture 输出仍为原输入 uppercase，独立计算输出 SHA 与记录一致。

**限制必须保留：** 两条 Cell 实际记录均 `trained_head=false`、`semantic_decoder=false`。这闭合真实 MiniLM packet 到原 fixture Cell/单次完成协议的资格，不证明已经训练语义 decoder、四模态生成能力或 NDU 策略质量提升。F32 新 converter 没有进入本次执行；本次 packet 的池化/归一化原值是 F64。

## 完整首末快照

26 个 source（25 源 + freeze）、10505 个 workspace 文件、15 个 Owner runtime 文件均逐条 metadata/pin 相同。97 compiler declared/resolved 对象完整前后相同，11 个旧 observer 原件及其输入/选择记录前后相同。integration 中 cache_before/cache_after 是空对象，不能据此称本次重新核了全部 Cargo cache。

numeric 当前运行时首末 212 files 与 227 modules 相同，both complete，无 runtime cleanup_error、无 historical_metadata_drift、`historical_torch_epoch_reused=false`。原 raw maps 采样不是逐字相等；本报告不把运行进程的 maps 文本变化误说成静态文件变化。7 个原模型文件前后相同，合计 23,516,451 B。

## 资源、收尾与证据限制

原 H600 s / 8 GiB / CPU200% / nice10，原 work540/final580 不变。主 RESULT 的 elapsed_before_final_outputs 为 15.345065338071436 s。outer I/O 报 read_bytes=2699892208、read_calls=45011、write_bytes=10846、write_calls=6；numeric I/O 报 read_bytes=51628474、read_calls=202、write_bytes=26938、write_calls=4。numeric runtime 另报 returned_bytes=213706466。各读/写、保留上界和嵌套账保持各自语义，不能相加冒物理磁盘量或收费。REAL_CHECKS 的 billing、physical_energy、full_model_mac 仍是 null。

运输使用 110 个固定版本、每块不超过 64 KiB 的大文件读取，加 16 个小成员与原 MANIFEST；随后 19 件末次 file_info 全 pin/version 核同。原文件未改、未删，未新增科学 H。所有纳秒整数原 token 保留；分析解析器将超 53 位整数转十进制字符串，仅用于比较。

本地只读 verifier 开发中保留三项事实：大数组一次 spread 解码触发栈上限，改为 16 KiB 分段后无须重读；首版 equality 误依赖 JSON 键顺序，改为无序对象/有序数组比较；libtest 第一条 JSON 与测试名前缀同一行，提取器改为逐行唯一精确 marker。原件、科学门和科学结果均未因此变化。最终源码与全部结果表附在本包，Root 可直接对同一原字重核。
