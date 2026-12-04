# Q3B V5：独立输出命名与不覆盖安装源码审查

## 结论与身份

**SOURCE_ONLY_NO_REMAINING_STATIC_BLOCKER_IDENTIFIED_IN_REVIEWED_SCOPE。** 本轮接受固定 V5 的输出命名修正，可交 sole runner 进入原定格式与资格流程。它不是 Rust 编译、测试、链接器、内核或文件系统通过凭证。本轮没有执行候选代码、Cargo、rustfmt、模型或故障实验。

固定源根为 `/tmp/hepta-native-followup-3f50/chain-q24-q3-source-v1/stage-q3b-prefmt-v5/`。`SOURCE_IDENTITIES.json` 为 9,361 B，SHA256 `5e7617d7e99c5cf816e078320dd9b6268a1d3ba889bdd8c3c4d99dfcc9b0bc89`。完整补丁为 72,585 B，SHA256 `dd524b48553ebd13d3915def35fa4e398259d2ab037454f5cc33cea78a49c6ff`；自然范围为 14 路径、1127+/23−。这些是相对 Q2 已组合来源的 stage 变化，不把全部源冒称为原 Chain 7f582 的未修改字节。

独立机械读回记录在同目录 `SOURCE_READBACK.json`，21,738 B，SHA256 `63eb2149820e382d31922ec57f94289c37421178caa28656925260b4cd975fca`。它核了 14 个 after、8 个 before 的完整 bytes／SHA256／Git blob／文件 mode；完整补丁和两条增量都按原行位置重构，零 fuzz、零 offset。V4→V5 实际为 5 路径 46+/19−；V2→V5 为 5 路径 89+/2−。9 个路径与 V2、V4 均逐字相同，包含全部 7 个库文件。既有 4 个 integration 与 2 个 cut unit 所在的 V2 两个完整源文件，仍分别是 V5 文件的精确前缀。

## 阅读范围

本轮完整读了 7,740 B 的 `V4_TO_V5.patch`、9,304 B 的 `V2_TO_V5.patch`、V5 253 行 command/helper、108 行 output unit 源和 7,837 B 的说明；读了实际 CLI 新拒绝用例及有关原用例上下文。既有 owner/cache/selected guard 的业务结论沿用已保存的 V1 独立审查；没有把本轮对 7 个未变库的 hash 核验写成重新逐行审查。V2 平台原语和原两 cut 定义的完整阅读，保留在 `q3b-noreplace-independent-chain-review-v2/`。

相关实际源均在 V5 `source/trillionnium/crates/trnm-data-availability/` 下：

- `src/bin/support/cell_q24_candidate_command.rs`：`prepare`、`validate_output_path`、`install_output`、`rename_output_noreplace`、`verify_output` 和 `OwnedTemporary`。
- `src/bin/support/cell_q24_candidate_output_tests.rs`：三个 bin unit 定义。
- `tests/support/q24_candidate_cli.rs`：四个原 integration 定义及第五个真实 CLI 早拒定义。
- `src/bin/trnm-cell-adoption.rs`：本次只补新命令的准确使用说明。

## 1. 两入口的前置检查与命名不相交

`prepare` 完成参数解析后，先检查平台，再调用同一个私有 `validate_output_path`，之后才执行 `common.setup()`、输入读取、cache 打开及 owner 使用。`install_output` 的直接入口也先进行平台／期限／同一命名检查，再打开输出父目录或创建文件。因此不能经内部 installer 跳过 CLI 的新命名合同。[源：command.rs 的 prepare、validate_output_path、install_output]

校验只针对新输出的 basename：路径必须绝对且有文件名，basename 的全部原始 Unix 字节必须来自非空 ASCII 字母、数字、点、下划线或短横线；然后以 `eq_ignore_ascii_case` 拒绝 `.trnm-q24-` 前缀。生成器使用同一 `TEMPORARY_PREFIX` 常量。没有 lossy UTF-8 转换、另写 Unicode 归一化表或把 PID／计数不可猜作为前提。

对于已审的精确字节比较与 ASCII 大小写折叠，任一内部生成名都具有该保留前缀，而任一被接受输出名都没有，故两者不相交。V5 又在此前排除所有非 ASCII 原始字节，从输入侧排除了 V4 尚允许的 Unicode ignorable／归一化等价 spelling。该论证针对已读的正常 Unix／Apple 文件名比较合同，不声称约束任意自定义挂载实现的命名规则。

这是有意收窄新命令的输出文件名接受域。父目录名、用户 UTF-8、模型 payload 和原其他命令没有被这条新 gate 收窄。仅含点等不能构成可用 regular 输出的路径，仍受原 `file_name`／canonical parent／regular-file 检查约束；本审没有为它们增加写入例外。[源：command.rs；V5 usage 与规范增量]

