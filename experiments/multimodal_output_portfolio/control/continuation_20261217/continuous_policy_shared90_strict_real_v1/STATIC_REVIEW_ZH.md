# 三角色完整链静态核对

未执行本source，未AST、compile或import。只做文件字节读取、数学推导和不可变Git全文回读。

- catalog逻辑保留原训练源的全16 ZIP成员、原32κ、完整物理树和七公开group；只把state及feature的binary64解码改为F32词到准确Fraction。原MODES是text/image/audio/video，已逐字核对。
- 最终115词直接解码；RNE以相邻F32中点单元独立核偶数tie，保留sign/subnormal/zero，不调用producer RNE或浮点转型。
- 原seed90以binary64位模式准确解码。每角色90个系数分别核seed+(target−seed)/2；五个midpoint lift和最终115→90投影均准确重建。
- 三角色每个72×5 affine独立使用同115系数和原22feature；三个角色无去重。重复public alias核同feature的精确preactivation及interval结果。
- kernel固定23acc5a…已ROOT功能验收4ac811，源码553行也被同伴全文静态审；未见主体数学错误。三角色source只导入这份已正常kernel，原项目源不导入。
- Q128/32项/8与1平方/Q80的计数与caps不改。每角色32κ/24guard及全部3profile，无失败角色删减，无旧q二次ray证书移用于参数路径。
- 比较保留全部原三个real candidate、三个profile与已有upper。只有全部门pass的候选lower可更新；C−A严格负则保留mean更强。gap只为[0,U−best_lower]。
- SLSQP两次status9/80iter真实保留，不说收敛；数值prediction只作参考差值，没有拿浮点数当实数证据。
- 输入包含actual ROOT正常件与完整manifest产物。失败目录必须fresh且owned；资源/输出不全不能登记新lower。原所有冻结包、Git refs和已证结果不变。

ROOT仍须全文审927行及合同后按固定PROCESS独立运行；本记录不替代其真实终态和全字节接收。
