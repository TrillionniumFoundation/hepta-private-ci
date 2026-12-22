# 固定 305 世界 pooled 风险读取器最小修订静审

本次只读复核 `PEER_SPLIT_FIX.diff`（2045 B，SHA256 `c37388ed474532930cb6586c2d6b09b23a6bdecc1371d46563c5c88976428fab`）及修订文件的完整字节身份；没有导入或执行目标模块，没有读取实际 PMF、运行 Actor、DP、拟合或云科学事件。

原读取器仅允许 `iid/ood`，会在进入全量汇总前拒绝原有 33 个 old/train/validation 世界。修订允许五个原 split，并在完成原 305 唯一世界轴后同时核对完整 split 计数 `old=1, train=16, validation=16, iid=136, ood=136` 和 group 计数 `development177=177, previous_validation64=64, new_confirmation64=64`。没有删除任何世界，也没有把前 33 个世界混入 IID/OOD 子集。既有逐世界 index/case_id/group/split/source_stage 对 BATCH 身份核验保留。

runner 唯一差异是将 END 的 `input_files` 字段更名为 `raw_saved_batch_input_files`，使 60 个固定原始 BATCH/PAYLOAD/AUDIT 文件的口径明确；没有改变算法、读取对象、汇总轴、资源或接纳门。

修订后的 `saved_inputs.py` 为 6528 B，SHA256 `2a80f58c8c7b7e56375e9213fbaf90b146dd8921f7ec7abcfef8bec65285ba8a`；`run_once.py` 为 8962 B，SHA256 `1ee4bb1fc9ab1ac39c50b5f5d7d7ebeb2e8ac7c962ec81fe0846c0b2311cfcb4`。原三文件保留于 `pre_peer_split_fix/`。

此修订闭合此前静审的 split 轴阻断。原数学、core、reader/runner 静审的其余结论保持；最终执行仍以父代理冻结的源码、协议和一次身份为准。本记录不是任何科学执行或结果通过声明。
