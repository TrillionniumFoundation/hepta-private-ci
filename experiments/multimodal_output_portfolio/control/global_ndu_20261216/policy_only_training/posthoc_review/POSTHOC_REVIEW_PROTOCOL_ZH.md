# 单轮 teacher 原 ZIP 的确定性后验核对器

状态：候选源码已创建；尚未 AST、import、读取真实训练制品或执行。原训练触发提交固定为75efa615069a17bffe373022acec822e7348e7e3。本入口不是新训练、MC、trajectory replay 或 CI gate。

## 冻结源码

| 文件 | Git blob | 行数 |
|---|---|---:|
| policy_artifact_io.py | 7fb18ef98bdff95cc589e908c136f1c52496a390 | 228 |
| policy_artifact_numeric.py | 6d777e159841b9b33575dcd06ec3bb1a7b3db480 | 177 |
| verify_policy_round_artifact.py | 9879f77dcbedb3422856765d330df47115811159 | 445 |

建议放在原 policy_only_training/posthoc_review/ 子目录。主程序按同次读取的bytes核两个support的Git blob后执行它们；不加载原actor、utility或训练代码。正文算法范围沿用 POSTHOC_ARTIFACT_REVIEW_PLAN_ZH.md（c854b94391abe990ce73714adbbf9066e6a72465）及 TRACE_SCORE_RECONSTRUCTION_ZH.md（b4b7d16aba1a9db29ca166adc071aaa6ca208d92）。

## 输入与身份

只读取已经通过正常通道取回的一个原ZIP，必须提供其实际外部SHA256、bytes、run_id和artifact_id。RUN、inner source manifest、事件commit固定；源码26pins、原inner15objects、全部ZIP成员/CRC/bytes/SHA/Git blob、两级inner inventory、before/after source记录与原完成回执逐项核对。artifact_id由调用者绑定正常下载回执，不能从ZIP自证远端分配身份。

不下载、不访问API、不执行ZIP中的任何文件、不写原件、不解压到文件系统。允许已审311e语义的canonical零字节普通directory entries，检查duplicate、casefold-prefix和file/dir父子冲突；exact manifest只比较files，不假定GitHub省略目录项。输入ZIP必须为稳定独占的普通canonical文件；开始/结束全量hash不能证明抵抗恶意并发改写再恢复。实际读取依赖该稳定输入合同。

只允许本轮np.savez的NPY1/2、little-endian float64/int64/bool、C-order、预声明shape；不接受object/pickle、未知成员、重复key、非finite或泛化dtype；内层NPZ也只接受普通file和STORED/DEFLATED。外层expected_zip_members须为精确sorted唯一file列表。ZIP最大280MiB（含容器开销），展开payload仍遵守原272MiB；NPZ独立8MiB、JSON2MiB、JSONL单行128KiB等为读取端上限。它们不改变原训练输出/时间预算。

## 执行方式与环境口径

可由Root选择正常已有的CPython3.9.6+标准库或已固定3.12.16入口。此为新的只读核对环境，记录其实际版本；绝不冒充原3.12.16/NumPy2.4.6/Torch2.14.1+cpu训练环境。无依赖安装；要求-I、-B、optimize=0、binary64 Python float。

预期命令（只有取得实际run/artifact/ZIP身份后填值）：

    python -I -B verify_policy_round_artifact.py \
      --zip /absolute/original.zip --zip-sha256 ORIGINAL_SHA256 \
      --zip-bytes ORIGINAL_BYTES --run-id ORIGINAL_RUN_ID \
      --artifact-id ORIGINAL_ARTIFACT_ID --output /absolute/new_review_directory

输出目录必须不存在，父目录先存在；不覆盖旧review。源码/原ZIP前后身份都要相符。这里只给候选命令，没有调用它。外部执行的资源上限由Root根据正常入口在首次调用前固定；本源码只提供字节/shape/count约束，不能冒称已建立进程CPU/AS/deadline隔离。

## 完整检查与失败范围

先遍历原trace，保留实际可解析行数；只有原receipt exit0/group_absent/launches1及result.complete均成立、512+1024+1024+16行完整才进入全量核对。缺失/截断/失败保留unknown或错误；不能把部分2576计为全通过。

硬检查：初始147参数、冻结62坐标、一步LR1更新、候选原SHA；16+16固定prompt/target；三base数组bytes与RNG记录；每event共享U；源码实际Fraction chooser分支；每笔整数budget/合法mask/policy/decoder/refine费用字；last_count覆盖/active-channel更新；每条time/log原序累加；每组实际调用数及trace/NPZ/summary/原result链接。真实static只有16次、无policy、仍收费init/decoder。

源码确实保存policy_features全部16项。它不是从gap重算的假定字段；缺失即失败。_choose也确实在原39a源码中使用Fraction.from_float表示权重及严格阈值比较，核对器不把浮点cumsum替成理想算法。

费用的每笔字和整数ledger严格核，累计货币值另外与exact Fraction费用和比较。后者与Python3.12的sum操作顺序/实现可能有末位差；不把在3.9的数学重组称为原3.12逐字重演。control_time和policy log则按保存的逐次二元加法核对。

## 数值诊断与不接受的范围

另用原保存h和相应incumbent/candidate85坐标重算policy logits/probabilities/selected-log的数值诊断，防止把candidate臂误接到incumbent；不重算physical state。train/incumbent的零logits及合法probabilities逐字相等为硬检查，但不强制exp(logsoftmax)逐字等于理想1/K。

从保存emission重组外部Q；以保存Q/费用重组R；核原utility/partition、描述CE、两组配对差和固定Hoeffding半径。数学函数由当前标准库重算；误差表报告实际最大差和位置，**不设未经证明的容差或数值pass**。

训练85梯度采用原h/p/action、phi0=0，每个selected policy score一次，不加reset score。提供理想1/32权重与冻结degree-one reverse-DP浮点权重两种参考；exact Fraction只精确累加所选表示因子。新math.expm1从保存R求u，原每world Torch u字和backward中间量未保存；不能称它们已恢复，不能从梯度接近推出ideal-law无偏。

normal/Exp逐event字未保存；核对器绑定原共享数组和代码索引合同，但不重算count/gap。因此物理sample与其base的逐world函数等式仍是本只读范围之外。

报告分structural_checks_passed与diagnostic_only，review_complete仅指本次原件核对完成。accepted始终false，paired_numeric_error_bound/sampler_bias_bound仍None。种子、源hash和同一次运行不证明IID或对新prompt泛化；原round_result不修改。

## 原件与收据

新目录只写artifact_review.json，包含实际输入身份、源身份、原状态、各组实际计数、全部85坐标及数学参考、确定性差值和观察边界。失败时仍尽量保留已观察行数/原状态/异常；若原ZIP或关键metadata尚未通过身份门，后续证据留空，绝不生成替代科学结果。原ZIP始终不变。

本候选尚未接收真实artifact，所有数值误差、通过数和训练收益目前均未知。
