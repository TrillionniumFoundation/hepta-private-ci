# Pair PR #8949 后续 CI 源码整合

状态：已建立未引用 Git 合并对象；没有移动分支、启动工作流、编译或执行测试。

## 固定身份

| 项目 | 身份 |
| --- | --- |
| PR 分支前像 | `d7fdbfecb8c5cab85e46136fc4cfe6f10e56aaac` |
| 选定最新 main | `07e5265b02853da34c97aed44e2bdeeb85c1831d` |
| main 根 tree | `17d914d6d72c75010b1a3452fdd61b3d8d52a991` |
| 源码合并 commit | `d7f8935a02bacc6760ef425946c9abb8e1ee91f8` |
| 源码合并根 tree | `f76fef4dcd3fbf6d2dd2b289a6ee6a4f5b76f55d` |

合并 commit 的有序 parents 为原 Pair 分支、选定 main、HIA 修复 `d434d8b3bb4d68e5220aa3c72877a531699c96c0`、已审维护 `6ca8a94f12a7c0fdf97e6c4ed92b0e3e275631b6`。此报告位于其后续资料 commit，不改变科学源码。

## 整合范围

1. 保留原 Pair 的 12 个源码文件、4 个资格入口文件和 15 个证据文件。包括原始 ZIP、最初未格式版本记录、实际首次资格与最后 fix/fmt 差分；没有重写旧资格清单。
2. 导入 HIA 修复的 2 个源文件及 6 个原始资料文件。`target_provenance.py` 仍为原 blob `b91f13e275c120e6731acce997d251f32f06f8ba`。
3. 导入已审的精确 Pair ZIP allowlist 条目、`cargo_owned_object.rs` 三个数组的格式化、同 blob 的研究文档改名及两份引用修复。
4. 全部其余内容来自选定 main。读取期间 main 从 `91c360607c06b196e1c60646db7da779e5eb439a` 前进到 `07e5265b02853da34c97aed44e2bdeeb85c1831d`；唯一新增变化为其他 NDU 工作流，已完整保留。

所有 45 个受管路径的新旧 blob、来源 commit 和 mode 列在 [ASSEMBLY.json](ASSEMBLY.json)。删除的旧文档路径计一个路径，新增同内容文档路径另计一个；Git compare 因将其识别为 rename 而显示 44 个文件项。

## 实际静态核验

- Pair 的 6 个原有文件前像和 6 个新增路径的缺席状态全部匹配。
- 选定 main 的完整 `codex-rs` tree 与 Pair 基线完全相同。完整未截断列表分别有 13,454 和 13,460 个条目；Pair 仅改变其约定的 12 个 blob 路径。
- 合并后的 `codex-rs` 全量读回为 13,460 个条目，相对原 Pair 子树只有 `utils/hia-native/build.rs` 的已审变化。12 个 Pair 源 blob 和所有 mode 均保持原值。
- 合并 commit 相对选定 main 的 Git compare 展开 rename 后恰好等于清单的 45 个路径，所有后像 blob 一致，没有额外路径。
- 原 Pair 资格目录 tree 仍是 `265b5e4e3906bd721950c8d38d10991abe39f2aa`。15 份 Pair 证据及 6 份 HIA 修复资料按原 tree 逐条匹配。
- 选定 main 的 allowlist 尚不含 Point ZIP 新条目，且逐字节等于已审维护的前像；因此此次直接导入已审 Pair 后缀，没有删改并发 allowlist 内容。

这些是源码身份和整合检查，不能当作新候选的运行资格。

## 预计工作流行为

根代理若随后把已打开的 PR #8949 分支从约定前像正常前进到本候选，GitHub 将产生 synchronize 事件。

- 原 `blocking-ci` 的 `pull_request: {}` 接受该事件；原 blob-size-policy 和 Codespell 可复用工作流由其调用。其他执行分支仍由原依赖范围选择器决定，本次没有改变选择器或跳过门。
- 原 `hia-native.yml` 的 pull_request 路径规则匹配 `hia/**` 和 `codex-rs/**`，因此预计触发 HIA native owners。实际作业结论必须读取新 run，不能沿用旧 run 的结果。
- 原 Pair 专用资格工作流只声明 `pull_request.types: [opened]`，因此不会因这次 synchronize 自动重跑。它及其原输入、证据完整保留；本次没有改触发器、重写原输入或主动 workflow_dispatch。

旧 Pair 实验的历史结果仍只适用于其原记录；这份整合候选含新的 HIA 编译闭包修复，正式门尚未执行。既有其他 CI 阻塞也不因建立 Git 对象而消失。

## 发布边界

本次只创建 Git tree/commit。正式更新 ref 前应再次确认 PR 分支仍为约定前像，并检查 main 此后是否又有同路径变化；存在变化时重新核对，不能覆盖。此次工作没有作任何分支更新或 CI 调度。
