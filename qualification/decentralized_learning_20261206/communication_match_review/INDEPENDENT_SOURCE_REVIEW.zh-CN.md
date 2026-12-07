# Communication-match 冻结源码独立复核

复核对象为 source freeze `89266015a2a99bfd76ed90f2460b6abf0d71d344` 的 `run_study.py`、`PROTOCOL.md`、`PARENT.json`，以及已验证的父 engine。复核发生在本轮fit完成后、fresh运行前；不能将其描述为fit前的独立预审。没有改动任何冻结文件，没有执行模型或读取本轮fresh。

静态审查未发现阻断所述实验语义的问题。以下设计关系匹配：

- 6个baseline和288个父候选全部复用，逐stride 1/2/4/8校准，共1176个head、2352个FP32 forward、225792个开发episode。没有根据父选择丢掉未入选候选。
- parent archive、fit/source/receipt和候选closure被固定；物理loader在import前核对7个上游文件。当前实际import的是父engine和UPSTREAM，父fit元信息由另行pin绑定。
- cached hidden参数保持原FP32值。normalizer来自同模板父baseline，并逐字节核对所有候选相同。FP32设计矩阵完成后才cast64进行原ridge，最后head cast32部署，符合协议。
- baseline先按当前stride校准。每个方法从这个baseline开始，按原索引扫描16候选，B阈值为当前baseline+0.005，combined MSE只在严格更小时更新。轮换改变方法执行顺序，不改变候选索引顺序。
- FIT保存6×4×4=96个选择。baseline选择index=-1，候选回退到baseline时沿用相应stride的artifact与head。fresh五个arm的映射正确：一个stride1 baseline head对照、一个当前stride baseline head、三组当前stride所选head。
- fresh使用独立197xxx/207xxx seeds，包含240份结果；开始前核对独立发布的fit commit格式与指定manifest hash、全部文件身份及源码身份。远端发布本身仍需编排器独立验证，脚本未将一个40字节字符串冒充远端认证。
- fresh禁止head fit；main结束禁止BP/FP64 physical forward。计数和完整/失败状态保留。成功后的CANDIDATES seal包括EXECUTION回执，所有输出目录与NPZ文件均create-only。
- 程序保存FP32 features/design/prediction及FP64 solved predictions/head，足以对1176个保存解做stationarity和选择复算，不需要重新拟合。

数值审计应额外检查stride1的294个头与第二轮deployment-matched calibration对应保存头的一致性。这是相同数据、参数、normalizer、ridge与算术路径的跨实验控制，不新增forward或拟合。

协议中的范围限制正确：这是本地固定hold stride模拟，不包含真实WAN时延、丢包、抖动、异步wallclock、原生worker身份或adoption路径。概率状态只保留门槛摘要，独立存储复算无法据此重演完整物理trajectory。旧BP候选生成成本不能因本轮只做SVD而被清零。六模板是跨初始化的复制单位，1024个episode不能当作1024个独立模型。

本文只作源码/协议语义复核；1176个头、96次选择、完整hash和实际计数的独立数值检查将在已发布fit身份下另行保存。未把静态审查等同数值或生产合格。
