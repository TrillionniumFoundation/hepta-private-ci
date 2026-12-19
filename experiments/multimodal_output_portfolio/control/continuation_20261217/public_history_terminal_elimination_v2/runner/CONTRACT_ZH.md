# Terminal occupancy V2：独立固定解析运行合同
1. 这是 Stage1 ac5506c32b7d9dd8ca2608659ae0ed3699c17244 的正常运行接线，不修改已通过的 LP V1、原九例、51/100新例、四臂训练或旧 B 门。
2. Stage1三源码分别365/142/193行、合700行；本独立Stage2新检查380行＋单文件wrapper245物理行、合625行。桌面版本仅四处环境字面量差，不再算一套算法。
3. 原core35475/intervale51/simplexac3/oldflow54473四模块原字；新flow16c7/drivercbac/tests ed684及checks3bdc共八模块全文嵌入。源身份核只是固定文本，不证明生产trace来源。
4. Colab源2a93f46c497a32429cc3854ac8b052d77c03d0ef为179664B/SHA256 f1286d8f50c8f90c226b487f504e5724ec7e39c9d4f603d4b29ef27db2fdc602，低于原262144B上传/source门。
5. 桌面源a4de1de1d017e88c445b1a9c192912a131f9c7fa为179750B/SHA256 4e53cdf21e00057c77f9a9bad81be07e5ff4ace3d5d5aea0088c76effea45c3e；与Colab仅doc/OUT/experiment/CPython门四替换。
6. 原九例7f1a6c/期望cbf2/独立51/100 e0d3的完整字节不动；继承独立Taylor32/33区间、原count枚举器及真实解析期望，不以新LP自己的优化器自证。
7. 正常验收仍是10个解析law、原2101＋新增15＝2116个count表。非唯一旧4/6/8等只验值界/quality/failure/合法同history策略，不强比偶然最优count表。
8. 每个LP公开结果从十进制pair读回，核原稀疏primal/dual/Farkas；V2另提升到全部未消元原列，与reported full_dual/full_farkas逐值相等。
9. 51/100手构dual改为保留列的两条等式乘子；终端cost从同原latent后验取出，另核full lift的五个原列。49/100连续解、8/16失floor、7/16整数witness条件不变。
10. generic.json内新增十项结构记录：六个原可行law用同count比较V1/V2全部moment和history质量；四模态H2形状；零text支持Farkas；纯terminal初态混合；新driver须经full Farkas。
11. 四模态H2是完整结构解析例：82原节点、9decision、73terminal、原127逻辑变量；仅消掉非根terminal x，求解器保留54变量/67行/325非零，phase-I tableau15946格。
12. 它保留所有原terminal/failure与history，不删字节信息、不改合法菜单；它不是已采集生产四模态trace或其 provenance，不承诺真实8×73/所有H2都能在该小域完成。
13. 宽树结构例不新增一个大数值求解承诺：从固定可行count直接重建原latent flow，手构常reward dual；故能独立验证127列而不向simplex提交127列。
14. 故意改坏reduced目标后，reduced dual仍可行而full原列必须拒绝；仅reduced报告或连续lower不能取得整数可行upper。
15. root已是terminal时保留其x与root质量，不消掉常数partition。零text支撑且κtext=1/4可由checked empty-row/Farkas明确不可行；其它预算/域超限须保持unknown。
16. 原generic LP正负RHS/冗余行/手Farkas、Hamilton K1/K2/K5、12域拒绝、Phase-II partial primal和变量/位长/格数/work未知例全部保留。
17. 各模块仍限制96变量/160行/2048非零/32768格/256pivot；retained Fraction2048bit，原parser4096bit；临时整数可更宽。没有提高原2,000,000共享work或45秒协作deadline。
18. 正常独立CPU进程科学窗60秒，alarm55、CPU55/56、AS256MiB、FSIZE1MiB、CORE0、NOFILE32，进程nice再加5，最后出版入口58秒。hard kill可没有末JSON，不能据无末记录推零成本。
19. Colab要求实际独立Linux/CPython3.13.18；桌面要求已观测Linux/CPython3.12.3。均不伪改sys/ABI，不向持久kernel本体施限；两套请求是供ROOT选择的互斥提案，不自动并跑或fallback。
20. Colab仍走正常provider=colab/account=qiqian/accelerator=cpu/timeout60；busy、无ready或未建request均遵循原锁/正常inspect，不换账号绕过，不把旧ready观测当本次allocation。
21. 桌面保持已成功V1的/usr/bin/python3 -I -B -u、60秒/256MiB/CPU100/nice5。只新source和fresh绝对OUT；不会重写旧V1输出。
22. Colab request_id=ndu-public-history-flow-lp-colab-20261218-v2，rog源=/home/qian-qi/ndu-public-history-flow-lp-colab-20261218-v2.py。
23. 桌面source=/home/qian-qi/HeptaRuntimeTasks/ndu-public-history-flow-lp-desktop-20261218-v2.py；OUT去掉.py；正常process idempotency_key=ndu-public-history-flow-lp-desktop-root-20261218-v2。
24. 只16原产物路径：case_00..09.json、generic.json、unknown_cases.json、rejections.json、report.json、failure.json、manifest.json；结构记录并入generic，不添加第17件。
25. 14普通件各≤65536B，后两final各≤16384B，静态总950272B<1MiB；create-only/fsync/32KiB final reserve/attempt前计费/已完成prefix保留均原字。
26. 新generic成功shape的纯JSON长度投影上界43595B，距65536B门21941B；投影使用固定解析例的dyadic有理长度上界、零Farkas结构与显式8192B旧generic/driver余量，不是实际输出或新算术试跑。
27. 任何实际写仍独立检查单件/总量/尝试数；失败部分文件不覆写，actual manifest exclude自身。written SHA仅写时摘要，实际接收仍须ROOT正常原字读回。
28. 成功路径预计检查数不作为事实预填；现有256检查上限不变。Stage1新增13个语义check、8模块较旧6模块增加2、10例full lift及1手dual检查，预算仍由运行时严格执行。
29. 达原LP/work/pivot等预算时数学状态是unknown，已独立可行witness可保留；没有checked full Farkas不得称不可行。外层异常/硬终止/出版失败要连正常terminal和prefix解释，不把failed当数学不可行。
30. report的CPU/wall/RSS在最后出版前读取，不冒称包括最后fsync/上传；source/readback/实际耗用/实际count table结果均待本次正常执行。
31. ROOT已报告V1实际211/211、2116count表成功；该旧事实不复用为V2验收，也不删除V1报告。新V2 actual字段均null。
32. EXACT_RUNNER_DELTA含旧checks五替换、wrapper八处语义/元数据替换＋一整块机械transport、desktop四环境替换，完整正反逐字相等。
33. 首次纯文本delta自检因把transport块外一个换行纳入前像而报不等；已用精确span修正并保记录。三候选源码本身未因该机械自检修改，也没有执行候选。
34. ROOT独占H stage/plan/execute/collect与ref；作者只源构造、Git create/readback、纯文本/JSON身份核。没有AST/import/solver/RNG/model运行或预填科学成功。
