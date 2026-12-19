# Public-history flow LP：固定解析验收与正常 Colab 提案
1. 本包是标准库LP独立验收，不运行encoder/模型，不改四臂或旧B；模块合同6d19e722c3663880b1591f26beae67fcf6bf9f11保留。
2. 原core35475、intervale51、九例7f1a/期望cbf2原字嵌入；新增独立51/100=e0d3。没有回写旧例或改κ。
3. 三模块ac3f/54473/d964共668行，各<500；新checks15f1b4f50ca009011a61a92df6a048d1ac3bfd59为371行，设计已落实测试源码，仍未运行。
4. 单文件37b026201ae143ab4ef6f651daa9f5f8d2a43b90，231行/145766B，SHA256 cebee547f0e28e9e68609787b5e95a2cdd422a5918b0666f40022640617b2d70。六模块全文bytes/SHA固定，无远程加载。
5. 测试从公开结果pair回读，重新算原稀疏primal/dual/Farkas，并从原latent forest重算同law，不以tableau状态充最终依据。
6. 原九例6可行/3不可行、2101表加新例15表仅是事前验收规格。原count枚举器独立同law交叉核，不用LP/greedy自证。
7. 独立exp参考为u=0/1/2有理Taylor32/33；partition/quality/failure另有解析期望。
8. 非唯一旧4/6/8等只核partition、quality和合法共享策略，不强比偶然count表；旧0/3/7及新51/100可比较唯一优化解。
9. 新例连续text49/100、Hamilton8/16违规，整数U只从重验的7/16、STOP9/16witness取得；另手构dual与(21/400)*(exp(-1)-exp(-2))严格gap检查。
10. Generic例含x>=2、负RHS−x=−1、零RHS/冗余行、x=0且x>=1；精确拒错误primal/dual/Farkas、bool/float/维度错。
11. Phase-II pivotcap=1先保独立可行Phase-I点再unknown；0work及variable/bit/cell超域不得称不可行。
12. Hamilton另核K1、K2平手TV1/32、K5锋利TV3/40；非法/零合法count、错sum/bool拒绝。
13. 原12拒绝样例函数全文复用；另核hidden共享、population/fixed initial、同count不能跨floor继承U。
14. 未提交/未执行的纯文本草稿曾误从嵌入字符串匹配helper起点，已改按物理换行；最终八个IO/guard定义原字继承。该自审记录保留，最终template与嵌入重建全同。
15. 正常独立Colab subprocess限定Linux/CPython3.13.18；既有profile观察不保证本次allocation。不向持久kernel施限，不伪改sys/ABI。
16. 科学timeout60s，共享45s/原2M计费work，alarm55s、CPU55/56、AS256MiB、FSIZE1MiB、CORE0、NOFILE32，nice增加5；不抬平台原32MiB FSIZE。
17. LP 96变量/160行/2048非零/32768cells/256pivot不变；2048bit限retained Fraction，临时运算整数可更宽；原parser/evaluator4096bit不改。不承诺1664或真实8×73可完成。
18. 16产物：10 case、generic、unknown_cases、rejections、report、failure、manifest。14普通件各64KiB、后2各16KiB，静态总950272B<1MiB。
19. 继承create-only、<=16尝试、partial预计额、32KiB最终预留、fsync、58s出版门。失败prefix不删；外层60s硬终止仍可缺末JSON。
20. case用finally保当时完整已生成记录。预算不足unknown_resource/exit2，数学/实现不一致failed/exit1；全部固定检验过才passed/exit0。
21. usage在最终出版前；written SHA不是独立回读。ROOT须正常collect逐原字验收。本包不填实际CPU/wall/RSS/primal/dual。
22. request_id=ndu-public-history-flow-lp-colab-20261218-v1；rog源=/home/qian-qi/ndu-public-history-flow-lp-colab-20261218-v1.py；正常独立cwd下fresh out。
23. 普通hepta-compute plan为colab/qiqian/cpu/timeout60并列16artifacts；execute/inspect/collect同id，不绕busy/账号锁，不自动换key。
24. 管理进程plan90/execute600/inspect90/collect300只管路由，不是延长科学窗；管理256MiB/CPU100/nice5保持。
25. collect1114112仅原1MiB科学文件另64KiB日志；CREATE仅四支持字段host/path/data_base64/expected_version=absent。
26. ROOT独占正常stage/plan/execute/collect；作者0候选执行/AST/H/ref，实际allocation/terminal/artifacts全部null。
