# 锚定旧摘要和真实数值载荷

旧清册内 2,457 个未核对象未排入 R 或 P。按全部 44,762 个互异对象的 Git blob ID 升序从零编号，单独核实其中 266 个摘要文件，保留另 14 件涉及不纳入路径的对象。逐项校验 Git blob、UTF-8 和摘要行结构；不打开摘要中指定的文件名，也不按文件名拉取任何内容。

266 件共有 400,601 字节，4,170 个非空行，GNU 行 4,169，单列 1。未识别行与同一清单内同名不同摘要均为 0。共 3,763 个不同的 SHA-256。对照四批 P 类经 Git 身份校验的 1,299 个互异载荷，计 120,770,961 字节。重新计算其实际 SHA-256，有 14 份清单、53 行出现对应值，共命中 50 件、10,839,486 字节。报告仅保留清单序号、计数及命中载荷序号。

摘要相等支持旧清单确实引用了相同字节，不能独立证明对应文件名、作者、预训练来源或任务表现。未经比对的其余摘要可以对应源码、评估输入等，不能按权重缺失计。50 件 P 已在前批中，合并只增加 266 个 C。清单索引只汇总 R 基本批、1,299 个 P 和本批 C，另见后续含 T 和超长记录的汇总。
  
## 重放

清册与按 Git blob ID 命名的缓存留在本地。依赖前批 history_numeric109.json 与 history_probe.mjs。第一行可独立复算分组和身份。第二行需要 266 件清单和全部 1,299 件载荷缓存。核查使用同一 V8 函数分批完成，Node 入口另经语法检查。目标文件须为新路径。

~~~sh
python3 -I -B history_checksum_index.py "$LEDGER" history_batches_4267.json --output /tmp/sums-map.json
node history_checksum_replay.mjs /tmp/sums-map.json "$CACHE" /tmp/sums-result.json
cmp /tmp/sums-result.json history_checksum_replay.json
~~~
