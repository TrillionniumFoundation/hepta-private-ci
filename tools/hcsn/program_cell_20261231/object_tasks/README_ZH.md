# 可直接构权的对象任务细胞

本模块复用 ProgramCell 数值网络和受保护编辑器，组合对象选择、几何读出和异步动作协议。输入是调用者提供的结构化对象与明确 Goal，输出是绑定观察的 Proposal。它是 HCSN 组合干细胞的程序/动作部件，当前没有连续 belief、原始像素语义、语音理解或设备驱动。

## 权重

Model.authored 编译264个整数参数，另有四个初始状态位。几何头含十个F32参数，布局2×5，输入为[x0,x1,y0,y1,1]。现有保护编辑器直接构造该头，常数偏置保持零。十进制分数取最近的严格内部2**-24网格点，使F32互补系数精确和为一；回执记录请求值与存储值。

对象选择另用七个固定整数：六个合取系数和偏置。它们与规范化、关系比较代码构成host选择器，不能把其语义能力归给264个ProgramCell参数。标签采用Unicode规范化后的精确匹配。

## 分化与会话

differentiate_recovery(parent) 复制已有数字数组，仅改四项权重，继承point字节。允许变化的映射只有state=(1,1,0,0)收到no_effect：由终止改成请求新观察。其余143个状态/事件组合的完整Step保持。重复分化为零编辑；已有其它特化仍继承。这是单步映射保持，允许改变的转换会影响后续轨迹。

唯一、可见、可用、位于视窗内的对象才可生成提案；同分候选不任意选择。Session默认至多尝试两次，仅确认无效果才可恢复，效果不确定则停止。Proposal绑定独立session、model、ordinal、Frame、Node和point。执行前调用revalidate。看到新帧后旧提案失效；同版本内容冲突、陈旧时间、跨session反馈被拒绝。可失败计算先完成，再提交状态。物理时间和revision分开保存。

Session没有设备I/O。调用者仍须提供真实观察、后置条件和执行权限。POSTCONDITION_OBSERVED是调用者的事实断言，不是模型自行看屏幕后确认。

## HIA执行范围

hia_integer.py是新增专用实现，不是失踪历史hia_kernel.py/hia_specialized.py的恢复。只消费numeric权重，利用canonical conjunction约束降为整数掩码。guard、first-match、状态更新、输出及trace都在HIA生成的机器代码中运行。

ABI为program_step(u64 state_bitset,u64 event_index)->u64，依次打包state/output/guards/active，限制n+o+2r<=63。编译器固定Hepta dc7c2d68440cc030426054e19665b6f20a85290a，Linux x86-64。cold loader核对权重、生成器、numeric、HIA源和原生库身份。Session显式传入匹配的NativeIntegerCell；错误不会静默回退Python。

几何头和对象选择仍由宿主执行，编译器含Python工具链；此处不代表全模型HIA自举。

## 验证入口

从仓库根运行：

```bash
python -m unittest tools.hcsn.program_cell_20261231.object_tasks.test_object_tasks
python -m unittest tools.hcsn.program_cell_20261231.object_tasks.test_differentiation
python -m tools.hcsn.program_cell_20261231.object_tasks.hia_integer --help
python -m tools.hcsn.program_cell_20261231.object_tasks.hia_integer_qualify --help
python -m tools.hcsn.program_cell_20261231.object_tasks.qualify_sessions --help
```

原生包从本源码、实际权重和固定compiler构建至全新目录。数值对照、协议脚本和真实设备任务分别计数；排列和冷复核不增加独立任务数。开发失败与修复保留在研究回执中。
