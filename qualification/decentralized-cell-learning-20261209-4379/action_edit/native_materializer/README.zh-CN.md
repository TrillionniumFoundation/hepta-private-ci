# 实际 CellHead 编辑与冷恢复资格包

本资格包关闭了一个具体实现缺口：受限求解器的有理数更新，现在可以成为**实际完整 `CellHeadV1` 参数**，并经过量化后原生验收、独立进程加载、实际 SQLite Circuit 恢复及所选 child head 的执行。LP、同约束 SLSQP、整数构造候选和 r=32 特征域约束候选四份非零候选都通过了这条路径。它们都来自已经暴露的同一组 16 个开发状态，本包不把这些重放计作新任务、盲测或新用户收益。结果和逐项原生读数见 [NATIVE_COMPARISON_SUMMARY.json](NATIVE_COMPARISON_SUMMARY.json)。

## 已完成的实际验收

| 检查 | LP | SLSQP | 整数构造 | r=32 约束候选 |
| --- | ---: | ---: | ---: | ---: |
| 完整 3072 维 router head 的实际参数改动数 | 64 | 64 | 64 | 64 |
| 最大参数增量，Q24 整数 | 11,442,277 | 11,442,292 | 11,442,199 | 11,501,740 |
| 原生 guard 通过 | 15/15 | 15/15 | 15/15 | 15/15 |
| 原生 target 通过 | 1/1 | 1/1 | 1/1 | 1/1 |
| guard 最大 logit 变化，Q24 整数 | 4,194,294 | 3,055,338 | 4,194,304 | 4,193,614 |
| target 实际唯一动作 margin，Q24 整数 | 65,554 | 65,551 | 65,536 | 79,835 |
| 独立 head replay | 完全一致 | 完全一致 | 完全一致 | 完全一致 |
| parent/edited 的 SQLite prepare、resume | 四个进程均成功 | 四个进程均成功 | 四个进程均成功 | 四个进程均成功 |
| 已暴露 fit8 的历史结果查表 | 7/8 → 7/8 | 7/8 → 7/8 | 7/8 → 7/8 | 7/8 → 7/8 |
| 已暴露 select8 的历史结果查表 | 4/8 → 5/8 | 4/8 → 5/8 | 4/8 → 5/8 | 4/8 → 5/8 |

四份请求都使用相同的 31 个 feature 加 bias mask、16 个既有状态、4,194,304 的 guard score 容差与 65,536 的 target margin 门。原生程序验证最终整数 head 在这 16 个中心点的合同。整数构造的全局最优性证书以及 r=32 的完整 3072 维 feature-box 证明是独立数学产物，需要对这里取回的实际参数另外核验；native 进程本身没有证明最优性或整个 box，也没有把 feature 空间结论扩大为 raw prompt 或用户效用泛化。

四个候选都只把 `router_select-sql_counts-01` 的实际路由从专家 A 改为 B，其他 15 个原动作保持。这个任务的既有记录是 A 失败、B 成功。native driver 确实执行了恢复后选中的 child，并核对其 cell id、head digest、logits 和 abstention；表中的成功率随后按**原有结果**查表，未重新运行任务控制器。[原始证据归档](NATIVE_EVIDENCE_V3.tar.xz)包含实际参数、输入、每个进程的 stdout/stderr、退出码、SQLite 数据、prepare/resume JSONL 和完整输出。

SLSQP 通过说明这个明确的受限问题也能由梯度约束方法求解。LP 的通过和另一些 Adam 配置的失败，都不能推导出 BP 普遍无效。这里没有改变编码器、训练基础模型或证明全网训练加速。

## 软件与数值身份

本次真正运行的 materializer binary SHA256 是：

```text
f4f2721a1405799d2188b03c0e9d3c0d99a1a19f09277f955f6312eb674dfca7
```

它基于精确源码 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 加本包的 prebuild 源。完整基线的 10,398 个 source blobs 在 Linux 上逐个核验；合并构建同时包含 evaluator 的独立软件合同补丁。`just test -p codex-hepta-neuron` 为 **201/201 通过**，其中 7 个是本次 materializer 边界测试；共享构建中的 intelligence scope 为 94/94 通过。`just fix` 和 `just fmt` 均退出 0，materializer 没有 Clippy 语义修改；格式化只改变布局和尾逗号。原始日志、完整合并 prebuild 源和格式化源见 [PROVENANCE_AND_GATES_V3.tar.xz](PROVENANCE_AND_GATES_V3.tar.xz)。

实际数值验证运行的是上述 **pre-format binary**。最终 review patch 单独命名，未把格式化源码冒称为已重新编译出的同一二进制；没有为格式化重复执行测试。两个 patch 都经过以精确 `3ffe` 为基线的独立临时 Git index `apply --check` 及应用后逐文件 SHA 核对。[SOURCE_MANIFEST_FORMATTED.json](SOURCE_MANIFEST_FORMATTED.json)列出两套源码和不变 owner 文件的 Git blob 身份。

SQLite Circuit bridge 复用此前已经资格化的 schemafix binary，SHA256 为：

```text
c258627989653cf09d4bf4e08be40cb6141c8023f3d282d8147866fd13c39e1c
```

