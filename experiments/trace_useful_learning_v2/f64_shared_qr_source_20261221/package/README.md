# P15 共享 f64 QR：已冻结源码，等待一次执行资格

本目录交付可运行的独立Rust标准库求解源、独立Python精确验真器和原输入字节闭包。当前没有调用Rust编译器、QR求解器、checker数值路径、模型或训练。原exact、native226和BP结果只作有身份的参考。

## 已准备的具体实现

- 将同一2560×23设计的21个非gain列做一次列主元QR，同步投影目标和两个gain，复用三个RHS；四面在两gain尾空间求解。
- 固定二次幂缩放、逐位反缩放检查、确定性主元和秩拒绝规则；无jitter、伪逆、gain裁剪或oracle回退。
- 保存全部16个实际f64向量，再用原整数矩逐面精确重算SSE、rho、同面二次型差、gain合法性、选面和U<L。
- 普通f64不预设逐字等于原有理oracle的舍入结果；CE不能从SSE自动推出。
- create-only、真实操作前缀、全部文件收集及输入后检；结构失败时不把预期计数填成已完成。

## 阅读顺序

1. [PROTOCOL_F64_SHARED_QR_V1.md](PROTOCOL_F64_SHARED_QR_V1.md)：目标、坐标推导、固定容差、失败与CE边界。
2. [source-v1/f64_shared_qr_v1.rs](source-v1/f64_shared_qr_v1.rs)：23051字节core-v2原字。
3. [source-v1/check_f64_shared_qr_v1.py](source-v1/check_f64_shared_qr_v1.py)：仅原矩求值、无求解。
4. [INPUT_CLOSURE.json](INPUT_CLOSURE.json)：原67参考文件及四个行输入。
5. [COST_SCOPE_20261221_ZH.md](COST_SCOPE_20261221_ZH.md)：原保存CPU/wall和不同工作范围。
6. [EXECUTION_PLAN_V1.json](EXECUTION_PLAN_V1.json)：拟议1CPU/512MiB有界事件；未获得本次执行资格。
7. [PACKAGE_MANIFEST.json](PACKAGE_MANIFEST.json)：本完整候选每个文件的原字身份。
8. history/与preparation/：原core-v1、floor修订、字节准备与静态AST检查原记录。

原online8行Woodbury在这一次固定数据上慢于cached-moment full factor，不能只报告相对8次single的改善。当前QR从行输入工作，与缓存moments分解的输入成本不同。新精确验证的全部成本必须包含在资格总计。

这不是在线owner接线、外部agent轨迹模仿、未曝光确认集或同质量训练加速的完成证明。实际资源、工具链、ELF/runtime和runner要另行冻结并由root核准；若数值失败，保留原件，不按结果调参或重试。原数据和目标的标签/梯度来源已在协议显式说明。
