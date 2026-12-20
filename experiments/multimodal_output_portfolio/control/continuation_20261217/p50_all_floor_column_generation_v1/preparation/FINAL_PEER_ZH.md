# P50 全质量底线求解器与正常载体：最终独立静态审阅

## 结论与范围

最终 solver b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd（973 行、48,415 B）及 launcher be71809d535ae5835b1ba8d7d4a1bd18b795dc11（342 行、16,165 B）在本次已读数学、保存数据接口、资源和发布范围内无剩余静态阻断。此结论不是运行、完成、LP 最优值或 NN 可实现性的结果；作者准备态及全部实际结果仍未补填。

独立全文读取原 solver bbcdf48872a6a3a77697693730dccceb4aa855b6 的 893 行，再对最终 25 组新增/替换逐行读审、正逆重建全文；38 个顶层函数原字相同，5 个顶层函数改变，其中 pivot/solve_root 仅计量名称替换，数值主体不变。最终 carrier 342 行、INPUT、RUN、PROCESS、114 行合同与预算全文均已读。未导入/运行候选、旧 operator、interval core、DP、LP、模型或 exp/log，未作 AST/编译/CI/H/ref 操作。

最终 INPUT 为 1f228a7e63e9d468874104504a033b0b79709fb0；RUN e3c0850621a9cee0600db2fb39ab312f88dd90d5；PROCESS 54eefbda531f9cd0fd7edd53514c06ab644c4cd3；合同 9ddbcadaca10c80528cf07b204ebae799675d09f；预算 f4956b4b6e908aa6f7d4ff9945d5a76cca295aaf。完整 25 组差分 a54a232822fb4122b23f8427b5fd20b6dc0981ff、EOF 单差 5148f0b7f2c3184f03065747f7198d1237e887dc、carrier 11 组差分 300e18cced74e4b2d83355dbb8e080cc02744c93 均独立全文正反相等。

## 数学与原矩阵接线

P50 的两个局部顶点族、稳定排序及 A/B 两支的非负局部乘子同 e96401ed638b6f35183fbf2f5e0f81f72aa97a33 的已审推导一致。local_p50 对五列与 RHS 作精确相等核。允许任意有理 modified cost；未假定它为正。

每根仍为 45 个 occupancy，public/feature 分别为 14/29 条 equality。270 条局部不等式是 45 minmass、45 cap 和 180 ordered pair；再保留四条原条件质量底线。child reach 为对应 root-action occupancy 的一半。相同策略 sibling 的 cost 先平均再作局部最小化；alias 行 u_plus-u_minus 的自由乘子取 (d_plus-d_minus)/2，符号与两列相抵关系正确。完整 lifted dual 再独立对全部原列逐项比较，不以 DP 返回值替代列核。

master 每列是 (1,Q_0,Q_1,Q_2,Q_3)，四 slack 为 (0,-e_m)，cost 为 0；所以 slack reduced cost 是相应 quality dual，完成已有列/slack 的负 reduced cost 清理后才要求 lambda>=0 并调用 pricing。初始 baseline 不需是 P50 极点：它是已验证可行列，连四 slack 组成可逆 B0，实际 x_B=(1,Q_baseline-kappa)。固定 B0 的 lex 扰动和 ratio 向量沿每次 basis inverse 更新；没有重置扰动、实际改动 kappa，或把最负 entering 规则称为 Bland。

price 的 t>v 明确拒绝。只有 t=v、当前混合完整 primal 满足所有 E、270 局部行和四 floor、完整 dual 可行且 c-minus primal=dual，才闭合此根。全四 floor 同时成立，不预设单 active multiplier，也不沿用旧有限 lambda 菜单作为完整最优性依据。每个最终 c-plus 都是在同一混合 primal 上计算；全局每域八根只乘一次 1/8。该包输出成本上下界，不新算 log，也不把 c-minus 的精确 LP 最优自动说成真实指数目标精确最优。

两域及所有候选均绑定固定 677d 生成器和原 95899 的 32 条 kappa。P50 类仅是已声明理想/新增 ratio-guard 类；保存 baseline 的 P50 可行性不认证旧未设 guard 的整个 F32 actor 类。whole-policy 混合不保证实际 D16 单表或 115 个共享参数可实现，源码与合同对此均保留否定范围。

## 位长、计量与保存来源

