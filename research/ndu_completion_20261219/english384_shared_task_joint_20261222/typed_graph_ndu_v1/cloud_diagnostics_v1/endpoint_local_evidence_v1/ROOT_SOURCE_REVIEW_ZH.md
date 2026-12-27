# Colab 实际端点本地归属投影：Root 源码审阅

已完整审阅16885字节Python与四成员完整包，重核全部SHA和请求内嵌源码逐字相等。端点来自本次已完成官方inventory；请求为rog Python3.14 -I -S -B、H30秒/256MiB/CPU100、内部25秒。

只读配置中qiqian的state_dir与账号身份，不外送配置/邮箱/凭据；固定已知两个数据库，按唯一实际endpoint最多各8行，仅返回有限任务元数据。先核五已读公共源和release-map；只按真实返回key读取原Journal路径。模式只读、query_only、trusted_schema_off、独立事务、明确WAL/热journal拒绝；不通过重新构造Manager/Router改变业务状态。

逐段核对公开源中的jobs schema、jobs_session(endpoint,kernel_id,state)索引、private_input_json迁移字段、Router receipts/provision_key字段及state路径。数据库未做全文件hash，不声称跨库原子快照。普通文件两次完整hash与metadata一致；36MiB显式读取帽、每库16MiB、SQL进度/时限、完整stdout128KiB帽保持。SQLite可能使用临时读锁，不声称绝无任何文件系统瞬时副作用。

没有目录扫描、模型、provider导入、网络、创建、绑定、取消或释放。complete仅为本地证据查询完成；reuse_authorized固定false、remote_idle/kernel固定null。终态记录保持终态，无匹配不等于空闲。实际执行和实际归属结论待返回，本文件不预填成功。
