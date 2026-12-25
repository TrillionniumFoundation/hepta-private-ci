# Pocket4 只读刷新：2026年12月21日00:42纽约时间

控制、输入、评估分别在00:42:22.836、00:42:25.324、00:42:30.110更新；三个完整文件独立读取，不构成原子快照。

仍为114 completed、2 failed、0 running、0 admitted。候选ID仍为8fe51f…bf5a；本次没有重新读取完整adapter字节，不能用ID相同代替新权重字节核验。控制器仍为HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE，理由HOST_FULL_MEMORY_PSI_PRESSURE。观测full PSI avg10=0、avg60=0.13，可用内存11822080000 B高于8589934592 B门值；实际门仍拒绝，不能仅据可用内存或avg10宣布资格恢复。归因样本partial=true、causality=NOT_ESTABLISHED，没有把其他进程名称认定为压力原因。

当前输入段于00:18:35.111开始，记录275次失败：273次SOCKET_CONNECT_FAILED、2次TimeoutExpired，0条QUOTE；last_valid_quote=null、quote_fresh_now=false、CAPTURE_UNAVAILABLE。该段不同于上一轮23:18段，275不是与旧248同一段的累计差。输入采集进程存在，不等于有有效行情。

评估0个预测worker、promotion=false，仍有71个历史REJECTED计划。training_data_refresh_performed=false、source_scan_performed=false；原NO_FORWARD_TRIAL checked_at仍是历史值，future_observations=0。此次没有启动训练、查询broker、修改资源、模型、服务或交易状态。

完整原字节和工具响应仅存此私有证据包，公开summary单独整理。此更新不改变固定177研究模型的质量结果，也不能为其提供真实未来市场收益。
