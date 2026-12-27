# 2026 年五月至八月取数前的选择

[设计与下界证明](SPRING_DESIGN.md) · [公开数据脚本](spring_source.py) · [一至四月指纹](spring_pre.json) · [选择](spring_choose.py) · [实际轨迹](spring_lock.json) · [核对](spring_review.py) · [核对摘要](spring_review.json)

四站 A、B 均合格。B 每站各 2710 对，共 10840 对。B 的六种预测只读 A 拟合表、日期组和当日可见的上周数，存下逐块预测的摘要。两机分别运行 GEPA 0.1.4，权重混合使用与外部引擎完全相同的查询记录。下表用 E 表示外部优胜者，R 为十块总分最小者，J 为不允许混合的稳健重选。H 的 u 表示最终输出的十六分之 u 取自右列指定候选，余下使用 E，零表示保持 E。数字组合按窗口天数和长期样本权重书写。长指只用长期。

|起点|站点|E|R|J|H 混入项|u|
|---|---|---|---|---|---|---:|
|28/16|Elliott Bay|28/16|56/4|56/4|56/4|13|
|28/16|Mountain to Sound|14/16|14/16|14/16|保持|0|
|28/16|Thomas|14/4|14/4|14/4|56/16|1|
|28/16|12th Ave S|14/16|14/16|14/16|长|3|
|长|Elliott Bay|56/16|56/4|56/4|56/4|14|
|长|Mountain to Sound|14/16|14/16|14/16|14/4|1|
|长|Thomas|14/4|14/4|14/4|长|1|
|长|12th Ave S|长|长|长|保持|0|

两个起点分别执行 292 和 296 次区块评价，含重复标签分别 78592、79696 次。R 和 J 在此批完全相同。H 在每个起点各有三个站点与 E 不同，任何一个起点均不能在每站严格胜 E。原设计的合并及删除一站标准仍需计算。B 上更低的损失不能推断 C 的符号。H 需要额外计算两列预测间的平方距离，调用数相同不等于 CPU 相同。

ROG 首次下载第四份文件遇到 HTTP 500，已保存的三份未重取。重取缺项后全部与 Pocket4 一致。独立核对程序首轮打包遗漏 delay_review，补齐后两机直接按日历恢复概率，核对 GEPA 的全部调用和接受顺序。独立重算 3040 个区块及混合权重组合，逐一检查准确收益与保守下界的差距，并枚举删除任一区块。两机原始结果都是 20725 字节，SHA-256 为 `14f463444094fbe84033e4debb257f54bfc5a3bf961cd3719eb1f1472ed01627`。本次提交之前未取本轮五月至八月的 C。

## 另列的跨年查回

[截至 2025 年的分析](DAY_EXTEND.md)缺四份下一年首周数据。此次 B 填补了四份，每份 168 个可用小时。[跨年补算](spring_extend.py)只使用相应时段能否组成配对，旧预测完全不变。两机分别运行 107432 次 daycenter、22080 次 daywealth。M 对 L、M 对 E、H 对 E、近期概率对长期概率各补回 28、15、5、503 个有效位置。相对原表延长期，命中差下界分别增加 28、8、10。Thomas 2025 的相应原日是 12 月 29 日，1 月 5 日才有一周查回条件。可见证据过线站年从五个变为六个。两个对 E 比较仍没过线。保留原截止日的结果，详情见[补算输出](spring_extend.json)。

~~~bash
python spring_source.py "$PRE" pre | cmp - spring_pre.json
python spring_choose.py "$OLD_C" "$PRE" "$GEPA" | cmp - spring_lock.json
python spring_review.py "$OLD_C" "$PRE" | cmp - spring_review.json
python spring_extend.py "$CENTER" "$WEALTH" "$OLD_AB" "$OLD_C" "$PRE" | cmp - spring_extend.json
~~~
