# P15 saved-design diagnostic — implementation awaiting review

状态：仅实现、静态语法与输入身份准备；**未执行**。固定实验身份为
hepta-p15-saved-collocation-d01ae8c518bc-v1。一次性 launcher 的调用不是本 README 的执行授权。

原理论/协议在 /tmp/hepta-feature-augmentation-theory-d01ae8c518bc-v1，冻结 SHA：
3c4dff0f2f781b960f4119bfa8fc40a2a234aa11b605101f972054eda90f8655。

- [IMPLEMENTATION_NOTES_20261221_ZH.md](IMPLEMENTATION_NOTES_20261221_ZH.md)：与已审协议对应的实现选择、数学边界和全部额外成本。
- [p15_saved_collocation_v1.py](p15_saved_collocation_v1.py)：四 Cell 全部行；bit-exact aliasing、P15、一次 QR/SVD、全部 gain faces、精确记录级比较。
- [run_once_v1.py](run_once_v1.py)：create-only 输出、单 CPU、实际资源上限、日志与终态。
- [OUTPUT_SHAPES.json](OUTPUT_SHAPES.json)：完整数组预算及动态/失败字段。
- [ENVIRONMENT_SNAPSHOT.json](ENVIRONMENT_SNAPSHOT.json)：准备时实际 Python/NumPy/BLAS 身份。
- [STATIC_PREPARATION_RECEIPT.json](STATIC_PREPARATION_RECEIPT.json)：仅解析源码、保存元数据及 hash；没有模型或拟合执行。
- [FREEZE.json](FREEZE.json)：代码/文本/预算和外部原输入/运行时的固定身份。

候选成败、精确充分条件是否满足、可观测混叠是否为正，均保持未知。
当前目录不含新的科学数组或结果；不得将保存设计诊断写成已安装新 Cell、
新任务收益、旧任务保护或普遍 BP 优势。
