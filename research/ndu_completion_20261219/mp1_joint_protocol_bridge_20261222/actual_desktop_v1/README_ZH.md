# MP1 joint protocol：实际 Rust 验证与最终源码

## 结论

固定父提交 `973ae6a0dd726a261dd856a994057681e576f7fb` 上，原候选 `ac738d9da2f0006c4203e60e084c610690d6fb37` 的五文件已在独立 desktop checkout 实际接合。原规定顺序已完成：

| 原 recipe | 实际 H | 结果 |
|---|---|---|
| just bazel-lock-update，任务独立缓存后继 | 1a2b9c27ab2-49c7-1945 | H0，完整且 durable，双 EOF |
| just test -p codex-hepta-ndu | 1a2b9ca1782-49c7-19b8 | H0，171 / 171，0 skipped，6 binaries |
| just fix -p codex-hepta-ndu | 1a2b9cb9fbb-49c7-19d4 | H0，1 个 Clippy 自动修复 |
| just fmt | 1a2b9cc3ee8-49c7-19e9 | H0，完整双 EOF |

所有四项请求均为 CPUQuota 200%、MemoryMax 8589934592 B、nice 15、H timeout 1800 s。没有在 fix 或 fmt 后重新运行测试。最终只读源码收取 H `1a2b9cce38f-49c7-19f4` 为 H0；其原始 stdout 和完整 metadata 位于 ACTUAL_OPERATIONS.json。H0 不在本报告中代替具体测试输出；171 行 PASS、原 Summary 和全部 stderr 均已保留。

## 固定来源与隔离范围

仓库 TrillionniumFoundation/hepta-private-ci；HEAD 始终为上述 973ae6a。新根：

`/home/qian-qi/.cache/ndu-mp1-joint-protocol-282018-v1`

checkout、Cargo target、Bazel 独立缓存都在该新根。原 C1 / bridge checkout、它们的 target，以及 MiniLM frozen target 均未被本任务更改。没有推送 ref、创建 commit 或更改 CI。读取根 AGENTS.md 全文并核 pin；五个明确下级 AGENTS 路径均不存在。父 recipes 的 test 包装器调用 cargo nextest，fix 调用 cargo clippy --fix --tests --allow-dirty，fmt 使用原 scripts/format.py；没有改成手写替代测试命令。

最初正常授权 Git fetch / checkout 已成功。该首次准备 H 随后的 pin-check 输入出现 KeyError('path')，H1 原件仍保留。修正的是只读校验输入形状，随后独立只读 H0 完成全部父来源检查；没有重做 checkout 或隐藏失败。五文件 overlay 随后完整写入、fsync、读回且与已审候选逐字一致。

## 原 Bazel 失败与实际修复

第一次原 recipe H `1a2b9bb9ab1-49c7-18e8` exit 2，报告 43 个 extension 无法评估。完整 28753 B stderr 保留，SHA256：

`03050479b7f2cf9a183d4a4e9c4661676751054609df3f07d1e2fb411a510e2c`。

只读诊断在四个实际失败仓 windows_support、rules_cc、rules_rs、llvm 中确认：原 output base 的 external 名称指向已有全局 repository-contents cache 目录，但所需 BUILD 或 .bzl 路径缺失。rules_rs 的某个 extensions.bzl 仍存在；这不是“所有目录完全为空”。该观察不证明缺失的历史成因，也不凭四项观察声称逐一审过全部 43 项。

按既有授权，新建本任务独立 output_user_root、repo_contents_cache、repository_cache、disk_cache 和 Bazelisk home，仍用原 Bazel 9.0.0、原 MODULE、下载身份与所有检查。530 B 包装器只接受精确 `mod deps --lockfile_mode=update` 参数，并加入这五类隔离路径；未禁用 direct-dependency 检查，未写伪 BUILD，未变更原版本，未删除或修补其他项目缓存。随后同一 just recipe H0。

原平台 / rules_cc 解析版本 warnings、libgit2 / libssh2 annotations warnings 原字保留。未以忽略 warning 的选项消除它们。第一次 gate 可能通过原正常 Bazel 路径读写其默认缓存；诊断及修复没有手工修改全局缓存，第二次 gate 使用独立缓存。

