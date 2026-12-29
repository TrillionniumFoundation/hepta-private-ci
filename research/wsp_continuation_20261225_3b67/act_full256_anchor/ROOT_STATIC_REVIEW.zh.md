# Root 静审：ACT完整256坐标，phase-A

已完整阅读SOURCE.py（7f8b0fa1af365a846ec7e7666d3abb6e4fd7a7c04b0eafa9d50bbfe568197934）、PROOF和PROTOCOL，并复读所复用primitive/exact_rank。实际72×256输入、已舍入base logits截距、B反对称非零、旧72行身份与前64理想gap都被源代码绑定。

Gram用独立primitive行，一次正定Bareiss、三组提前固定rhs；消元逐步整除，回代另核Gα=t和范数恒等式。全部72等式残差决定是否为插值见证，失败不被称作分类不可行。PRICE保护是ACT理想输出，full256只增加head可编辑支持。

两参考的后192偏移为0来自旧固定merge范围；新报告仅理想距离/旧理想球，不继承d≤64机器界或原F64/global门。没有实际F32参数输出、softmax/新wrapper前向或新标签。

同意冻结协议下单CPU、512MiB、120/121 CPU、150秒alarm的一次ROG标准库计算。已有云资源最近检查无ready项，数据已在本机；禁止因秩/Gram/资源失败自动换后端、改变anchor或重跑。输出只是曝光缓存表达分析，不能改称新模型收益。
