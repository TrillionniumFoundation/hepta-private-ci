# Q3 STORED ZIP 整流 XZ：纯字节传输合同
1. 基线ad488d4360c0cc64202c0ca34437bc97c9ae3afb及已审Q2合同c2eccf0233707599ab2684a0c52d8452b437fa30原算法继承。本版8组/11次字面替换，只更新Q3路径/标签/schema/实际raw身份，5helper逐字不变。
2. 输入为已正常成功Q3 originals_124.zip：28672408 B/SHA2a06e048ebf102e8e2687eff79dee5c80e7cab041aff2fa475ff2b02b4c9f4ac。实际receipt2652baafb8410107bbf666b88344c7b00a7078dd完整原字/SHA已核，124原件合28652308 B；本作者未独收整ZIP。
3. SOURCE=/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-memory-q3-xz-wrap-20261218-v1.py；RAW=/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-memory-q3-preservation-20261218-v1/originals_124.zip；OUT=/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-memory-q3-xz-20261218-v1，必须不存在。
4. 新177行source338329cd9e3603b51eb0047467aa123e33d81f2b，8636 B/SHA05f9c4614a27a90e5e259973948c0daf323ade56fe5255cd6b3d19187ef7765f。正常python3.12 -I -S -B -u，外部参数传同SHA，当前CREATE用data_base64/absent。
5. 先全ZIP SHA、随后再读/压缩时重核；逐目录O_NOFOLLOW，原文件/成品regular+nlink1，前后fstat/current-path七元相等。只读原ZIP，输出独立create-only；不执行ZIP内容，不重新模型/codec/科学。
6. 单同步LZMA2/XZ/CRC64，dict16MiB、lc3/lp0/pb2、NORMAL/BT4/nice_len64/depth0，原设置不动。压缩结束flush/fsync，释放compressor，再以64MiB memlimit完整流解压，每输出块≤65536 B。
7. roundtrip须原长度/SHA完全一致、CRC64/EOF、无unused suffix、无拼接流；XZ整流SHA/Git-blob SHA1及前后stat也核。原STORED标签是固定输入的实际身份声明，不冒称wrapper重新逐成员解析。
8. 保正常120s/256MiB/CPU100/nice15，内alarm110s，FSIZE仅min(继承值,64MiB)，不提高AS/CPU/更小文件限。C调用可延迟Python信号，成功时长/RSS不预承诺。
9. XZ≤64MiB、receipt≤128KiB，总新文件payload≤67239936 B，沿Q2不增；非目录磁盘quota、非原科学96MiB预算变更。压缩比/运行成功未知。
10. 完成只写originals_124.zip.xz和receipt.json；新schema hepta.q3.stored-zip.xz-byte-wrapper.v1。receipt耗用快照先于其出版，不冒称原子快照、目录fsync或断电事务性。
11. 失败保独立partial，可能无receipt，不自动重试/覆写。receiver仍须正常终态、实际XZ SHA和有界解压原ZIP SHA，再按独立124原件协议验收；complete字段或CRC单独不足。
12. Q3原train COMMIT与dev-eval下降保持，不构成新接受或生产准入。actual XZ身份/job/null，ROOT唯一stage/start；作者0H/压缩/模型/AST/候选/ref。
