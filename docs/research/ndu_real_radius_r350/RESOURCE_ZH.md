# R350 固定资源接合

原P160/4096bit/2M单Work常量不改；所有库函数共享传入Work，库不new/reset。Root后继owner已声明：两seed各一Work块，每块8proposal×4context；统一480s科学deadline、总≤4M调用；任一触帽全run停止，不能换Work续本块。owner需要在调用前落实总帽，记录拒绝attempt，不隐瞒父Work.hit先增加计数再拒绝的行为。

16 builder=1280坐标差/norm项与16个scale isqrt。64 interval NN=4224权重乘法、896bias、384tanh节点、512sigmoid节点；真实endpoint/series次数单列。64个新参数saved-forward=320个residual-centered根包围。新AFW/SLSQP/根搜索、Torch F/B/训练均0；interval NN本身是实质计算，不能称全run无forward成本。

proposal≤262144B；单case/solve≤16MiB；JSON≤500000节点/64深度/65536字符字符串；recorded fraction≤1234数字；Fraction保守raw bit≤4096；固定P160不自适应；trunk/head激活域≤64/128；每Ray显式context预算1..64（原菜单4）。

Work仅显式checkpoint/整数参数/时间界，不是每条bigint指令或全部内存计量。JSON先限raw bytes后遍历，hash/report/deepcopy等另由owner全墙钟/CPU/RAM/IO覆盖。库不启动子进程或访问原文件路径。

Root已保存R350_SAVED_INPUTS.original.tar.gz：3499785B/SHA256 e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb；163原件+index，总原字20943307B，其中64完整solve18962040B。此为Root报告的输入身份，未由本包重编码/裁剪。

后继owner只归档完整新source/results、旧输入索引与前后pins，证据archive≤4MiB；旧完整3.5MiB归档独立保留，不重复装入输出。不得暗中分片或改变科学菜单以达帽。所有正/负/未判定和失败prefix保留，正gain不是资格条件。
