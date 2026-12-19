# Neuron／NDU／Agentd 三 crate 门：独立静态审阅
结论：PASS_STATIC_UNDER_DECLARED_SCOPE；本审没有运行候选、AST、import、编译、测试、fix、fmt、H 进程或 ref 更新。
这不是工程执行通过，也不证明三个完整 crate 能在原时间窗内完成。
## 1. 最终绑定
| 对象 | Git blob |
|---|---|
| helper（437 行，32,204 B） | e11d72d5447950ad7dad3da0b8320a403085fbe6 |
| workflow（114 行，4,781 B） | b62250af29ee10668b439f1b24a42dcafe8ccc16 |
| 最终 RUN（205,424 B） | 38373aa0488f9ac2ada87421e5dafa136850dcbd |
| 最终协议（78 行，10,002 B） | ef274f55568ce386f4eb7bf3c21746e3b0e0ed0f |
| 23＋9 精确替换 | e2d399b382cdb0b27dea82a48b4b32783de88481 |
| 作者函数／身份记录 | 5aefac69626ca6235409a45ade366573fc38bea5 |
| 正常 Git 来源／完整树映射记录 | f7584f9984a2ae6f69540d98e7c36f53c7311ce9 |
source=3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183；tree=a423ae90eff68fb5be8a2b07a9a3fa9bc75b09ea；base=856d7e28dbc5bc5a542535f05688f4f2808e360e。
helper SHA256=54657eb59411f0575bb061b8398a0c28e74ff509aec173f733d33a9aa9723645。
RUN SHA256=deee8dce7a1dc2c0f94363ebd3a100b1d92dc43dcffba0628b8ca6c19a4a803f；协议 SHA256=eba88baa4e2daf103ba2316393e86df7561ba53c565cdbcb56ce274e964c538b。
旧 RUN 9388dc39／协议 de3936 保留为前稿；最终仅新增一项 true 声明和协议第62行的失败 XML 保全范围说明，源码不变。
## 2. 实际阅读与独立数据核对
完整阅读 helper、workflow、协议和23＋9替换；重新取旧 ca80ea27／36f7a7a6 原字，逐步正向及逆向重放均精确相同。
按纯文本函数边界独立比较 need、identity、binary_identity、owned、save、save_json、absent、cleanup、run、git、text、interrupted，12段原字相同。
全量解析 RUN／来源记录，独算275唯一针与6,051,046 B、715路径集合、64 Rust的46＋18互斥完整划分，以及全部41必要叶的唯一已固定源路径。
核对提供的正常 Git tree 映射275项；本审没有重新发167个树API请求，也不把715个叶身份记录称为715件全文语义审计。
源码真实 admission 会重新核 source/tree/ancestor/ahead33、每针原字与 ls-tree、完整 NUL diff 和715路径集合，不能只用截断300项 compare.files 通过。
## 3. 稀疏检出与 formatter
18归档项逐一绑定路径、mode=100644和原 source blob，全部属于明确 experiments 前缀；46实际 Rust 完整纳入275针。
源码要求二者无交集并且并集恰好是64项；没有以“忽略 experiments”任意排除其它变化。
admission 与每次 snapshot 检查18项不存在且不是 symlink；异常 snapshot 先保存差分／status与有界文件，再拒绝，不能把拒绝当完整成功快照。
实际读取 scripts/format.py 4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb 的 changed_paths：只有实际文件或被删除的指定格式配置进入处理。
当前变化没有这些格式配置；因此归档未物化时不会因 base 全树差异而被当作实际 Rust 文件格式化。没有修改 formatter 或隐去全树 diff。
另6个 infer／ledger 已采用后像仍完整固定，若 fmt 再改变它们，允许范围门会拒绝；这不是预先保证它们不会变化。
## 4. 真实命令、JUnit与失败保全
实际命令先构建同 source 的 codex-cli／codex，保完整二进制身份与版本，之后设置该精确 CARGO_BIN_EXE_codex。
唯一 test 命令选三个完整 crate，保原 workspace、features、nextest profile/retry，没有按41叶过滤。
JUnit要求三个真实 unit classname 均存在，按 classname＋唯一末级名称逐叶核23 Agentd＋2 NDU＋16 Neuron；16含7数值、5Cell、2双错新叶与2原lost-ACK扩展。
所有 XML testcase 仍拒 failure/error/skipped；保完整其它binary、原属性和实际总数。ignored未列入XML、自动retry和历史旧153／236／391不能被外推成此次执行。
fix和fmt仍后处理；普通fix非零保差分后允许fmt，timeout／清理不确定则阻断下一命令；postprocessed_content_tested=false不变。
原控制流在普通失败时尽力保留日志、XML、final snapshot与receipt；硬取消、保全本身异常、磁盘不足等仍可能只留前缀，不能宣称所有失败均有完整收件。
## 5. 时间、并发与证据容量
90分钟job、79分钟step、4500秒共用command window、build/test各1800、fix600、fmt120、cleanup2与finally90完全保留。
同一绝对窗口扣除实际已耗时；下一条命令须上一属主进程组已不存在。短私有TMPDIR、实际CLI前后身份、单build/test线程保持。
无新增物理内存或aggregate-CPU硬界；不能因扩大到三crate便声称原1800秒test必然够用，旧fix600失败也不会由本静审消失。
snapshot路径上限显式从160／224变320；单文件8MiB、单snapshot64MiB和JUnit8MiB验收门不变。
最初275原件＋六份完全未变snapshot就有42,357,322 B，尚未计日志／patch／XML；旧16MiB数据reader明确不可沿用。
finally原本会保存超8MiB的失败XML，故8MiB仅是JUnit验收门，不是所有失败保全的硬cap；最终RUN／协议已准确收窄，没有删原件迁就旧receiver。
源码没有aggregate artifact硬cap；ROOT须按真正生成的ZIP成员／大小冻结后续纯数据接收预算，不能从320路径自动推总量上限。
## 6. 范围结论
本范围未发现阻断。所有平台setup、实际编译、测试结果、真实总case、fix／fmt、完整归档与后像性质仍待ROOT唯一正常工程事件及原件接收。
不赋予producer认证／owner权限，不把Cell原Result保全当durable费用结算，不将未知成本填零，也不把数值20维与实际Cell接线当全局NDU或自然四模态收益证明。
