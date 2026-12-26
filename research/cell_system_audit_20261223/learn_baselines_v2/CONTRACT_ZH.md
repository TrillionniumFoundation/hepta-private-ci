# 真实反向 AD 与 BVLS 基线源码草稿 V1

本片提供两个数值更新出口及依赖准入接口。当前只有源码、官方wheel、已装包文件身份和人工资格计划；没有导入执行NumPy/SciPy/Autograd，没有运行数值资格，没有读取HAR、训练、调用Reader/HIA或采用参数。科学harness和新的执行GO仍是前置条件。

## 固定更新含义

沿用 learn_r1_design_v1 的 ARM_CONTRACTS_V1 与 DESIGN_FREEZE_V2（SHA256 54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd）。只有25个value/local/bias可塑参数；Q/K固定，phi是固定整数attention W定义的连续有理数特征。目标是半平方损失加lambda/2到本代固定adopted parent的距离，lambda=1/1024；两方法输出同一Q24 box。

reverse_mode.py实际调用HIPS Autograd的autograd.grad，图内用autograd.numpy的dot/mean/sum；没有用手写解析梯度替代AD。每batch16先把exact Fraction phi一次明确转binary64，对连续仿射目标反传，eta=1/2；每步将实际binary64更新值精确变成Fraction，再nearest-even到Q24并clip。外层仍必须先完成16个原Reader forward；传入整数分数保留，不把连续图结果冒称实际Reader预测。固定affine head的AD不能称完整网络BPTT。

box_lsq.py实际调用SciPy1.16.3的lsq_linear，固定dense float64、method=bvls、lsq_solver=exact、tol=1e-10、max_iter=500。N=256，数据块除16，正则块I/32，response为y/16和parent/32，均不需近似平方根。只产生一个最终候选，不补训练Reader调用；V/E仍须R1→普通Reader→实际Cell。

代码用独立标量math.fsum重算g=Phi^T(Phi*x-y)/256+lambda*(x-parent)，再检查G=x-clamp(x-g)。原x最大primal违规允许1e-12，G无穷范数≤1e-8；全部solver原始数值必须finite。先核原x，之后才唯一Q24投影，不能先clip再检查。失败返回FAILED_NO_CANDIDATE并保留bounded原字段，不换方法、不加迭代。

已只读SciPy的lsq_linear.py与bvls.py：max_iter=500是API参数，BVLS初始化迭代另计，nit可包含最多25次初始化。保留实际nit，不能把max_iter误报为全部内部线性代数调用≤500。本方法是数值连续优化，不是严格全局最优证书或离散真实Reader的全局oracle。

## 官方原件与已装包

官方release JSON：https://pypi.org/pypi/autograd/1.9.1/json

唯一wheel：https://files.pythonhosted.org/packages/6e/ce/8c98e6604bb1ec9d03c8493c328185b69bb7533fe08f3640f0f3641bd9d1/autograd-1.9.1-py3-none-any.whl

wheel54387 B，SHA256 b788bae3fa010cbffb4cfb7b8ba2a3f0daa6072a8506da6164c779fe9cf3e05a；41成员全检查，原MIT license保留。METADATA声明Python>=3.10、Python3.14分类与numpy<3。已读grad/core源码支持reverse mode的接口解释；metadata不等于环境执行资格。

ROG Python3.14.4，NumPy2.3.5、SciPy1.16.3。完整包文件清单包含现有bytecode。首次locker拒绝NumPy目录symlink，失败原件保留。V2仅跟随实际观察的4个精确link/target，目标树内容全部入清单：_core/include、_core/lib、f2py/src、random/lib，目标均在/usr/lib/x86_64-linux-gnu/python3-numpy/numpy下。没有全局忽略或全盘搜索。

## 执行与成本边界

DEPENDENCY_LOCK.json绑定原Python、两个完整文件清单与官方wheel。dependency_guard.activate只供已审隔离Python -I -B新进程使用；在fixed_schedule或任意第三方import前检查完整成员集合/字节和6个one-thread环境键。wheel只加入这个进程sys.path，不全局安装；实际模块路径与Autograd grad入口再次核对。

包外OS/BLAS动态库尚未因数值执行观察，不能冒称系统transitive ELF已经全部预冻结。首次另获授权的人工资格需保存实际/proc/self/maps加载对象及SHA，结束复核已有对象并记录新增对象；实际身份应在HAR科学执行前固定。BLAS/LAPACK/C扩展工作不计为HIA f0次数，但全部wall/CPU/RSS计入。依赖检查、转换、序列化亦属总成本，不因局部细项计时而消失。

QUALIFICATION_PLAN.json固定34个命名案例：8次实际Autograd grad、5次实际BVLS、9个纯数值接纳门案例、12个输入拒绝。人工score由字面Fraction夹具生成，不伪称实际Reader。AD与独立Fraction导数比较；BVLS保留原返回并独立重算原binary64 x/Phi的Fraction KKT，再核唯一投影。这只核软件算术和拒绝路径，不宣称任务训练收益。

本稿没有可执行qualification runner；实际案例源、独立oracle、原件写入与固定命令需要单独实现、冻结和root审查。首次异常保留后再修改，不挑案例、不重试到绿。已完成的15项HAR基础资格不在这里重跑或重复计数。

## 与A1和R1的关系

A1有两个实际构建的HIA库，但两次Reader构建均被取消；106 f0/52 Reader资格未执行。本片不绕过此前置，不重启Reader构建。

父代理已报告R1真实发布555b6055d7ff17abf1e503821dd95f9839213511/tree ca426884ddc476d3f5e091b69c0751b9f1121537。后续科学harness应显式绑定该已审R1或另经审查的兼容版本。本A1数值资格仍固定79744739890e7f8c48455d95602b6e18e09a2fe1，没有默默换head。

数据准入、七臂固定调度、真实参数publication/CURRENT/next-use、独立E和完整成本仍需科学harness完成。连续两代参数变化本身不构成improver自我改进或RSI证据。此草稿全部package数值调用、任务数据、训练、Reader、HIA f0均为0。
