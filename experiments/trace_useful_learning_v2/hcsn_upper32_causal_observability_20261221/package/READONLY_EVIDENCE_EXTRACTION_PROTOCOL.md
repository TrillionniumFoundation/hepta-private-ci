# P15 正混叠组与原始当步输入：只读证据提取范围

本阶段只读已保存的 P15 recovery-v2 输出、其原始 COLLOCATION_ROWS、SAMPLES，以及原 reflected comparison RESULTS.zip 内实际使用的 fit_inputs.bin 与源码。全部四个 Cell（4、5、6、7）均纳入，不按结果筛选。

工作限于：完整读取原分组记录；验证每个 Cell 的成员覆盖 0..2559；枚举全部非单例与正组；按原记录的 example/time/upper 顺序将组成员映射为 position=row//80、time=row%80；读取对应原始 64 字节 X 与目标 drive；比对正组键；从原 fixture 固定偏移读取当步五个 f32 的原字节及其精确 binary64 cast 值。采样编号和标签仅用于核对原记录来源，不作为新增模型输入。

附带对已读取的 32 个 t0 输入元组作原字节相等性检查，列出重复元组的成员与对应原 drive 是否相同。此处不计算新观察域的组内 SSE、不构建新的增广设计、不求解、不开模型或 native forward，也不改变先前 P15 算法或结果。读取当前字段只检验可得性和信息碰撞，不能证明新增线性模型可实现目标。

原 data.rs、network.rs、direct.rs、coordinates.rs、reflected_ops.rs 的身份须与同一原执行 INPUT_MANIFEST 一致。原 encoder 的源码 blob、保存 ENCODING_RECEIPT、原 fit_inputs.bin 与比较 archive 中的 fit_inputs.bin 须逐字一致。仅读 normalize 的 AST/源码；不导入或执行原研究程序。脚本记录全部输入 SHA、实际时间、读取行数、失败；任何断言失败停止，不自动修改范围再跑。

新的消息、调度、初始化或 feature-profile 实验另行冻结协议。本提取不授权或执行它们。
