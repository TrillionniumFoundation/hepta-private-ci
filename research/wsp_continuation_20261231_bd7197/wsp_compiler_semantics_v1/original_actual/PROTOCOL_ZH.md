# 固定 WSP 编译语义实验 v1

作者原件：ahmedehabb/wsp-compiler 的 90f9f4aa60c087e9e13657a148a26fc40fb9c918；主文 https://arxiv.org/abs/2612.46094v1。三个 MIT 模块和许可逐字保留。只加载明确的原/strict模块，不运行仓库顶层初始化、完整 benchmark、GPT 会话或 Pocket 模型。所有数值输入是公开合成固定量。

## 固定菜单

study_cases.py 是完整病例与 oracle 的执行定义，不使用标签择例或结果反馈。F32/F64 分别执行以下项目：

- CSE：delta=2^-32，ReLU(x)-ReLU(x+delta)，八点面板包括七个近零 dyadic 点和 x=1。保存实数参考与目标 dtype 逐次舍入参考；保留 x=1 的 F32 抵消。
- 小系数：c=2^-42，c*x 的七个 dyadic 点；原 epsilon 过滤与仅精确零过滤比较。
- 分支：原 x>0 与 x>=0，七点面板；margin abs(40*x)>=1/2 的四点为声明的布尔精确域，另外三点保留反例。
- ReLU 正控制：max(x,0) 的七点面板。
- tiny max：max(x,1/4398046511104) 的七点面板，直接覆盖右侧非零常数修复；对称左侧分支只有源码代数依据。
- 门：flag=0/1 与 value=-60,-50,-1,0,1,50,60，共14点。原 M50 在其声明域内匹配；±60 的泄露是 caller 超域。独立编译 M64，深拷贝 M50 后精确改两个 flag 系数及两个 bias；整模型参数须等于参考，随后完整还原并再次前向。
- 拼接：非零最小出边被零 patch 替换、head选中行为零但 S→K 非零、两层隔离尾槽、带恒等补层的隔离尾槽。前两项 guard 拒绝、原拼接器另行保留反例；后两项 guard 接受并调用同一原函数。四例的 base/patch/spliced 都在七个整数输入上求值。第一例 min_norm 与 tail 对应同一槽。

最小五行修订、快照所有权和实数隔离证明见 STRICT_CONTRACT_ZH.md。未修订 LinearExpr、tanh、splice_patch 和一般 Python 语法不获得整体资格。实数函数相加证明不等于全域 F32 位相等，也不保证任意母模型存在可用隔离槽。

## 预定事件与原始记录

成功要求24次编译、48个完整Torch RNG状态观察、24次构造后状态改变、2次深拷贝、28批Torch前向/256行、4个F32加4个F64参数字改动、2次整模型还原、4次原list splice、guard4尝试/2接受/2拒绝、12批NumPy顺序模型求值/84行，以及90条完整JSONL记录。梯度、优化器、训练batch、实际checkpoint模型和生产采用均0。

原 nn.Linear 先随机初始化再被作者代码全部赋值，所以最终参数确定不代表零 RNG。所有state_dict、输入、输出、RNG状态按dtype/形状/原字保存；每条record fsync；异常保留已完成前缀。计数只覆盖声明事件，不能冒充全部算术、加载器IO或所有系统熵。

## 正常执行和资源

正常 HeptaRuntime plan/execute/inspect/collect：qiqian、Colab CPU、public-ml-600s-work1g-art32m-v1，provider请求180s；源内部总墙时120s、CPU60/61s、1 CPU affinity、AS8GiB、RSS成功上限2GiB。单文件8MiB，全work64MiB/128文件；源UTF-8不超过262144B。导出 WSP_COMPILER_SEMANTICS_COMPLETE.zip 与 WSP_COMPILER_SUMMARY.json。没有任务网络、子进程、依赖安装、账户轮换或profile修改。

固定已有正常Colab的Python3.13.18、Torch2.14.1+cpu、NumPy2.4.6，以及解释器和两包的METADATA/RECORD/WHEEL原字；实际数值源码与共享库另做运行前后绑定。不是完整loader/FENV闭包，不假定与ROG原环境位相同。

Root独立审读后写实际review/admission，renderer只打包与AST检查；create-only namespace，一次执行，无自动重试。源和所选runtime执行后必须原字相等。RESULT/manifest/summary的成功字段均须真实外部进程和provider终态共同确认。wall从首monotonic起、CPU从进程启动累计，前缀与重叠成本不相加。准备和传输不是免费，未全面测量的总成本不填造数。

本实验定位特定编译与写集缺陷，不能代替完整作者benchmark、真实checkpoint收益、HIA原生接入或金融价值验证。
