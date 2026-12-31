# 连续时间生成元：固定首达/reset 原型

理论起点见 [THEORY_ZH.md](THEORY_ZH.md)，数值包围与共享六次首达构造见 [NUMERICS_ZH.md](NUMERICS_ZH.md)，固定12例和预算见 [EXECUTION_PROTOCOL_ZH.md](EXECUTION_PROTOCOL_ZH.md)。

当前状态：三份 Python 源仅做 AST 解析和文件身份检查，模型导入与科学运行均为0；独立审阅及资源包装准入后才可运行一次面板。参考为原 R4 保存的39个值，新参考求值为0。原重心投影失败结果保持不变。

本原型只资格有限 CTMC 的数值运算和既定36个参考点，空间统一误差式(23)仍未闭合。没有声称有限状态精确闭合、移动边界、全网梯度或性能优势。
