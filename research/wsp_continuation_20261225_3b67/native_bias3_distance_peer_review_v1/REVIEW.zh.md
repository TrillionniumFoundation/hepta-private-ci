# Bias3 精确距离核与新入口的独立静态审阅

结论：在当前冻结字节和正式三缓冲非别名合同下，未发现算术、索引或新编译身份门的阻断。此结论是源码审阅，不是编译、参考运算或 Core/native 资格；没有构造新菜单，也未使用实际 bias、模型或收益结果。

## 算术与状态

完整阅读 BUILD_DISTANCE3.py、生成的 BIAS3_DISTANCE.hia、证明、REFERENCE.py、CASES.py、静态计数源码及保存结果。符号拆分正确：六个平方进入 C，异号交叉项 2|ab| 进入 C，同号交叉项进入 N。零符号不影响零乘积。C−N 恰为 P²Σ(new−old)²，P=2^1074，没有先进行 F64 减法。因此覆盖非零父参数真实存储字距离，也覆盖有限操作数之差超出 F64 范围的情况。

四个部分积组成未舍入106位乘积，cross<2^54、middle<2^33、hi<2^42。一般交叉项允许位移余数31，左移不足2^63，右移距离1…32，无移位64。first≤127、first+4≤131；base只有0、132、264，工作区访问不超396个u64槽。

有限字缩放绝对值<2^2098，单积<2^4196。C<12·2^4196<2^4200、N<6·2^4196<2^4199、Q<2^4196，均被4224位容量覆盖。累加total<2^33、carry∈{0,1}。减法先选p或p+2^32，再做一次checked subtraction；不存在预先求值的下溢分支。r=n+borrow≤2^32，digit在32位范围内，最终borrow=0来自全局C≥N，而非逐limb无借位假设。

extent在读取前，7字非有限在radius符号及所有写入前。+0半径接受，−0拒绝；old/new两种零等值。状态1/3/4保持两个可写缓冲。状态2只属预检后的不变量错误，workspace可已有前缀而output未写。末尾8次store不提供被杀时的原子发布，文档已正确限定。

## 静态计数

生成文本分支与emitter一致；product最多10次、每次最多132轮，清零396轮，减法/比较各132轮。将互斥拒绝块一并计入是保守上界。保存的268,787 ticks与分块计数及call-entry/op/terminator口径相符；不证明墙钟或RSS。此次未运行计数器、参考、菜单构造器或HIA。

## 新编译身份和闭目录门

完整阅读COMPILE.py、QUALIFY.py。validate_compile_binding在CASES/REFERENCE导入、菜单和oracle之前核原编译协议、成功RESULT、BUILD_RECEIPT、实际ELF、编译可信终态以及最终目录门和其可信终态。job/nonce、成功/完整/持久状态、HIA/installation、Core/ELF SHA及字节数均有绑定，并区分emission和数值资格。实际资格再次emit后须匹配原Core/ELF；原件结束前再次核pin。

FINAL_ARTIFACT_GATE.py的identity、absolute、pinned、safe_relative、snapshot、same_snapshots、terminal_gate七函数与已资格norm159最终目录门AST完全相同。新schema、producer key与BIAS3路径已适配。含RESULT的32MiB、单件8MiB、普通单链文件、双稳定快照、外置create-only receipt均保留。这不是quota证明，也不独立认证reviewer绑定的H原终态。

两协议仍为draft，expected_compiled_kernel为null，未填实际编译/目录门/可信终态；这些是刻意的执行前阻断。须先选择目标、完成单次编译及目录门，再由根冻结正式协议和批准。此审阅不使draft可执行，也不替代实际主机311文件/204支持/121依赖身份门。

## 非阻断表述

FIXED_NUMERIC_CONTRACT.accepted_output里的 `sum(F(new_i)-F(old_i))^2` 有先求和再平方的歧义；证明、参考与HIA实际都是Σ_i(F(new_i)−F(old_i))²。保持冻结源原字，后续解释报告明确写后者即可。

资格阶段标签残留bounded_exact_norm_qualification，门错误文案残留fixed norm stage；不改变新schema或入口。报告应称“三对精确距离”，不能以旧norm159资格替代本新逻辑的实际通过。

仅文件读取、SHA、JSON字段读取和AST元数据比较；0原源码导入、0参考/菜单/数值调用、0Hepta编译/Core/native、0模型、0参数或服务变更。候选文件未修改。
