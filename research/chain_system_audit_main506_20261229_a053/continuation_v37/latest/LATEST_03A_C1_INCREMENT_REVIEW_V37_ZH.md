# f1之后的03a增量：测试修复、C1实际证据与完整目录树恢复

审计日期2026-12-29，America/New_York。来源中的2026-12-31和2027-01-01仍作为原标签保留，不用于推算本轮工作时长。

## 1. 最新固定范围

发布准备期间再次读取两仓main：Chain仍为660e56ddb933c9a30740599d86ea932d07dc6f5e；Hepta已推进到[03a87690ba42eeaea82d5db907806a641bb57f43](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/03a87690ba42eeaea82d5db907806a641bb57f43)。根tree为721c3de07044ea2050731af1022f9112c8e86b28。相对f1为ahead3/behind0，18路径：9新增、9修改、无删除。原f1区间的179路径与codex-rs未变结论继续保留为历史观察，不能用作03a的根树结论。

两个根目录均56项且truncated=false。本次codex-rs与research变化，其余54项相同。codex-rs新tree为5956334cf26dff12bd5ae6147c7516e28838b8f0；六个代码变化路径都是测试fixture，未修改生产实现路径。五处对真实临时父目录canonicalize；第六处仅在macOS用原项目短/tmp父目录模式，保留TempDir、canonicalize、0700与完整身份断言。六个完整hunk已读，不把未变化的全部函数重新签为全审通过。

18份全文共292,126B均取得并核blob/SHA。九份新文档/结果全文读，三份既有文档读完整改动hunk及lint相关行。另取得203,590B受测源码capsule，SHA256 b2356dec9af01b6e6f6ae8468d58e440bae09de72bc1e0c3badb203b3090cb03；其中12完整源共187,557B均与受测manifest相同，内嵌结果等于公开PUBLIC_RESULT。来源与范围见[清单](LATEST_03A_SOURCE_INDEX_V37.json)及[路径](LATEST_03A_CHANGED_PATHS.csv)。本轮没有新取原私有JUnit/完整运行时ZIP，也没有重跑这些Rust测试。

## 2. 五类执行不能混加

| 原执行 | 已发布实际记录 | 当前接受范围 |
|---|---|---|
| 原Stage2 | 942 run、928 pass、14 fail，另7 skip；exit100 | 原完整失败不改 |
| 五处canonical fixture修订 | 12指定测试中11 pass、1 fail；test100/outer1 | 剩余为socket路径；后续单例不改成一次12/12 |
| 共享writer/history组合 | 23选中通过、失败/选中skip0；test0/outer0；444过滤 | 固定macOS组合工作区，未覆盖当前main全仓或Linux |
| 同源码新worker的CLI | 两测试各一次通过，test0；原outer1因JUnit收集位置错误 | 后续只读恢复保留原outer1，不新增执行 |
| 短socket R3 | 指定objective_input_replay测试1通过、test0/outer0；315过滤 | 独立新环境与六源；原11/1及preflight0不改 |

共享组合run为73d66a48-d773-449f-a56b-7b33accf4bcc。23是通过数，444是未选中；nextest6.128秒、含编译test233.444254秒、outer256.493718秒是三个窗口，均不直接给出吞吐。CLI原run为7048c7b1-ce38-4012-b0e8-2d290d91d5b9；新worker527,825,200B、SHA6578c47fe13985a0b3048fec21bad232eae90fea4dac4a5fbed2b4416a5023be。后续只读确认原两项JUnit，但原wrapper仍exit1。原旧worker运行结束时不变、后来路径不存在，是两个不同时点。

R3六个受测源均逐文件匹配03a当前源码；nextest0.815秒、含新构建test482.739376秒、wrapper493.537325秒。新目标为空构建目录，fmt0且六源无变化。这仅支持已定位fixture的单例修复，未提供完整当前树通过。根在此核公开原值、源字节与清单；直接读取原JUnit的主体是上游报告作者，保管范围分开。

直接来源：[C1报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03a87690ba42eeaea82d5db907806a641bb57f43/research/cell_system_review_20261231/C1_CONTINUATION_ACTUAL_R1_ZH.md)、[23项结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03a87690ba42eeaea82d5db907806a641bb57f43/research/cell_system_review_20261231/c1_retrieval_actual_r1/PUBLIC_RESULT.json)、[CLI原值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03a87690ba42eeaea82d5db907806a641bb57f43/research/cell_system_review_20261231/c1_cli_recovery_r1/PUBLIC_CLI_RECOVERY_R1.json)、[R3原值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03a87690ba42eeaea82d5db907806a641bb57f43/research/cell_system_review_20261231/c1_socket_actual_r3/RESULT.json)。

## 3. 23项通过为何不能直接赋给本轮候选

受测12源中，五个Agentd文件经过fmt，精确字节发布在d0f4fb91eb6539645f9f42ba000ce602146c59da；Ledger的lib.rs和production.rs保留原Stage1的current_read模块/导出overlay。它既不是干净f011/efb checkout，也不是本轮含+55/-1历史测试补强的12路径候选。

根逐项比较：受测文件与未加本轮补强的选定基线有5/12完全相同；与含补强的resolved基线有4/12完全相同。sink b3ec4a49与historical f7891ac0原生产文件确实相同，应保留局部实际支持；其他字节的差别也须保留。typed新增进一步改变sink/owner/getter，新四回归执行仍0。语义近似、仅格式变化或局部相同不能变成完整候选树的同一执行身份。[逐项对照](LATEST_03A_C1_SOURCE_COMPARISON_V37.json)

原C1 lint准备因cache缺失停在preflight，fix/fmt/test0；03a README另称从新target执行scoped lint，但本次18路径中未附该次独立终态。新lint不计通过，也不把旧preflight0写成对所有后续工作的永久结论。03a的push观察有blocking-ci 53074442898及postmerge-ci 53074442870，两者completed/cancelled；combined status返回空列表。未调度、重跑或取消CI。[CI观察](LATEST_03A_CURRENT_CI_V37.json)

## 4. 已恢复的发布目录树错误

上游f7700ef7bd4b29193e704a0f83e45b12bac5cf99发布报告时遗漏基础树。根本轮读取实际commit及完整递归tree：仅12个目录/文件项、8个blob，truncated=false；没有完整源码树。父f1仍保有原源码。

恢复commit997da6981c92f05d3a1fbac476046ab7a1dda0d6是其直接子提交，tree为cd4485186fa48532ef2718182e5b0cebda3fc5c0。根重新读到56根项，除research外55项与f1相同；f1→恢复的完整比较仅8报告（5增/3改），与记录一致。上游另做384目录项/子树核对；根没有把384计为自己重复执行。末端03a在该恢复父上加入六测试修复和明确记录。

当前完整树已恢复；错误提交仍在历史。错误ref存续期间其他客户端是否取得不完整目录，本次没有证据消除此影响。错误commit不能用于完整构建base；仅回读新增文件不能证明发布没有删掉原项目。[根直接对象核对](LATEST_03A_PUBLICATION_RECOVERY_ROOT_REVIEW_V37.json)

本轮V37发布采用原研究分支明确的非空父tree，在更新ref之前验证完整变化集合及未变根子树。这次增量审阅本身没有Git写入、测试重跑或Provider调用。
