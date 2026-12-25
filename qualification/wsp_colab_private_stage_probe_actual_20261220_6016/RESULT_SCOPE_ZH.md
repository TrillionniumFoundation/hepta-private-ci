# 正常私有输入最小全链已实际通过

同一个业务 request `wsp601614-private-stage-probe-20261220-v1` 已正常 COLLECTED，release confirmed/released，唯一实际 submit_attempts=1。三个输入通过普通 native absent 上传和全原字回读，正常计划的账户、源码、私有包、资源合同、当前注册版本均已核对。

实际探针只读取一件230B合成私有文件（953B正式私有ZIP），两次合计460B。入口0模型/梯度/solver/DP/主动网络调用。官方 before=true、after=true 的输入回执，以及 CPU45/46、wall60、AS1GiB、单核affinity/nice15 的真实资源回执均收集并核全SHA。入口测得 CPU 0.001965175999999999s、wall 0.0016233540000030189s；计时起点在入口导入之后，不代表整个云过程CPU。正常控制器负责分配/绑定/收集/释放，不能把其墙钟当科研CPU。

阶段原件51739B/SHA55ef8873680718a8d6ed95751338fdeb9bf511b7d608635e4fd08bb0621d4b03，37行，17对完整ENTER/RETURN，0RAISE、0缺失结束。正常连接打开/断开各3次，其余准备/claim/包上传/全包读回/唯一wrapper各1次；局部dispatch、子PID、真实terminal observation各1。完整hash chain、原payload重新计算、profile/runner/code/private contract/已注册adapter与sink源码绑定均通过。状态/产物manifest原字由正常adapter校验后写下hash；本地另有完整正式产物及控制器原件，但没有独立回收原云status.json/artifacts.json全字，不能声称有这两份原件。

两个真实失败保留：最初execute控制器错误添加只对plan/evaluate有效的 --json，argparse exit2（stdout0/stderr259），未进入Router；根审阅显式CLI修订后，正常preflight inspect逐字确认原PLANNED/无dispatch，才执行去flag的新controller。业务key不变，未重做plan或上传。物理controller共6个，不能写成只有一个controller。另一次离线回执核验错误要求provider连接也只1次，完整链此前检查已过；读取真实status代码后更正为允许完整成对的重复连接，保持唯一次dispatch/wrapper，校验v1源和失败记录仍保存。没有重跑云探针或科学工作。

这证明该当前版本的一次小输入正常全链和新阶段日志有效。没有证明5.75MB/16件输入、长期可靠性或旧两次unknown失败的根因；下一已冻结科学任务仍须独立预算与完整终态回收。旧unknown任务未重投、未释放、未重写历史。
