# 数值提案薄入口独立限定审阅

## 结论与实际范围

未发现本轮已读范围内的确定阻断错误。结论只覆盖静态源码、固定调用链、费用/失败分类与字节差分；不是数值资格或真实三种子结果。没有执行 import、AST、NumPy、Fraction 样例、gzip、LP、模型、AD、provider、H process或Git。

目标 numeric_execution_review_v1/SOURCE_MANIFEST.json 为2679 B，SHA256 88ef58c69abcb3c7d9385dabca834d3d19bd1ba9532575fe64b7fdd95611598c。完整17件均读；补读旧 execution_review_v2 的manifest、Calls/LPOutput/ReadSet/旧study/原entry，以及固定 e96_io，共24件140942 B，全部首末全文和SHA相同。逐件身份在 READ_IDENTITIES.json。

本轮四个新增Python合764行：run_numeric_vertex 356、qualify_numeric_vertex 211、numeric_matrix_study 110、numeric_saved_calls 87。原独立160bit包含核心沿已交 numeric_core_v1 审阅；本轮再次用已保留全文核了 propose/verify 的入口、finally观测和异常类别，没有重跑数学。

## 接线与来源

RUN_DELTA.patch 的9个hunk已按完整旧 run_vertex_lp.py 严格逐行应用，产物与 run_numeric_vertex.py 全字节相等；前136行 bootstrap/source/Metadata 无变化。此字节核对不是运行候选或执行AST。

入口先验当前stage/auth/key/run-root，再分别核 entry、原exact core、numeric core、legacy execution 四个实际 publication绑定。每根manifest+其全集逐文件首末核验；新runtime仍固定NumPy2.3.5，源码说明没有宣称整个NumPy包及全部动态链接文件已封闭。固定五个线程环境键是在numpy导入前设置，保存原值与新值，不当作实际硬件线程数或FLOPs证据。

actual 必须消费同一当前source/core/legacy/numeric manifest的真实新资格RESULT与H0/完整持久确认/双EOF；模板中的false/null/占位只是待Root真实填入，没有自动调用资格或造假结果。无新owner、无重放旧exact失败。

原十输入plan、512 IDs、三seed、96坐标、epsilon=1/512、eta=5、无穷盒以及2048原约束不变。origin 绑定前阶段完整H/manifest/RESULT/三个summary，逐seed raw固定压缩字节只读一次后供至多三个独立流重放，末尾原输入全部再读。未把数值提案的行子集当实际原约束集。

## 25结果与45 API

手核：十几何各两proposal加一check=30 API；六返回边界各一check=6；九指定异常=9。合25 outcome、45 API，其中proposal21=正常20+专用callback1，independent_check23=正常16+拒绝7，bounded_value1。原九几何及新增弱hard/e2案例意图保持。

负例只认指定异常的精确类型与标签，且调用前后都过实际checkpoint。PlannedCallback先调用真实checkpoint再抛专用类型；全局TimeoutError不会被这个case冒认为通过，真实checkpoint过期后的再次检查也会中止。

returned_bit_cap 用两个各自checked的16385bit因子调用注册mul；超32768帽的32769bit产物不计returned。失败原件再全文读回核attempted=1、returned=0、checked=3及完整incomplete标签。没有把此前旧exact实际33504bit失败改写成新成功。

六返回边界明确分开：真正极小hard违反、根正但外包不能证实、相消零hard被外包跨零、nu符号零上界、固定2^-20修复、合法大系数的16544bit中间shift。fixture直接有理常数/序列化/已知预期比较不在Work标量计数，全文说明了这个范围；整体进程CPU/wall仍记录。

## 实际矩阵失败与继续规则

每seed固定 uniform_root → strict_interior → independent_check，最多六个数值proposal和三个check。即使primary已找到方向也不省略第二个预声明proposal；没有结果挑选或新参数搜索。

仅捕获 NumericalUnresolved，而且再次核实际checkpoint、该API失败原件已保存并全文回读、没有cleanup_failure，才把该proposal显式置None并继续下一个预声明API。不会重复该label。原Arithmetic的Incomplete、解析/来源/IO/close和全局时间失败都传播并终止，未运行seed保留not_run。

两proposal都未决时独立核仍须读完整原矩阵，可以返回无正见证或合法的零上界分类；不会把局部数值未决改称原问题不可行。actual passed仅表示三个有界分类完整完成；positive_seed_count、all_numeric_proposals_completed与unresolved_numeric_API_count单列。参考方向仍不等于binary64端点五门或全状态NDU改进。

## 完整保存、复核与费用

NumericCalls复用原Calls：先持久预约、callback、独占JSON写入/flush/fsync/close、Book全文SHA读回，后续独立核消费读回对象。失败另保存完整observation及主错；失败保存异常只附cleanup，不能替代最初异常。再次checkpoint失败仍真实抛出。

每次numeric callback前另持久预约2e9 dense-element上界，内部FloatWork事件全保留但不再次叠加到该整API额度。numeric_source_conversion的exact工作、Bounds标量、directed整数shift/divmod、数值预约分别汇总；这些都不等于全部CPU/GCD或硬件FLOPs。

独立check的选中1536 hard bounds、512 root bounds和96 residual bounds全部逐行写共享CHECK_PRODUCTS流，每行gzip.flush和sink.flush，header前fsync；header记精确起止record与各组长度，最终完整gzip SHA由最终manifest给出。没有正见证时前两组可明确缺席，不能缺96 residual；失败扫描索引、极值、g区间仍在完整observation。不能用单独header代替该共享流。

费用scope已覆盖新每完整扫描2049×96=196704 coordinate products、983520注册scalar；新report覆盖父类旧589824口径而不是套用旧值。API上限资格45/实际9，解析与独立核仍守原32768bit/700m cap；exact转换另列，不重复合并。

## 预算、库存和终态

固定压缩输入十件61462714 B，正常两遍122925428 B<128MiB；read最多32，每文件32MiB；最多9流而原硬帽12，各返回128MiB数据加独立最多1B EOF，单行1MiB。ReadSet先按remaining约束read并计实际返回；Lines的extra EOF返回独立记录，错误不生成完整流证据。

原Book512MiB/4000次、data184MiB+metadata8MiB、单JSON8MiB、单文件64MiB、最终192MiB/64件均保持。CHECK_PRODUCTS raw帽256MiB与普通32MiB事件帽分别登记。没有把解压内部工作或OS隐式读取冒充已精确计量。

成功库存算式：10基础件+45 API文件+QUALIFICATION=56；实际10基础件+9 API文件=19。每个未决proposal只保存一个FAILED文件，仍是同一个预声明API位置；额外或缺失文件由实际expected集合门拒绝。外层只有passed才要求对应完整正常集合，失败目录保留实际部分与manifest。

qualification work240/final280/H300 s、1GiB；actual840/880/H900 s、4GiB；CPU100。输出close只锁存错误，finally源/runtime核验不覆盖主错；RESULT写后仍有最终库存、完整读取、manifest和stdout flush后deadline。故RESULT中的passed本身不能替代实际H0及完整最后输出；迟到失败必须保留真实非0。Bootstrap前或被强杀时也不能保证有完整RESULT。

## 尚未由本审证明

没有运行25例或九个实际矩阵API，没有证实实际数值会在预算内完成、三个seed是否有正见证、gap大小或新端点改善。没有访问原大矩阵/gzip/NPZ内容，没有重读703全部runtime依赖来宣称新的runtime实际准入。Root需依当前源码真实发布、有限资格和单次actual结果继续；旧exact失败和此前实际科学五门不变。
