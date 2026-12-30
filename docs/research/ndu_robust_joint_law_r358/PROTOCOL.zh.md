# R358 固定 gap 核验协议（SOURCE_ONLY）

## 目标与计数

验证固定 affine 场景 / 共同概率集合 / 凸非负费用下的独立 gap 核；不运行生成器、训练或提案优化。所有输入是本包预先写定的规范有理数，不是经验 law。

固定顺序：

1. 八个有效案例：SINGULAR_ZERO_GAP、SINGULAR_OFFCENTER、BETA_ZERO、CONSTANT_13X4、BOX_13X4、INTERIOR_T0、INTERIOR_T_HALF、INTERIOR_T1。
2. 一个解析辅助项 ANALYTIC_INTERIOR：只包围 \(\sqrt{13}\)、验证代数二次方程的两个有理系数为零、验证严格内部和严格低于顶点，并核三个 gap 区间包住该解析最小值。
3. 六个拒绝案例：P_MASS、P_NEGATIVE、EMPTY_BOX、W_MASS、NEGATIVE_BETA、UNSUPPORTED_COUPLED_P。

预声明 8 次区间求值、8 次概率线性 oracle、8 次 simplex 权重 oracle、8 次精确矩审核、9 次平方根（8 风险半径 + 1 根式）。拒绝项只调用 ingress，不调用区间求值。0 implicit-H inverse、0 optimizer、0 model、0 PRNG、0 FD、0 BP。全部案例必须保留；任何非预期错误停止剩余菜单。

## 科学定义

输入 \(Q_{ij},p_i,w_j,\delta,\beta,c_0,l_j,\kappa\) 为精确有理数。支持 \(1\le n\le13,1\le d\le4\)，\(Q_{ij}\in[-1,0]\)，\(p,w\) 为非负且精确质量一的向量；\(\delta>0,\beta\ge0\)。费用固定
\[
c(w)=c_0+l^\top w+\kappa\|w\|^2/2,\quad c_0,l,\kappa\ge0.
\]
控制域仅为完整 simplex；概率域仅为规范 box-simplex 或指定两端点线段。一般线性耦合 P、额外 W 约束、非仿射输出均明确不支持，不静默降成当前域。

计算顺序为 \(y=Qw\)，\(\mu=p^\top y,\nu=p^\top y^2\)，原始方差区间 \(\nu-\mu^2\)，再与非负半轴相交。相交的依据是已独立精确验证的概率可行性；若上端已经为负则按空区间失败，不能强制改成零。随后计算 \(r=\sqrt{1+\mathrm{Var}/\delta}\) 及 F、a、d。全部完整 covariance 项都保存，并用精确有理 Gram 恒等式核对，未删除跨模态项。

没有把 interval p 看成一个新未归一化 law：真实输入 p 是精确有理点，P160 输入区间只负责包围该点。所有公式计算的是同一个真实点，区间依赖只可能放宽界。

## 独立线性 oracle 与区间方向

概率 box oracle 对明确的 d 下端系数排序。输出完整可行 primal、排序、阈值及
\[
\tau+\sum_i\min((d_i-\tau)\ell_i,(d_i-\tau)u_i)
\]
对偶下界；以精确有理数要求 primal=dual。线段 oracle 只对线性目标比较两个端点，不据此枚举非线性最坏风险。

权重 oracle 取 a 上端系数的最大 simplex 顶点。保存原 L8 score 包围和两个非负 gap 上界。对 regret 同时记录原含 F 宽度式和同一真实目标相消后的 gap 和；后者必须不大于前者。该加强不改变原稿或旧实验。

固定 STOP 展示使用 \(\lambda=0,\rho=1,g=-1\)。只做精确有理 positive-part / division，不求一般超越 H 的逆。它没有多步统一误差、统计覆盖或 actor 采用结论。

## 数值与资源

