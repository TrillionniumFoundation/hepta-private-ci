# 一次保存概率比较的消费请求与真实退出

这是 SOURCE ONLY 接线草案；本文件不启动进程。根完成全文审阅、固定源发布和实际 readback 后，把下面三项晚绑定字段写入独立 request，并给该 request 的真实 bytes/SHA。旧输入、Q、三个批、两臂、20 节点、120s/512MiB/CPU100 界限不因观察结果调整。

## 科学调用

解释器：/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/bin/python。实际解释器终点必须为已绑定 Python 3.14.4，NumPy 2.3.5；不安装任何包。H host=rog，key=ndu-mnist-positive-support-saved-282018167c22-comparison-v1，timeout_seconds=120，memory_max_bytes=536870912，cpu_quota_percent=100，nice=10，无额外 env。

argv 为 -I -B -X pycache_prefix=<root>/cache_v1 <root>/source_v1/compare_saved.py --request <root>/transport_v1/REQUEST.json --request-sha256 <requestsha>。root 固定为 /home/qian-qi/.cache/ndu-mnist-positive-support-comparison-282018167c22-v1；output=<root>/run_v1。cache/output 必须原先不存在，保留已存在的任何不明原件，不能用新 key 重放同科学。

## REQUEST.json 精确结构

字段 schema=hepta.mnist.positive-saved-comparison.request.v1；plan 必须逐值等于 SOURCE_FREEZE.plan；source_freeze_sha256 为真实冻结 SHA；output/cache 固定如上。晚绑定 publication 必须为根实际发布 7 个封闭源文件的完整 commit；publication_receipt={path,bytes,sha256} 绑定根实际收据。REQUEST_TEMPLATE.json 保留 null 作为未完成提示，不得执行；不能用虚构 hash 填补。请求通过外部 argv SHA 再绑定，字节身份首末重核。

publication_receipt 是根从原 Git 全文/Git blob 回读和原实际 CLI ref observation 导出的消费投影，不冒称原工具回包。字段必须为：
- schema=hepta.mnist.positive-saved-comparison.publication.v1；
- commit 与请求 publication 相同；
- source_freeze_sha256 与源实际 freeze 相同；
- files 精确为 freeze.files 并加 SOURCE_FREEZE.json 的 bytes/SHA（7 件）；
- all_content_and_blob_equal=true；
- actual_ref={exit_code:0,observed_commit:同 commit}。
可额外保留 provenance/original_tool_receipt_sha256 等说明；七个文件字段必须来自实际 readback，不能先写 true。源自身不绑定自己的 Git commit，避免循环身份。

## 源和请求的准备

首次 staging 只能用 create-only 普通文件复制/逐 SHA 核对；不得把 binary_write 的锁文件写进封闭 source_v1 树。review/transport/缓存/输出均在科学树外。6 源和 SOURCE_FREEZE 原字节停止修改；所有旧诊断/资格输入原地只读，不复制原模型或其它大数据。可以先做有限 file_info/元数据确认；准备进程的 H 0 不代表科学已经运行。

## 执行和收集

仅直接 H process_start 一个 Python；科学代码没有 subprocess。完整保存实际 request、H initial/status/read 所有页、最终 exit/timeout/complete/durable/terminal_confirmed、stdout/stderr 双 EOF，以及 run_v1 全部输出字节和清单。工具 unknown 只查询同 job/key；失败保留首次记录，不自动启动第二个科学进程。无新 Owner 通用封套，真实进程退出由现成 H supervisor 拥有并观察。

内部 main 110s 是合作式检查；外部 120s 监督器界限保持。最后输出封存/最终 stdout 抛错可能留内部 passed=true，但实际 H 非零或不完备就不能判成功。RESULT 和 manifest 的内部通过是必要条件，不是实际 OS 退出的替代。启动前 source/request/flag 门失败可只留原 H stderr，不补写不存在的内部结果。

需核一处完整通过：source/input/runtime/request/publication 首末身份相同、19,200 完整行、230,400 具名局部检查、3 NPZ decode、20 原坏节点完整对应、0 新拒绝/问题、输出清单完整、实际 H succeeded/0、双 EOF 完整，无 timeout/cancel。所有成本窗口和原始失败按协议保留；本轮不执行新模型、旧 compiler、评分或采样。
