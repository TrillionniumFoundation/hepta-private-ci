# F60-01 独立静态复核：AGENTS.md 的 UTF-8 正文字节预算

## 结论与冻结范围

对作者最终 DEL 0f694426144bfd51f4006b729159f47dd00904b6 的三目标有限复核，未发现新增功能阻断。结论是静态支持该最小修复进入 ROOT 原门，不是 Rust 编译、测试、运行成功或最新 main 已应用的声明。作者原件无需因本报告循环修改。

完整读完新生产源 agents_md.rs 530 行、新私有测试源 164 行及完整 236 行 patch；原生产受改段、原测试帮助函数与模块接线另读。原 1738 行测试正文没有重新取得本次完整语义信用，但通过完整字节重建确认逐字保留。全部20作者 payload 的完整文本身份已独立核对；389项普通文本/身份/patch双向检查正常，0 H、0 Rust、0测试、0科学、0工作树和0 ref。

三个后像为：
- agents_md.rs：8f67e2fd796d749d0a133c2a64bf046e2792c739。
- agents_md_tests.rs：bcac2582043b4a16b5eb75078c8a1e034d673c0a。
- agents_md_byte_budget_tests.rs：65878e7c7271415fd8bae282e1aa932550b2fcaf。

## 实际问题与代码行为

原 read_agents_md 先按剩余原始字节截断 Vec，再 from_utf8_lossy，最后按被截 Vec 长度扣账。解码后的 UTF-8 正文可能大于这个长度：有效字符被截断会产生替换字符，原无效字节也可能扩张为三个字节的 U+FFFD。外层 load_project_instructions 虽然按 contents.len() 扣账，但条目已经被加入，不能补回本次超额。

新 read_agents_md 第154–192行仍走原 read_file、NotFound 跳过和其他错误返回。它先把全部原数据有损解码成合法 String，超过 remaining 时回退到不大于 remaining 的字符边界，truncate 后仅对真正加入的非空白正文扣同一个 text.len()。remaining 改为 usize，与 max_total 和 String.len 的单位一致；不新增转换溢出路径或公共 API。

边界循环没有下溢：只有 text.len()>remaining 时进入，end 初值落在字符串长度以内；0必为字符边界，所以不会在0继续减一。有效UTF-8字符至多四字节，边界回退至多三字节。首字符放不下时可保留空前缀，不人为新增替换字符；后续文件仍可使用未消耗预算。

设初始预算为B，已经输出的项目正文总长为S。每次加入长度l时都有0≤l≤remaining，并将remaining减去同一个l；未加入空白条目时两者都不变。因此S+remaining=B。外层第68–106行使用同一contents.len跨环境扣账，归纳得所有环境项目正文总量≤配置B。原saturating_sub保留，但在这个正常不变量内不需要饱和。

## 保持的作用域与实际限制

全文件双向patch核验确认生产只4个hunk、11新增/10删除；根查找、覆盖/fallback顺序、trust、sandbox、路径及environment provenance、零预算与错误传播均原字不变。LoadedAgentsMd的host内容、单环境分隔、跨环境标签及contextual_user_fragment也未修改。F61错误传播问题没有被顺带改变或宣称解决。

本次cap仅是被加入的项目正文UTF-8字节数。host instructions、分隔符、环境标签、消息包装和既有replacement notice不在这个cap内；不能扩成整个prompt或token上限。read_file仍完整读取，先完整lossy decode相较旧前缀解码可能增加工作量与临时分配；本候选没有I/O/RSS上限证明。这是作者已明确的边界，不是新的未披露行为。

## 新回归源码和接线

5个tokio函数、12个普通临时文件场景针对实际公开加载路径：5个有效多字节前缀边界，4个无效字节有损替换预算，两份层级文档共享预算、两环境共享预算，以及零项目预算保留host内容。断言包含完整LoadedAgentsMd/Option及原provenance，层级/环境两项还核实际拼接文本。全部新源码已读；没有运行它们，没有将静态预期算成通过。

父测试文件仅末尾增加空行、明确path属性和私有mod声明。child的use super::*可在既有私有测试层级使用make_config、load_agents_md、resolved_local_environments、TestConfig及路径扩展trait，不新增public测试接口。TestConfig的Deref/DerefMut与原helper参数相容；两环境helper保留输入顺序，测试不通过修改进程环境传参数。新的pretty_assertions显式导入与现有dev依赖相符。

Cargo.toml第7–9行仍由src/lib.rs作库根；生产文件既有cfg(test)路径导入agents_md_tests.rs。Bazel defs.bzl第331行的src/**/*.rs glob包括新增兄弟文件，393–404行unit rust_test复用库及dev依赖；core/BUILD.bazel原compile_data也包含该源。候选不新增include_str/include_bytes/数据目录、依赖或锁，因此本变更本身不产生bazel-lock-update要求。未声明Bazel已编译，新增路径实际缺席及三目标当前前像仍须ROOT独立checkout准入。

## 原门核对

已完整读根AGENTS faa57cc0…、justfile a215a76…、run-nextest 1ed63ab…、core Cargo/BUILD以及相关defs范围。GATE506529f…保留：
just fmt；just fix -p codex-core；just clippy -p codex-core；just test -p codex-core --test-threads=4；随后just test --test-threads=4的完整workspace门。修复/格式化在测试前，未新加过滤器、skip、deadline或retry。just test仍设置原local profile并进入cargo nextest run --no-fail-fast；scoped metadata优化不删除原参数。

这个GATE是ROOT所有的计划，未给本侧运行许可。完整core/workspace实际需要原生依赖和既有执行资源，三文件补丁不能证明这些工件当前存在。不能用5条新测试取代全core/完整workspace，不能将原构建取消或缓存缺失归因于本修复；这些历史仍独立保留。

## 证据边界

本侧仅静态Git原件、逐字差分及正文证明。完整原1738行旧测试、全部外层conversation消费者和所有平台执行没有在本次重审或运行；作者F60_CALLER_BYTES_ZH.md是既有消费者审计来源，不扩为本报告的独立全链通过。一次合并显示输出截断已记录，缺失的Cargo/BUILD/defs/帮助函数/nextest尾段随后单独完整显示，不给隐藏内容阅读信用。候选生产正文/新测试无修改。ROOT的后续实际结果须另以完整终态、原日志与postimage绑定。
