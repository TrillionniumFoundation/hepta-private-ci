# R372：两类 reset 算子的固定菜单实际结果

## 外部有限强度 nonlocal 算子

516 个检查全部通过：36 次有限步长风险求解、9 个闭式 Hamiltonian 案例、8 个合同拒绝。
有限步长求解共 1,948 次二分、72 次整数区间 sqrt；闭式 Hamiltonian 使用 6 次 sqrt、0 二分。
二者求解不同对象，不能把次数直接当作同任务加速比。

固定 λ=7/16、d=4、β=1、δ=4^(-k)，k=1,…,12：
z=0 的约束算子缩放值从 0.2867174964822413 到 0.25000000760580127，解析极限 1/4；
z=3/4 从 0.12612658678469832 到 0.06250001390775071，解析极限 1/16。
有限区间误差界由原定理给出，菜单作具体核对。
未约束原式给出负的最优 jump 权重，因此不能用作这些案例的概率 law。

科学执行约 0.140709 秒，外层约 0.511566 秒，退出码 0、stderr 空、源身份不变。
此前磁盘预检在 child dispatch 前拒绝，原记录保留；科学菜单实际只运行一次。

## 首达／重置的有限格接口

新的独立菜单共 36 cases、124 predicates、24 full-state-law comparisons，全部通过。
直接逐 tick 正核与反射／ballot first-hit renewal 的完整状态 law 相同。
保留首达时刻、age、reset quota、remaining ticks、terminal priority；
包含 4 个边界案例、2 个精确有理 NDU 接合例和 6 个非法合同拒绝。

科学执行约 0.0129644 秒，外层约 0.297837 秒，退出码 0、stderr 空、源身份不变。
这是本菜单唯一一次科学执行；0 风险根、0 sqrt/exp、0 native/model/provider。
源的 SOURCE_ONLY 表示冻结当时状态，实际执行状态以本次回执为准。

## 两个对象的关系

有限 λδ 跳跃与连续路径 first-passage 不能互换：离 guard 为 O(sqrt(δ)) 时，
首达概率一般为常数量级。新的 first-passage 理论单独构造 stopped BSDE 和有限预算递归。
有限格菜单检验一个明确的离散实现，生产 HCSN 的 400 维过程尚需独立接合。

即时 reset 使用零时间的 −K+continuation；剩余物理时间、预算和随机费用继续保留。
完整控制上确界、生产 HCSN 接合、连续正核误差及真实多模态质量仍需后续工作。

## 原件身份

nonlocal RESULT：250095 bytes，SHA256 cfa090ba691b291f440d9ea750df3a3d2717a0fc0aa6e29755698d87226edc0d。
first-passage RESULT：142458 bytes，SHA256 4dfa2e3596e9d4c8d34e823d3478cd47150acf5676a56a0e1bbb31979042ef53。
first-passage owner：5335 bytes，SHA256 bef8541c703d77297d34c1a6001228b8d23faa04f6e6dc730230fbee52913bef。

两个 *_actual.json 是原文件的无损容器，含全部结果、外层程序、stdout/stderr、
预检和 source before/after。restore_archive.py 只恢复文件并校验身份，不执行科学程序。
