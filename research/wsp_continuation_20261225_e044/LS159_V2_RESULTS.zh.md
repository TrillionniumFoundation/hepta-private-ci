# LS159 v2：调用影子价格修正了训练目标，外评仍未通过质量门

## 结论

新32/16/64世界实验已按冻结协议完成，源码、lambda菜单和随机seed未因云故障改变。lambda=1/4使Direct和Adam在16个learned-law选择世界通过原E6的mean/risk/calls三预算；两方法lambda=0子菜单均回退E6。然而64个新测试世界上，两选中模型仍失败mean非退化门；independent law的平均收益与J均低于E6。因此该实验闭合了“调用影子价格进入真实E6 Bellman目标并产生选择域可行编辑”，没有闭合独立质量提升。

## 执行身份

官方Colab readiness曾恢复，但随后ROG文件staging传输超时，原identity的恢复及健康查询失败。科学plan/execute从未发出。root授权采用独立本地短CPU运行目录，保留原未知staging身份，没有换云request重派或将本地结果称作云成功。

- Protocol SHA：05d75aa367b064818903b433648d3bd192090d5c8bbe4578ca2f04c0e8b1a5f5。
- Candidate seal SHA：92002e6b831dae9efb2a48317ff613dee8f665bd6b4ee6aa39ae9bcfdded9161。
- 实际Python3.12.16、NumPy2.3.5，OpenBLAS0.3.30，实际pool为1线程。
- 每阶段显式回读45/46CPU、1GiB AS、4MiB文件、64文件描述符、core0；单CPU affinity，外层60wall timeout。
- fit、evaluate、statistics三进程均exit0，原nominal参数文件在fit目录之外，seal后才进入外评目录。

完整来源记录：LS159_V2_EXECUTION_ORIGIN.json；完整阶段资源收据：ls159_v2_local_run/LOCAL_*_RECEIPT.json。

## 方法和受控新增

eta=1、原risk强度5、原调用价.01。lambda固定为0、1/64、1/16、1/4，每个teacher动作包含终止动作都使用c′=.01+lambda。当前c′在terminal/continuation比较中抵消，future调用代价通过V_lambda保留。每个训练世界/价格精确核对root=原support−lambda*calls，teacher调用随price非增。价格为有限探索菜单，不称最优dual。

同一Gram、相同159球与同一ridge，按price分别编译RHS/constant；Direct0梯度，对照每价Adam4096。新增32世界的teacher平均calls按price依次为4.6965100、3.84375、1.53125、1.0。原价teacher在32世界中11个根即终止，最大price为32个全部根终止。

各方法共同alpha菜单.25/.5/1。主比较selected_direct−noprice_direct；无price控制仅在lambda0子菜单选择。全部8个raw臂与E6、zero159、四个selected，共14臂全部外评。所有最终PMF/J恢复原.01调用价，lambda不混入真实收益。

## 外评结果

| law | 方法 | mean | pooled CVaR95 | calls | J |
|---|---|---:|---:|---:|---:|
| learned | E6及两个noprice选择 | .1366097234 | 1.1483731995 | 2.8075897834 | −.1785594743 |
| learned | zero159 | .1673852511 | 1.0895074187 | 3.0263015129 | −.1352546187 |
| learned | Direct lambda0 raw | .1662812485 | 1.1259051418 | 4.2860547818 | −.1580555847 |
| learned | Adam lambda0 raw | .1736347174 | 1.0973103798 | 3.5751639067 | −.1364445166 |
| learned | 选中Direct及Adam | .1363301500 | 1.0000000000 | 1.0000000000 | −.1236698500 |
| independent | E6及两个noprice选择 | .0535164966 | 1.1504959352 | 2.8020897757 | −.2621283849 |
| independent | zero159 | .0215601192 | 1.0948789915 | 3.0226475036 | −.2823861037 |
| independent | Direct lambda0 raw | .0301992412 | 1.1301980154 | 4.2873646963 | −.2952239096 |
| independent | Adam lambda0 raw | .0265225163 | 1.1001948212 | 3.5741619710 | −.2842678087 |
| independent | 选中Direct及Adam | −.0326850652 | 1.0000000000 | 1.0000000000 | −.2926850652 |

全部lambda1/64、1/16臂的原始结果、精确有理数和向外F64区间保留于RESULT.json及RESULT.public.json，未因失败删除。

两选中模型在64/64测试世界都只有1次inclusive call，completion=1，0个STOP，即立即SUBMIT数字终端预测。它们并非“不交易”的零收益退化，但也没有证明新增信息或预测能力。D/A的64组完整条件PMF相同；完整状态动作hash仅48组相同，不能把相同根行为说成所有未访问状态电路都相同。该诊断从封存后的测试记录派生，没有改变选择，也没有额外模型/world评价。

## 不确定性与求解质量

4,000次预注册配对世界bootstrap先混合PMF再算CVaR。主比较selected_direct−noprice_direct在learned law的J点差+.0548896243，pointwise95%区间[.0121238771,.0938972266]，但mean点差−.0002795734，区间[−.0426980012,.0418402081]，精确有限测试mean门仍失败。

independent主比较mean点差−.0862015618，区间[−.1327307408,−.0477825628]；J点差−.0305566802，区间[−.0759387313,.0048169214]。calls点差−1.8020897757，区间[−2.4215566895,−1.2221021131]。模型确实减少调用与尾部损失，但牺牲independent平均收益。D/A选中模型所有指标差均0。

这些为冻结模型条件下的pointwise近似区间，不含训练种子不确定性，不作多菜单同时优越推断；mean/calls的分布无关Hoeffding界同时保留。64世界的精确区间不是总体置信区间，nominal CTMC也不是市场真值。

| lambda | Direct至共同已证下界gap | Adam至同下界gap |
|---|---:|---:|
| 0 | 9.3143166607e−15 | .0038635836 |
| 1/64 | 9.3282717025e−15 | .0038596333 |
| 1/16 | 9.9195976803e−15 | .0036650255 |
| 1/4 | 1.4286959580e−14 | .0041674519 |

四个Direct solver合计CPU.007056648秒，四个Adam合计.378220362秒，共用LDL2.979540925秒，最优性界.259650760秒。完整fit wrapper20.143915659秒、test25.723777161秒、统计.609169317秒，总46.476862137CPU秒；峰值RSS分别38,452、63,808、67,948KiB。每阶段均在固定限制内。solver优势不能当整个流程同倍数节省，更不能当质量优势。

## 当前定位与交付

v1显示teacher调用预算错配与线性逼近两层问题，v2使teacher和选择决策受调用价格控制，却仍暴露learned-law terminal解码跨law失配。固定终端解码、无新观测、不同环境模型和原mean预算之间的冲突仍在。没有根据这次测试重新选lambda/alpha，没有生产采用。

下一步已开始独立的147个**原E6已有参数**写回数学及功能资格，保留原decoder，使零编辑完整checkpoint和原Actor逐位不变。它尚未拟合或声称收益改善；与新增159残差子系统明确区分，不修改本实验。

主要交付：ls159_v2/冻结源码、METHODS.zh.md、QUALIFICATION.json；ls159_v2_prepared/原冻结输入；cloud_v2_fit/正式路由上传候选；ls159_v2_local_run/完整本地结果、所有参数与PMF、STATISTICS.json、RESULT.public.json、TEST_GATE_DIAGNOSTIC.json、资源收据。全部科学日志v2_fit.*、v2_evaluate.*、v2_statistics.*保留。
