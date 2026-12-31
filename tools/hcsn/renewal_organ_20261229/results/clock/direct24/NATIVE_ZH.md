# HIA 原生状态更新与三个读出头

[生成器](r2_hia.py) 从已交的 direct24.npz 和 cubic.npz 取中心化权重，将冻结原头、线性子体与三次子体的实际常量写进 [HIA 源码](terminal24.hepta)。用 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8) 的直接原生路径编到 x86_64 Linux，生成物 40,536 字节，机器文本 26,386 字节。状态更新、成对相减、读出和阈值在 HIA 中执行，软件实现二进制浮点。编译器完整性由上游 hia_kernel 检查。此范围只覆盖固定二元观测、终点查询和所选权重的运算。

第一遍 [逐位比较](native_comparison.json) 在 3,008 条短、中、长及边界轨迹核对了 406,024 对状态和 9,024 个头输出。与数值参考的状态和分数逐位差异均为零。另做零和符号等边界控制。

第二遍 [完整面板](native_panel.json) 重新生成 [已封存的输入](cubic_results.json)，6 组各 262,144 对。正反轨迹分别从 0.5 冷启动，全部实际执行，共 3,145,728 条、254,803,968 拍含查询，四路累计 1,019,215,872 对状态更新。三种判定逐组的正确位流摘要和总数都与向量化参考一致，镜像分数反对称无偏离。此遍没有与参考逐个比较全部中间浮点位。记录 logits 位流摘要便于重跑比对。镜像有确定依赖，统计单元仍为一对。CPU 进程约 374 秒。

## 复现

按 [依赖说明](DIRECT24_PLAN_ZH.md) 放置 r2_model.py 和 r2_tasks.py。在另一目录准备 Hepta 固定提交根，包含 hepta 包的源文件和 HIA 定义。若用精简检出，将 docs 下四个 ABI 文件原样复制进 hepta/_data/docs，Git 对象如下。

- HIA_CORE_LOWERING_ABI.json  c44d5f4b25c81455aff0b4af1a9790a61b526be5
- HIA_CORE_EMITTER_ABI.json  0b7e457dce794039351a5cb96a47c3bea0f42004
- HIA_BYTE_WRAPPER_ABI.json  f7fc56ef15b09ff456e6869548bbfbca75fe52d5
- HIA_MACHINE_OBJECT_ABI.json  e08d0fbb89fde64832bf1f95152cf0434589d3e6

在本目录且上游 tools 与上级可导入的环境中运行以下 Python。C 编译器使用 /usr/bin/cc。[驱动](r2_driver.c) 只控制循环、镜像和调用传递，不接收标签。标签只在 Python 侧核分。

~~~python
from pathlib import Path
from r2_hia import compile_native
from r2_native_test import verify
from r2_full_native import run
import os
d=Path("fresh_native")
d.mkdir()
abi,fields,receipt=compile_native(Path(os.environ["HEPTA_ROOT"]),Path("."),Path("."),d)
assert (d/"terminal24.hepta").read_bytes()==Path("terminal24.hepta").read_bytes()
verify(abi,fields,receipt,d)
run(d,abi,fields,receipt,Path("cubic_results.json"),False)
~~~

原生实现等价不增加任务泛化证据。大规模稠密主干、样本产生、编译器和评测器仍使用其他宿主代码。没有启动训练或设备控制。
