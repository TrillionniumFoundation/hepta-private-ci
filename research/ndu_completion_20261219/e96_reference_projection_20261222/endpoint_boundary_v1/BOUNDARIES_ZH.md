# Mixed96 20项有限字值边界（SOURCE ONLY）

这是独立有限检查入口，不自动运行真实24候选。它不读真实 checkpoint/NPZ、训练数组或USPS，不导入NumPy/Torch，不写参数，不进行rank搜索、LP或新梯度。复用同一个已发表 mixed96核、旧 strict单字/证明函数、原 sparse 独立checker和 byte/runtime helper。

三份 synthetic稀疏输入给定 rank0 或 rank1 基，不进行消元/选基搜索。固定基构造器完整列出32列等式、选定z和费用，然后调用原独立checker核完；没有伪造 passed checker 标志。原64基准是四条相同单位行，其 exact primal/dual、k0/k7原槽分别由原证明及原字值 verifier 实际检查。它们是明确的合成数学对象，不冒称真实数据的 H/文件来源资格。

20个固定案例及预期见 CASE_PLAN：9次 formed+verify（5qualified、4unqualified），10次指定 form/verify拒绝，1次32769位派生返回拒绝。覆盖 -0、active exact0、even/odd halfway、一次内向、subnormal、最大有限字、k7、ideal零空间经舍入失效、原字/role/斜率/类型字段篡改和4096原始/32768返回位两边界。

只接受每个拒绝的准确错误标签；全局deadline、意外预算耗尽或其它异常不能伪装成预期负例。所有案例预置not_run，出现意外失败后停止并保存剩余状态。Book/原ProofArithmetic各自计数，fixture/proof/slot和mixed调用的嵌套时间不相加。每个fixture的成本与checker started/returned在finally保存，失败也不写成0。

固定请求H60s/256MiB/CPU100，程序work45s/final55s；外层不保证多个10s上限API能全部完成。原Book仍50000 Fraction/200000 operations/32768位，旧ProofArithmetic仍20000checked/16384位，不抬任何算术cap。三个fixture与checker各3个Book；mixed form/verify各14次尝试；局部bit负例1次checked；旧proof+word共8实例。源码构造常量、少量未注册比较/JSON/GCD不冒充已全计机器工作。

本地模块由已核原字节预载，不改变sys.path；沿已固定NumPy/stdlib profile做字节身份读取，但不导入NumPy，profile范围如原门所述。源与runtime首末都相等才可完成；输出完整 RESULT/MANIFEST两件，RESULT≤4MiB、最终≤8MiB/4文件、stdout≤64KiB。最终scan及stdout flush后再次核55s截止。Root仍须独立核实际H0、完整持久confirmed和双EOF；先前JSON中的passed不能替代真实终态。

本包只有AST/字节冻结，20项尚未执行。REQUESTS仅供Root审核发布后唯一派发，无自动资格→真实候选链；旧已发表源和结果不改。
