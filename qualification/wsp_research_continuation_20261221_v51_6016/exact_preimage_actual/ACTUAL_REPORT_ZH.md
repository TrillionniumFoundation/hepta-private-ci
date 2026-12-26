# old33/Q56 精确舍入逆像：一次实际两臂结果

唯一 key `wsp601614-old33-q56-exact-rounding-preimages-20261221-v1` 已退出0。32个预给期望的边界向量全部通过，294个原Q数字→RN64绑定和294次整数F32提升完成；随后独立完成inner403与outer406各319行。没有native、Actor、body、Belief forward、BFS、DP、训练或参数查询。

## 结果与有限范围

两臂均返回原4339字全域：rank `[1134692051,1134696389]`，F32原字 `bbddf92c` 到 `bbdde83a`。这是指定保存H48、固定终端与literal sequential RNE64头电路的动作集合逆像。本次没有独立native边界对照，不扩为完整177世界、完整Actor或新NDU收益。

|实际臂|状态/成员|固定Q dot|变量逆推|API take|CPU秒，含逐行保全|
|---|---|---:|---:|---:|---:|
|inner403|319/403|638|50|347344|1.394041444|
|outer406|319/406|638|49|346654|1.415393637|

全638行、每臂五片 `[64,64,64,64,63]` 完整保存；空单状态列表均为空，全局上下界未收紧。两臂最大normalized numerator87bit、denominator97bit。完整目标API694392，含向量100、原Q绑定294、两臂693998。两个arm未共享科学结果缓存。软件固定Q读出是真实新增科学运算，不能因native为0就写成零readout成本。

## 身份纠正：catalog native_final 不是当前e6

原 `catalog_input_domain.provenance.original_model_labels_from_manifest` 明确：

- catalog单轮R1/native_final：`fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348`。
- 本次e6来源：`e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4`。
- 原563a家族基点：`563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86`。
- 原R3 floor：`90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff`。

state23的R1原动作文件SHA `5a319b8988e73f41e3accf7f3157f93a86ec953a3ee24f9d8fba504d640229df` 保存action2；本次e6动作文件SHA `e8147d7e5da861462e9ac88acffda03b9f40c2554a456d63a4c7c340185f8de0` 保存action1，原safe为 `[1]`。当前逆像固定胜者是action1，action2胜出区间为空，因此允许action1的区间是全域。把旧R1负见证误标e6会产生表面矛盾。此次用原件纠正标签，没有删除旧失败、修改源或重跑科学。软件顺序Q1与原NumPy保存Q1有字差，独立native对照仍另行进行。

## 来源、保全和成本

原两数学源SHA `efdd76e5abdbc3e1d29eb542524c3dcc1845b72052bbe047965855e6d1441d7e` / `b0c7422c1ec1e99b8f86b03150d0ea8f45eb2d35ae6876ba4af63ba8f7986ca9` 未变。59输入3,645,400B接完整177、catalog与outer真实终态。e6/563a仅56不同、e6/R3完整非Q相同实际通过；模型比较保留原数值token，不冒称整段JSON空白/键序不变。旧body、原终端、原R3 floor未重算。

20科学文件352982B；父ZIP99成员、4171463B / `8ef60c5f20f711fb9216e1f3d0fc52632e7bc8b95a4ea50cb26bc35e27b10541`。总解压4158837B含manifest，98载荷4146311B排除manifest。全部CRC/SHA、原文件、638行与32向量预期由本线程及root独立只读核对。root首次metadata检查混淆这两种解压量；该失败与修正后的审阅都保留，科学没有重复。

wait4 child CPU **3.563972秒**、wall **3.581940683秒**、maxrss39916KiB。worker CPU3.496260573秒、wall3.498154117秒。父计量段CPU0.322536989秒、总wall3.876122861秒；父自进程启动rusage约0.429294秒，范围不同。metadata CPU0.087913195秒，原Q数字及结构绑定CPU0.551523789秒。部分短子项计时差为0，不代表零成本；inclusive总dot/inverse不能再加其子项。没有新benchmark或相对native/训练的速度结论，也未计全Agent总研究成本。

完整私包45外层成员5905162B，ZIP2533321B / `f4104d54788a14626e11c334b793dc4a4cd20e8012bf9e657d150a3c6bc154b7`，Library `libfile_fde3_f-3013148502d88191a3167cae228ff3a4_8da960a3c0b48191a74898256d846263` v0。包含原99包、全科学输出、父completion/claim、准备包、root准入/原工具终态、两版审阅及身份原件。

inner为充分动作内集，outer为必要外包络；外集非空不证明共同价值可行。只覆盖一个固定319状态世界与既有4339字家族，不涉及其余176世界、未曝光holdout、live F64 MCP安装或生产准入。没有更换候选或新增部署。
