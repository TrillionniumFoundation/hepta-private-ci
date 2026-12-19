# Affine-yz whole-NDU 正常工程门 V2

## 固定新源与保留的真实失败

1. 本门唯一产品 source 为 `0a263443d951ba28eb2f989f0dc9767625af5423`，tree 为 `83d6357c137b7c63753484de8c49229f63d07ef3`；实际直接父为 `65765581b3effd8d5ede08dc45baf936ab9f8e6a`。
2. BASE 与 HISTORY_BASE 仍固定 `85399b21ad734277bd969a55d9e6491fc4c35b84`，是当前 source 的 7 提交祖先，不是直接父。完整正常 compare 返回 188 路径，未达到 API 的 300 路径返回边界。
3. 旧 run `50501371957` / job `155825261147` 的完整原件包为 `1f8091b4803903c4e2aa0ac48522e7a17661033e`：176 个 JUnit testcase、37 必需叶通过，XML 与 nextest 均未报告 skip，test/fix/fmt 分别成功，但 gate=false。
4. 该实际失败是 after_fmt 的 protected_lines 比较：测试中同一 DENY_ALL 断言被 formatter 拆行。完整原 patch `e2309eadd622ef26528ded172af3c9f7fd78fed4` 仅改变两份 affine 源，25 hunks 已双向核对；fix patch 为空。三个阶段成功不等于整个门通过。
5. ROOT 已把两份实际格式后像单独应用成第1项新源。core 为 `1504ec8113fdb711c79f2dd6a654448e18d07fd4`，tests 为 `6df6f0eb023c7aa87d05ca60d83fa4a977a1f288`；lib 仍为 `64574bd53bf6c5f181200bdbf692be917de95a98`。
6. 后像独审 `1206dd235031e6d34677c2577b206deac19b3b14` 只确认静态格式/断言范围。旧176次测试没有执行这些后像；本门 actual_case_count、event、耗时与通过状态均保留 null/未知。
7. 本版 protected_lines、snapshot、JUnit 保留/验收、清理与命令执行函数全部原字保持。旧保护门没有忽略断言、规范化换行或增加例外；现在直接以新 source 的完整字节作为比较基准。

## 完整差异与唯一写许可

8. 188 路径中的 8 条 Rust 精确分为 3 条生产源和 5 条归档，交集为空且并集完整。所有原路径、状态及 source blob 分别保存在正常 compare、RUN 和 SOURCE_BINDING。
9. fix/fmt 唯一许可的生产路径为 `codex-rs/hepta-ndu/src/affine_yz_step_shadow.rs`、`affine_yz_step_shadow_tests.rs` 和 `lib.rs`；后二者与前者同目录。
10. 5 条归档是原 affine_yz_step_shadow_v1/candidate 下 3 份原稿，加旧 affine_yz_ndu_actions_v1/actual/originals/stages/final/files 下两份实际后像。RUN/ARCHIVED_RUST 按完整路径逐项固定，旧稿与格式后像不会混写成同一身份。
11. helper 实核完整 188 路径、8 条 Rust 的 Git blob、两次距离7以及所有 formatter-owned 路径；完整差异中没有其它 formatter-owned 文件遗漏。
12. source checkout 保持完整 `.cargo / codex-rs / docs / scripts` 与 cone 规则下的根文件。5 条归档均在 experiments 下；五阶段每次 snapshot 都拒绝它们存在或为 symlink。
13. 正常 formatter `scripts/format.py` blob `4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb` 的 changed_paths 仅保留实际 is_file 输入或被删配置；未物化归档不会传给 rustfmt。没有发明显式路径参数。
14. 命令仍为 `just fmt --base 85399b21ad734277bd969a55d9e6491fc4c35b84`。scoped rustfmt 的 skip_children=true、先验 fix 许可门以及全工作树/新建/删除核验均保持。
15. 旧测试源4e336到新0a263另有完整正常 compare：ahead6、171路径、4条Rust（2生产后像+2归档）。它仅用于来源核对；实际formatter/history准入仍使用第2项188路径范围。

## 源码、依赖与测试范围

