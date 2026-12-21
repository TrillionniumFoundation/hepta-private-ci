# 实际参考准备失败

作业 1a298cb0d66-d253-3af0 正常 exit1，输出完整持久化；15 个固定参考已完成，saved_local_records=0，Core/native/model 调用均为 0。

prepare_workload.py 的 len(manifest['files']) == 125 与固定原资料不符：manifest 的 124 个 payload 总计 209090011 字节，manifest 自身 15887 字节；合计 125 个物理文件、209105898 字节。原 producer/receiver 都完整一致，失败来自本次准备程序的计数守卫。

后续修复应显式比较 len(files)+1 与接收记录 observed_file_count=125，保留完成标记、完整 SHA/bytes、唯一名称及 assessment/checkpoint 行检查。使用独立新目录和经过审阅的新 source/INPUT，保留本目录原始失败；没有自动重跑或跳过剩余三例。
