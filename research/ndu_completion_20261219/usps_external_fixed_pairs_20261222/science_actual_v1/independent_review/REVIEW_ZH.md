# USPS 外部固定三候选：实际 SUMMARY / parent / work 限定独立审阅

## 结论与范围

本次独立审阅未发现已读取元数据之间的确定矛盾。三个原定候选 7103/k4、8207/k6、9301/k4 均完整评估，均值与固定 ε 鲁棒门的结论相同：quality 不下降门失败、pixel error 不上升门失败、MAC 不上升门通过。由于 cheap 门拒绝，原流程没有计算 CE；uniform root CE、robust root CE 和新域 Armijo 均保留未计算状态。程序 H0 说明这一预定评估与保存流程完成，不表示三候选获得科学接受。

独立读取范围为 32 个完整原件，共 2,784,704 B，另直接读取实际 H 状态与 4,769 B stdout / 0 B stderr 的双 EOF。32 件全文均核 SHA；封存前又对每件调用原生 file_info，完整 SHA、bytes 和不可变 version 全同。第二次是原生全文件哈希/身份核验，不冒称第二次向审阅者传回全部正文。

未独立解压 48 个 TRACE、3 个 witness TRACE、48 个 NPZ 或 PARENT_ARRAY_CHECKS.jsonl.gz；145 件 368,278,004 B 的完整库存是从已读取的实际清单逐项接合。下面对父端行级/数组工作给出的是已运行父端记录与固定源码的接合，不冒称又执行了一次行级独立 producer。未启动 H、模型、AD、LP、exp/log、原候选代码或 Git ref 写入。附 READ_IDENTITIES.json 保存完整读取清单、187 项字节/元数据/有理关系检查与准确边界。

## 实际终态与固定来源

实际 job 为 1a2aba86cc6-d253-235a1。独立只读 status 得到整数 exit_code=0、succeeded、output_complete/output_durable/terminal_publication_confirmed 全 true、timed_out/cancelled 全 false；stdout 4,769 B、stderr 0 B，均完整 EOF。request digest 6514f14ddf02507cff219aa8b8a7d09d3711d4858a64346ffae48d18ab523079 来自 Root 已提供的实际派发身份；本次 status 接口本身没有返回 digest，未伪称从该接口重得。

实际根：
/home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1/science_run_v1

主要原件：

| 相对路径 | bytes | SHA256 |
|---|---:|---|
| RESULT.json | 802027 | b11888673553adfa8227e1a7bde86ad0a53431e05cbaa5ae245904baac820e72 |
| MANIFEST.json | 18282 | f87cbf769d14dfaa921d435ba86e9fbdff64ecdea4e4d5029ffcc04fd04f186f |
| science/RESULT.json | 468989 | 6be2ac0b41c80b790a3b8ab166d96fc7e4d79fd0237248a08e31645887604f73 |
| science/DRIVER_RESULT.json | 711006 | f511e628b11d769fdd96ea86bb0f4c562d55858450098449a7269376e0d38d60 |
| science/7103/k4/SUMMARY.json | 78513 | fdc273f8e5a226b7d264d4b08d40b0a215366f86eb74a9faad745c70477c9e0a |
| science/8207/k6/SUMMARY.json | 82838 | 932b47ade9ff102f5e3235397d9411dc633f25fea29415432e8b0eabcaa68702 |
| science/9301/k4/SUMMARY.json | 84930 | 132d59882359a4635630160b81ec52641ff90bf4d82750b968756ca9b79defd3 |

outer 与 driver 的 identity_before/after 完整无损比较相等；大于 JS 安全整数的原 JSON 整数按原十进制字面保存比较，没有经 Number 四舍五入。source.files 的全部 155 项与此前已全文审过的冻结树逐项同 pin；publication 为 024a9bc3a3c280de6f798ed238712e69cddda422，receipt SHA 9618224d0bef40e6cbf99ce3ebf8694405fcfa0f7aa6ea1ddcad44e430dafc93。

记录中的 14 个关键 runtime 文件、703 extra 身份首末相同。本次没有再读取这 717 个当前文件正文；这里只核实际保存身份与前次固定来源。24 项新接口资格的 H 及 RESULT 身份在源/运行准入中完整消费；没有把旧 32 项或本报告的 115 项工作量比较冒充新资格。

