# Mixed96 20项有限边界独立静审

## 结论

本次完整读11件冻结源及8件关键原始依赖，未发现固定20项必然失败、把意外异常判通过或扩大模型权限的确定阻断。0 import/AST/资格/Fraction程序/模型/NPZ/LP/Git/新进程；只文件读取、字节摘要和人工源码/符号复核，不声称20项实际通过。

源根：/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_boundary_review_v1。
SOURCE_MANIFEST.json：1307 B / 0fd3f55919db186d3315d894c41b15abeca3be579c0f411ff2e34cd5087f1e53。11件42748 B首末全文相同，本地重算SHA与工具一致；关键8依赖与声明pin一致，详见SOURCE_BINDINGS.json。

## 原检查器和预期

fixed_sparse实际调用未改check_saved.check，未手填passed。原checker核逆矩阵、32列/3行、字典序、tau/M/gamma、择列、全Bz/根内积/支持；rank0也强制B全零。三个显式基对应z=e0、(1,1)、(-2^-1074,1)，gamma=1；不运行rank搜索/LP。额外fixture_scope位于允许的顶层，certificate精确字段仍满足原checker。

old_slot实际调用原certificate/verify_saved/old_form/old_verify；四单位正行对应cost=-e0，原rows将成本变成负MAC正行。k0/k7的旧步是1/16、1/2048，半裕量1/32、1/4096。两套共8个ProofArithmetic实例，仅合成对象，无真实来源冒充。

| 项 | 独立预期依据 |
|---|---|
| T01 | 单新坐标精确+1/16，旧裕量和新根存活皆真。 |
| T02 | 不活动坐标31的-0逐字复制，合格。 |
| T03 | -1/16+1/16精确为零，原nearest要求+0，合格。 |
| T04 | 2^49的ULP=1/8，半ULP=1/16；偶中点回旧字，无内向，新根存活假。 |
| T05 | 奇中点先上舍入，再恰一次内向回旧字，新根存活假。 |
| T06 | B质量=(2,-2)，z=(1,1)，原新字(2^53,0)实际步(0,1/16)；新质量-1/8加旧1/16=-1/16，低于1/32；新根存活真但整体假。 |
| T07 | 首理想步-2^-1078舍入-0；次步1/16，新负MAC为+2^-1078，旧裕量不破坏，合格。 |
| T08 | 最大有限字+1/16仍是原有限字，新根存活假；此项不等于实际溢出测试。 |
| T09 | k7 scale=1/128，新步1/2048，合格。 |
| T10 | 错role SHA→same_STEP600_new_bias_words。 |
| T11 | 非规范0x0p+0→canonical_finite_binary64。 |
| T12 | 错checked gamma 2→same_positive_sparse_root_gamma。 |
| T13 | 改旧字但不改实际步→preserved_old_actual_word_steps，先于SHA门。 |
| T14 | 保存rounded伪造1/8→saved_RN_even_neighbor。 |
| T15 | 伪造不必要内向→one_inward_step_only。 |
| T16 | 整数0换False→完整递归类型比较拒绝。 |
| T17 | off-support -0换+0→zero_coordinate_copies_all_original_bits。 |
| T18 | 保存actual_steps换零→完整重构/类型比较拒绝。 |
| T19 | 1<<32768实际32769位，原Book先计returned/max_bits，再拒returned_fraction_bit_cap。 |
| T20 | 1<<4096实际4097位，原inputs(raw_input=True)先拒bounded_positive_denominator，未靠后续行高度门。 |

计数相符：9 formed+verify=5合格+4不合格，10准确标签API拒绝，1直接bit拒绝；form/verify各14尝试9返回；3次实际原sparse checker。四个合法不合格对象仍须原verify返回False，不能与异常拒绝混同。

## 收尾与资源

全case先置not_run；意外失败即停止。负例只接受准确错误标签和complete=false；全局TimeoutError不在捕获类型内，局部deadline即使是RuntimeError也因标签不同失败。T19只接受returned_fraction_bit_cap。

三个fixture、旧proof/slot和mixed API都保留各自finally成本。窄范围限制：T19的cost只在预期bit拒绝分支保存；若该小段遇到其它意外异常，全run失败/总时间仍有，局部cost可能缺失，必须保持未知而非填0；不构成通过分支。

源/runtime首末核对；已核字节加载不改sys.path，不导入NumPy/Torch/模型/sparse solver。runtime只沿原范围读取NumPy/stdlib身份，非完整Torch审计。无子进程或真实参数变更。

H60s/256MiB/CPU100；work45s/final55s；每API前12s余量。原Book10s/50000 Fraction/200000 operations/32768返回位/4096输入位，旧ProofArithmetic20000/16384位不变。总API上限不保证全套一定完成，超限必须真实失败。

RESULT写前4MiB门，fsync后完整读回；MANIFEST同样读回。最终严格两件，8MiB/4文件上限；final scan和stdout flush后核55s。首错与cleanup错误分离；较早RESULT.passed不能覆盖末尾H非零。验收仍须真实H0、双EOF、完整持久确认。本审不加执行门或框架，也未干预Root的24构造验证。
