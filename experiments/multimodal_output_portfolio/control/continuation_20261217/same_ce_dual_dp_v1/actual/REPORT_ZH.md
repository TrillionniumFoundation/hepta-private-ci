# 固定677d同CE策略上界：实际双域计算与审阅

## 已取得结果

ROOT单次本地执行正常exit 0，状态为 **BOUNDED_DUAL_MENU_COMPLETE**。固定当前677d生成器、原八个训练context、同一Q32 entropic CE和原95899的32条有理质量底线后，已得到实际的策略改善上界：

| 数值 | 严格端点的18位向外显示 |
| --- | ---: |
| 当前真实677d策略的CE下端 | 0.720295096141444460 |
| public-history松弛的CE上端 | 0.769088396154202969 |
| actor-feature松弛的CE上端 | 0.768499552961384322 |
| 仅改共享actor的Q32 CE改善上界 | 0.048204456819939862 |
| 计入新旧两侧reward量化误差后的改善上界 | 0.048204457052770505 |

完整精确有理数在[RESULT.json](RESULT.json)。零质量乘子时两域的改善上界均约0.050759363351913；加入原质量约束的乘子后，feature域进一步收紧。这里的0.048204是允许改善的上限，未产生达到这个数值的新神经策略。该界的生成器、encoder、flow、head均固定，不能用它限制联合更新全模型的潜在收益。

## 本次实际计算

SOURCE为`3b0171e0e2e7536327334c4da1776d69988c61f4`，INPUT为`c62fe40373b6dd983e73793d1b15dd303e6ebcc2`。从原八棵完整树重建360变量及584个终端叶、32条原κ；608份原payload逐字核验。公共域有64组公开历史，feature域有40组完整actor输入。source按同父等机会分支添加120个额外等式。

使用原严格区间core的408项共享exp缓存，重现原baseline partition和CE的四个数值端点。首先完成两域16个零乘子根，随后按冻结的26值菜单、三个非text模态各一扫，完成1248个有限乘子trial。总计1264次DP，每次程序均验证45个原稀疏对偶列及完整抽象witness。SEARCH有header1＋zero16＋finite1248，共1265条，严格改善更新173次。

完整14件原件共 **1,285,835 B**，manifest覆盖13件并排除自身。它们均已逐原字创建Git对象并全文回读，见[ORIGINALS_DELIVERY.json](ORIGINALS_DELIVERY.json)。计算产生16280个Taylor项（407个非零指数各40项）、7次log/672项；没有调用模型、codec、actor或外部优化器库，没有开发集选参或权重采用。

## 独立核验和保留的失败

[独立审阅](independent/PEER.md)用保存的408个exp区间重建目标系数，并以独立feature原矩阵核验16份zero＋16份final的1440个列等式、全部witness流/别名/minmass/质量/成本以及同一baseline四端。15,298项保存数据检查通过；未重跑exp/log或DP。

中间1248个trial保存了λ、值、顺序及验证布尔，未保存每个trial的完整乘子。独立审阅核对它们的菜单、坐标起点、严格更新和最终选择；不把这部分称作另一次1440列以外的完整独立对偶重算。

所有最终抽象根菜单的STOP count为12/16。feature域P09_01的video、P08_25的image、P16_02的image底线在对应witness下仍被违反；public域P08_25的image也被违反。这些负值保存在原件中，不能把松弛witness装成已接受模型。

两域P06_02、P15_11、P12_05、P22_105的witness满足全部floor，且对保存的exp下端系数有primal=dual；这四个条件根已获得对应连续松弛的最优性验证。其他根和整体八根问题仍只得到有效上界，未声称全局连续LP或共享NN最优。

## 实际资源与载体

[RECEIPT.json](RECEIPT.json)记录源码main之后、出版前的CPU约33.17776秒、墙钟约44.68146秒、RSS峰值84,987,904 B；DP保留有理数最大259 bit，共3,362,113 work units。实际AS限256 MiB、CPU限160/161秒、单允许CPU、nice15；源码设170秒中断及175秒强退出。上述计量未覆盖全部解释器启动和最后出版开销，独立外层进程总时长未记录，不能用于与BP或其他设备比较速度。

实际命令是`python3 -B`，OUT为`actual_local_one`，见[ROOT_ACTUAL_LAUNCH.json](ROOT_ACTUAL_LAUNCH.json)和[NATIVE_TERMINAL.json](NATIVE_TERMINAL.json)。晚到的prepared PROCESS提案使用绝对python路径及-I/-S/-u、另一个OUT；这些差异原样保留。SOURCE/INPUT、数值算法和源码内限制相同，没有为了匹配提案重新运行科学计算。实际未采用提案的解释器隔离flag，不能据提案声称已采用。没有外部watchdog或cgroup配置的声明。

原METHOD的“外层180秒”措辞已在最终SOURCE/INPUT/BUDGET/DELIVERY中明确纠正为源码自身175秒、external_watchdog=false；该变化只影响记录字段及身份，ROOT逐字正反验证唯一literal修改。原材料作为准备历史保留，有效限制以实际源码和receipt为准。

本轮通过本地stdlib备用通道实际完成；当前没有本任务新的Colab/Kaggle私有输入准入证据。此前Colab公开有限LP实验的成功独立保留，不能替代本次实际运行记录。

## 后继方法

本次每根至多选出一个非零质量乘子，audio乘子全部为0。下一步采用已经保存的exp区间，精确求一维dual折点，并尝试把两个相邻极点的occupancy混合到active质量底线。只有混合解满足所有原约束且原矩阵primal=dual，才把相应完整多约束LP标记为最优性闭合；其余情况保留有效上界。下一版尚待冻结和执行。

共享参数实现、真实F32新生成器、独立测试数据、完整费用/critic与Agentd多模态生产输入仍有各自验收条件。两个GitHub排队作业及其他整合分支的运行状态，不由本次控制计算代替。
