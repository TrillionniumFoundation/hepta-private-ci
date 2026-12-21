# 接线边界与尚未完成的运行合同

这是供ROOT/T并行审阅的静态方法组件包。六份Python源均未import/编译/执行；当前没有新的PROCESS.request。原R2源码和源文件名空间不被覆盖。

## 已给出的精确接线

1. 新 anchored_restoration_proxy.py 从旧92a28f…逐文本差分得到。新增fixed_cell_quality wrapper，旧joint builder完成原forward之后、任何VJP之前替换三条legacy scalar，再由PolicyTangentCollector.capture保存原trace的必要常数。八图/48次VJP/全部16F64块保存不减少；family明确改为legacy_fixed_cell。
2. 新 anchored_norm_matrix.py 从旧0cf087…逐文本差分得到。每个全新基列生成且保护/finite验证后、释放前调用consume_basis。原202-block完整2304收缩旁只增加MediaSlopeCalibration.consume；新增数值计数和旧D身份独立记录。
3. 原质量builder/global objective source629c309…及F32-primal/F64-adjoint source6072b107…完整字节不改。quality wrapper只改本次quality对象的三个quality_outputs，不对global对象生效。
4. exact_cell_model.py负责原单位整数cell、经验reserve、97变量模型的精确行与cleanup后检查。它不调用神经算子或求解器。source identity/header不等于真实文件准入，完整pin门由未来driver承接。

## 单次父进程未来调用顺序

* 按同一RoundContext接受5f668、677d原点、原96κ、完整8当前archive与72完整动作；旧14功能和F64实际成功前置只按已接收原件绑定。
* 以父check初始化PolicyTangentCollector；八次quality capture写原完整FORWARD，形成48新F64梯度。
* 按完整R2 manifest只读一次原DIRECTION.f64le，校完整SHA、finite词；构造MediaSlopeCalibration，引用新的13/15/17行。
* 新build_coefficients在原工作期限内形成同一48基、2304 A、17280 K词、3旧D收缩。
* 读取原完整288/36诊断，逐身份/顺序形成compact calibration输入。原whole报告保留全量，child可消费已绑定的精确选片/数值结果，不能把未认证选片当独立事实。
* 用exact_cell_model编译原单位rows；父保存原完整依据与model文件。一个新child组装scaled矩阵并一次调用HiGHS；不能调用旧195行child冒充包含1152个guard。
* cleanup后的完整48F64系数按exact L1、全部exact rows、原/缓冲两t值验收；保存数字solver状态和原warnings。数值matrix删除小项不改变后续exact门。
* 如有有效系数，完整生成原3λ及24实际树。重建原公共alias、codec、三law、原96κ；另216实际节点整数cell记录。proxy flags不得伪装actual成功，count变化不得与partition变化混名。
* 原H/S/filter/rank无改变。独立cold仍覆盖全部3×8树及完整byte关系；θF由完整原门/ROOT最终接收决定。没有可接受点时不重派solver或扩大λ菜单。

## 还没有完成的部分

当前新LP child和coordinator不在这个组件包内：它们尚需新1347行编译、数据身份、完整原单位证书与既有父子累计资源计数接线。只有这项完成并独立全文审阅后，才能冻结可执行INPUT/PROCESS。FINITE_MENU.json明确execute_now=false，不能拿这个对象直接发H。

旧child1MiB单产物帽可以保持：最大1347×97个F64矩阵词的二进制文件是1,045,272 B，rhs另10,776 B。不能把这些词写成>2MiB hex JSON后仍声称旧1MiB帽成立。完整矩阵、rhs、缩放、源K/A必须可独立重建；落盘格式要在新child源里最终固定。

新增运算有约4.2亿affine项及2.48M旧D乘项；原180CPU/240wall不扩大，未证明必定能完成。原准入若需额外元数据读取，应列实际新closure总字节，不能复用旧stage计数。超时/不完整前缀照常保留，不作为无可行解证明。

## 独立接收最小增量

* 原actual/cold完整media/quality/filter/保护/范数照旧；
* 新raw K/source trace和三旧D收缩保留完整字节/来源，是否独立重算需单独具体预算，不能凭producer声明算通过；
* actual cell每个U、T、k、winner集合、全部严格/弱row可用stdlib整数独立重算，全部216节点保留；
* 新模型原单位可从保存F64词转有理重建，原96行和全部guard不能只核摘要；
* 校准3行必须对照原36数据的M0字段；不使用M或旧legacy A替代；
* 冷加载若同字，即原actual cell事实可按完整byte身份继承，但独立接收范围要写明，不多记第二次科学算子执行。

## 审阅范围

SOURCE_DELTA.json保存两份原/新源码的完整字符串hunk，已做纯文本唯一匹配和逐字反向还原。该检查不替代语义审阅。本包所有新全源可供全文读，未执行AST/语法检查；模块级均为常量、函数、class定义，没有driver顶层loop重绑定helper的结构。
