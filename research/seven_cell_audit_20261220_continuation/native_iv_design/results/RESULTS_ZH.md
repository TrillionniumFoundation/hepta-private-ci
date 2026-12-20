# IV 位宽与HIA实现设计：已完成的检查

## 结论与限度

对全部原生LS合法ABI输入，IV的矩A/B不到67位、C/E不到75位；det可达2^133，需134位；两个分子的绝对积之和小于2^142；量化比较的最大保守阈值1537det小于2^144。原128位不足，192位足够，后者不是理论最小宽度。

512行合法边界frame实际复算得到D=2^133、NL=-18·2^137：这分别是134位与142位。没有借用当前noise夹具中较小的数值来缩窄证明域。

本次只有数学推导和固定host算术检查，没有新IV native实现、构建或资格；没有新的科学种子、教师目标、原生调用、owner采纳或RSI证据。

## 原生接线的两个实际缺口

原LS只支持scalar64×small的宽累加，IV需要A²、AC等宽×宽乘法。12个u16按列相乘可以用现有HIA checked u64实现：每列小于2^36，输出符号加减沿用已检查的signed borrow规则。量化沿用阈值比较二分，扩到12limbs。

IV的A/B会跨行抵消。9个固定frame之一含512个逐行非零T/Z/U，但全部A=B=0且C非零。原LS的any-informative预检在这里不成立。设计改为HIA局部SSA high/low32两份累加器做完整无写preflight，精确判断A/B是否为零，之后才允许output stores，保留HOLD/拒绝的所有buffer零写语义。

## 已执行的固定检查

4份设计源码先复制到source-v1/source并固定manifest SHA：

`ba2bcc3819e14e62c73cb36b05b96974fa7309438820f9c874a4fd102478997b`。

随后一次host检查完成9个明确列出的合法frame、3074行、84个量化primitive比例探针。逐行signed64界、preflight高低32位等价、独立物理Fraction尺度/符号、192位Comba结果、带符号limb加减/canonical zero、部署盒内half-up二分均通过。固定frame包含最大宽度见证、轴/驱动反射、零time/drive、跨行抵消、很小det和空frame。完整frame原始22字节行文件均保留。

这只是有限检查对全域解析证明的补充，不是所有limb路径的穷尽证明；比例primitive不是新的ABI观察或新独立科学样本。实际最大Comba列值只是这些稀疏边界矩的观测，不能冒充算术上界；2^36上界来自归纳推导和独立最坏列carry探针。

结果 `host-boundaries-v1/RESULT.json` SHA：

`11f5f74d2d4daaa8dfbb270838160475879e2fdc89b3d35f8faf4dfd0b8f4ddd`。

父执行总wall 794699862ns，子user CPU 0.575361秒、system CPU 0.118324秒；checker自身计wall 441343758ns、CPU391035868ns。0次新native、0个正式seed。全部stdout/stderr、argv、退出码与源pin保留在host-boundaries-launch-v1；源码结束时逐字节不变。

对复用依据还核了固定旧manifest9434…12ac，当前generate_source/emitter_ops/limb_emitter/native_runtime逐SHA相同；底层Function emitter仍为1cab72…1c189。已有native资格只支持这些已执行指令/旧profile的来源陈述，不能替代未来新IV编译/转录。

## 下一可实施切片

新建独立生成器及240字节ABI runtime，分开实现无写preflight、12-limb宽乘signed累加、f0矩fold/量化。每个逻辑模块保持可审规模。源发布冻结后才做真实B3编译；独立保存新库pin、完整buffer/canary以及Fraction参考。原noise研究、旧128位LS、BE和LEARN冻结方法均保持原样。原生候选接入owner时使用新的method identity，必须继续独立EVAL，不继承旧资格。
