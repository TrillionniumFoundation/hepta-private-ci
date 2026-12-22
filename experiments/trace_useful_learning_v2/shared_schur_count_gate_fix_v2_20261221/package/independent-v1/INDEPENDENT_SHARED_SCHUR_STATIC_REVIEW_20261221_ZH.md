# 共用 Schur SSE 核心的独立静态审阅

本次仅阅读固定源码与数学说明，没有运行模型、数组解析、Gram构造、LDL、解方程或数值诊断；未修改原 v1。审阅对象为 main 的 candidate-v1/source-v1/shared_schur_v1.py、THEORY_20261221_ZH.md、IMPLEMENTATION_NOTES_20261221_ZH.md，以及原 37,108B gain_floor_sse_v1.py 中白名单的11个定义。精确文件 SHA 见 SOURCE_PINS.json。新核心647行已全文阅读；旧 helper 的未选 main/run_face 等不在本次逐行审阅范围。

## 结论

未发现固定23列、2个gain下界的共用 Schur 代数、scale、mask求解、完整矩验证或预声明计数有阻断问题。发现一处失败路径报告字段的窄口径错误：complete_count_gate_applied 由“16面完成”推导，不能在异常路径保证实际 count gate 已执行。它不改变整体失败退出语义；见末节。此结论是静态审阅，不是对已报告运行的独立复算。

## 1. dyadic尺度与固定目标

代码将保存的二进制64位输入严格转换为有理数，并按列最大二进制分母缩放。若 A_ij=V_ij/2^d_j、y_i=Y_i/2^d_y，则 w_j=theta_j*2^(d_y-d_j)，目标成为 ||Vw-Y||²/2^(2d_y)。因此 gain 的原 theta 下界 ell 必须变成 ell*2^(d_y-d_g)。core的make_shared和恢复theta两处指数方向一致，没有把原固定下界误用到scaled坐标。

NPY helper核magic/version、有限值、shape、C-order、精确payload长度；保存X/y与原collocation按(row*4+cell_index)的9个word布局逐行比较，Z只读既有保存值。本审阅没有执行这些读取或转换。

## 2. 共用分解与四面

按原索引剔除6、7两个gain，得到21维非gain块H。三个长右端为q_F及J的两列；先得到v=H^-1 q_F、R=H^-1 J，再有S=K_GG-J^T R、t=q_G-J^T v。代码用精确LDL三角解，不显式求逆。

每个面均取w_F=v-Rg。mask0精确解2×2自由gain；mask1/2分别固定对应gain下界后解剩余一维；mask3固定两个下界。正分母/正pivot检查失败时报告rank-undecided或negative，未用浮点fallback冒充精确解。S的对称性由精确等式检查，mask0另要求S00及det为正。

因此完整成功路径只需每Cell一次H分解和3个长rhs，共4次21维分解、12个长rhs；不是为16面各做一份21～23维大分解。

## 3. rho、KKT、SSE与证据复用

原helper定义rho=q-Kw。完整free坐标必须rho=0；原gain A_g^T u=rho_g/2^(d_g+d_y)，下界最优的符号是A_g^T u<=0。core采用该方向，且精确重算全K的rho/SSE，与Schur缩约目标交叉核对。

对偶下界2u^T y-||u||²-2ell*sum_g(A_g^T u)的符号、缩放及非gain正交条件一致。必须同时满足gain可行性与互补条件才声明原约束精确最优。裸自由面或单纯SSE较小不能获得该资格。

审阅确认比较对象包含16面完整rational字段集合/值和16份实际binary64系数文件，而非只比较最终选择的4面。有限浮点候选用完整moment计算rho/SSE，并与原moment/direct-row证明对应；原residual hash被明确标为继承，不声称本轮再次逐行计算残差。只有精确输入、原系数bytes和新完整moment等式相符时，这种固定输入复用才有说明力。它不验证新任务、新native forward、全模型utility或BP速度优势。

## 4. 静态计数核对

4×2560行×24个标量给245,760输入/转换；23列上三角Gram为4×2560×276=2,826,240个乘积，rhs为235,520，目标平方10,240。

4个21维LDL有84个pivot检查、840个对角求和项、5,320个非对角三重项；按helper每项两个乘法，对应12,320次Fraction乘法、6,160次减法、840次非对角除法。12个长rhs的两次三角积为5,040，D除法252。Schur S/t构造乘积504，常数项84，det乘积8；16面恢复非gain乘积672。16×23×8=2,944系数字节比较；每套全矩matvec为16×23²=8,464。

这些是源码定义的算术事件计数，不是机器指令、Fraction内部gcd成本、RSS界或实测加速比。报告也明确序列化/完整验证成本不应只藏在“大分解减少”后面。

## 5. 白名单helper与取消范围

load_legacy_helpers先核原文件SHA，再仅选11个FunctionDef/ClassDef执行定义编译；未执行旧module-level/main入口。选中函数依赖的F、math、struct、ast、io、zipfile、N/P、计数器及固定read_reference均由显式namespace提供；Book所需check/add/progress/observe/f*接口匹配。读取路径和实际runtime预算由context承担，本稿不独立审未提供的整个launcher或沙箱。

## 6. 一个非阻断但需留档的失败元数据问题

位置：core run的600–604与632–636行。

当全部16面完成后，最后一个Cell的selection_original或predeclared_selected_mask检查仍可能抛异常。此时run尚未走到EXPECTED_COMPLETE_COUNTS的验证循环，但finally式报告保存的complete_count_gate_applied仍仅依据face_fully_completed==16，可能为true。即使进入count loop，途中检查失败时，该bool也不能表达所有计数已通过。

整体status仍在except变为failed，CHECKS保留失败，未发现这一字段会把失败科学事件改成PASS。因此这是报告口径/未来复用可靠性问题，而非当前代数反例。建议后续版本分别记录count_gate_entered和count_gate_completed或count_gate_passed，并只在相应位置置位，保留当前冻结v1及原运行不改写。

作者已确认这一窄问题，并告知本次原运行成功且实际complete_count条目存在；本审阅没有读取或重算其执行输出，因此仅记录这一作者消息，不将其升级为我的执行验证。无新增执行请求。
