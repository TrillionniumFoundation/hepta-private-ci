# R8 模块拒绝诊断：有限资格实际结果

唯一资格已通过：固定发布 `c89b69f2a897bc20525b9fbe5d8171c2d86e2a3f`；H `1a2a206a570-d253-117b2`、实际外层与 child 均退出0，534B stdout/0B stderr完整双EOF，未超时。

## 实际覆盖
- 12个顶层case、14次observe、177项检查；2接受，10个顶层预声明拒绝/故障case。snapshot_io含write、flush、fsync三种变体，所以实际拒绝/故障attempt共12。
- trusted与virtual接受；unowned、missing、symlink、trusted_mismatch、bytecode、snapshot_io、rejection_io、close_failure、budget、unicode按原异常规则拒绝并检查诊断。
- 检查完整模块表快照及身份、原始filename/resolve路径、准确phase与拒绝规则；fsync主异常与第二次记录异常同时注入时，保留原fsync异常及永久次级错误。
- worker只检查AST中“诊断先附加、然后close”的顺序，未执行worker。
- 原Owner实际WNOWAIT→Popen.wait0→ECHILD，observed=[]、live_polls=0；日志和清理错误均空。
- 13源+freeze共14成员，732实际runtime文件在parent与child首末一致；新空cache保持为空。

## 必须保留的范围
资格调用真实LoadedClosure方法，但构造合成sys.modules和空maps，绕过whole-wheel构造器；不证明Colab真实依赖、Torch/CUDA ABI或完整映射闭包。
故障是显式注入，不是宣称发生真实磁盘故障。拒绝路径继续被拒绝，没有增加允许目录或放宽来源校验。
R8只覆盖已预声明snapshot写入及后续module-loop失败；前置getattr/字典构造/模块计数错误不保证有完整snapshot。
本次没有模型forward、训练、GPU分配或新Colab任务。原R7失败的具体模块/path仍未知，本次不能追认其原因。
外层0.782020142s包含runtime/source核验、fixture、I/O与进程收尾，不是模型或内核性能。

## 原件与追溯
原始运行60个文件、507052B；其完整外层及child manifest原字节复制为本目录两份ORIGINAL清单。
私有完整包含80成员、938619B，压缩85452B，SHA256 `9b7ff4459ff28c42178ec09329b011c798a60b03cb8c52c9249de60676f599f9`。
包包含14个已发布stage成员、60个run文件及6项固定输入/真实工具/身份准备回执；逐成员SHA和源首末已复核，未重跑fixture。
公共文件省略私有H nonce/能力值。ORIGINAL_CHILD_RESULT.json逐字保留原始结果，含本次owned合成fixture绝对路径；这些不是原R7未知拒绝模块的定位证据。原H完整回包仍在私有原件中。
后继仅准备imports-only Colab定位计划；完整checkpoint→真实输出及四模态目标仍未闭合。
