# HAR 七臂实验：精确评价与宿主适配核心

本片新增精确指标、固定随机流、信用适配及两侧扰动运算，完成一次冻结的人工资格：15/15 PASS，0实际Reader、0HIA、0HAR读取、0训练。它不是真实学习或RSI通过。

唯一资格job为1a2a4a8ac94-d253-15be3，权威exit0，完整stdout2337 B、stderr0 B。RESULT.json 3247 B，SHA256 f6d14ba9fec7b271cfb32e4b17b568a9da4c8c313e9badc437e47e3c91f24790。脚本计时211041684 ns、CPU149247197 ns、单进程峰值RSS42754048 B均为人工资格成本，不能用于声称端到端速度优势。

15case覆盖严格Brier边界、BA等号、受试者/类别宏权重、完整ID连接、八seed缺失分母、E隔离、负数tie、连续phi、末行二次舍入、shuffled双来源、两侧更新正负号、投影不对称及全部八seed的固定完整数组。其中18个拒绝子例不与15case重复加总。

原case10保留一个舍入差异：人工末行X=4时，精确mu为33554432/23709289个Q24单位。先RNE(mu)=1，再RNE(1/2)=0；直接一次RNE(mu/2)=1。适配器按前者执行，未额外运行HIA。

源清单476068a9d3b8db3104e02864d97b17e995ad3fc3400aab197e15bee50824edc3固定八文件。核心四源已有独立静审；资格runner与case由root审阅。资格前仅补runner总输出16MiB预写检查和GO路径绑定，旧草稿与变更记录保留，最终freeze后首次一次运行通过。

NumPy2.3.5实际安装锁含858项、26833492 B及Python3.14.4可执行文件身份；完整清单在原始包内，SHA256 84ee6c2cc1221990594ba3f41f473ae0ac8bdb88d34718f0aff40ac3e1b2a6f8。它覆盖列明包文件与metadata，不冒称全部OS动态库。没有安装或升级全局包。

numeric_selection只给数字门结果，无采用权限。外层仍须验证原head JSON decoder、normalizer/来源、R1三组件/CURRENT、普通Reader、committed Cell、独立scorer、原时钟、成本和next-use。W来源与本代固定parent也必须在外层核验。

七臂、八seed、两代、每代一个candidate不变。box_lsq固定0额外训练Reader；E的theta0/adopted1/adopted2三个槽分别真实执行并计费。任何seed缺E则完整均值为null/INCOMPLETE，保留其余原逐seed记录，不删除失败。

原设计九文件、八源码、完整15case输入/结果、所有随机数组、依赖清单、GO、静审和权威进程状态均在RAW_EVIDENCE.tar.gz。数据准入的12人工case已另在learn_data_v1发布。本片只完成基础算术与计划具体化；A1实际数值资格、A2科学入口、AD/BVLS基线、完整真实数据实验仍继续推进。