独立重推并用纯 BigInt 复核 D<2^62、H=1024D<2^72、S=2^202、120H^4<2^295、120SH^4<2^497、720SH^4<2^500、8S(120H^4)^8<2^2565。五行整数化 basis 的 Cramer 界独立于旧单活跃算法；quality dual 的 H 因子与行分母相消后，新的 DP/lift 端点仍在合同的保守 root 1024 位范围。八根同-primal 成本共同分母界适用单独 4096 位 guard。具体 Gauss–Jordan/交叉乘法仍分别受规范结果及 8192 位临时整数门约束，本文没有证明任何输入一定在时间/操作/输出预算内完成。

128 pricing、512 pivot、128 新列、2,000,000 checked-fraction-results 为固定总门。后者不计所有 Fraction 构造、比较、取负、整数和 I/O；修订已准确命名。attempted 在 BEGIN 写入之前递增，verified_saved 才对应已完整写入 END 的成功进展，失败 prefix 不应把 attempt 当完成次数。

本次另以独立标准库字节读取核验本地 10 个准备文件及 10 个已保存输入原件，共 1,321,948 B 输入，逐 bytes/SHA256/Git 与冻结 INPUT/请求相等。没有重新计算 cache 指数或旧 LP。prior manifest 的程序重验范围是八个选定原件，feature 与其它针由 INPUT 独立绑定；不声称重读旧完整 20 件/所有原始公共 history。原始 public/feature 拓扑和旧 baseline 的数学与 saved-data 前门沿已有独审。

## 已闭合的发布与异常问题

保留原 bbcdf/676011 预执行负历史：资源异常原来可能误称 INVALID；旧计量名称过宽；旧 receipt 的 input_files_modified:false 缺整任务后像；旧 same-primal-cplus 旗标未区别未完成根；原 stream seal 未按实际长度重计总量。最终源均已按真实检查范围收口，MemoryError/资源 OSError/其它执行异常为 UNKNOWN，明确数据或证书断言仍 INVALID_INPUT_OR_CERTIFICATE。

最末次发现的具体问题是 676011 只记录 JSONL 缺 LF，却仍可能继续 complete publication。最终 b380a46 新增两行：非空 stream 末字节不是 LF 立即抛 Unknown(incomplete_jsonl_record)。此两行已独立正反精确复原，不改数值算法。

最终 seal 将实际目录名与已登记输出名比对，对两个 append 流以同一 O_NOFOLLOW fd 重读实际 bytes、SHA、Git、尾 LF、七项 stat、单文件 cap，并据实际长度重算总量；其它未记账文件拒绝。append 中断若留下半条 JSONL，或新文件部分写入而尚未登记，不得发完整 child manifest，外层 finally 只保 UNKNOWN_PUBLICATION_PREFIX 和既有字节。若一次 append 实际完整落盘而随后内存计量未完成，seal 可恢复真实大小/身份；科学完成计数仍按原异常位置解释，不能补造 END 或 solver 成功。

seal 后最终报告写入再失败同样不会得到完整 manifest/正常成功。RESULT 的 publication_complete:false 是报告生成时状态，最终成功发布由 manifest、父逐件读回及正常终态共同决定。输入保证限于每件 intake 的完整 SHA 和同 fd stat，程序不写输入；不再声称结束时全部输入后像已经重验。

## 一父一子与实际资源边界

carrier 全文与旧 9e2db537 的 11 组差分正逆一致。唯一 child 用完整绝对 argv、-I -S -B -u、Python 3.12.16，shell=False/start_new_session；父正常命令与 RUN/PROCESS 的 argv 均相等，source/input 字节及 hash 全绑定。

子 active CPU140、RLIMIT150/151、active wall170、alarm175；父监督 child180秒，TERM2秒+KILL3秒同一 cleanup 窗，parent200秒自退出。父 AS soft128/hard256 MiB、CPU soft20/hard151；子 AS256 MiB，继承单 CPU/nice>=15。它们是逐进程限制，不是总256 MiB cgroup 限制。

child 21 件 cap 合14,986,204 B，硬累计16 MiB；父6件cap合1,179,648 B、硬累计2 MiB，两者声明 cap 合16,165,852 B。父逐件核 child manifest namespace、实际 bytes/SHA/Git、累计量、实际 argv、exit、source/input hash及一致状态。EXACT_ALL_ROOTS_CLOSED 必须完整21件和子0退出；缺 manifest 或发布 prefix 保未知，不能据父进程完成把科学未知改为成功。

## 审阅记录

附 205 条独立文本、JSON、身份和 BigInt 边界检查，全部通过；这些不是 205 次科学试验，也不替代新求解的实际结果。原负审保留在上文，没有执行候选来复现。ROOT 仍是唯一 launcher 和 ref writer。当前没有需要再改 operative 源的本范围问题。
