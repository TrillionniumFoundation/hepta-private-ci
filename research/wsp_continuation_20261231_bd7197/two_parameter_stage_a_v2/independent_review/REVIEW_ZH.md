# Stage A v2 / control r2 独立源码审查

结论：源审 PASS；新实际 metadata、正常路由 plan/execute 和科学准入仍由 Root 另行绑定。本审查没有 H、CLI、数组、helper、模型、SDK 或 native 执行，也没有重做作者的 AST/compile。

## 实质修订

旧控制器 e91409… 在 Popen 已创建子进程而 process/PID 尚未登记的窗口可被 SIGALRM/SIGTERM/SIGXCPU 打断，finally 看不到句柄。这个问题在执行前发现，旧源码完整保留，不当成真实科学失败。

r2 只替换 run_cli 的 spawn 临界段：屏蔽三信号、拒绝原 mask 已屏蔽这三信号、子进程 preexec 恢复原 mask、父进程登记 process/PID/count 后 finally 恢复。新旧共同前后原字核对相等；正常 CLI argv、账号规则、算法和预算都未变。恢复时 pending signal 可由原有已登记句柄清理路径处理。

## 数学和输入边界

804行科学入口与完整7754 B helper已静读。科学入口相对原v1只改RUN，新旧物化器按声明命名/身份替换后全字节相同，九数据descriptor无变。没有读取这些实际数据。

原2×48字段四词结构给有效系数 a=2×F32半字。旧24维仍冻结，原parent预算仍为4，绝不把当前primary重锚。两表示各354原保护行、每个370半平面、原anchor通过门、完整48列独立margin/绝对尺度和原RMS成本均按源码核对。alpha=0的实数区间与F32端点/邻词检查只说明这条截线，不说明整个二维域不可行；没有实际候选或机器score资格。

Mixed TRAIN JSON含原label/latent字段，源码明记384份解码曝光，不用于新选择。新Gaussian、旧64/1536开发评价、solver、拟合、原guard/score均未授权。

## 正常路由与资源

完整41件/566998 B原字及39个控制freeze项已核。15份正常私有输入、独立确定性ZIP与原private transport相同；review、Root admission和实际metadata字节另绑。Root本次选qiqian；sunfo模板不是自动后备。

四CLI最多各一次，plan后需在5秒预启动门内进入execute。所有权与普通guard保持，PLANNED/ready不是分配保证。子进程WNOWAIT后唯一PGID清理再wait4，末端日志尺寸及fsync为成功门。CLI返回0不等于科学成功，COLLECTED仍须原科学结果及provider exit独审。

科学24/30秒、CPU20/22、AS256MiB；正常private child60秒、CPU45/46、AS1GiB；host controller450秒成功、455秒清理、H460秒，逐进程CPU60/61、AS512MiB。远端profile明确无cgroup保证，不把它与host请求1CPU/1GiB混同。所有最终限额依赖真实外部终态；失败前置RESULT不能覆盖非零退出或缺失完整包。

## 结论限制

本PASS仅覆盖冻结源。必须读取新实际metadata；实际正常plan继续检查原账号/源/输入/私有协议与所有权，任何拒绝/未知不自动重放。未来原CLI输出可能含capability/account信息，只进入私有保全。没有新的样本、候选、模型或金融NDU改善结论。