输入顺序固定 512 行、索引 0..511、ID 4000000..4000511，来源总行数 7291。所有 seed 的输入身份和逐行 public SHA 接合。原训练 checkpoint/actor/generator 九次读取均返回，首末原输入与数组身份一致。每个模型 21 个 role 只有 theta.image_refiner__0__bias 与 theta.image_refiner__2__bias 两项改变，保持原 32+64 实际字值，三候选 k 从外部评估之前已经固定。没有外部方向搜索、选槽、optimizer 或新 reverse。real_holdout_qualified=false 和 production_adopted=false 均保留。

## SUMMARY 的精确有理关系与负项

审阅只对保存的整数分子/分母做 BigInt 交叉乘积，不调用候选数值模块。核对三组五指标 mean_after−mean_before=mean_delta、整数 MAC delta 一致、负行索引和 ID 完整合法、九个 signed sum=512×signed mean，以及九个鲁棒 support 的原公式。

下表小数仅供阅读，符号结论来自完整有理数：

| 固定候选 | mean Δquality | mean Δpixel_error | mean ΔMAC |
|---|---:|---:|---:|
| 7103/k4 | -1.6837000657e-8 | 1.4738610800e-7 | -8.5784692302e-7 |
| 8207/k6 | -7.1646843122e-9 | 8.6556231843e-8 | -3.6290216363e-7 |
| 9301/k4 | -2.3146327258e-8 | 2.8168476922e-7 | -1.5113399199e-7 |

固定集合为 Wε=(511/512)u+(1/512)Δ，u 是同一完整 512 行上的均匀权重，ε=1/512。对 d∈{−Δquality,+Δpixel_error,+ΔMAC}，逐条核
support(d)=(511·Σd+512·max(d))/262144。
未换成 TV 球，也未将三个种子合并成一个根。

| 固定候选 | support(−Δquality) | support(+Δpixel_error) | support(+ΔMAC) |
|---|---:|---:|---:|
| 7103/k4 | 1.8385012676e-8 | 1.5211632250e-7 | -8.4751810773e-7 |
| 8207/k6 | 7.8691174092e-9 | 8.8634512870e-8 | -3.4403260930e-7 |
| 9301/k4 | 2.4450756776e-8 | 2.8941803706e-7 | -1.1792248489e-7 |

九个精确 support 与保存标志相符。这里是从保存的 sum/max 复核代数恒等式及符号；本轮没有重读 TRACE 来独立重新寻找 512 行最大值。最大值索引均在完整顺序内，且与相应负行清单接合。MAC 的逐输入最大 Δ 为正而其固定 ε support 为负，所以 MAC 结论不是逐输入都下降。

| 固定候选 | quality 下降行 | pixel 上升行 | MAC 上升行 | correctness 下降行 | reward 下降行 |
|---|---:|---:|---:|---:|---:|
| 7103/k4 | 423 | 413 | 59 | 320 | 423 |
| 8207/k6 | 439 | 488 | 133 | 246 | 438 |
| 9301/k4 | 426 | 479 | 207 | 257 | 426 |

三组 CE_lower_nonpositive / CE_upper_negative 的计数为 null，不是 0。9301/k4 的 mean correctness 有极小正差，但 mean quality 为负；二者没有混用。全部八门中每组为 4 false、2 true、2 null，external_eight_conjunction=false 且 external_eight_evaluated=false；第九个新域 Armijo 也为 null/not_evaluated。SUMMARY、独立 DECISION、TRIAL_RESULT、inner/outer/driver 与 H stdout、父端重折叠 decision 全部同一。

## 父端保存值与数组复核的实际接合

三份 TRIAL_RESULT 全 complete/evidence_closed/restored/gradients_clean/observer_restored，failure=null、cleanup_errors=[]，每组 10 个 witness，合计 30。每组 fresh baseline 返回 512 次、16 卷；cache_hits=0、physical_origin_artifact_reused=false、historical_forward_in_new_totals=false。旧训练域 baseline origin 不冒充新外部 forward。

PARENT_INPUT_ADMISSION 与 child 的 24 个来源/48 次首末读取在仅移除四个明确时间字段后相等；返回 bytes、expected/observed pin、完整状态均保留。

PARENT_ARRAY_PLAN 固定 64-member inventory、37 selected members 和三组各 16 卷顺序。实际 parent 记录 48 次 NPZ 完整读取、1,776 次 selected NPY 返回、283,170,816 B 解压 NPY，普通输入读取 101,595,866 B；分别处于 3 GiB / 4 GiB 原帽。26 项 fresh baseline 数组逐行哈希为 39,936 项、264,118,272 B（1536×171952）。3,072 份 staged CE payload 与 1,443,840 law 整数乘积检查不是 CE/exp/log 计算。