enclosure/arithmetic.py 和 __init__.py 原字复用父 fd6dcbd9b584c1f7e4a907886d7ca67a60dcab8e。P160 / SCALE、2M Work 调用帽、4096 bit 帽均不改。

新有理层将加减交叉乘积、乘除分子分母和比较交叉乘积显式交给同一 Work 检查，随后只用 Fraction 约分；没有用未记录的 float 运算或 libm sqrt。Fraction 的 gcd 内部步骤不冒充逐机器指令计费；Work 是明确的逻辑调用/整数范围预算。P160 平方根另保存并验证下端平方 floor、上端平方 ceil 关系。9 个 sqrt 的真实调用数必须与菜单相等。

科学 Work deadline 为 60 秒。建议外层 H120 秒 / CPU100 / 512 MiB / nice15；owner 自降 AS≤512 MiB、CPU soft80/hard90，100秒墙钟信号触发异常，最终外层120秒仍是强制边界。源码不承诺被 SIGKILL 后可以继续落盘。没有预算自动加大或重试。

每个输入/源文件≤128 KiB；解释器实际文件≤32 MiB；共享读取（前后源、解释器和输出 readback）≤80 MiB。每个输出≤4 MiB，全部输出≤8 MiB，成功路径32件。达到上限即失败，不拆文件绕帽。

## 启动与身份

执行前需要 Root 将本包七个 frozen 文件及 FROZEN.json 部署到全新私有 root。argv 带精确 FROZEN SHA；输出目录必须尚不存在。入口要求 -I -S -B 和 Python≥3.12，先核全部源/fixtures，再 import 三个新科学模块与父 arithmetic。源、fixture、freeze 和真实解释器在首末均完整读取，比较九字段 metadata、字节数与 SHA。

只记录实际解释器，不冒用历史解释器 pin；完整动态 Python/stdlib/native-library closure 明确为 false。当前作者只完成一个本地 AST-only 检查：Python3.12.16 解析六个 Python 文件，0 candidate imports / 0 scientific calls。这不是实际 executor 或菜单资格。

EXECUTION_BINDING_TEMPLATE.json 的 host/executable 为 null，必须由 Root 按当时真实资源填入；科学源和 FROZEN SHA 不因此改变。不得把模板当成已派发请求，不以旧 runtime readiness 替代当前绑定。

## 首错、前缀与输出

每项科学计算之前先 create-only 写 intent；计算返回即写 returned 原件，再做固定断言。当前 active、已返回 row 和 Work 也保留在最终 RESULT。已完成的逐项文件从不覆盖。

输入、计算、MemoryError、SystemExit、信号、输出失败统一保留最初异常对象与原 traceback。后续 close/write/readback 错误单列；记录 later error 自身失败只置不完整标记，不替换首因、不阻止独立 close。close 未返回不能标 complete；不对同 fd 重复 close。短写循环直到完整，zero write 为错误。

RESULT 在 source/runtime 后核后 create-only 写入；OWNER 再保存 RESULT pin 和所有此前输出收据。OWNER 自己的 write/readback 不可能包含在其自身预先序列化 snapshot 中，该边界明确标记，最终 stdout 保存 OWNER 的实际完整 pin。外层 H 的终态、stderr 和双流也必须保留。若文件系统或进程强制结束阻止这些步骤，仅保留真实前缀，不能补造成功回执。

COLLECTION_PLAN.json 显式列出所有32件成功输出，包括 RESULT 和 OWNER；不再仅声明一个先生成的 archive 而遗漏之后的 companion。失败时按原身份回收实际存在前缀，并保留缺件观察；不重跑科学以取得遗失文件。

## 状态

数学同行核验已完成；代码仅完成作者全文检查、文本/pin检查和 AST parse。没有执行任何 fixtures、线性 oracle、P160 interval、sqrt、隐式 root 或 H。真实通过只由 Root 未来唯一有界执行的完整原始结果确定。