成功 gate 后及 fmt 后的 MODULE.bazel.lock 均为 1750757 B，SHA256
`0e69d65397445cb33f2b811d46d221099452059e76433598586d646f7d8e6f29`，
相对固定 HEAD 的 diff 为空。Cargo.lock 仅保留候选的一行本地依赖接合，没有额外更新 crate 版本。

## 实际测试覆盖

新五例均在真实 nextest 的 ndu-modality-portfolio binary 中出现 PASS：

1. clean_menu_uses_one_supported_action_and_original_emit_cost
2. complete_joint_menu_selects_once_and_stays_pending
3. invalid_law_and_stale_snapshot_leave_the_entire_owner_unchanged
4. joint_correlation_changes_choice_with_identical_marginals
5. original_protocol_requires_output_ack_after_joint_choice

同时执行该 crate 的原测试，共 171 项；原 C1 callback、snapshot、菜单、pending / acknowledgment 相关测试也在本次日志中。不是借用旧 C1 13/13 或旧 bridge 326/326 代替本次结果。测试编译报告 1m15s，nextest Summary 报 2.522s；这些只是该日志的实际字段，不作为模型服务时钟或效用费用。

原编译及 Clippy 仍给 JointProtocolError 六个 payload 字段 dead_code warnings（Debug 的派生使用不计字段读取），全部保留。没有为消 warning 删掉错误 payload 或增加 allow 门。

## 最终源码变化

Clippy 把测试中不再使用的 `let mut duplicate = base.clone();` 改为 `let mut duplicate = base;`。fmt 把测试 helper 的一行调用按原格式拆行。两处合为 2 hunks、+5 / -2；无生产实现或算法修改。其余四文件与实际测试前候选完全相同。最终 sibling tests：

- 226 行，7828 B。
- SHA256 `7fac795d3602bf558a49bf14d0729f132b9d15def291f3bfd765ab392e8234b0`。
- 全文及 CANDIDATE_TO_FINAL.patch 随包。

最终五文件相对固定父为 +484 / -1；两个新模块分别 247 / 226 行。该统计由原 tracked numstat（+11 / -1）加两个实际新文件全文行数得到；没有将未跟踪新文件漏出 diff。唯一实际 dirty / untracked 集合仍为原五文件。最终五份全文合计 446546 B。最终源码由已通过原测试的候选经过规定 fix / fmt 得到；依仓规未对格式后版本另跑测试，不能把“格式后再次测试”写为已发生。

## 调用与证据边界

ACTUAL_OPERATIONS.json 含 13 个原 H 的身份、请求、完整终态、完整 stdout/stderr、原 H 读回响应；两个原失败也在其中。平台曾替换 V8 runtime，早期六项原 start response 未在新缓存保留；已沿相同既有 job 收取其 runtime request.json、完整终态和原始日志，没有重发这些操作。该缺失在逐项字段中明确。原 request.json 的整数纳秒和指纹原文保留；派生摘要使用十进制字符串保护超 53 位整数，未用 JS Number 重写原件。

所有原日志完整且 durable，seen=stored，无截断，无日志错误，终态确认。派生 pin 由完整 UTF-8 与 bytes_hex 对照后计算；恢复的输出文件也核原 SHA。SETUP_FILES.json 保留 checkout 输入、准备失败、只读恢复、overlay 结果以及 Git 原四步双流；独立缓存诊断和最终 source observation 的原文包含在各 H stdout 中。

本结果证明此 scoped Rust owner/protocol 接合真实可编译、171 既有与新增测试通过，并完成规定维护 recipes。它不声称已加入自然 decoder、learned projector 或完整多模态端到端模型，也不把 fixed-eta entropic evaluator 当 Riccati flow。新增表估值的真实 CPU 与模型部署费用、自然 caller 数据的统计有效性仍需相应实际接口验证。没有重新运行任何 MiniLM、encoder、actor 拟合或旧科学资格。

本包只新增不可变 Git blob；普通分支发布由 Root 处理。
