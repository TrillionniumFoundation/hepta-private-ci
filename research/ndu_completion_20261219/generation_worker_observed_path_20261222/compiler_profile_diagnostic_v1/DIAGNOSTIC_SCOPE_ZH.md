# 编译器 profile 独立只读诊断

## 定位目的

v7 在 original_installed_compiler_profile 拒绝；Root 已核该次是 0 commands、0/40、收尾 compiler_after 也拒绝。原 worker_build 把两次 snapshot 直接放在 require 中，没有保存其返回值。新诊断只采集之后的当前状态，不声称还原失败瞬间。

原 build_profile.py 和 TOOL_PLAN.json 与 v6 相同。rows.metadata 使用 list(stamp)，objects.metadata 由 read_file 返回 list(stamp)，不存在此前 receipt 的 tuple/list 表示差异。stamp 为 dev、ino、mode、uid、gid、nlink、size、mtime_ns、ctime_ns，完整 profile 相等会同时比较这些元数据与内容 pin。尚未取得新观测前不推断哪类字段变化。

## 固定输入与唯一动作

Root 只需 create-only 物化 run_compiler_profile.py 与 SOURCE_BINDINGS.json 两件，共 15775 B。原 v7 目录中的 byte_inputs.py、build_profile.py、TOOL_PLAN.json 三件共 25092 B 保持原字；本次已从不可变 Git blob 完整回读相等。入口先核绑定 SHA、四源全文，才按原 load_exact 方式装入 byte_inputs/build_profile。没有新 subprocess Owner、编译器运行、Cargo、安装、模型或 AD。

原 profile 固定为 /home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/materialization_v1/COMPILER_PROFILE.json，64682 B / c4e9afccca1957fc0f189ffe8e6d21fc80d7883613eadfd8fadbde297934e92f。原始字节直接保存，不先规范化。新 profile 调原 snapshot 两次；97 个计划路径、5 manifest、7 fixed 仍由原实现读取和验证，resolved/link_target/完整内容 SHA/9项 stamp 均保存。

读范围是上列固定源与 profile、原 TOOL_PLAN 的全部指定输入及它们的受限真实目标、固定 /usr/bin/python3.14、当前新输出的回读。路径清单不加目录递归，不读凭据、环境、进程命令行或未知任务。只写新根 diagnostic_run_v1 的六个固定文件，不触碰 v6/v7 根或原物化树。

## 六个结果与结构差

完整成功时保存 ORIGINAL_PROFILE.json、CURRENT_PROFILE_1.json、CURRENT_PROFILE_2.json、DIFFERENCES.json、RESULT.json、OUTPUT_MANIFEST.json。每件 create-only 写完均全文回读。失败时保留已有文件、writer reservation/returned-byte/error 记录和首错；不会为获得两个成功快照重试。输出 manifest 的 files 记录已完成并核字节的文件，writer_records 另保留未完成尝试。

三组完整比较分别为 old→current1、old→current2、current1→current2。类型不同、键集合或长度变化均作为完整差异保留；相同结构逐叶记录。before_json/after_json 是规范 JSON 文本，避免纳秒整数经非精确 JSON 消费者舍入；比较本身使用 Python 任意精度整数。metadata 索引同时标出字段名。

另列 without_metadata_equal 只帮助诊断是否仅 metadata 不同；它绝不替换完整 profile 门。diagnostic_complete 和 exit0 只表示诊断/保存/源收尾完成，即使 profile 不相等也可为真，不能据此发 Cargo。原 v7 gate 失败、历史 0/40 不变。

## 有限读写与时间

H 单次 60 秒、512 MiB、CPU100；实际采集及差分最多 30 秒，身份收尾与完整保存截止 50 秒，不等待填满预算。新请求有独立 key，原 v7 H 不重放。只读 snapshot 本身不增加编译器/版本探针。

bootstrap 仍最多 4 MiB/64 返回读，随后从原 byte_inputs 的 8 GiB/200000 返回读预算中扣除已经完成的 bootstrap；两次 snapshot 的 distinct object 累计分别受原 2 GiB 帽。完整读取原12 pinned输入、Python首末、源首末、原profile首末及输出回读都照原 reader 计账。原内部失败未返回的 I/O 不伪造字节数。

新输出总预约不超过 8 MiB，六个固定名；旧/当前 profile 单件上限 1 MiB，差分 4 MiB，RESULT/MF 各 1 MiB，始终先过剩余总帽。结构遍历累计≤65536节点、≤8192差异行，不做截断来凑成功。任何读写/时间/身份失败都保持非完整状态。原结果与来源若尚未齐备，不自动重试。

## 仅源码交付

原 snapshot 与 reader 没有改动，也没有删去 metadata 等式。本次只写不可变 Git blobs 并完整读回；无 H、主机写入、ref、AST/import 或候选运行。原三件 source 的实际运行身份仍由这次新入口再次首末核实。本包不增加资格测试或泛化框架。