16. 74 个唯一受控源合计 1,102,362 B；相对旧RUN保持72针，仅两份 affine 后像更新，合计增加1,827 B。74源和5归档均按固定0a263正常完整读取并独算 SHA256/Git。
17. 当前 NDU src/bin 中完整58个Rust均在74针表内，另16针覆盖实际 Cargo/lock/workspace/配置/根规则/just/formatter/nextest。完整workspace checkout及运行时来源树仍保留，显式表不冒称全部依赖逐行语义审过。
18. 11 个正常 Git tree 共456条 entries，均重新计算 Git tree hash；74路径的 mode/size/blob 与树逐项一致。根AGENTS原字已读；codex-rs、hepta-ndu、src三级AGENTS正常404，新helper/WF/RUN路径也正常404。
19. whole `codex-hepta-ndu` 无测试过滤；旧37个必需键原字全部保留，包含原26和11个affine叶。37条实际定义路径和当前blob分别绑定，末级函数定义各唯一。
20. 当前58个Rust的外部进程入口词法核只见4处 process::id；实际Cargo与just接线未变，因此不增加业务codex CLI预构建。结论只限这些实际来源和入口词，不作全仓否定。
21. 工具版本/action commit、短私有/tmp、单构建/单测试线程、执行覆盖拒绝门全不变。新helper相对旧helper仅15处完整文本替换，16个辅助函数（包括snapshot和protected_lines）逐字相同。

## 正常执行与完整原件

22. 来源/工具/完整tree/diff/工作树清洁与无预存JUnit全部通过后，先 `just test --locked -p codex-hepta-ndu`，再 `just fix -p codex-hepta-ndu`，最后执行第14项fmt。
23. whole成功取决于原just/nextest真实退出；必需叶仅是附加门，不代替整个crate。测试后工作树和74针必须完整不变；37必需叶任何 failure/error/skipped 或重复均拒绝。
24. fix与fmt实际exit0，且各阶段/最终的全diff、status、untracked、保护行、3路径许可、5归档缺席均合格，才可能 gate_passed=true。保留原所有失败路径和无自动重试规则。
25. finally尝试保全完整JUnit和final原件；8MiB只限制成功解析，不据此裁剪失败JUnit。owned group清理不确定即拒绝后续命令，未知不填0。
26. `postprocessed_content_tested=false` 仍固定。新的非空fix/fmt产物须再独立审阅，不能借测试前字节通过覆盖后处理结果。
27. 正常always上传完整工程/source原字、全部命令日志/JSON、JUnit、五阶段快照/patch、receipt、manifest及平台outcomes；新artifact使用独立v2名，旧run/event/原件保持。
28. 当前任务仅正常Git/纯字节/JSON/文本核对，无候选AST/import、编译、测试、模型、H、tree/commit/ref或派发。ROOT负责真实工程push及后续验收。

## 原预算与本次增量

29. job45min、gate36min、toolchain5min、平台元数据1min；source与engineering fetch-depth64原样。距离7在原depth范围内，未增历史fetch预算。
30. 共享命令窗口2040s，test1200/fix600/fmt120/普通命令30s；每次仍取自身上限与共享剩余减5s的较小值。原group cleanup2s与final capture90s不变。
31. 命令窗口加final capture名义上限为2130s，小于外层2160s；文件拷贝、hash、cleanup、发布与调度均实际占用外层窗口。该算术不是完成保证，未把所有命令上限简单相加或额外延长执行。
32. 每快照160路径、单文件8MiB、总64MiB、成功JUnit解析8MiB及观察free disk≥8GiB门全保留；没有新CPU/RSS硬限额承诺。
33. 74原源加5份未变快照的源基数为6,614,172 B；它不是完整artifact上限。日志、patch、receipt、manifest、平台附件与后处理体积另计，接收预算必须按实际ZIP准备，不能默认沿用旧16MiB总界。
34. 工件所含旧归档身份检查不赋归档写权限；新准备不新增编译次数、fixture过滤、可接受失败或后台任务。

## 审阅交付

35. EXACT_DELTA保存旧 ed5f09e/helper、c26a7a2/workflow、f007062/RUN到本版的15处/8组/13顶层字段正反重建；所有输入是完整原字，不靠摘要补源码。
36. SOURCE_BINDING给完整source/parent、188/171两份正常compare、11树、79完整原字身份、3+5分区、37定义、原保护行与旧失败证据。STATIC_CHECKS保留两个纯文本reader错误及其修正，不把reader错误归为候选执行。
37. 本门尚无新event、case总数、资源实测、最终patch或pass。它验证当前有限 affine-yz 条件步与whole-NDU回归，不将其升级成一般连续BSDE、真实owner授权或四模态端到端结果。
