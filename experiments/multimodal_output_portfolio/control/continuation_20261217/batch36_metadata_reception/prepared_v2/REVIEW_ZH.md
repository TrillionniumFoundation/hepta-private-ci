# B36 v2：明确 recovery scope 的最小接收修正

## 结论与实际失败

原 v1 已由 ROOT 唯一执行，正常返回失败；接收器本身不是科学作业。原 ROOT 回执 2702618cfa439dc9dce83ae1e9ca8082c6d5f814、FAILURE b8d5d3726797d552e5272deb7e6ede7c057eb61b、ATTEMPT 4f07be1bef5938b2f6ac0cedc99ab993aac3b967 全文正常 Git 取回并保留。它在 1,831,795 checks 后拒绝了新增完整记录比较，98 个原件已核，0 个第二遍后像；不能据此增加 B36 正式覆盖。

此次只更改源第 171 行一个比较。SOURCE_READ_NOTES 中每个原 note 不含 scope；CURRENT_COVERAGE.current_reviewed_files 对应新增记录必须严格等于完整 note 加唯一字段 scope="new_full_semantic_source_read_recovery_v2_same_fixed_tree"。明确要求 note 原本没有 scope，避免覆写既有冲突值。任何其他缺项、多项、值差均仍失败。原 CURRENT_COVERAGE.new_full_read_files 必须与完整原 notes 相等，此门逐字不变。没有删除原字段、放宽比较或改写任何作者 JSON。

源由 eee8634257970ef4abb26f1387964f5cc39d24a5 变为 9a6c18c11d99482491b57c33ae531fbb68cb90ee，377 行保持，1 hunk、1 行删除、1 行增加；反向替换恢复完整旧源。RUN 仅更新新 v2 store key 和完整 INPUT 针，反向也恢复完整旧 RUN。其余源码，包括双次完整哈希、LF 切片、重复键、union、tree、恢复、分类及出版均不变。

## 失败点之后的实际 schema 核对

我重新全文读取旧源第 172–377 行，并对照正常 Git 完整原文解析实际 JSON，未调用任何 receiver 或作者 VERIFY_METADATA。独立静态比较共 2,606 项全部一致；逐条保存在 STATIC_SCHEMA_CHECK.json，按组摘要在 STATIC_SCHEMA_SUMMARY.json。这是 JSON 字段/身份比对，不是候选接收器通过或新源语义阅读计数。

- 新记录：50 条完整增强对象、50 条 note 无 scope、1 次完整原 notes 别名，共 101 比较；1743 条继承完整记录也保持。
- 分类：43 implementation、5 test/support、2 个 QA 分类仍未分配；只能扣已知 48 行。部分分类和为10845，精确未读唯一路径10843，相差2保留，不伪造精确类别余量。全部 Hepta 分类与目录计数不变。
- 迁移：实际150条原候选行确实且只含 path/git_blob/bytes 三键，逐完整对象核对；四条发生变化的 prompt 路径保持旧/新 blob。没有把 B35 的七字段形状移植给 B36。原 B33 正式1643/1645、B34/B35历史 pending100与当前已正式 B35 1743/1745分开。
- 恢复：旧丢失的4个截断历史不重建；新 recovery_v2 的102个完整段、2个零信用拒绝、2个完整替代和 snapshot 针正确。二次缓存丢失、50次仅运输重取、零新增阅读信用及本地创建前失败均按原字段保留。
- 后续50条固定菜单、378993B、未读标志、原 pending历史以及完整 fixed tree 身份相符；本次不赋予它们语义覆盖。
- 原作者21个显式 payload别名、31个输入文档、33个索引、完整12个外部依赖别名、31715原 metadata receipt 的边界仍与原件相符。原作者 verifier 未执行。原两项源码修补仍是静态 postimage；本接收器不应用它们。

剩余依赖使用、读取总量、独立第二遍原文哈希、实际时间与正常输出只由 ROOT 的新唯一运行决定。这里没有预填这些实际结果。

## 新合同与预算

新目录逻辑目标为 /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/batch36_git_js_reception_v2；本地文件未声称存在。全部产物以正常 immutable Git create/fullfetch 保全。

新 attempt 是 batch36-git-js-independent-reception-v2；store key 是 b36-git-js-independent-reception-v2。首先允许读取原 b36-git-js-independent-reception-v1:transport_files 中完成的完整双取回对；缓存只省运输，每个原文与第二次全文仍由新 core 独立哈希。原98依赖、15614886B单遍/31229772B双遍、50源418691B/11125行、53次最多 LF 分解全部不变。

60秒 cooperative wall、4000000检查、8MiB单件/64MiB总输入/8MiB总输出以及单独5秒/32检查/128KiB失败出版全部不变。没有OS CPU/RSS/RLIMIT执行声称。RUN 在调用前保存独立 attempt，已有新key状态即拒绝重放；所有旧失败保留，ROOT仍唯一调用与最终覆盖接受者。

正式覆盖仍为固定9b849的1743及DD25映射1745；候选1793/1795不能提前成为正式，也不是最新main7e606的覆盖。0 H、0模型/solver、0项目测试、0 ref变化。静态准备中的两次工具脚本构造拒绝也保存于 PREPARATION_OBSERVATIONS，不冒充 receiver失败或成功。

## ROOT 唯一启动入口

完整可执行入口在 PROCESS.json 的 functions_exec_bootstrap。它正常取回已审 RUN/既有 SHA helper，核 RUN 字节数/SHA/Git，然后仅由 ROOT 调用。无需 ROOT 自行补写外层或猜测 pending 字段。请先读 SOURCE_DELTA、INPUT、RUN、PROCESS及本说明，再按新身份执行一次。
