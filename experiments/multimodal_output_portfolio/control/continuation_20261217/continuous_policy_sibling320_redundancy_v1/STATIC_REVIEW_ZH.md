# 静态审阅记录

源 check_redundancy.py 共 467 行、26854 字节；SHA256 690644342d7b580fccfeda31f8da2e7c50a466204c6ee3653c86a45fa07f3018；Git 1b0543816bad9a628cb1ebac344934c54cad8762。已对不可变 blob 全文回读并比较全部文本。此记录不是运行结果；ROOT 尚需独立全文审阅后唯一执行。

已逐项静态核对：archive 精确 member pin、完整 88 字节拼接、有限 F32 指数位而无数值解码、32 对完全相等、两种 public/feature alias 的区别、全部 64 子节点 half-parent flow、160 个原 E 索引、正负320方向证据、全部原 E/F 在现行 variance LP 保留、已有280 root 行不重复新建、三 profile 已接收上下界仅做接续不改值。

常数链为 softmax 单坐标导数行绝对和 ≤1/2、tanh≤1、共享权重≤4，得到 q 条件概率的33/16×D；乘 W 后仍是33/16，乘父 root occupancy 时才是33/32。本 catalog D=0 由字节相等直接证明。

改源过程中修复了输出目录尚未接纳时便设置全局 OUT 的问题。当前 frozen 源只在 fresh namespace 条件成立并成功 mkdir 后设置 OUT；不向既有输出目录写前缀。该修复发生于冻结 Git blob 之前，无已冻结原件被改变。

资源、固定次数与计数条件已经静态列入 INPUT/WORK_BUDGET。未执行源、未 AST、未 compile、未 import、未运行 solver、模型或 R，也未预填任何本包实际成功。原 accepted strict ROOT_NORMAL 与旧 upper normal 的 bytes/SHA 绑定到原 RESULT。

已知范围：本件重用先前正常接收的 dual 和区间证据，不重新验证全部旧 Taylor/dual。新运行若失败，原 lower/upper 继续有效。即使本件正常，也只证明拟议320行为冗余，不能说全局最优差距闭合。
