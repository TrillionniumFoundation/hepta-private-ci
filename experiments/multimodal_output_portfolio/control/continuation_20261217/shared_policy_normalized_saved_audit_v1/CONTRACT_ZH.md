# Raw / range-normalized 两次本地训练的保存数据审阅合同

## 1. 冻结范围与身份

本 reader 只读取已完成的两次明确本地 CPython 3.12.16 运行。raw 数学源为 d4d4e146ae36ed46f63f2a5f906c1d1e66a6c19a，normalized 数学源为 2267e181a0b785b4f0744753f925716e16a546b9；原五件输出、入口、合同、同一 ZIP 都逐字固定。两套各九个逻辑角色共3,389,389 B，除同一670,503 B ZIP外不合并，实际17文件共2,718,886 B。INPUT固定实际Library路径、bytes与SHA256。源码只作为身份原件读，不import/exec/compile/AST。

新 reader 沿已运行原保存审阅源62e9af39437dfe6192a0c6cb78d252f7f903659e作19组精确文字增量；十个原纯数据函数原字保留。新增输出只在本目录create-only生成REPORT.json；不触任何原结果。ROOT唯一运行，作者至交付未执行新reader、科学源、模型、优化器或exp/log。

## 2. 可独立核验的完整内容

分别核两次五件complete字段、RESULT四件身份、source/entry/contract/bundle绑定与输入后像声明。原ZIP核16唯一成员、全CRC、2,903,455 B展开量与每成员bytes/SHA，恢复八树、584叶、72节点的保存概率和counts、32原κ及同一incumbent。

从保存F32 probability原词独立计算Fraction Hamilton counts，按固定H2路径构造73叶完整正概率law。原三层count和STOP/两chance权重均沿原纯数据函数，不生成新policy。逐树核保存leaf count及四模态quality对应；对incumbent与每次两个整数候选，重新计算原32个精确期望质量与余量。此处不是媒体重评分，不调用codec。

核每个profile恰97个iterate、原115词初态、zero-dual、box4、保存raw margin/support/1e-10门、保存objective的八根汇总、gradient cap与最高可行iterate选择；没有可行点时保留iteration96诊断。核selected F64→115 F32词、candidate SHA、保存概率→counts、RESULT候选引用与禁止采用声明。保存的梯度差只核已给analytic与central_difference之减法、阈值及八项menu，不再求导或计算有限差分目标。

## 3. 精确范围和中心化

对每个context×modality，s=max73Q-min73Q使用原Fraction重建。s>0时逐73叶计算a_i=(Q_i-κ)/s，序列有canonical SHA；s=0必须为精确可行常数行，a_i按训练合同停用为0。normalized的ADMISSION与RESULT全部32项range、active、128/s及4/s²须逐项一致。

对保存整数候选的完整归一law，独立核Σp_i a_i=(Σp_iQ_i-κ)/s的Fraction恒等式。报告同时给原margin、相对incumbent的精确差、是否恰等κ与是否严格大于κ。这个结论只针对保存整数law，不能推广到未保存的浮点连续mass或共享NN可行性。

## 4. TRACE证据缺口必须保留

normalized TRACE每步没有保存32个Cn或73个mass；CANDIDATES保存初始、已选和F32-rounded三个profile的cohort Cn。禁止由raw浮点margin/s替代原先先中心化再求和的Cn，禁止重新运行policy/cohort填缺口。

reader将保存初始与已选cohort绑定到对应TRACE的roots/objective/feasibility。对有已保存Cn的迭代及s=0常数行，精确按原浮点运算核λ_next=clip(λ-4Cn,0,128)。可用Cn的完整行也可精确重汇总该点L。其余迭代仍核dual有限域/cap及原raw门，但明确计入not_independently_reconstructible；其L仅保留已保存有限值，不宣称已重算。raw版本原margin直接保存，故其全部dual转换和L汇总仍完整核验。

为定位，reader对normalized各次已保存dual转换计算一个实数Cn的必要兼容区间，输出其完整canonical序列SHA以及每行首末转换区间。这只是从dual倒推舍入单元，不是来自独立mass的证据。设λ、next为保存二进制64数，乘4在本固定有限域无溢出且精确。内点next的实数舍入单元边界是与相邻float的中点，ties按尾位偶数纳入；将[lo,hi]经C=(λ-v)/4逆映射。next=0时C≥(λ-2^-1075)/4，next=128时C≤(λ-mid(prev(128),128))/4。无界端明确null。它们不含“生成了正确Cn”的结论，也不补造轨迹。

对保存Cn与raw浮点质量/κ/s之间的差，只输出精确Fraction表达和差值，不要求相等、不引入新容差。候选相同policy跨三个profile的保存Cn应一致；这是字段一致性，仍不是policy前向复现。

## 5. 结果解释

每个run/profile分别给97点每质量行的最小/最大raw余量、负值次数、原门失败次数、所选失败行、最差连续余量、精确整数负行、dual最大值/cap命中、gradient cap命中。normalized另给逐行raw等效最大乘子，不将两种单位的λ直接比较大小。

整数候选相对原incumbent逐行比较可区分严格改进、恰到原κ边界与仍不满足。与incumbent做整回合混合的最大许可权重仍由原exact margin计算；零slack行受损会使该具体混合只能取0。这不证明整个连续policy类为空，也不把递归效用当线性混合。

两次都正常完成或都未找到可行点，不足以证明训练公式错误、全局不可行、训练泛化改善或实际Torch实现。报告只比较这两个固定菜单结果；同声明Python/资源配方不冒称全部硬件/libm相同。两次原失败仍原样，reader绝不采用候选或重新选择参数。

## 6. 资源、出版与失败

固定CPython3.12.16，单Python、无child/network。RLIMIT_CPU20/21s，AS256MiB，FSIZE1MiB，NOFILE64，CORE0；工作CPU18s/wall25s每1024次检查合作检查，自alarm30s。没有外部watchdog/cgroup承诺。所有额度共同覆盖两次输入、计算与出版，不是每run各给一份预算。

输入单原件读取cap2MiB，SOURCE64KiB、INPUT32KiB，解ZIP成员cap2MiB。源和配置及18逻辑原件前后读取一致。一个REPORT≤1MiB，exclusive创建/fsync/完整readback，正常stdout给实际bytes/SHA/check计数。超过资源、任何字段冲突或报告过大均非零，不把失败报告当通过；保留正常stdout及可能前缀，不改原五件。正常训练终态仍由ROOT外部原记录确认，此reader不凭JSON自证调度器状态。

## 7. 明确未核

不重算θ→概率、73连续mass、递归utility、梯度、Adam参数更新、媒体质量、Torch或完整T；不跑新的搜索/LP/DP/采样。源码、模板和本合同仅准备；actual_reader_result=null。后继若需要完整normalized逐步更新认证，必须在新的事前合同里保存每步32个Cn，不能补写或重跑本次历史。
