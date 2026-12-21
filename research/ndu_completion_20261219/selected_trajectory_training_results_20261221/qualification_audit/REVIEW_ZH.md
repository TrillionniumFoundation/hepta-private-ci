# Selected-path 资格保存结果的独立复核

## 结论

一次实际保存数据审计退出 0，Popen.wait 返回 0，无超时、stderr 0 字节。未导入 Torch 或任何科学模块，未重新执行模型、目标评分、资格或训练；没有读取原训练/评估输入数组。原资格和执行器仍固定于发布48d0160fee7c567fb0593591873050caa9832ff7。

原资格job1a298a072dd-d253-37de的真实工具状态为 succeeded/0，output_complete、output_durable、terminal_publication_confirmed均为true；完整stdout89B、stderr0B。collector、stage、science三个清单分别40、33、27个成员（均不含自身清单）逐文件集合、大小、SHA完全一致。顶层共有41文件；嵌套成员数不可相加为独立文件数。collector保存的WNOWAIT终态为正常退出0，与其真实Popen.wait一致；stage九个所有权事件的观察、一次组信号、reap、最终ECHILD顺序吻合，两层均无未闭合child。

## 数值与路径范围

4191个原始numeric/condition检查全报pass，4199行journal还含8行明细记录。审计独立读取所有保存数组，并复算1938条路径（1920forced、12随机π、6greedy）的活动行、预算前态、合法菜单、概率首argmax、STOP载荷保持、最终token/route/used/forced_stop、完整MAC和选中logp组合。forced仍是穷举资格历史，不是1920次真实随机采样。实际抽样只为两训练输入、三个seed的18条资格路径。

逐seed的640条forced路线计数均为STOP20/T200/TI200/I20/IT200，合计8059520 Linear MAC。所有路径按原五路线6080/9568/14496/11296/14496计费且不超过18000。共享draft的实际训练forward与每条独立部署账本分开核对。两副本保存的RNG初末链相符且初态不同；本审计没有重放Torch RNG，也不冒充独立PRNG算法实现。

486个保存梯度张量关系全部在原容差2e−9+2e−8|参考值|内，覆盖完整树、canonical、selected zero/LOO/event/H及direct+token-score+actor-score之和。最大绝对差4.562322741819003e−16。216项保存中心差分从原plus/minus/步长独立计算，并与方向和旧解析梯度相乘核对；最大差1.9432287549914218e−10，在原5e−9+2e−5|解析值|内。没有修改容差、参数、样本或差分步长。方向点乘额外只允许预先写入审计器的机器舍入界，用于NumPy与Torch求和顺序差别。

原4191条检查的生成器/参考图计算没有在这里重跑；本复核核其原始日志闭合，并对已保存梯度与路径账本另行计算。严格排序及greedy支持的证据限于资格锚点与差分端点，不推广为整个区间或后续训练全程证明。0 optimizer updates与三seed参数恢复报告完整。

## 时间与完整性

原科学main内计时6.213816618秒；stage封存前8.494241408秒；collector封存前8.602364136秒。三者范围不同，不能相加，也不是推理延迟。独立保存数据审计实际Popen窗口0.447420842秒。所有原资格文件在本审核前后身份相同；科学/执行freeze、15科学源、5外层源、7输入与参考模型身份在原三层记录间完全相同。

## 磁盘中断的实际处理

第一次只尝试写本地waiter，磁盘0导致ENOSPC并留下0字节文件；没有启动审计或科学程序。随后调用已经AST定版的只读audit函数，唯一执行以stdout/stderr返回并保存在工具/store，真实exit0。恢复空间后仅把这些原字节落盘，没有再跑审计。未执行的0字节文件保留为execution/execute_audit.py.ENOSPC_EMPTY；actual tool、inline reader、命令、wait、stdout/stderr均完整保存。

此处是训练前资格原件的独立审核，不是九组训练结果或泛化、性能、最优性结论。
