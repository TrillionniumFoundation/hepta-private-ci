# R6 依赖预检有限回归（待执行）

本协议只对应新 dependency_preflight.py 的依赖计划与解析器来源门。原 R5 25 例及其真实失败/正常 release 原件保持不变，不重跑 R5。当前只有源码和 AST 检查。

## 固定范围

- 唯一新回归共 **27 例：10 接受、17 拒绝**；接受/拒绝指被测门的决定，27 个预期判断全部相符才算回归通过。
- 22 例是显式合成 distribution metadata 图。环境 marker 固定解释为 Python 3.13.18/Linux；不假称合成表是 Colab 现场安装清单。没有随机数、真实数据、权重、Tensor 或模型。
- 另 5 例为错误完整 parser wheel SHA 拒绝、base/private 版本同一接受、base/private 版本冲突拒绝、已保存表身份接受、表字节改动拒绝。
- metadata 22 例包括：selected FunASR 完整但非 selected global 缺失仍只观测、rapidfuzz 缺失/冲突、six 缺失、pinned base 冲突、传递缺失/版本冲突、active extras 缺失、inactive extra/marker、无效要求、direct URL 拒绝、未声明 extra、Python 不兼容、缺声明、循环终止、名称规范化、多个缺项全部保留、双 extras 上下文、PEP440 release 补零、extras 与基础 extra='' 要求同时生效的阴/阳两例。

## 解析器与执行边界

固定官方 packaging-26.4-py3-none-any.whl：140049B，SHA81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2。该版本与已固定 BASE_RUNTIME 相同。回归仅在新 owned 目录解出这个小包；完整wheel、成员路径/类型、源码前置freeze与该包RECORD全部核对后才导入packaging。错误SHA例必须在任何packaging import前拒绝。

checker在首次candidate import前核所有21源+freeze和自己固定SHA，-I -S -B -X 指定新空pycache；源码首末再核。被测函数只读取合成字典或已保存小metadata，额外真实native/rapidfuzz/Torch调用=0；不安装pip或访问网络。包装器保存真实Popen终态/实际wait和stdout/stderr；新结果目录必须不存在，内部60秒与独立有界外层收尾，首失败保留、不换键盲重跑。

每例保存完整plan/判定；源门、参数、I/O或观察异常不算预声明拒绝例的自动通过。只有指定的错误parser SHA、base/private冲突和保存表字节改动允许对应 ValueError，预期异常之外即失败。最终 RESULT 记录实际27/10/17、真实解释器与来源、原始失败与执行范围。完整科学模型资格仍另在固定唯一R6 provider作业中进行。

## 正式 R6 与本回归不同

正式worker读取新现场安装metadata及全base/private递归active要求，先保存完整表后拒绝缺项；extras逐上下文同时保留基础extra=''。此时未知依赖不会因回归通过被视为已满足。原全部wheel/RECORD、实际加载闭包、四native ABI、四shard SHA、READY/四真实请求、费用/Owner/正常释放门保持。

正式worker新增的三个RapidFuzz确定C++调用是另一个后续门，分别得到0/1/3，原生调用数3且Linear MAC0；它们不在27个纯metadata回归内，也不替代模型或原8216 MAC ABI。
