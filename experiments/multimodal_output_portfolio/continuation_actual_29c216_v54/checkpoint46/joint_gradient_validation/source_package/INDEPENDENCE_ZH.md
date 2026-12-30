# 两条数学路径与第三条完整保存读取

| 检查 | 生产侧 | 新完整保存侧 | 不能据此声称 |
|---|---|---|---|
| 点方差 | centered sum | raw second moment minus mean squared | 任意不确定区间的两种 extension 逐字相同 |
| 根 | 原 isqrt/Q96 与原 JVP 整数二分 | 保存端点逐条精确平方，零搜索 | 新算了一遍模型/根 |
| seed interval | 原完整 pairwise enclosure | 单独标准库 interval 与相同已证明恒等式 | 共享公式不存在共同理论假设 |
| 反向 | 原 reverse 累加表 | 另建 incoming-edge 列表后逐节点求和 | 自动是实际 W/encoder VJP |
| 独立方向 | 原 raw-moment JVP，不读 q/g | 原根观察＋raw-moment 微分逐字段关系 | 仅区间重叠已证明任意未知梯度 |
| FD | 原十六个新偏移点与四条统一 bound | 完整原图/割线/统一余项的保存算术 | 无余项浮点差或三阶精度 |
| law 及概率导数 | 原 centered-factor 多项式 | 16维可逆中心矩系统 | 仅和为1或导数列和为0足够 |
| 负例 | 八个明确有限字段变换 | 同一已证明关系的拒绝、保存完整替换 | 八个独立训练实验已运行 |
| 生命周期 | 新 desktop producer 实际 | 新 saved 进程全原 normal/ZIP/source/receipt join | 借用 implicit/Colab 历史实际 |

新的八个 `jvr_*.py` 文件都不导入 `jg_*` 或 `jv_producer`。它们不包含 isqrt、sqrt、root bisection、模型、H、target、native、numpy、torch 或 pickle 接口。Fraction 仍使用标准整数/gcd 算术；这不等于零算术。两个角色 sys.path 只分别加入已全字核验的 math_source 或 saved 目录；其他角色模块一旦出现就拒绝。

数学上仍共享同一风险定义、盒内单调性与已审 FD 余项命题。独立实现不可能把条件命题升级为无条件世界模型保证。完整局部关系核可检查本次有限程序的返回；真实信息状态充分性、hard decoder、离散 actor 改变拓扑、动态支持、机器舍入 VJP、h/β trainable owner 均为下一独立合同。

原父 source 中的 `whole_saved_reader_implemented:false` 永远保留为当时事实。本包 SOURCE/MF/README 另声明已经提供完整 reader 源码，所有 actual 仍 null。源码存在、AST 通过、将来 producer 返回、独立 saved 返回、最后 root actual admission 是不同阶段。
