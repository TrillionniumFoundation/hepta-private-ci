# 作者完整源码自核与状态

本次实现是独立整数语义的交付核，不假定旧 Torch 全权重表达式的 IEEE 求值顺序。
已逐分支核 decode、dyadic integer mix、subnormal grid、normal carry、ties-even、1 与零边界及原 operands/返回/错误留存。
资格表的 16 返回位型与 10 错误均为手工冻结的预期；相邻位型整数距离参考不调用候选 round/decode。
完整源码未 AST、导入、执行；没有使用固定表求实际输出，尚无资格 RESULT。
只做 V8 文本构造、源码针脚/旧依赖相等检查和 Git 不可变字节回读。没有普通 ref 修改。

代码 API：
mix_fp32_word(c_word,f_word,p,k,*,journal) 返回一个 int word。
qualify(fresh_report) 为后续固定 26 次入口；完整报告可用 plain_evidence 作纯数据转换后由 owner 保存。
无效 float 仅用于拒绝；不执行任何浮点运算。新核不导入 math/struct/array/Torch/NumPy/Fraction。

214 位和 41 次受检调用是合法标量路径的解析上界。224/64 是新独立硬门。
当前资格完整输出解析上界 1510144 B；该上界不包括一个尚未编写的物理 owner 全部环境/源码/双流记录。
后续大视频任务只应持有当前词 journal，原所有输入和完整输出词必须另以固定文件保留；不得累积 417792 份 verbose journal。

已有 raw reader 三依赖在包内原字保留。原 INPUT_BINDING 中旧冻结 weight 不改。
新已选择 weight 与已保存连续 RESULT 的绑定尚须 root 提供完整实际 bytes/SHA/字段；本文件没有在本地断线后伪造原件读取。
不读取新 test、不执行新 forward、不重新求最优权重，不覆盖旧实际/源码。新交付仍是相同已观察窗口上的 posthoc 方法比较。
HIA 仅交语义/证明义务，没有编造 Core 或声称 native/all-input 验证已完成。
