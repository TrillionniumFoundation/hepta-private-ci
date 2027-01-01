# R13 provider/路径与执行记录修订（零编译执行）

原固定版本为 6aca509f30461676b740da8e7ce1142d827dad9d。两个输入、15门、Q192、两个真实编码、4文件计数、20/25秒、CPU0与总256 MiB科学合同不变。

实际本地准备只读检查（exec chunk bca509）发现 /workspace 仅274432 B可用，且两个输入未物化。编译执行数0，没有清理其他任务文件，没有转到/tmp执行。该观察不是科学失败。

包装增加受控 provider/存储根映射。新增显式 --provider、--persistent-root；默认不存在，调用方必须按冻结映射给定。所有路径 resolve 后核对根归属，读取实际mountinfo、拒绝RAM/模糊叠挂，statvfs容量门保留。独立静审另指出原25秒alarm晚于部分准备操作；现将它前移到START后、资源设置/重导入/argparse/目录创建之前。之后只检查剩余时间，不重置期限。清理与原件收集算法不改。

独立静审同时指出已算mean/C/中点/clock在float/pack之前未挂载，转换异常可能丢失已完成前缀。经根侧限定准入，compile_saved.py仅补这些值/阶段的即时检查点，区分clock_proposals_computed、clock_encoding_attempts、clock_encodings_completed；成功时均为2。原e7f0源保留在6aca提交，新数学表达式、区间流程、目标和15门不变。

派发顺序：fresh HeptaRuntime Colab/Kaggle 正式可用性/plan；只有云科学明确未提交且不可用/不支持，才以同一固定科学源走一次正常HeptaRuntime ROG。任何unknown只恢复原身份，不重派。provider元数据须与实际工具收据相符。准备/路由/构建计数另保留，不把零ODE当零成本。

云工作目录只是非RAM的执行原件位置，不能代替正式collect；确认原件SHA、收集终态后才释放自有资源。ROG允许自有 /home/qian-qi/work/hcsn-audit-3c210f35677b 下的新唯一目录，并把结果立即转入函数存储/Git。目录既存即停止并恢复，禁止覆盖原请求。

本修订只作AST/静审；未执行编译器或新增科学。实际唯一请求仍须根侧对修订diff/manifest的限定审阅通过。
