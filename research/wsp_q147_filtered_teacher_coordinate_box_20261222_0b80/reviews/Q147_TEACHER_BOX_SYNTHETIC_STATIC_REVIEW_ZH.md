# 固定 q147 teacher-box：独立合成资格与分阶段接线静审

审阅方式：只读源码与既存元数据，未导入目标、运行夹具、调用求解器、读取真实177数组/BFS/PMF或查看本事件结果。本注记补充此前几何/严格tie数学审阅；不是全部29源的新一轮完整复审，也不授予执行。

未发现所审合成资格的数学阻断。81个固定(h0,u0,u49,u146)点，每点四个mask产生13个teacher标签、40个比较；再加两组非零terminal偏置各6标签/30比较，恰为1065标签和3300比较。参照函数直接构建196个绝对Fraction参数并计算六分数，不调用被测稀疏row builder。147坐标与末尾三个bias索引一致，protected49保持独立。该有限grid不是全输入证明。

四个RN-even/端点例覆盖相邻binary64中点、nextafter与零方向保留原signed-zero字。12项拒绝有明确异常门，零算术预算检查在操作前；不能外推所有恶意输入或任意IEEE实现。

五节点小图的零质量分支不进入正支撑；两条汇合历史分别保留3/16和1/4累计费用。独立完整路径参照显示：只改off-support动作不改变历史分布，改正质量路径动作会改变。此验证支持有限DAG上固定teacher正支撑匹配的轨迹归纳，不是按state合并费用或新PMF计算许可。

微型LP的唯一有效坐标u0=3/4、u49=1/4、u146=1/2，目标9/16；独立非负dual系数(1/4,1/4,0,1/4)给同一9/16上界，符号与约束一致。四舍五入后的真实高维点仍需原精确盒/半径及实际producer门。2^-40早索引裕量是充分强化，浮点infeasible不证明原teacher不可实现；fixed teacher不因成本榜改变。

合成runner只放行源/库/固定profile路径，原world/payload未加入读取域。15/16 CPU、20秒alarm与13/18主体预算包括导入/profile/资格，前后profile计时另报而未从阶段总开销扣除；本注记不声称时间快照覆盖解释器退出。

实际三阶段源码先receive_gate再激活prepare/solve/qualify；solve专用SciPy进程，qualify进程在真实producer前后拒绝SciPy。父进程必须完成前一阶段完整manifest/RESULT校验后才释放下一阶段。仅有精确单行box阻碍时不释放solver；solver有限点即便非最优也只是一份提案，不能由eligible或正常退出推出数学可行。原人工定义完整producer门仍独立存在。

v3新增整数FD许可限于固定Popen创建窗口、FIFO、3..63和合计9次，log setup先登记后setblocking/register；失败日志的registered/EOF与complete分别保留。此次只审这些差分和release/terminal段，不把它宣称通用进程隔离安全证明。
