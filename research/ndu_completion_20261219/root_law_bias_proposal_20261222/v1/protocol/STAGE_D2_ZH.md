# D2：单受管子进程、完整首错与正常清理
1. collect_once与run_once机械适配已实际使用的父执行路径；原ownership.py SHA a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372不改。每阶段只有一个真正子进程；不同阶段需要不同明确授权。
2. Collector在首次科学import前验证完整源/publication/固定runtime，记录CHILD_REQUEST原argv，再由Owner prepare/launch。H返回的真实job/key、start/status/read/双EOF由根代理另存；本程序不伪称观察到外部H终态。
3. 实际wait_leader后，无论错误/超时/日志错误，finally继续原terminate_group_once、reap_leader、drain_adopted；实际child0、ECHILD、observed=[]、完整stream与journal、全部保存检查同时成立才passed。原两个5s字段分别为leader wait与adopted drain，不是新TERM grace。
4. SIGTERM、stream write/flush/fsync/close、journal IO失败均保留并锁存；日志失败不阻止Owner收尾。未知原任务只观察原身份，不产生替代科学key。
5. Worker在导入前核源和全部输入字节；attempt自带的前置失败与恢复仍沿A/B记录。源码门/import/输出创建失败也记录实际外层时间与首错；若尚不能创建输出，真实H stderr/终态仍为必要证据。
6. reverse reference的入口必须torch.is_grad_enabled且不在inference_mode。仅原endpoint/witness/BiasEdit自己的inference/no_grad区域保留；禁止外层整体inference_mode把梯度链截断。
7. 两阶段仅减少现有Output的总预算：预留8MiB供最后结果/身份；资格total56MiB、science原1GiB减8MiB，单件仍不超过原128MiB且资格更小。额度异常保留已经写出的partial，不删减后重试。
8. 第一阶段函数是qualify.execute(output, checkpoint)，第二阶段是prototype.execute(bindings, output, checkpoint)。原实际模型角色、30见证、全部3072端点及三独立接受门未改。
9. 子进程RESULT中的io_before_result/io_before_final_result和耗时是最终RESULT写入前快照；driver.io_after_result含RESULT，随后DRIVER_RESULT/MANIFEST与全部最终hash的字节/时间由collector.closed_artifacts另记录。两种窗口不相加。
10. 成功资格有6个科学输出/12个含外层输出；成功science有121个科学输出/127个含外层输出。所有候选无论接受与否都保留；科学完成passed不等于提案accepted。
11. first_error原traceback不被后续集合不完整/收尾错误替换；次级错误也保存。外层最终预算检查的实际进程exit必须独立读回，不能只看早写的passed字段。
12. 资格成功不触发自动训练；根代理核真实H0、child0、完整12件和45检查后，才填科学请求原实际槽并启动其唯一key。