其 CellHead、shared encoder、route policy、native profile、native graph 和 native driver 六份实际源文件，现场逐 SHA 核对等于 `34b75b02f2846d37e6dc871722a379c20afd660a` 对应文件。新旧二进制分别复制成独立文件，核对复制前后身份，再运行本次实验；不会把旧 bridge 的完整构建身份说成新 main 的构建。

| 候选 | 原始请求文件 SHA256 | 实际 head digest |
| --- | --- | --- |
| LP | `dd8bf07ba4bb99589b93f9fcf9ad8b4739e505e207535a5414bab096a74f06e1` | `0946d32269323c1ca0244f8ae58ddf2b9c1006d506e02d27c0a82cd4b5e664bd` |
| SLSQP | `d039506e61d206a0515092b85a1d8de3a0bc69e348beb29115baf9d1c52bc046` | `7cdedcfdf19048a5b181d6191687bf31423eaa35e31423f9096a5b075dcbf246` |
| 整数构造 | `08fdaf7605b1cb3b8cf11f00e9c000e00c577b3805800f58d1f0f31f5c22841f` | `0148cfab853b8cdefadba843c7eb1cc695a8d01a16f96baaa34851a080954cbf` |
| r=32 约束候选 | `7eb69086e259ce54a0a9f54d2191ac59123129d08d0e0ff7ef7fdca66cd1ba3e` | `0c598964df879a0132710e353cfc930f286ff2fcdd7196042c1b8f4e5ea58147` |

四份请求除 `plan.action_updates` 以外逐字段相同；后两份是新构造的参数载荷，未重复运行已完成的 LP 或 SLSQP。所有候选使用同一个原生验收程序。原始 SLSQP 文件为 441,841 字节；先前消息误沿用了 LP 的 441,849 字节，第一次打包因此正确拒绝。SHA 从未改变，修正大小后才上传和执行，这次拒绝也保留在收据中。

## 阅读与复算

- [CONTRACT.zh-CN.md](CONTRACT.zh-CN.md)：实际 row layout、digest preimage、Q24 截断、nearest-even delta、guard/target 和 owner 边界。
- [patches/materializer-formatted.patch](patches/materializer-formatted.patch)：最终可审查 Rust 代码、7 个测试和 CLI。
- [patches/materializer-prebuild.patch](patches/materializer-prebuild.patch)：本次真正编译、测试和实测所用源码差异。
- [scripts/run_native_repair.py](scripts/run_native_repair.py)：create-only 的 materialize、replay、parent/edited Circuit 执行与独立整数校验。
- [EVIDENCE_INDEX.json](EVIDENCE_INDEX.json)：本包文件大小与 SHA256。

两份归档现在直接使用 `tar.xz` 保存全部原始逻辑文件及路径，`REPACK_MANIFEST.json` 逐文件列出字节数与 SHA，并绑定旧 gzip 包的外层 SHA。LZMA 的跨文件压缩保留重复内容，未删文件或切块；没有打包两个大型可执行文件。四个 case 的 181 份原始实验文件合为 277,148 字节，134 份源码和收据合为 94,648 字节，均低于原 512,000 字节 blob 门。最初的 95 份实验原件与 109 份源码/收据逐字保留，新增 case 只追加自身记录。旧包保留在历史提交，本次外层 SHA 明确改变，所有既有逻辑文件字节不变。[LOSSLESS_REPACK_V2.json](LOSSLESS_REPACK_V2.json)记录转换身份。下列命令会先完整验证，再恢复原始逻辑路径；目标目录必须不存在：

```bash
python3 scripts/restore_evidence.py NATIVE_EVIDENCE_V3.tar.xz \
  --sha256 871b6c7792656909e67bacc7dd658227b33332269713043a5ff7cc5b195b8167 \
  --output /tmp/cellhead-native-evidence-v1
```

恢复后，实际候选分别位于 `lp-native-v1/candidate.json`、`slsqp-native-v1/candidate.json`、`integer-optimal-v1/candidate.json` 和 `robust-r32-v1/candidate.json`；原始来源及 driver 位于 `inputs/`。另一归档的 SHA 见 `EVIDENCE_INDEX.json`，使用同一恢复工具。复算时应记录本次重编二进制自身的 SHA；历史 debug binary 的 SHA 用来标识本次执行，不承诺不同路径或机器上编出的 debug 字节完全相同。

运行成本保留在每个 `*.process.json` 中。首次 LP、SLSQP 的 materialize 进程分别约 393 ms 和 396 ms，独立 head replay 约 345 ms 和 295 ms，包含 debug 程序启动、JSON、digest 和持久化；Circuit 冷恢复另有真实 SQLite 成本。这些不是训练计时，也不包含编码器重新计算，不能与全模型 BP 训练耗时直接相除来声称加速比。

## 剩余范围

这里已验证的是“已暴露固定特征上的受限 action-row 编辑可以变成实际可执行候选”。真实在线行为概率、独立新任务结果、长期迁移、多个 cell 的联合效用、来源认证、隐私保护、去中心化聚合和奖励采纳仍是各自的合同与证据问题。candidate 中的 `authority_claimed=false`、`fresh_encoder_forwards=0` 保持不变。
