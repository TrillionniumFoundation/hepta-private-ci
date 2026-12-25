# 真实 worker-host 构建失败原件

原 H 1a2abe23064-d253-23c4a 返回1，完整持久终态已确认。Cargo已开始编译真实worker-host依赖，随后因为原合同的old assets + new root合计超过2 GiB被终止，命令返回−9。采样值2,147,496,854 B比上限多13,206 B；这是磁盘合同失败，当前日志没有给出Rust源码编译错误。

compile不完整；borrow与runtime均未运行；passed_cases=0。此前真实NDU八测不用于替代worker-host资格。原命令process_group_absent=false原样保留；之后精确systemd unit的两域查询为not-found，所有状态收录ROOT_REVIEW，不把后验观测改写为历史清理成功。

收尾又出现whole_result_readback。已核固定源中的tuple来源为WorkerDisk.new_link_identity.link，JSON回读将其变为list；byte_inputs.read_file的metadata返回值已是list。原第一处磁盘错误和第二处JSON错误分别保存。后继需要明确的新有限磁盘合同及严格JSON snapshot修复；本目录不重派原H、不改原freeze、不声称任何测试已通过。
