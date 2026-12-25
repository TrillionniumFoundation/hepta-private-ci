# v4 的唯一行为修复及历史事实

本包只有源码。v2 原构建因 owned_file_symlink 中止，末门 ordinary_file_link_contract 拒绝；v3 已修该两项，但其实际 H1 在 original_cache_input_unchanged 拒绝，五个构建 phases 均 not_run。两次 v3 缓存检查同为 copied_checked=21、personal_sources_checked=20，active_relative 指 allocator-api2-0.2.21.crate，十组 owned_pairs 均已保存且首末相等，10453件源码树首末相等。原结果、目标目录及失败费用保留。

当前只读诊断的个人 archive 与 owned 副本都为63622 B、原 SHA683d7910e743518b0e34f1186f92494becacb047c7b6bf616c96772180fef923；个人 inode/mtime/ctime 与原物化 stamp 不同。v3 没保存当时失败 read_file 的返回值，不能把事后观察填入原件，更不能识别修改者或把H1改成成功。

新合同始终要求个人源及 owned 副本的完整原 bytes/SHA。旧物化 stamp 是不可覆盖的历史事实；本次 first pass 完整读全部1278项并建立当前 stamp 基线，second pass 完整读后必须与这份基线相等。允许已登记的跨 run metadata 差异，不允许本 run 两次观察间 metadata 改变、当前字节改变或未完整首遍后自行重设基线。稳定读依旧核 path/fd/末次 stat，不声称持锁或排除两观察之间的所有外部写入。

每个 personal read 在调用前建立有界观察行；正常返回后、任何 pin/metadata 比较前保存 observed_pin、observed_metadata、materialization_metadata、run_before_metadata 和所有不等字段。若 read_file 本身未返回，相应值仍null、read_returned=false，实际全局IO及外层首错保留；不能编造一个未返回的pin。每遍最多1278观察行，首遍失败则final pass明确拒绝未完首遍，不再建立新基线。

v3失败 H=1a2ab0f545c-d253-22672，digest0070ff3baf6191ce460d387125ca5300431cb1377675cf542eed0033673bfb8f；完整 RESULT3605923 B/00ae9af415ccb92933146daf1bc685d42b38c240af884d72c27094c1533ebe0c，发表59d19f7e45181e2e41716b621eee8e1db9b43b9e。新入口实际读该v3全文，按其保存lineage严格相接v2失败H/pin/phase/compile receipt、旧成功物化和原probe。v2失败RESULT3577517 B/043cc7172b9f38efe7d955dd9250d0857cebeb27e42c25d19b5e588fb69eb6ec本轮不再打开，原件仍保存；不能声称两个旧失败RESULT都由本轮全文读取。v2的925B原compile receipt继续原固定路径完整读，必须与v3嵌入值相等。

一换一发生于source_before、admit、source_after三处，每处增加28406 B，共85218 B；两种旧/新RESULT的1MiB分块数及EOF读取次数相同，不加读取轮次。其它源码/元数据的必要新字节另按实际read_block收费，原8GiB/200000calls不变。没有新cache复制、安装、materialize、网络或额外构建owner。