父端数组检查 1,536 对行全部完成；无新 model/reward evaluation/exp/log。48 卷 archive pin 逐项与 inner/outer MF 相同，PARENT_ARRAY_CHECKS.jsonl.gz 的 pin 被外层 MF 绑定，原始行流大小 7,677,130 B。未在本轮重新解压该流。potential reward keys=43,008 只是保存数组键的统计，actual evaluated exp keys=0。

三个 role 记录各 2,069 次 role call、4,138 次实际 parameter copy；合计 6,207 / 12,414，复制 payload 4,766,976 B。记录中的两组 candidate member payload SHA 与全部 21-role 绑定、outer candidate 相同。这些复制费用单列，不抵扣物理 forward。

父端 robust 重新折叠记录 9,216 次保存 Fraction 解析、9,261 次 Fraction 操作、18 次整数检查；attempted=returned，最大检查分数 285 bit、原 16,384 bit 帽、first_failure=null。child 与 parent 的完整算术账户及决策相同。PARENT_* 各收尾错误/cleanup 列表为空，未发生以 close 错覆盖 primary 的记录。

WORK_COMPARISON 的 115 个字段逐项 expected=observed、differences=[]，这是工作量核对数量。PARENT_ARRAY_RESULT 与 outer 复述的计数/来源/结果相同；两次报告的 wall/cpu 取样时间略有后移，已明确只允许时间字段差异，没有把它们称为逐字相同。

## 实际费用、库存与收尾

| 实际范围 | forward 返回 | MAC 返回 | dense 返回 | node 返回 |
|---|---:|---:|---:|---:|
| 三组 endpoint 两端 | 3072 | 1985839104 | 1179648 | 433152 |
| 三组原 witness | 30 | 335616 | 246 | 102 |
| 合计 | 3102 | 1986174720 | 1179894 | 433254 |

16 个总计字段均与逐 phase 求和及 parent/H stdout 相同。原有 9,216 reverse API 作为历史来源保留，本轮新增 reverse 为 0；reverse MAC 未给数值，保留 null。新 reward score attempts/returns 为 983,040；CE staged payload 为 39,321,600 B，new_qplus_CE_interval_calls、CE_rows_completed、new_reward_exp_keys 都为 0，interval_work={}。

child 的 130 件库存（含自身 MANIFEST）与 outer 逐 pin 相接。51 个关闭流=48 TRACE+3 witness，保存记录数 1,566；没有 CE_TRACE。父端已完成完整 gzip EOF/行数复核的记录与 child IO 相同，本独审不再冒称独立 EOF 解压。inner tracked write 364,088,789 B，写 RESULT 后为 364,557,778 B；START、DRIVER_RESULT、MANIFEST 由各自外层账务覆盖，没有混入 inner Outputs 计量。outer 144 个清单成员加自身 18,282 B，精确得到 145 件 368,278,004 B，与 H 最终 stdout 的 closed_artifacts 一致。

完整 collector wall 260.637046294 s / CPU 25.321383872 s；driver wall 234.674281601 s / CPU 232.943472419 s；inner science wall 230.264871284 s / CPU 228.923608304 s。这些计时范围重叠且 parent CPU 不含 child CPU，不能相加或当作单一速度指标。原 3000 s supervisor、2400 s child、2640 s owner、2990 s final、2 GiB memory、CPU200、4 GiB output 帽仍为原值。outer actual_child_exit=0，descendant_cleanup 完整、最终 ECHILD、无观察到的遗留后代。

## 仍未建立的结论

本次外部负结果与旧训练域接受可以同时成立。固定 512 行上的均值/ε 门不证明未暴露的总体泛化；real_holdout_qualified 继续 false。未计算的 global NDU/CE 不能因 quality/pixel 失败而自动判为下降，也不能因 H0 或 MAC 下降判为上升。后验 CE 如另获授权，应以同三个固定候选与同保存 joint law 另建明确新增 exp/log 工作阶段，原门和原 not_evaluated 记录不改写。

本报告不扩张为全部 145 文件第二次独立读取、全部 TRACE/NPZ 数值再计算、GPU/硬件正确性或完整生产采用认证。
