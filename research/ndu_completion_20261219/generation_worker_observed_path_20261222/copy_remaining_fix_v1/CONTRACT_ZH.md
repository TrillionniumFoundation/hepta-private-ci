# copy_file 剩余额度最小修订及三个固定回归

## 范围

本包是独立 SOURCE ONLY 候选；未改 worker 原 source_v1、活动 dependency_run_v1 或其 H，也未执行导入、AST、用例、GET、Cargo、H 或 Git ref 写入。
原缺口是 copy_file 的第一次 lstat 与 read_file 自己的 lstat 未共用剩余额度：两次之间换成更大文件，旧版可能在 SHA 拒绝前复制超过剩余总额度。
修订仅将真正传入原 read_file 的 limit 固定为 min(64 MiB, 384 MiB − 已完成 payload_bytes)。原 reader 的 opened/final stamp、EOF、完整 SHA、IO 和 close 保留。
补丁为一 hunk、3 增 3 删；整个 candidate 逐字从原 15111 B 源生成。生产 GET、版本、锁图、缓存、原 600/540/580 秒及所有帽不变。
本包没有新的完整 dependency/build freeze 或自动重派合同。把生产修订用于新执行根时仍须由 Root 明确装配和冻结；现有成功/失败原件不能追认为已带修订。

## 三个固定用例

所有用例只在新的 fixture_run_v1 中创建 4 B/8 B 普通文件；不接触真实个人缓存。384 MiB−4 是显式合成的已消费计数，不声称写过该数量的数据。
1. old_replacement_counterexample：原 copy_file 第一次看到 4 B；在真实 read_file 被调用的边界替换成 8 B。原 reader 完整执行，预期写 8 B 后报 complete_copy_source_pin。此项是旧缺陷的阳性对照。
2. fixed_replacement_rejects_before_copy：相同替换用于候选。预期真实 read_file 的 limit=4，在自身 lstat 后报 file_size_bound；copy 写入为 0，payload read_calls/read_bytes 都是 0。create-only 目标已建立为空文件，不能把这称作从未创建目标。
3. fixed_stable_copy：稳定 4 B 原件在 limit=4 下正常完整复制、回读及原 SHA 核验。

受控 hook 仅在调用真实 read_file 前替换 fixture 自己的文件，并原样转交全部参数；不伪造 reader/返回值/文件元数据。finally 恢复原函数绑定。所有原错误和原累计 IO 保留。
fixture 的替换写入另有明确计数字段；copy_written_bytes 从原 IO 差额扣除这 8 B 测试准备写入，不截断任何真实费用。
原 37 件 payload 和 freeze 首末核 SHA；固定解释器先全读核原 pin。只加载旧原入口相同模块顺序，不调用 dependency/main/build 或任何子进程。

## 单次有限 fixture 入口

计划源根：/home/qian-qi/.cache/ndu-generation-worker-copy-budget-fix-282018167c22-v1/candidate_v1
原冻结源根：/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/source_v1
独立输出：/home/qian-qi/.cache/ndu-generation-worker-copy-budget-fix-282018167c22-v1/fixture_run_v1
固定 /usr/bin/python3.14；源内 work20s/final27s，建议外 H30s/512MiB/CPU100。无自动执行。
bootstrap 原 4 MiB/64 次；原 reader 降到 28 MiB/1024 次，累计写 128 KiB。seed 额外一次最多4248 B 明列，总读上限为 32 MiB + 4248 B。
正常数据目标仅六个普通文件；完整 RESULT ≤32768 B、写后全文回读。晚期失败另写 FINALIZATION_FAILED 并非零；用例未到达保持 not_run，已捕获首错不被收尾替换。
bootstrap 未能建立原 reader 时仅以非零进程终态判失败，不伪造已保存 RESULT。完整通过仍需 Root 真实 H0、双 EOF 和全部原件核收。

## 结论边界

本包静态修复严格的复制前预约边界。三个用例尚未执行；不包含 worker-host Rust 编译、四路径或四 borrow 通过结论。原当前 H 必须按其实际源码和返回结果单独核收。
