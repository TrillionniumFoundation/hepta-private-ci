# PinnedSliceReader R2：固定有限资格与完整原件

唯一原运行 exit 0；8 组、138 项 check 通过。工具观察 0.539496004 秒，runner 最终记录 0.400328804 秒。原 7 输入前后同，1 个测试线程回收、0 子进程/网络/模型调用。源码和运行计划按原字节发布；本目录是独立研究证据，不是普通 Owner 或生产部署入口。

**日志限定：** CALLS.json 与逐事件 fsync 的 CALLS.jsonl 有一个已确认字段差异。sequence 5 的初始统计为 JSONL 的 0；最终 JSON 保留了测试后来改为 999 的返回副本。sequence 7 再次读 reader 仍为 0。详见 CALL_LOG_DISCREPANCY_R2_ZH.md；两份原件都保留，未修写、未复跑。

## 文件与来源

- source/reader.py 是固定 R2：8636 B，SHA256 d03a306535a53fdeefa999fdb7126a12210b41717b5495e80caaddecfa789812。
- source/artifacts.py 保留 Hepta 09fed9224b7319587045a88501dee76de2ba64d5 的原 18253 B，Git blob e654088f3b7709cf71b32df1aafd714835a860b4。后续代码相同不代表资格已在新 head 运行。
- 原 qualifier、独立标准库字节 oracle、root 有界 runner、冻结 plan/dispatch/协议、批准及终态完整保留。RUN_PLAN 的固定 SHA 为 708d68d1cc70943752c7fadf392f2908b0a8d2276e6e6410379a37e81f0f3be6。
- actual-r2-once 仅平铺关键原件。全部 114 实际文件、两原 NPZ、15 次成功返回的 F32 字节与准备原件均在 136 成员 ZIP 中；COMPLETE_ACTUAL_MANIFEST_R2.json 绑定其中 135 件，ZIP 本身另含该清单。
- 根在运行后进行 625 项独立复核：完整归档、114 文件 356408 B、7 输入、8 组调用序列、15 个返回字节全部匹配。原记录为 ROOT_READER_R2_ACTUAL_RECONCILIATION_V1.original.json。它未导入候选/oracle，没有复跑，不能替代原始实际。
- PUBLICATION_MANIFEST.json 列出 Git 投影闭集、每件身份与源码分批顺序。完整 ZIP 在 Library 版本 0 保全，具体 ID 见 archive/ARCHIVE_PARTS.json。

## 只还原证据 ZIP

在本目录下，可以执行：

```sh
python3 restore_original_archive.py --output /tmp/Pinned_Chunk_Reader_R2_Restored.private.zip
```

还原器使用标准库，先核每个分片、原 ZIP 完整 SHA、136 件 CRC 和逐件身份，再以 xb 创建一个新 ZIP。它不解包，不导入候选，不启动子进程，不重新执行资格；目标存在时拒绝覆盖。若写入或 fsync 失败，可能留下未完成的新文件，不自动覆盖或重试。

还原器源码只做了 AST 静态解析。打包时另以数据操作确认分片可逐字还原原 ZIP；没有把还原器本身写成已执行的功能资格。原 RUN_PLAN 的绝对路径和 FROZEN_DISPATCH 是历史原记录，不能当作本目录的自动重运行命令。

## 可以确认的范围

实际支持内容按需获取、缓存与失败/重入资源语义。首次 64 B 结果只取 384 B 块，重复读取 fetch 0；原完整构造器对固定 synthetic 的 Python read() 返回 40996 B，其中包含重复读头。这不是 disk/wire 计量或生产吞吐基准。

R2 每次请求仍扫描 tensor 的全部 m 个 chunk 元数据，包括空 slice，CPU 为 O(m)。cache 上限只计保留 body；provider 分配、NumPy 临时数组和 Python 对象开销不在该数内。partial 切片成功不等于全 tensor 聚合摘要验证成功。

原 NPZ 的 19 个 F32 和 2 个 F64 参数保留，只把 F32 readout(28,71) 投影成 chunk；不将 F64 降精度，不声称整模型转换。内容身份校验不代替发布者授权、CURRENT/lease/撤销、Owner 采用、网络可用性或自然任务收益。更详细结果与边界见 RESULTS_REPORT_R2_ZH.md 及日志限定。
