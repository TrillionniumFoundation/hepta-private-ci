# 有限编码器与线性演员可实现性：实际闭合记录

冻结源码MF为 `0abb8f68b9821993a36c006ef386607c58a79006affea56150d5081ec2eea4eb`。修复AR-B01后，一次producer与一次独立saved检查均在ROG通过H完成，退出0，完整日志耐久、无截断。producer实际用时0.08001896800124086秒，saved为0.07286402300815098秒；二者分别受30秒work、45秒绝对结束、单CPU/nice15/256MiB地址空间合同约束，H外层60秒/512MiB。这些是小型精确有限实验，未运行训练或大模型。

|角色|H job|完整档字节|SHA256|
|---|---|---:|---|
|producer|1a2c82f2c8e-49c7-25efb|163525|6acea93a46b92bb647e63e00bc67c6c61b21795fa7006cb40b3125b5898a9097|
|saved|1a2c8312eae-49c7-25f72|177350|1aea82622a44ee56ccf5b5a5b8cb13ad00695dee54301510a8022baaa9edabb7|

9分类案例共197条线性约束、8865个有理系数。20节点别名图保留全部4种决策策略及其自身子值；6节点不可达图保留初始与全状态最优的差别。独立saved报告1903B，SHA256 `acfc72ca3600b50424f33c43857986568397e5bed53730f27219f4132d2823d3`，通过46820条关系、拒绝16个完整注册反例。该报告未导入producer或actor，未执行LP搜索、sqrt或原168策略重放。

实质结论如下：原别名特征无法同时实现两个根的不同最优动作；新固定标签与注册整数权重可以实现该构造的完整最优策略。原特征的全局初始NDU差距下界为187/500，而不是局部regret。不同特征仍可能构成线性不可分的XOR；单位margin、实数权重与受限整数部署也有不同可行性。初始最优不推出全状态最优。

源码前后完整46 payload身份相同；两个输出档10/19成员全部CRC、EOF和SHA核验。saved档内的producer原请求、输入、结果、反例、normal/start/status/logs、receipt、root collection与根保存原件逐字相等。原Bellman的4个完整来源也逐字绑定，只检查所选对象，未将旧完整runtime资格冒充为新检查。

安装后的一次metadata-only准备任务 `1a2c82d5ec0-49c7-25e94` 返回launch_unknown，其原历史保持未知。使用原身份对账仍无工作目录，随后原启动被正式fence，未重放原请求。独立读取确认review输入目录不存在；new review随后通过已注册SSH alias的create操作写入，完整读回匹配266B/SHA。原失败、拒绝user/port override和成功alias创建的全部封套保留。这段metadata历史未改记为成功，科学producer仅在准确review已存在后启动一次。

最终准入 `ROOT_ACTUAL_ADMISSION.json` 2353B，SHA256 `73be9810cd4a8abf6bf25c6740d681633b4de4ac1a43b05df14c7197063deb14`。它仅闭合该固定有限可实现性实验。真实DS的第4坐标已有其他语义，本实验未修改DS encoder ABI；没有新的foundation call、连续份额全局最优或HIA原生F64资格声明。
