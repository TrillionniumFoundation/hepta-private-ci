# 保覆盖外层、停止准则与来源覆盖

本文是静态算法合同，未执行新方法。固定 beta>0、delta>0、正有理 lambda_lo 和共同有限参数矩形。每个中心内层须完整求解同一自由信息策略类，返回包含常数C的精确H及一条可行策略。

## 上下界与原子 split

每个cell保存中心、半径、H、策略及 B=lambda_c*r_m^2+((delta+D^2/4)/lambda_c)*r_lambda^2。初始upper可取min(U,H+B)，其中U是终值支持上端。所有已完成中心策略的H之最大为全局LB；当前完整leaf cut的upper最大为UB。因为真实J>=F，每条完整中心策略均是合法下界候选。

只有完整覆盖已核且0<=UB-LB<=epsilon，才返回声明问题的全局epsilon结论。预算用尽、未知调用、部分求和或部分枚举不能直接转PASS。一个cell的upper只约束接触点落在该cell内的策略；其中心最优策略的接触点可在cell外，故不能逐cell要求upper>=全局LB。

选择upper最大的active cell。将较大的几何项所在轴二分，退化轴不分。先分别完成两个child，child upper可取min(parent upper,U,Hchild+Bchild)。完成第一个child时允许提高LB，但父cell仍active。两个child均有有效上界后，才原子替换父亲。任何中断都留下原父覆盖以及已完成的完整子结果。

## 正容差的数学终止性

在精确内层、无限算术预算且epsilon>0时，若选中的UB>LB+epsilon，则H<=LB意味着其B>epsilon。所选较大项>epsilon/2。两个系数全局分别不超过A=lambda_hi、B0=(delta+D^2/4)/lambda_lo。因此被分轴半径必大于对应sqrt(epsilon/(2A))或sqrt(epsilon/(2B0))。

每次将该半径减半，各轴沿任一路径只能在上述阈值以上被分有限次；整棵二叉树的深度与节点数因而有限，最终达到全局gap条件。此证明不承诺有限256bit/工作帽必然足够。epsilon=0无一般有限停止保证。声明预算耗尽时可以保留既有有效UB/LB，但返回未完成状态，不能叫精确最优。

## 原来源和不执行范围

原V2 `785842677cdc0da113c2728b07cd2aea7213e038` 全文随包，明确旧eta/ell表示的归属。新lambda=beta/(2ell)仅换元。原信息集完整16件包 `6e28f4cb3a83de6da470703dedc1a21891ed1534` 原字随包，不重写其SOURCE_ONLY历史状态。

本轮全文代码覆盖：finite_terminal_control.py（e794相同17505B/9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044）、information_partition.py（4804B/719f83ea9448352e5e91b963cfecc78956cfc0b3bc0ef69d2d5c672d64e88fc1）、information_oracle.py。其它完整旧包成员作为来源保留，不宣称本轮重新逐行审过全部qualification。

新实现采用独立结构准入：不调用原<=256枚举准入，不修改其来源；复用原树准入和同一Arithmetic。用序列规模边界替换完整策略乘积限制时，仍只支持完整自由信息类，不支持共享NN约束或期待预算。原零概率拒绝及原树lambda_upper覆盖门保持。

新一次声明32节点以内可出现1024完整策略：根唯一动作以1/10到10个可辨认信息类，每类两个动作分别到不同叶，合计31节点；序列仅22个。这里只说明合法结构及规模，不调用旧四例、七例或新数值菜单。真实科学效果、模型校准、物理费用及控制部署均未新增信用。

审阅勘误：此前发给root的一条简讯漏写lambda方向的/lambda_c。正式推导、反例及本合同均有除数；没有使用归一化半径掩盖该漏项。