## 2. V2 的不覆盖原语和晚失败合同保持

GNU/Linux 仍调用实际已有 libc 的 `renameat2(..., RENAME_NOREPLACE)`，macOS 仍调用 `renameatx_np(..., RENAME_EXCL)`，二者均使用已打开的同一父目录 FD 和相对 basename。C string、File 的生存期覆盖调用。其他 Unix 对此新命令在 setup／cache 前拒绝；运行时内核或文件系统拒绝时仍返回错误，没有覆盖式 rename 或 hard-link fallback。[源：command.rs；已保存官方 libc 0.2.184 及 Apple rename(2) 原文证据]

完整、同步的本次临时文件成功 rename 后，清理 owner 立即失活，再进入可能失败的测试 cut 或原 verify。成功不再依赖第二个用户态 unlink。EEXIST 分支只删除本次同 inode 临时名，再验证既有 canonical bytes。原 regular、uid、private mode、nlink=1、稳定身份、完整 bytes、file/dir sync 与 deadline 门没有被改弱。旧 V1 双链接遗留状态仍明确拒绝，不尝试归属不明的修复。[源：command.rs 的 install_output、verify_output、OwnedTemporary；原两 unit 定义保持]

成功 rename 后的 sync、deadline 或最终回应失败，仍可能留下完整 canonical 而没有成功 JSON。它不是采用 ACK，不能据此推断实际当前选择仍等于历史 cut。cache 写、owner 事务与输出文件系统没有统一原子提交；这里也没有证明突然断电、远端文件系统错误或所有平台原语的实际运行行为。以上限制在 V5 说明中保持准确。

## 3. 新增拒绝定义有实际调用，但尚未运行

第三个 bin unit 调用真实 `install_output`，传入本 PID 的生成名形式、全大写形式、非 UTF-8 后缀，以及前置／中置非 ASCII 字符。它分别要求 reserved 或 safe-ASCII 错误，随后断言输出不存在、目录为空。此用例不依赖全局计数器恰为零，因为校验先于计数器读取；它验证命名合同，而不是重演原 self-path 安装。[源：output_tests.rs 的 reserved_output_namespace_refuses_before_any_file_creation]

第五个 integration 通过实际 CLI command fixture，给 reserved ASCII 与非 ASCII 输出名，检查指定错误、cache 两表计数和 owner snapshot 不变、输出不存在。此前四个完整 integration 及两个实际 syscall/cut unit 的源体逐字保留。前两 cut 定义仍覆盖成功 rename 后注入返回错误的 exact reopen，以及 EEXIST／旧 nlink=2 拒绝。[源：tests/support/q24_candidate_cli.rs；SOURCE_READBACK.json 的 old_tests_preservation]

这些均是 **NOT_RUN 定义**。所用 `\u{200B}` spelling 只验证拒绝非 ASCII，不能引用为该码点在当前 Mac/HFS/APFS 上形成别名的实测证据；同样不能把 cfg(test) 返回错误注入写成进程崩溃或断电实验。实际 binary target 发现、平台编译和原完整门由 sole runner 留证。

## 4. 保留四版发现，不能回写为通过

| 原冻结版本 | 原发现／边界 | V5 的对应处理 |
|---|---|---|
| V1 | hard-link 发布与随后 unlink 之间可遗留 nlink=2，原冷重试拒绝 | V2 已改为同目录 no-replace rename；旧遗留仍拒绝 |
| V2 | canonical 可与内部生成临时名相同，提前写入并可能被自身清理 | V3 起同一私有 gate 在两入口隔离命名空间 |
| V3 | 大小写不敏感目录可能把 ASCII 大写形式当作同名 | V4 起用原始字节 ASCII casefold 拒绝前缀 |
| V4 | 仍接受非 ASCII spelling，Apple 文档说明的 ignorable 比较可破坏仅原始前缀隔离 | V5 先拒绝全部非 ASCII basename，再做前缀检查 |

V4 是源码加官方文件系统文档形成的条件式反例，不是已执行本机复现。官方依据为 Apple [TN1150](https://developer.apple.com/library/archive/technotes/tn/tn1150.html) 的 Case-Insensitive String Comparison Algorithm；此前下载其额外比较表失败也保留，本审没有补造特定码点实测。

V1、V2、V3、V4 原始源码与 HOLD 均不可覆盖；V5 的静审结论仅属于本次精确身份。其余当前授权、训练历史来源、跨仓 actual handoff、后续 observe／decide／adopt、外部动作和收益判据没有因这个文件系统修正而变成已闭合。应按原计划对最终组合进行实际资格验证。
