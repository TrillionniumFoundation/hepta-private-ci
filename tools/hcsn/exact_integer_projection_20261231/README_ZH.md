# 独立 HIA 精确状态查询投影

`NativeProjection.project(payload, output=None, request_key=None)` 接收只读 EIS1 精确整数状态，并返回 `(code, EIP1_bytes, native_receipt)`。这是查询投影接口，不推进 cursor，不更新质量或模型，也不调用 Python 数值 fallback。`parse_output` 返回 K、L、cursor、Q30 向量，校验成功输出的零 scratch 与质量范围。

ABI 和数学界见 `MATHEMATICS_ZH.md`。执行源码由 `build.py` 生成完整 `exact_project_q30.hepta`。直接 Python 大整数除法只用于独立 oracle；实际调用经 `NativeProgram` 的 owned native slot 执行。此阶段没有改动已冻结的 `exact_integer_cell_20261231`。

## Run01 实际资格

冻结协议 SHA256：`2bc759fe5b12e8d5e3276515845c8798d07e5936fc430b1c4d5afc4c92a7b313`。

运行时：`9b5e5020758e923593d93da9ebc2082b77ad4e18e7bd42c0b8340318def2c6bf`。

HIA 源码：19,843 B，SHA256 `1f4d763467f8e97b305b44b210278975e2427124ee8b6db2e8f8e139db15d048`。

实际 native image：38,424 B，SHA256 `8764ffadc2b94692f05388c5c643e38aba79b66137550d9c7e1ad43eb3dd595c`。

资格包含40次 owned 调用：28项边界（其中18项定义拒绝）、10个此前实际 HIA 递推产生的状态、1个明确标注的闭式长状态，以及1次独立冷进程调用。两项边界使用 K64、L1023 的最大输入 extent。逐字节、逐项 floor 不等式、归一化 L1 误差界及只读输入检查全部通过；6项机械测试通过。冷进程的 image 与源码身份一致，两次 owner 均完整关闭。总资格壁钟72.736秒，是整个资格流程耗时，不是原生性能基准。

独立代理完成了源码与数学边界的只读审阅，记录在 `research/exact_projection_independent_review_20261231`。审阅不替代这40次新 image 的执行资格。

本次为0梯度步骤、0优化器步骤、0新科学任务样本、0生产模型采纳。旧递推与旧NDU调用数没有计入本次。剩余接口工作是把此投影接入新 typed NDU 绑定，保留精确质量为唯一递推状态、完整模型身份及动作误差界；本模块自身尚未完成该接线。
