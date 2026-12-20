# P50 actual — independent saved-data review
1. 范围：唯一正常 session 73557 / terminal ff444b，冻结 SOURCE b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd、INPUT 1f228a7e63e9d468874104504a033b0b79709fb0、carrier be71809d535ae5835b1ba8d7d4a1bd18b795dc11。仅标准库整数/Fraction 对保存原件核验；没有导入候选、重新定价、LP/DP、exp/log、模型、HIA 或 CI 调用，没有 ref 写入。
2. 原21科学文件与6父文件的完整 namespace、原manifest各记录、实际 bytes/SHA256/Git、常规文件及读取前后 stat 均相符。总2,751,197 B（科学2,729,526 B）；27件均已 normal Git create 并 full fetch 逐字回读。超过524KiB的两原件分131072字符块读取，未用截断stdout构造文件。
3. 主独立 reader 实际 exit 0，206,847检查全部通过；另97项旧证据/基线/有序界/无损检查包装通过。原14,063,003 B CHECKS.json 保留本地；CHECKS_LOSSLESS.json 是该完整文件的 zlib/base64 无损副本，解压后全部字节/SHA及206,847记录独核相同，不省略负记录；本次没有执行失败记录。
4. 从584叶实际 path、chance、Q32 reward key及408个原保存指数端点，独立重建360个 c−/c+ 列和四模态质量列。未计算任何新指数。全局先验1/8仅在最终聚合使用一次。
5. 两域逐context独立构造完整矩阵：public E14、feature E29；F270=45 minimum+45 cap+180 ordered-pair，另4原始质量行。原65a2/feature映射的flow/alias/minmass/quality逐项与之相符，所有16个matrix SHA独算相同；原32 κ没有改写或均值弱化。
6. 69个 QUERY 的BEGIN/END身份和顺序完整，保存策略的45个occupancy及每个局部count table独立重建；每条完整对偶都核了45原矩阵列、270非负局部乘子、4非负质量乘子、t=C−λQ、完整RHS对偶值及局部互补。无需再次调用pricing就能验证其已保存的原矩阵下界。
7. 53个 PIVOT 的BEGIN/END和新列全与查询连接。独立核 Bx=b、Bᵀπ=c_B、已有policy/slack reduced-cost≥0，保存 T 满足 BT=B0，方向 Bd=a_enter，每一个合格ratio的完整[实际,ε..ε5]字典、唯一lex离开、实际步长、下一basis非负可行和不重复。B0固定，ε没有加入真实κ；最负进入不称Bland。
8. 最终16根的basis混合全重建，E、270局部行及全部4floor成立；c− primal=完整对偶，全部局部/质量互补闭合。因此这些固定有理下端c−的P50 LP逐根全局最优；此结论由完整原矩阵等式和可行性推出，不依赖结果文件的true字段。
9. 同一最终混合的 c+ 成本独核。它与c−最优值提供真实指数目标的上下夹界，未宣称c+或真实指数目标也已优化。本轮原new_exp=0/new_log=0保持；ROOT另做的4-log后处理是不同任务，本peer没有执行或核其新trace。
10. 独核旧v2保存基线occupancy、四quality、slack、cost两端原字一致，旧完整c− primal/dual相等；逐根 old-relaxation optimum ≤ P50 optimum ≤ retained-baseline c−。feature约束包含public，逐根feature成本下界不低于public。旧677d CE/partition四端按原字保留，未重算log。
11. 最终conditional count必要检查：public 69/72节点为整数，feature 66/72；两域各5/8根全部节点整数。public非整数是context1/node8、2/node6、3/node3；feature为1/node7,8、2/node5,6、3/node1,2。这里只否定这些已保存混合本身的D16实现，不能据此排除最优面上其他D16策略，更不能证明共享115参数可实现。
12. 科学计数完整匹配69 pricing entered/verified/saved、53 pivot entered/verified/saved、53新列。子CPU10.805583599 s、wall97.1547 s（精确值见REPORT），父child阶段103.038849002 s；normal exit0、两manifest、stdout/stderr EOF、单子回收均闭合。父AS128MiB软/256MiB硬与子256MiB是逐进程界，没有总组256MiB/cgroup保证。
13. 声明边界：P50是已证明的ideal或新明确ratio guard域松弛；本次actor_F32_ratio_guard_verified=false，不反向认证旧无guard的F32全类。没有NN/adopt/部署结论。
14. 后继最优面筛选的数学前门成立：任取本次已核最优对偶，任何等值可行primal必使所有正局部乘子对应slack为0，正质量乘子对应原floor为等号；反之全原primal可行加这些互补即达到该c−下界。minmass令所有9节点reach>0，可按alias组筛整数count表；仍必须核完整E和全部floor。当前未枚举这些新face候选、未估算实际幸存数或运行新science。
15. 完整checks与报告按原保存数据产生；两处自己的执行前reader口径（policy id的十进制补零、稀疏原行排列）先对照原字段修正，没有把它们称为候选错误。

