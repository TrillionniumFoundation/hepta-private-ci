# 多层 CE 一次有界纯资格 v1（尚未执行）

本包闭合已审组合器的可执行入口；不填造物理 B2/N7 Qhat、ε或目标。当前仅源码/精确输入/AST与compile-without-exec。根审阅后唯一启动。原组合器、loader、严格CE与action-error四源码逐字继承。

## 固定六组

INPUTS.json完整展开17个DAG；q:n/d还原约分Fraction，数组还原tuple。故意非法anchor为普通整数0，不偷偷转换。模式、菜单、支持、后继、费用、锚点全在manifest前冻结。

|组|固定调用与独立参照|
|---|---|
|Q01|同一Stop图normalized/raw各一次。q=3/4、log=-1、费1/8：规范化差0，raw值7/8、comparator5/8，差-1/4，不截零。|
|Q02|Stop1/4、identity continuation真后继3/4、费1/8；策略仅支持Stop但菜单含continuation，真差1/2。|
|Q03|两子锚点1/4、logs=-1/2和+1/2；raw子值3/8、1/8。T=(x²+y²)/4在[0,1/2]²上ε=0、L=1/2。normalized父1/32、raw父5/128，差-1/128。|
|Q04|N2/6/7 normalized及7 raw；另3个log整数原件。常值3/8、费1/8，规范化恒1/4；raw为1/4-log(n)/4，无context gamma。|
|Q05|两个费用链和一个control→context图。当前共同费在非零机会损失1/2中抵消；未来费不确定性1/16经L=1/2留下1/32半径。真费3/16、父真值5/32。不同context误差分别求界。|
|Q06|七项logs前五个0、后两个0和65；第一片LSE完整返回，第二片span>64拒绝。另拒绝前向引用、多键、非Fraction、计算后发现的不可达节点。|

Q03是显式合成收缩模型，**不是现有cubic C0**。偏导x/2、y/2非负且和≤1/2，实际子值都在盒内。两个偏移平均0仍改变父值，独立有理oracle识别“平均后根扣”错误。

Q04的规范化常值是精确身份；raw与冻结log_point(n)独立入口交叉核对，仍共享可信底层库，不是第二套超越函数证明。只对本固定常值区间要求宽度<2^-80，不声称全域界，不改旧N64/192bit/span64。

## 实际账与保全

预期六组、17图请求（12返回/5预期CompositionFailure）。边界共192请求、186返回、6异常：graph17/12/5，actionCE18/18/0，LSE122/121/1，action_errors28/28/0，log_integer3/3/0，finite_model4/4/0。LSE中72次嵌套在CE，50次直接context（1拒绝）。完整COUNT_CONTRACT另存。Fraction/helper/projection/定义加载不算具名数值边界；检查项另记，不冒称物理实验。

adapter在新进程暂将已准入strict模块的LSE调用槽接到记录代理，逐次调用原函数并在退出还原，以覆盖原CE内四次LSE。只改运行期分派，原源码/算术体/阈值不改。

每次request、完整return或exception均先落独立typed文件，file fsync、全SHA/typed读回、目录fsync，再追加journal并fsync，随后才断言。parent_call_id及顺序保留；Q06检查第一片return ACK在第二片request之前。exception保存完整traceback与CompositionFailure前缀。

冻结project_exact编码；独立reader只构造Fraction/tuple/dict和本地inert IntervalWords，不按序列化类名执行代码。认证完整值/类型，**不认证alias identity**。单件8MiB、总typed64MiB、100000visits、depth128、整数16384bit、请求200、journal1024行。384份typed原件终态全读回，不重算数学。returned_in_memory与durable返回分列；未配对请求UNKNOWN。

成功须child0、全组/账/断言、typed全读、backend还原、source相同和全ZIP校验。任何失败/超时保留create-only前缀，不自动重跑或扩大范围。

## 资源与输出

唯一actual_v1和ACTUAL.original.zip。wrapper55秒，单CPU（实际allowed集合首CPU，父子继承）；child等待45秒，前置/归档预留10秒。家族CPU软/硬40/45分配父5/5、child35/40；AS合计512MiB分父64、child448。父fork前保留兼容hard ceiling，Popen后立即收紧，避免子继承过小hard limit。仅一个子进程。

完整stdout/stderr、CPU/RSS/退出/源码前后和source snapshot保留。ZIP≤1024成员、128MiB，1MiB流式完整SHA/CRC/EOF。预算是上限，磁盘等待可能导致未完成归档；外部根入口也应设置55秒wall，超时仅认原失败前缀。

当前0候选导入/函数、0模型/native/target/H/Git/远端调用。物理误差、真实Qhat、IEEE整图与B2/N7采用均未获认证。实际数值与资源结果等待根唯一运行。
