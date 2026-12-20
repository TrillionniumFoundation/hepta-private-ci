# 静态交付摘要

已准备等额的 full endpoint 可行性修复 producer；没有运行。唯一科学入口为 repair_shared90.py，明确请求在 PROCESS.json / RUN.js。目标是让原 full endpoint 的少量 guard 违约通过局部参数修正消除，避免把旧半步导出重新命名为升级。

## 已核

- 原 v2 源 908 行全文审阅。36 个函数文本块和最前143行效用代码保持原文；原迭代逆求解、解析Jac、原32κ/24guard、三profile、lift/RNE未改。
- 23 个输入均完整本地读回 size/SHA，规则文件、link_count1、无symlink及读前后版本一致，总2,524,042B。正常静态preflight为844a57。
- 全部579行源差分已分四块审过。新源81272B，SHA5b0a7de3b6db2a99489461b963001e51e31737a32e9f1e11c2b8633d0543eebb；INPUT9191B，SHA9f17f9bb4ae1f7b8b9342b1afb14c7b41d06740c572a06357a1fd326187066a7。
- 原 normal 的27件家族、旧训练status9和当前strict normal都保留。无AST、compile、项目import、科学、H、云或ref操作。

## 实施选择

复用实际v2 full F32头1/14；原两训练同初值、同80iter的事实在admission中核验，新增后处理起点各自不同。每边3个局部QP，目标min ||d||²，固定解析质量Jac、η=2^-20、原域小内裕和局部半径，每轮全7个精确有理数trial，最后115F32完整再评分。QP有限点不可用则零修正且仍全菜单；异常/到限则不完整。两边相同8CPU/12wall帽，总资源沿原25/40和30/31 CPU等限制。

all69候选完整保留；A/B来自mean35件池，C来自NDU35件池。旧强mean控制不隐藏，B>C也保留。新HEADS只有42件，旧27的HEADS/NODE/LIFT以完整正常pin继承；STRICT_FOLLOWUP每角色明确原件或新件整体pin与offset，不假定全部角色来自新HEADS。

## 函数审阅要点

saved_feasible只复核保存的阈值标志与三profile完整性；prior_admission绑定正常历史、全部片段和共同初值；original_endpoint以原完整F32重新数值评分，并验证90维投影。repair_qp对两目标调用同一质量导数routine，使用固定预算和显式返回点检查，status不是最优性。repair_campaign对精确trial重新lift/RNE、保存pre/post距离与全部候选，carry规则只控制数值缺额。combined_selection不跨目标池借点。strict_followup为old/new来源提供全word/90/115/lift证据，并保留当前严格界。main要求两边完整、固定工作计数、全输入后像及11件正常文件。

## 仍需实际证据

不能保证固定QP/回溯菜单找到可行改进，不能预言新分数。完整数值菜单也不是严格证书。旧strict v1固定27/half-ray/A2B2C15；ROOT需要新admission后才能复用原interval kernel，认证最终F32实数law及三profile比较。当前strict主NDU下界仍为6101950862283476080337319/9671406556917033397649408。实际Torch、fine64/Hamilton16以及全局最优性均未由本包闭合。

准备期间纯元数据读取/文本提取失误记录在PREPARATION_HISTORY.json，未被算作科学试验或偷偷删除。输出大小若触及原1MiB/4MiB帽，必须保存明确失败，不得削减家族或扩大限制。
