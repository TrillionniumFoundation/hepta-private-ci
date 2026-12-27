# Population tail-v2：冻结前独立静态审阅

## 结论与方法

已完整阅读六件不可变候选，独立核对 core diff、MP oracle、协议、I/O helper 和控制器。未发现阻止冻结的实质问题。五个 Python 文件仅进行 AST 与内存编译；0 目标源码导入、0 科学调用、0 历史面板重放、0 源码修改、0 Git ref 更新。

这是静态审阅，不是科学运行通过证据。SOURCE_FREEZE 与 EXECUTION_FREEZE 发布时应绑定下列确切身份。

| 文件 | 字节 | SHA256 | Git blob |
|---|---:|---|---|
| population_flow.py | 10630 | `78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d` | `56f451b274fe24877971537101202d7e4b0340a9` |
| population_flow_v1_frozen.py | 9640 | `4f31026e7e10cb112b900cc2115d46ad8307aec4cce5dfcb790fb566f0591841` | `044bbf29337c62d9ca82991ac795de29b74fec99` |
| qualification_io_frozen.py | 25708 | `4c71aec1b5a1022886e2f27ea6b90e59439756d8a339e0c8855cc5adb6e63bf4` | `7bdbed3c6cb205c489836bf53494bbff7a9f3b44` |
| qualify_population_tail.py | 10050 | `028a4c01ed58be433bd2e5072c937b76ec094aa78fc70551cfbd5aaeb2123b14` | `b0f1e656a2ccc470ca8787cd6cad5b47444fc28c` |
| protocol.json | 2670 | `4d6c77b65467ace9c26df1af75967c787d8ed2db1c9997146b8075ec09b57443` | `281a836137addea76db6e7e52ae6fd2a1eec699e` |
| run_once.py | 4953 | `ba40cac5352f7b5283f43d88a559dd8cf0864a3d2851ba733088752ba52300d9` | `a07902a5430d5ab261fcf5ef46b722a59fd0466c` |

## 数值修订

core 只改变 checked、coefficients 和说明/诊断字段。_finite、_vector、features、generator、step、forward、reverse 的函数原文与父核相同。

新导数计算使用
\[
\log\ell'(z)=-|z|-2\log(1+e^{-|z|}),
\quad
\log d_I=\log(\mathrm{width})-\log h+\log\ell'(z).
\]
两个通道再在指数化前分别加入 log C、log P，恢复 Call 的负号。因此即使未缩放的输入导数最后舍入为 0，可表示的放大权重导数仍能保留。它不通过 1−sigmoid 消去正尾信号，也不先把极小 slope 转成浮点 0 再乘大 C。

width=0 和 feature=0 分支避开 log(0)，给出零导数。C/P 先检查维度、有限性和非负性。最终不可表示的无穷导数仍由 _finite 明确拒绝，没有静默 clipping。

checked 对实际 D=variance/2 再检查 D>0；σ=2^−537 的固定控制针对“variance 非零而 D 已舍入为 0”的原缺口。它不是对所有次正规参数组合的完整数值证明。

## 参考与固定面板

七个新系数点为 0、±40、±1000、745 和零 width；另有一次零 D 拒绝。全部点使用原生保存的 C/P，MP 以 mp.mpf(float(value)) 提升实际 binary64 输入，未重解释短十进制字符串。

MP oracle 使用 exp(z)/(1+exp(z))²，不用 1−sigmoid；其任意指数范围能够处理 ±1000。所有缩放在 MP120 中完成，之后才转换为 binary64；120 位字符串也在同一 workdps 范围内生成。这里资格化的是固定已保存 features 下的 rates/导数，不是重新证明 feature 生成本身的高精度。

最小次正规绝对容差被明确冻结。真实参考低于半个最小次正规时，最后舍入为 0 可以合法；同时 +745 设有“新 input derivative 非零、父核为零”的明确门。放大的 Call 导数分别保留旧核缺陷与新结果，不掩盖不利结果。

## 完整性、计数与控制器

独立手算调用数：new_checked=8、parent_checked=8、new_features=7、new_coefficients=7、parent_coefficients=7、mp_reference=7。若所有预设调用顺利走完，静态手算检查数为 114；这是执行前预期，不能当作已通过数量。

每次旧/新调用成功后立即保存；MP 输入先于参考求值保存，MP 失败成本在 finally 记账。case 失败和 DomainError 拒绝均保留，少做调用会导致计数门失败。加载旧 helper 只获得 Records 类；其旧科学 driver 不被调用，原 185 门面板不重放。

MP 数值运算与字符串格式化共同计入 scientific_calls；实际写盘另记 I/O。内部计时之前的模块启动由外层 controller wall 覆盖。控制器采用 create-only 目录、源与执行合同哈希、一次子进程、1 GiB 地址空间、60 秒 CPU、120 秒 wall、无重试，以及原始 stdout/stderr/退出码。线程记录是环境请求，没有冒称实际原生线程数已经验证。

## 适用边界

本次只覆盖七个系数点和一个 D 下溢拒绝，不新增轨迹、训练或性能基准。解析导数属于所定义的实数离散模型，不是 binary64 量化程序的处处经典导数。中等范围旧轨迹资格与此次尾部资格也不能合并成全浮点域保证。
