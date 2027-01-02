# Gaussian migration48 首次结构门：控制绑定审阅 R0

## 结论与当前状态

本交付已固定完整源码与可执行控制，供 root 作最终执行审阅。没有创建运行、派发工作流或移动 ref；候选 Rust、fmt、Clippy、测试、HIA、native、worker 和业务 owner 采用均为 0。这里的静态通过不能继承原 combined19 的 25 项执行资格。

固定生产基底为 dcf5832b31b24b0d8463a5d5b29901f5515d0f44，根树 847949d1b1242a374ba4ef707adc2629b7770a42，codex-rs 树 ba2c908a3895ad835326007b50756eba099f0f2f。候选 48 文件包含 37 个增量和 11 个原已资格上下文；26 个完整父像与固定 Git 树一致，22 个新增路径在该树不存在。原 9711b0fbc30380b6f8dc9b376f9d19bfe15ae770 的源码正文全部逐字保留。执行胶囊仅补明确基底/范围字段，并将源码与父像行按路径排序。

## 控制差分

原来源是已执行 combined19 控制 commit d3f17b4a03eb79c8ffc941de5a966a2646ec14ac。完整 CONTROL_DELTA_R0.patch 保留全部差分。qualify_ci.py 的 28 个原函数逐字相同，包括 held leader、WNOWAIT、完整进程组观察、原组清理、日志、JUnit 与 summary 联合核验、完整 ELF 测试前保管和执行后守卫。仅 capture_source_mutation、selected_listing、main 因 48/37/11/52 范围和结果命名调整。source_guard.py 的 11 个通用函数逐字不变，prepare 增加 37 与 11 的严格分割及上下文原字节约束。launch_ci.py 的 bind_command_path 原文不变。原 13 命令只更换精确测试过滤器；资源、工具版本及错误处置没有改变。

三个 fmt/fix 阶段只允许 37 个增量变化，每阶段保留完整 48 源、原完整库存与完整差分。11 个上下文文件始终要求与真实生产父像相同。最终源码先冻结，之后才编译和运行；格式或 fix 引入的语义变化仍须另行审查后才能晋升。结构夹具可以安装和冷读明确 Unissued 的持久对象，不能据此产生可写目标或真实 adoption。

## 源与测试绑定

52 个精确身份由 27 个 authored 用例与原 25 个兼容回归组成。EXPECTED_TESTS.json 保存实际完整模块名及出处；真实总库存、ignored 和 filtered 数量必须来自本次 listing，不从旧门复制。门要求全部 52 项各出现一次、均非 ignored，测试 ELF 在运行前完整归档并验证 SHA/CRC，执行后仍须逐字相同。JUnit、PASS 行、汇总、退出码必须对应同一精确集合且 retry 为 0。

源码保留真实 File/witness/replay、私有 lineage 比较、非循环 proposal/fence/genesis 绑定、独立 Migrate origin 与 tag11。普通 Observe/RETURN 路径未被当成迁移；HPTAGU01 不隐式变成 HPTAGF02。trusted selection、持久 clock issuer、实际 native prior 以及可写 target activation 仍未闭合。

## 完整树容量与模式

固定 dcf 全树只读审计取得 431 个未截断递归分区和 3 个直接树，独立重算 9,662 个 Git tree 身份并得到原根树。58,632 文件共 1,525,117,952 B，最大单件 22,313,323 B，原 64 MiB 单件/3 GiB 总量/250,000 entry 上限足够。叠加候选后为 58,654 文件与 1,525,247,753 B。完整 ls-tree -r -z 输出为 9,098,862 B；复用的 source_guard Git读取不含 ACT 的 4 MiB 截断上限。

模式为 58,527 个 100644、104 个 100755 和 1 个 120000；没有 160000。唯一链接 codex-rs/vendor/bubblewrap/LICENSE 的链接本体为 7 字节 COPYING，Git blob d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91。读取、SHA 与 Git 身份按链接本体处理，未跟随链接。元数据审计不替代运行时完整 checkout 字节核对，也不授任何后来新增 gitlink 的来源资格。

## 实际静态验证与保留的失败

实际执行过的仅是源码生成、文本/哈希/AST 核对及 shell 语法检查：48 候选与 26 父像全部相同；固定树父像和新增不存在检查通过；4 个 Python 控制 AST 解析与工作流 8 个 run 块的 bash -n 全部为 0。没有导入任何候选控制模块，也没有运行其中的命令。

首个源码生成尝试因原胶囊行未全局排序而在排序断言退出 1；该作者阶段失败、原生成器和输出均保留。独立修订只排序运行胶囊的列表，正文不变，生成及静态检查退出 0。此事没有进入 Rust 或 CI，不能记作旧候选失败或实际运行修复。最终 14 件控制文件已逐件创建 Git blob 并完整读回相同。

## 首次执行和结果口径

冻结 key 为 a77714-gaussian-migration-featureless48-github-r0。工作流独立控制 commit 的 push 必须含 [GAUSSIAN-MIGRATION48-R0-ONCE]，仅 attempt1；手工输入也必须等于完整控制 SHA。当前还没有该控制 commit 或 run 身份。

保持 Ubuntu 24.04、2 CPU、12 GiB、Tasks4096、7185 秒触发/7200 秒 service/7240 秒外层、0 retry，以及原磁盘、日志和产物上限。只有原 outer0、完整 RESULT、无 FAILURE/CUSTODY_FAILURE、真实进程/cgroup 闭合和完整原件保存全部满足，才可称本次结构门通过。任何部分失败或未知都保留，不能自动改源或重跑。即使通过，也不代表新的科学样本、数值迁移、跨重启时钟、可信选择或生产采用。
