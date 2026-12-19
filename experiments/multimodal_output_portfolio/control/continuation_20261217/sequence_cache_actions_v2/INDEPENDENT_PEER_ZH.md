# Cache v2：真实编译输入修正独立静审

结论：PASS_STATIC_FOR_CORRECTED_CANDIDATE。已知 docs/modules 输入缺失获得精确补齐；实际编译、测试与原件收取仍待 ROOT 的新工程事件。
旧 run50304023397 的失败及旧 v1 RUN/workflow 均保留；本审不把新输入声明当旧门成功，也不要求重发旧 job。

完整取回、全文阅读并独算身份：
- helper 039cdbde1174cbe6b87f0d8a8ab0936a8042dfd9，356行/25316 B，SHA256 79795e9513a49f28b8cafaecea78f1cf6c7770fe9a82c6ed1fb9c69249521c54。
- workflow 934d84f25b273080d1e73588a737073c14b99517，114行/4665 B，SHA256 4d7e56a8d5ce19905ae64c347eb75d62ff27918749cf4fb08a1d887707876881。
- RUN 52f2366c03c26bf3d6e786a0616b68493ef78d42，222行/9052 B，SHA256 de2b86f3b8fa418c5184d79dae0ff140afecfe1c810eeccbf9e49df4af342524。
- 协议 02731a4c505d5faf1f6e0ba9bb0a2e9df57c1e23，58行/5429 B，SHA256 ab92e18a7c74b60e80e24be84288b86e8b3c6560760c6b7e948a7ed1c48f76ab。

固定源码仍 f6c34307bdd884b577783bac6e5617779eaaaae9，tree d0f02b1772c101b8aea870df5e1fe3b1b362dfce，base c3955df63675bcfdb759974d914d585e21980731。
本审完整读取旧 helper962477、workflowb284、RUN883dd，逐行核新版与旧版。
helper仅7行变化：独立v2目录/workflow/schema、28→30针、sparse与NUL ls-tree加入docs/modules；全部逆替换后逐字恢复旧源。
workflow仅新事件/产物身份、标题和docs/modules一行；逆变换亦逐字恢复旧源。
RUN旧28针逐项相同，新增两针并刷新工程针；schema/pins/engineering_sources以外全部字段逐值相同。30针合计758197 B。

我独立从固定f6c343完整fetch_file取回新增原件，核bytes/SHA/Git并确认与fc6733原件逐字相同：
- codex-rs/hepta-fleet/src/module_catalog.rs，0790a39596629b0d042cd1a343688f9f1cb43400，14778 B，SHA256 1372843a06d3aaefaad74b6adcd22a5720189e8f43f35cb59c26c336e6cd56fd。
- docs/modules/MODULES.json，e4a5965a06b0af917130bd929158e714684a91bc，60117 B，SHA256 be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5。
已读实际include_str!及邻近源码，路径准确指向该仓库数据；catalog全字身份已核，未复算全部模块图语义或独立穷尽全部Cargo嵌入输入。
旧实际973.238244秒/exit101、group_absent、无JUnit/未fix/fmt是ROOT及作者原件报告；我未在此轮重新读取旧完整ZIP，明确不冒领该收件独审。

新门保留整个真实codex-rs/.cargo/scripts并加入docs/modules，没有改产品源、固定六Rust或六必要fixture。
真实两-p just test→just fix→just fmt顺序不变；原源test成功且clean后才fix，timeout/未知子组阻止后续命令，postprocessed_content_tested始终false。
六fixture要求唯一leaf、nonskipped、无failure/error，并保留原name/classname、完整XML与retry信息；不以最终通过冒称首次每个attempt均通过。
精确六路径与cfg/cfg_attr/DENY_ALL/grants_any保护行门未放宽；真实后处理patch仍须ROOT另审。
日志流式hash、JUnit唯一.preparing复制与源/副本完整hash验收、失败前缀、所有source/阶段patch保存均未变化。
45分钟job/36分钟gate/2040秒命令窗口、test1200/fix600/fmt120/cleanup2/final90保持不变；不宣称物理memory/CPU配额。
独立v2入口与concurrency不触碰旧门；硬取消可能使最终receipt/上传不完整，仍按真实平台原件判断。
本审只进行文本、JSON、hash及Git读取/创建blob；0候选AST/import/编译/测试/H/tree/commit/ref。无本增量静态阻断。
