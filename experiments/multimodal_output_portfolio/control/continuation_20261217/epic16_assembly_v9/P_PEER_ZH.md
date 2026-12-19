# V9 P／sidecar 复原／closure／shim 独立静态审阅

结论：PASS_STATIC_IN_REVIEWED_SCOPE。未发现本增量的静态阻断；这不表示 ASM/P/E 已运行或已获执行准入。
范围限最终 DELIVERY 14d1fee9b426834c4069fdc09991e08e179e8a91 的 P、闭包和 shim。共享图、assembler 全文及 1 MiB 聚合预算由 control_theory／ROOT 独立负责；本稿仅核直接消费接口，不冒领其全文重审。

## 原件与阅读范围

- P：d1104f92eb719f4d402380b320493a6ddcfbfca9；386 行／26165 B；SHA256 c2a3e52991d57acff7eef2dc6bf0931b3c95b8d983a46201c4302438f400a752，全文已读。
- closure：19278823189411e0643a17735c321662c02e9d5f；131 行／5202 B；SHA256 b408e0252dbeed4a51ef498285e8a9a709f8956ee0e08327e61c7eb36f210331，全文已读。
- shim：c247eff7aadd1058bae2257d4f426c46f099272a；158 行／8568 B；SHA256 886bb2e56f29d2ca49fb71456d5cd8a302488b0dca23a68f6e9e9651f915c8ad，全文已读。
- 协议 10b58db0a336b86f1453ed356323a966fea6f3ee，41 行／5522 B，及 P/E 两 binding、两 PROCESS 模板均完整阅读并独立核字节身份。
- 实际取回 graph 324e5c84e8c625bcb626479840427fe7e8b55c26、assembler 1d4a75e9943ff675829797b291988b0da5a56e11；阅读 configure／remember／collect／encode、sidecar save、encode_receipt／save／finally 的相关范围。
- 旧 V8 P 62ca5d3ae88c21ba993236a71b1044028d2cebc3、shim 2a63538ed355d5281561d3528fadef29a40ea160、closure 625fa36f880c724e30a55c5aec67ada8fa805a8a 本次完整重取。旧 peer deb25af41cd162002da1f9f28708cde99d11024b 保留。

## 精确增量与依赖

- 168f9f2e1dd1a315c957abe99cb835ad08ae24ba 中 P 的 8 块、shim 的 5 块文本替换，逐块检查唯一次数／声明次数，正向精确生成新全文，逆向精确恢复旧全文；无额外源差。
- P 的 metadata_read、bootstrap、stop 原字不变；完整 run 只改变两处 assembly schema 字符串。shim 五个辅助函数原字不变，main 只改固定 assembly_epic16_08→09 路径；所有其他 shim 逻辑保持。
- closure 的两代完整对象与 exact delta 一致。E07ba、support596b、media474b、codec7f2 四个科学 tuple 原字保持；fixed_input_sources、目标合同、metadata_input_budget 及未完成 claims 均保持。
- 7 个 transport 源共 253274 B、5 个科学源共 76069 B。11 个依赖原文完整取回并独立计算 bytes／SHA256／Git blob，全部匹配；每个实际加载源均不超过 65536 B，graph 为 65535 B。完整取字节不等于逐行重审所有历史源码。

## 两个 sidecar 的完整读取与复原

- P 先完整读取 externally bound receipt_raw 并核 ROOT 给定 SHA，再构造不重名 evidence。fragmented_sources 与 failed_attempts 两引用必须分别是 exact schema／path／identity 三字段字典，路径只允许对应固定 .json 名称，identity.bytes 必须是真 int。
- read 经原 io.child／io.read：相对路径不得含空段、点段或父目录；组件符号链接拒绝；有界普通文件完整读且读前后 stat 相同。随后完整 bytes／SHA256／Git 同 evidence 匹配，并以 seen==pin 强制 sidecar 身份三字段及值完整相等。
- 原 io.parse 拒绝重复 JSON key 与非有限常数；两个完整 body 分别必须解成 list、dict。只有随后才替换内存 receipt 的两个字段。receipt_raw、外部 SHA、最终输出保存的原 receipt 字节均未重写。
- 复原之后仍执行原 complete/scope/count/source/plan 门、共享图 configure／collect 的全部 derived 等价比较、173 canonical 覆盖、原失败／unknown 历史、21 producer 链及全 16 文件前后完整 hash。
- graph 的 encode 默认保留历史编码，仅生成的 sidecar 与 reference 显式 compact。P 的 check_saved 对同一最终 graph 派生的紧凑原字逐字比较。assembler 在保存 sidecar 后记录完整 META_FILES 身份，encode_receipt 只在副本中引用它们，不删除完整 body。
- P 完整读取两个 sidecar，按原 metadata_read 计入唯一完整输入字节，并在末尾重读；重复读取另记总调用与字节。8 MiB 是明确输入元数据口径，不是进程 RSS 或无需实际验收的输出成功保证。

## 资源、错误与准入范围

- P 输出仍 4 MiB／152 文件，E 仍 8 MiB／295 文件；没有新增模型 forward、改变 media extraction 或目标合同。两个额外 sidecar 读取只进入原身份索引，不另复制两个输出文件。
- P/E PROCESS 的 stdin 逐字等于对应 binding；shim SHA、closure SHA、P worker SHA、09 输入目录和 v9 source/output 根一致。普通 outer 600 s／CPU100／nice5 保留；shim 成本仍从 576 s 剩余窗扣除，再同 PID exec。
- 两 binding 和 PROCESS 的 MemoryMax 仍 null；原实际结果 SHA／job 尚为不可派发占位值。原 scientific venv 未恢复的事实保持。标准库 transport 恢复不能替代科学环境准入。
- 任何 sidecar 缺失、重复／非法 JSON、类型／完整身份／重新派生不等，均沿原异常及 failure-prefix 路径拒绝；不把引用或摘要当作 H 认证、readonly lease、已执行 model 或费用全部已知。
- ASM 的 1015423 B complete-success 静态投影及 33153 B 余量仅作为作者／另一审阅范围的声明引用，本审未独立重算其 21 原件投影；实际每件／聚合 runtime cap 和完整收件仍是最终验收门。失败可能仅留下 prefix，未承诺任意失败都能出版最终 receipt。

## 独立检查与未执行范围

- 本次 72 项纯文本／身份／JSON 检查全部通过；记录 d7b29ff5b487a7d720b205c708f3f72e4337ae4d（13759 B，SHA256 89f4c9721f566f8a64756b4ea9e8f3d5d056ebfcfe19513e74cac803ed1f24bf）。
- 首次自写文本检查错误地把 shim main 预设为全字不变，实际命中已声明的 08→09 路径；已修正审阅比较口径并记录，产品源未改。此为审阅器假设修正，不是运行候选所得失败。
- 全程仅 Git 读取、纯字节 hash／文本替换／数据对象比较与 create_blob 回读；0 AST、0 Python import、0 科学／模型／候选执行、0 H 调用、0 tree／commit／ref mutation。
- 本 peer 及检查记录均 Git 原字读回相同；不重复跑旧 V8，不替 ROOT 派发。
