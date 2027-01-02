# 固定七例终端 NDU：独立源码审阅
结论：对最终27件 d31e218cf7d8e7ca456bf2b7a803c0a024f31310（261946 B / 564917314ac062c1dae191cc81d8dd5c8e7aa0639c2af8e229c089da256ffd06），本轮发现的三处留证问题均已窄修；未见新的确定准入阻断。该结论仅为源码审阅和AST，不是七例实际通过。root仍须从本实例PREPARE取得原解释器/freeze/normal请求后才唯一派发。

## 全文审阅范围
原V3 17505 B/9e706198…；reference 4729/f45dfe…；harness 19490/48ce55e1…；owner 21375/7fa763bb…；preparer 9521/d2327e…；decoder 5147/1d4ea9ad…；完整30707B七输入、spec、resource、manifest、准备/执行计划、当前差分均全文读过。候选原V3严格与 e794f288…同字。原历史只保全及核差分，不把旧实际挪到本版。

## 数学与运行次数
终端效用、一次根常数、共同lambda域平方覆盖、一阶与gap二阶网格界，与 cbf9f98 已发布两文逐项一致。完整逐路径历史策略类是数学前件；source tag不证明真实模型law、费用或共享网络族已准入。
七个solve调用在进入前挂caller journal、原input/prepared_problem，并记录entered；返回先保存后断言，异常先保存后核精确类型/原消息/前缀。五返回322完整网格；晚拒绝另完成1点、下一点已进入，合323/324；129只是晚例计划量。早expected-budget拒绝没有grid/root。晚例保267位raw加法、两操作数、first G=0与active_point。
独立参考从预声明完整整策略原子law算原始/中心二阶矩，再逐点算G，与候选逐叶Bellman不同。候选5个isqrt返回加独立2个，合7/4unique；inspect_root没有隐含isqrt。1781条checks包含每成功的expected_return；≤2000预算正确。
checked计数的源码预测2775/8735/2249/1830/301/0/45=15935；它不计全部CPU指令，不得代替actual。源码明确保存每点动作/节点值，但只显式展开选中law；其它law由完整树和动作表决定。

## 三个已关闭的源码缺口
1. owner最后stdout失败原来只内存latch。现以create-only EXIT_FAILURE尝试保完整首错/次错/ledger，共用原64MiB帽，不改写RESULT/FINISH；再失败的stderr是带长度/hash/完整性标志的尽力预览，真实退出保持非零。
2. case校验异常可能被finally refresh后错覆盖。现先锁存case_error，再guard refresh；已有原错时后错仅追加secondary，原异常继续抛出。数学、七输入、计数与资源不变。
3. 数据decoder原finally close可覆盖read原错。现保primary并将close次错add_note；纯解码语义不变，decoder不在七例科学路径。

## 资源、输出与接受边界
纯JSON形状独立重算得候选点4353B/参考点1788B，对应8192/4096上包。三份323点、15个selected别名、322参考点、2000检查及4MiB余项，共13958144B <16777216B。晚active点也由宽计的晚例重复份额覆盖。该正常完成界不覆盖任意OS异常长文本/来源改写；这些受真实写帽保护，可保部分前缀而失败。
64MiB为所有实际prefix共享账，不是5×16MiB。plain对象峰值内存不是由JSON字节界证明；OS AS512MiB仍可能拒绝。owner CPU10/15、单核、nice≥15、40s工作/45s总墙钟、NOFILE64、128MiB磁盘门均不放宽。preparer是固定字节上限的源/AST/解释器读取，不把owner硬CPU/AS描述成preparer已经执行的限制。
before/use/after观测与写prefix分别保全，单个PASS/早RESULT不够；必须实际exit0、完整外层双流、无signals/首错/次错、durable RESULT/FINISH及完整源/输入前后。硬杀/存储故障不能保证内存journal全部落地；不填补为成功。错误数据保type/message，不声称提供未经保存的完整原Python异常对象或traceback。

## 实际静态检查
91fee9 exit0：core393、reference111、harness356、owner465及preparer前版206行AST。
1be857 exit0：最终preparer206与decoder131行AST；报告718 B/fd1c1b2fcd010ddda8d997d75c349b9ad03741df838fdf395ac7545d6d3c3307。
结合未改的四runtime，全六最终Python均有对应AST原件。0候选import、0参考计算、0owner/prep/decoder执行、0H/CI/native/ref写。准备请求仍须正常fresh绑定，静态结果不代替实际freeze。

## 接触域后继的纸面结论
已全文核0c4a3df…V1及12302026c47dd1060d29e6e2f83840982ffe0578 V2（7070/4f6965c9…）。同非空Π三矩Bellman、q上界减最小均值平方、投影mc支持方差界、center上界、父覆盖在两子完成前保留、子界取min父界及有限终止均成立。两次沿路径较宽坐标二分使加权最大半宽至多减半；gap仍大于epsilon时不会选择已误差≤epsilon的叶。
四行窄文字修改仅明确非空Π与“某坐标退化只使该项零”；原公式未改。手算M=-23129/41600、半宽项89/41600、U=-36/65及平方证据gap<1/4096全部核同。没有执行该后继，没有追加V3菜单，也没有声称4次实际或性能加速。
