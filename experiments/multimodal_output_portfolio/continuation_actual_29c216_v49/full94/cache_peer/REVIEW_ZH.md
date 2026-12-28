# FULL94 有界 readback 缓存后继：独立限定源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对冻结 MF `0e249b93265bfbdf8b6ad4b4d9d9086aee8c4be29052b8a3cb408507ebf52cd7` 的四个新缓存核、三处活跃接线差分及其实际旧 ABI，未发现确定必修阻断。此结论允许 root 继续其固定 saved-only 资格与后续独立准入；没有执行缓存、GraphView、Store、候选、reader、模型或数学函数，不是运行成功、加速或质量结论。正在另行编写的 qualification outer 不在本报告范围。

## 实际读取与身份

全文读 `rb_cache.py`、`rb_graph.py`、`rb_dense.py`、`rb_store.py`，最终 `ascii94_lanes.py`、`run_ascii94_once.py`，完整活跃差分、缓存契约、资源/失败说明和 root 执行说明。对照原 `gh_retention` 的构造、snapshot/compare、readback/close，`RetainedView.raw/load_part`，原 GraphView 的构造、fragment、pool、validate/materialize/compare/close，以及原 dense 展开函数。另核独立 consumer 的 lane/process/source 接线接受新增诊断字段而不以其代替实际验收。

79 payload 与 80 ZIP 成员全部逐字核 SHA/CRC/EOF；31 Python 仅 AST/compile，零 warning。旧 FULL94 的 48 件原字、7 件改变、无删除；只有 contract 三身份常量、两处 Store import 及诊断记账改变活跃执行源。原候选/费用/目标/数学/独立 reader 全部同字。八份引用源码与完整 B R1 MF `0610c433…` 对应原件逐字一致。`rb_dense.expand_inert` 经过独立 AST 结构比较，确实只改变 loader 参数名和一次调用，循环/别名/键/实例/计数/深度门原字结构保留。

## 缓存命中前的证据

每次 readback 开始先锁住写入口，取得完整 registry 身份。`_audit_all_blobs` 对每个当前 CAS 调原 `RetainedView.raw`，仍核压缩完整字节、SHA、解压 EOF/尾部和原始长度/SHA；旧缓存若存在还要与本次完整原字直接比较。只有完成该遍历后 `_rb_ready` 才置真。所有逻辑 entry 即使 report 命中也完整读回并核 pin，最终 registry 与所有已审 CAS/entry 文件 token 再匹配。异常将该 pass 标失败、清 memo、传播；close 最后清 memo。单线程 owner 和不可变保存文件仍是原信任边界，不作抵御任意特权篡改的额外保证。

report key 包括完整 graph、原序 dense/stencil 实例和引用目录项。命中复用的是成功结构检查的纯报告；不复用 live candidate 返回来跳过生成或 capture。报告只允许无 alias 的 dict 与原 JSON 标量，保留字典插入顺序；每次命中重新生成容器，sequence 在外层新加，避免跨报告 alias。

## 词与 alias 保留

view-local pool 首次走原全词 hash；后续只有同 row、同 fragment/pool 对象、所有 readonly ndarray base 最终为 immutable bytes，且身份/dtype/shape/strides/pointer token 全同，才复用该证明。两 fragment 逐出和 close 清相关引用；可变 backing 不命中。`compare_original` 在每次 live capture 仍实际比较当前全词/类型/顺序/alias。

dense memo 保存已通过原 load/unpack/pack 的不可变标量词。不同 marker 使用迭代构造新 tuple，同 marker 引用由原 walk memo 保持；原 MIN_WORDS=64 避免空 tuple 单例问题。readback 中 byte pool 每个独立 slot 由 memoryview.tobytes 建立新 bytes 对象，原 node ref 仍复用同 slot；array 节点保留原 view 规则。缓存不以相等内容合并不同逻辑节点身份。

## 实际边界与资源

正常 73 Store / 111 readback 次数来自固定 FULL94 调用排程；失败不得预填此数。主 Store 加一个活动 lane，单个活动 view 的显式 charge 上限为 `2×(32+16+8)+16+1=129 MiB`，但不包含原 live graphs、两 fragment、临时编码/解压、Python 分配开销及最终档案工作，不能当全进程 RSS 证明。3 GiB AS、工作/关闭/绝对 deadline 与科学矩阵维持旧值，饱和仅回到原完整 miss 路径。未测得完成时间或性能收益。

独立 saved reader 逐字未改，不导入 rb_store；其全档 SHA/CRC/EOF、typed/CAS/alias、lane/ACK/因果关系验收仍是独立出口。新增 cache diagnostics 只作观测，不能将旧 B timeout 改为成功，也不能将一次缓存资格扩成新 FULL94 科学通过。

## 附件与执行纪律

STATIC、AST_ONLY、STRUCTURAL_CHECK、实际语义读取清单及输入 MF/HANDOFF 随包保存。只进行文件/ZIP/标准库 JSON/AST 元数据核对，零候选或 reader 导入/调用、零 H、零 ref 写入。所有 producer、完整独立 reader、缓存性能实际字段保持未执行。
