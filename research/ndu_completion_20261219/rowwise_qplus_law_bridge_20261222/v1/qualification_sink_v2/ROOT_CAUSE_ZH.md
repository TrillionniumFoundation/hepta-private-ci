# 原 run_v1 首错与最小修复依据
## 已保存的实际失败
- 固定发布：1b7b1fd94e7bb108d483bd548f82e0cdbf98ddf1；SOURCE_FREEZE b84a31184ffc3104b37783a648b39a54015511883c06f28def3b82cde8cc85af。
- 唯一 H：1a2a3e4b28a-d253-147bc，failed / exit 1；stdout 1315 B、stderr 0 B，双 EOF，原终态完整持久。
- 17 原文件共 1072531 B；原 MANIFEST 1823 B / 838203226db583414c666d81bf2d39fc53ca8630c0a03440ef6687627b46f92c。
- 全 17 件已逐块回读 size/SHA，内外 manifest 一致；原 ROG run_v1 未修改。
- Owner 九事件含真实 WNOWAIT status 1、Popen.wait 后 leader_reaped 1、最终 ECHILD；output_complete=true 表示进程/输出已闭合，不是科学通过。
- outer/driver 的 source/runtime/previous/input 所列首末身份全部相同；完整包覆盖范围仍按原声明。
## 因果链
30 个 directed witness 已全部完成及恢复，随后 run_bridge.witnesses 首次写 WITNESS_IMAGES.npz。
bridge_io.Output.arrays 调用真实 np.savez_compressed；NumPy _savez 先识别 write 属性，继续进入 zipfile_factory。
该函数第 108–109 行先检查 read 属性；原 Sink 没有 read，因此 os.fspath(Sink) 抛 TypeError。
同一 traceback 在 worker first_error 与 IO 永久锁存中保存；WITNESS_IMAGES.npz 实际 0 B。
driver 因 worker passed=false 拒绝；outer 的 exact_complete_output_set_and_size 为次级完整性失败，不能取代首错。
## 独立只读源码支持
运行后实际读取已安装 _npyio_impl.py：99277 B / 92e71acf00ae7e1e26370102c99c447abc6ca9afc6c50333d6462e65444323cb。
已保存该文件 96–117、760–829 行原工具回包；源码与真实 traceback 指向同一路径/行。
标准库 zipfile/__init__.py：92261 B / 2fff1fe450613d94f2df223bcbf9757c1f7fb96245bc09071c6f51bebb963081。
1453–1508 行表明只写流传入后可用 tell；缺 seek 时捕获 AttributeError/OSError 并改 nonseekable。
这些观察没有执行 NumPy/ZIP 或候选；NumPy writer 的新文件 pin 不回填为旧 v1 预先绑定。
## 已发生与未发生
实际 witness：30 attempts/30 complete，246 dense 返回且验证；generator 192 / 320064 MAC，actor 54 / 15552 MAC，总 335616。
q+ compile 102、独立 Fraction node checks 102；10 NPZ 输入打开，10 unique。
保存 WITNESSES.jsonl.gz 52333 B / 862989e43089f3225c150987cd1fa8d490ae21e71975c7026e398079a63ca17c，内 30 条完整记录。
target_read_gate_passed=false，targets_decoded_after_all_witnesses=false；audit group、proof 和 volumes 均空，seed result 0。
因此没有完整 row-wise law/CE 转移的实际通过结论；预计划 1536 行与约 10.46 亿 MAC 不能写成 observed。
## 源码最小改动
仅 import io 与 Sink.read(size=-1)→raise io.UnsupportedOperation("write-only evidence sink")。
不提供 read 数据、不新增 seek、不绕过压缩写入/关闭/配额/永久锁存；父全部方法保持 AST 同一。
原父源保留 parent_v1/bridge_io.py；新 SOURCE ONLY 资格专门检验实际 NumPy 压缩写/完整读回与 partial 失败保存。
本地原始回收与收据在 failed_run_collection_v1；本地 offline 后新源码仅在独立 ROG 候选镜像完成。
原 H 实际工具单独保存 transport-v1/FAILED_SCIENCE_TOOL_RECEIPTS.private.json（16190 B / 768c09814a43f119bdac223f7da28c49153303dfbcc18c1e62c9315848c7c7bd）。
