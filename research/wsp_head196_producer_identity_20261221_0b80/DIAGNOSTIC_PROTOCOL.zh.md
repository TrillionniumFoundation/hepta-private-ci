# 首368状态的固定双算序诊断 v1

## 范围

只解释已保留的196-head v1父输出资格失败。固定首case development_000 / old33_00_old_00，368状态；不新增或挑选世界，不执行完整Actor、解析mass/bank重建、教师目标、Gram、拟合、DP或参数修改。v1原失败不变。诊断完成不代表196头研究完成或模型质量/NDU接纳。

## 两个固定实现

original_matmult提取原NumpyPolicy.predict中唯一out赋值的原AST，保留两个MatMult。v1_checked_sum对同一AST应用原checked_replay.MM，把两个MatMult改成原checked_mm。两臂都使用真实epoch241保存的同一X85，按43+33+9分出pub/mass/bank；固定原@先、checked后，各一次完整368行。

只在原子表达式外加返回原对象的记录包装，保存W1 dot、加偏置后的preactivation、tanh hidden、W2 dot、out4及out8。包装只复制证据，不替换算子返回值。去除包装后的AST必须与对应未插桩AST结构完全相同；两个原@或两个checked_mm调用数量精确匹配。保存实际生成源码及AST SHA。原sigmoid从同一类提取，函数体不变；完整输出沿原Q6/belief/logit顺序。动作使用合法掩码与first-legal严格>。

缓存X85的mass33/bank9须先与forward50对应字完全相同。public_features另作368行重建对缓存pub43，必须确认两原public定义均没有MatMult。重建pub不替换头输入；若它与缓存不等，保留差异，不能宣称整个v1特征路径已严格复现。

## 输入与数值环境

只复制原E6 gzip模型、首case allowed world、E6_FORWARD50、真实epoch241的E6_X85/E6_ACTIONS、源代码及原profile；不复制独立law或教师payload。模型SHA为e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4。准备时核对epoch241 OUTPUT_MANIFEST（fa7bf574516727749a6139996ed1bd7e5e8228ad4420ab5cb96a3914feb9e3f8）和v1 forward缓存身份。

原profile 1547B / SHA184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8。前后严格匹配Python、NumPy核心、加载库、OpenBLAS配置/Cooperlake核心/实际线程数、六线程环境变量、byteorder、FE_TONEAREST及代表性渐进下溢。另记本轮affinity、NumPy CPU features、NPY_DISABLE_CPU_FEATURES、错误策略；旧profile未记录完整dispatch/FPE字段，故全kernel等价仍为unknown/false，不自动推断完全相同生产者。

原profile不匹配即失败，禁止容差或后端替代。所有缓存比较按binary64原字，含signed zero；数值误差仅描述。

## 证据与成本

每臂保存368行六阶段F64原字、动作、各阶段差异数及首差异row/column/原字。首个不等row另存X85、原forward50、重建pub、完整state/mask、两臂阶段字及动作。缓存未保存hidden，新hidden仅是本次观察，不能冒称历史hidden。

两臂各368次头重建，合计736；原@完成736次BLAS dot，checked完成736次显式dot及736次内部BLAS审核。检查成功调用计数与阶段捕获；失败行的开始/结束计数、当前阶段字及已完成数组前缀均保存。Public重建368行。每臂CPU含插桩/复制，非部署延迟；共同读入/profile/I/O计入全事件CPU。0完整Actor、teacher、fit、DP。

ROG单CPU、nice15；CPU30秒（process_time含解释器启动）、主流程wall60秒，内层留最终写盘余量；H timeout90秒只作清理后备。地址空间与H MemoryMax均512MiB，输出16MiB。仅写新诊断目录，不动训练、active或runtime roots/config。

唯一key预先登记，根审新的协议SHA后才执行。任何profile/输入/源码/域/资源异常都原样保留并停止，无自动重试。输出不等是要保存的诊断观测，绝不写成同一性成功。最终必须联合读取RESULT与TERMINAL_RESOURCE_CHECK，不能只看exit0。

## 305缓存边界

前241使用保留原@的vendor/original.py，后64使用施加MM的allowed_context.Actor；完整链见PRODUCER_PROVENANCE.zh.md。本诊断只覆盖前组首368行，不重算64，也不按case选后端。196新研究的kernel分层或统一重建另行决定并冻结。
