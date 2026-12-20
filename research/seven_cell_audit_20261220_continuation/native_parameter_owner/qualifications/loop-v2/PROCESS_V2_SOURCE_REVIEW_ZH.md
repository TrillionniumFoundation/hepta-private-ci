# 进程身份 V2：独立只读复核

结论：六份修正源码无阻断；实际测试和阶段执行仍待发布冻结后的独立执行。未导入项目模块、运行测试、生成目标或调用原生库。

逐字节核验全部113份来源及107份未变V1来源。新helper读取实际Linux boot_id、PID namespace设备/inode、进程starttime和PID；stat最后 `) ` 后field22对应下标19正确。完整身份相同、字段缺失或实际读取失败均拒绝。当前身份不由调用方提供。

外部source gate仍先于helper导入及模型/目标工作。开始、case和结束记录一致身份；cold先核封存v2 admission和全部case，再核当前进程。原数值协议、数据、native拟合、质量门槛、原owner事务和完整重放规则未变。

V1的独立工具记录均出现PID2，但未保存namespace/starttime；合同已删除未经保存的具体原因断言。实读V1回执为838次forward、3次estimator、576次目标计算；cold失败新增调用/目标为零。V2为同一夹具的功能修复重放，须新胶囊/新目录，不能补造V1身份或称新独立确认。

完整pins及零执行声明见 PROCESS_V2_SOURCE_REVIEW.json。该元组仅提供可信Linux procfs下的功能证据，不构成对宿主的独立认证。
