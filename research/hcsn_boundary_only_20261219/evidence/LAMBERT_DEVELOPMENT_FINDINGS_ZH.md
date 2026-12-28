# Lambert 收益中心坐标公式：一次固定网格的开发核对

这是既有正 gap Lambert 解在收益中心 c 坐标中的重写及数值域检查，不是新的 QVI 解、性能实验或资格训练。未修改既有生产 API 或研究报告。原本地 executor 写入失败时尚未执行；随后仅在已授权的 rog CPU 运行一次，实际 provider 为 `hepta_runtime_rog_cpu`，再将原始结果收回本目录。本地没有重跑。

## 固定来源与网格

参考 commit 为 `7f66e0db9cf5db54ad6c2e953accc991457afb2b`。四份参考原文均从该不可变 Git commit 恢复，SHA256 与中断前记录一致；脚本、网格、协议及参考源码在运行前全部冻结。

120 个物理点 = 10 个 epsilon × 12 个情形。epsilon 从 1e-8 至 1e-2 各十倍点，并含 0.1、0.5、0.9；情形包含接缝、相邻浮点、两 regime、微小 margin 和 dimensionless margin 达 1e12 的极端情形。直接式使用参考几何的实际 epsilon，未改变现有 MINIMUM 门。本次实际 epsilon 均未低于该门。

运行环境为 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、mpmath 1.3.0。SciPy 调用固定 `lambertw(argument, k=0, tol=1e-12)`。三组 80 位同公式 oracle 分别使用原物理 float 的精确二进制值、直接式已舍入的几何/c_star、以及送给 SciPy 的同一个已舍入 W 参数。转换使用 `mp.mpf(float)`。没有根求解 fallback。

## 恒等式与分支

令 y=lambda(H-b)>0。由原逆式得到 t=epsilon*y+q*(y+exp(-y)-1)=y+q*exp(-y)-q，故 A=t+q=y+q*exp(-y)。令 w=y-A，则 w*exp(w)=-q*exp(-A)。物理解满足 w=-q*exp(-y) 位于 (-1,0)，因而对应 W0。另一实支 W-1 的 w<=-1 导致 y=log(q/(-w))<=log(q)<0，不能成为 continuation 的正 margin 解。c>=c_star 则使用原仿射分支。

80 位同公式检查全部 120 点成功；将 oracle 边界代回统一逆式，最大绝对残差约 9.7235e-63。84 个物理 positive-gap 点均记录了 W-1，并全部得到不合法的负 margin。这个数值残差支持本次固定网格上的公式核对，不能取代理论证明或全域浮点误差界。

## 原始数值结果

- 直接 SciPy 式：117 个有限实输出、3 个 NaN、0 个非实输出。相对 80 位物理 oracle，108 点在预声明的描述性误差容限 `1e-10 + 1e-12*abs(b_oracle)` 内；其余 12 点包括 3 个 NaN。
- 现有浮点 boundary_map：104 点返回、16 点因 `Positive root failed width or scaled residual validation` 拒绝；已返回点中也有 7 点超出相同 oracle 比较容限。浮点参考本身不是绝对真值。
- 30 点的 exp(-A) 下溢到零，直接式仍保留了这些原值；下溢本身没有被自动判为失败。本次最大的有限绝对误差约 1.2558e-4 出现在约 -6.4456e11 的大边界上，对应相对误差约 1.9482e-16。不能脱离尺度解读这个绝对误差。
- 接缝附近有 6 点的直接式分支标签与高精度物理输入 oracle 不同，反映 c_star/参数舍入；本次预声明网格中没有出现名义 below 点完全舍入成同一 c_star 的情形，不能声称已观察到该类输入完全不可分辨。

| epsilon | 参考拒绝点 | SciPy NaN | 直接式超容限或非有限 | 参考已接受但超容限 |
|---:|---:|---:|---:|---:|
| 1e-08 | 3 | 0 | 6 | 6 |
| 1e-07 | 4 | 1 | 4 | 1 |
| 1e-06 | 4 | 2 | 2 | 0 |
| 1e-05 | 3 | 0 | 0 | 0 |
| 1e-04 | 2 | 0 | 0 | 0 |
| 1e-03 | 0 | 0 | 0 | 0 |
| 1e-02 | 0 | 0 | 0 | 0 |
| 1e-01 | 0 | 0 | 0 | 0 |
| 5e-01 | 0 | 0 | 0 | 0 |
| 9e-01 | 0 | 0 | 0 | 0 |

## 可具体定位的病态

NaN 原始点为 17、27、28。它们送入 SciPy 的参数仍位于主实支合法域，同一参数的 80 位 W0 均为有限实数，因此这些 NaN 不能归因于数学公式无实解。例：点 17 的 epsilon=1e-7、c_star-c=0.03229138720780611，W 参数为 -0.367879439328426，距真正 -1/e 约 1.8430163382e-9；SciPy 返回 NaN，高精度同参数 W0≈-0.9998999050098652，物理 oracle 边界约 0.34993554398274437，参考浮点边界的绝对误差约 1.14e-13。结论只针对记录的版本、参数和 tol，未测试修改容差后的行为。

epsilon=1e-8 时 c_star 约为 1.04e7。点 0 取存储后的 c=c_star，但存储值和高精度物理 c_star 已有约 1.27e-9 差异；直接仿射求值又受到加减消去影响，最终边界误差约 1.64e-9，参考误差约 1.27e-9。这与 Lambert 特殊函数返回 NaN 是不同来源。逐点数据单独保留了 c_star-c、物理/系数 oracle 误差和同参数 W 误差，不能合并成一个未归因的“解析解错误”。

当 epsilon 和 t 都很小时，W 参数距 -1/e 的量级约为 (epsilon^2/2+t)/e；W 的敏感度和 A+W 的消去会放大中间浮点误差。数学上的 C1 边界和闭式表达，并不自动提供一个在整个已测域可靠的直接 binary64 实现。

## 原始证据

[完整原始归档](lambert_boundary_development_rog_v1.tar.gz) 中包含下列执行文件；`../` 指原件目录中的相对位置。[独立算术复核](LAMBERT_DEVELOPMENT_REVIEW.json) 核对全部计数及 14 个归档成员，没有重新调用 QVI 或 Lambert W。

- `../PRE_EXECUTION_FREEZE.json`、`../GRID_PREDECLARED.json`：运行前声明与来源。
- `../check_lambert_boundary.py`：实际执行的完整脚本原件。
- `../point_results.json` 与 `../point_results.jsonl`：120 点全部参数、分支、复数/NaN 标志及三组 oracle。
- `../SUMMARY.json` 与 `../ENVIRONMENT.json`：运行原始摘要和版本。
- `POINT_INDEX.csv`：仅从原始结果提取的逐点审阅索引，没有模型重算。

原始远端归档 SHA256 为 `b48d680961183c78b0ee467e61f60d5a696662f9b7899544461a041bc5f468a8`，403198 bytes。回收时校验全部分块哈希、整包哈希及原 artifact manifest 的 13 个文件。该归档不包含此事后分析目录；原件没有被覆盖。
