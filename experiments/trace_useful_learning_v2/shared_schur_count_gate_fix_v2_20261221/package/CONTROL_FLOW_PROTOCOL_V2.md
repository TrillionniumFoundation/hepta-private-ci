# Count-gate 元数据修复 V2：严格隔离的控制流检查

## 范围与冻结

原科学V1源33258B SHA205b73360e77423ed7306c15b165493eb418f1dd6367aa555624c0ef4640746f保持不变；其实际唯一求解和全部输出不改。本目录V2只修复运行控制元数据，不改任何数学函数、目标、输入、计数、次序、求解或选面。

V1的complete_count_gate_applied由face_fully_completed==16派生。若16面完成后选面检查失败，计数gate未进入却会记true；若gate内检查失败也不能称全部完成。两个错误都保持总体failed，不是错误科学PASS。

V2初始entered/completed均false；真正到达gate前置entered=true，所有预定计数检查返回后才置completed=true。输出显式两布尔；旧applied字段明确成为completed别名。失败退出不再把“完成面数”当“完整计数检查已执行”。

## 静态资格

先核V1真实SHA，生成最小diff。对V2 AST仅去掉4个新增布尔赋值、2个新增字段，并把applied表达式还原；要求整个module AST与原V1完全相同。还逐函数报告除run以外全部AST原字结构相同。这不是新的数学求解。

## 必要控制流检查

直接调用原V1及新V2的真实run函数，但用明确标注的控制回调替换run_cell。数值构造/求解/验证入口全部设为禁止调用的sentinel；helper传非None空映射，禁止加载或运行旧数学helper。输入controls只读原有COLLOCATION原字以满足原长度检查和原REGRESSION元数据，不解码任何样本/设计/目标。

V2固定4种情形：第16面后的选面失败；进入count gate后第一项不符；全部计数门槛完成；仅15面完成。V1仅重现前两种误标。真实run仍负责try/except、状态及COUNTS字段写出；输出由内存context接收，不生成任何伪科学REPORT目录。只保存测试名称、预期/实际布尔和状态，以及禁止数值入口调用计数。

“完成”控制回调使用显式fixture counters，绝不把它算作新训练/解算资格。总计6次控制函数调用；0 Gram/LDL/面解/Fraction目标/模型/新目标，且不重复原完整求解。所有检查失败保留原结果，不修改科学V1。

## 交付边界

before/原V1、after/V2源、PATCH.diff、AST_STATIC_PROOF与CONTROL_FLOW_CHECKS分开保存。V2不是原V1已运行的科学版本，也不是新runtime/scientific freeze；未来科学使用仍需另行完整资格。原329文件包可先独立发布，本小delta单列。
