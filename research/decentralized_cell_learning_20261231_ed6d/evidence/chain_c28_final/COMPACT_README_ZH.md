# C28 最终精确验证紧凑证据包

本包从已冻结的 13,348,671-byte 完整 ZIP 逐成员取出真实原件，所有保留成员与原包 FILES_SHA256.json 对应。打包没有重跑测试、构建或钩子，没有修改 Git 源码、元数据或远端。

## 包内实际包含

- source / metadata 两条原始 commit bytes、提交身份 JSON、完整 source generation 身份、最终 C28 identity、发布 handoff。
- 9 个变化 source 文件与 2 个 metadata 文件的完整 UTF-8 原字节；CHANGED_FILES_IDENTITY.json 列出实际 Git mode、blob、SHA256。
- 最终精确 source 的全部 10 个命令回执及原始日志：preflight、工具链版本、90 个 Rust harness 测试与独立 fork、fmt、strict Clippy、locked Cargo metadata、44 个来源负控、191 个项目边界控制、diff check。
- staged 与 committed pre-commit、pre-push dry invocation、structure-only、dev、diff 共 6 个原始门日志与回执。
- Markdown 验证回执与结果、12 个控制的实际日志、1,356 个 Markdown / 9,073 个本地链接检查的实际日志，以及原/现检查器完整源、现 checker 精确 pin 的审阅记录。未将其记为完整 check_repository 执行。
- 历史 C27/b0 失败及原重跑、独立诊断、alias/fork/构造早退负控的实际小型日志与来源/hash 索引；初次 metadata exact-fields 拒绝也保留。

90 指最终 source 的 Rust harness 总数，独立 harness=false fork 程序另计；旧候选的 88 / 89 不混入。资格状态保持 PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO，生产等标志仍为 false。

## 有 hash 引用、没有重复装入的大件

EXTERNAL_REFERENCES.json 列出完整原包、全部 Markdown 正文归档、Git tree index、详细 links/input 索引、旧 C28 与中间候选归档、完整 RAII 诊断 tar、Git bundle、publication JSON/gzip 和组合 patch 的路径、字节数、SHA256。完整原包仍原封不动存放于 ROG。

这些未装入的大件可从完整原包或已独立保存的归档取回。包内仍有全部本次变化源文件、两份完整 metadata 和所有最终实际验证日志，故不只是摘要。要恢复完整仓库需已有 C27 基线/历史或使用所列不可变 Git commit；本包不冒充完整 Git clone。发布完成状态由根线程的独立发布回执负责。

COMPACT_MANIFEST.json 绑定包内每份原件。ORIGINAL_FULL_FILES_SHA256.json 是完整原包的原始文件 manifest，不表示其列出的每个大件都在本紧凑包内。原始执行路径保留历史含义，移动归档不会自动重绑定可重放路径。
