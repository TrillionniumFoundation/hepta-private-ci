# v3：原E6的147参数真实写回、严格比较与失败回滚
## 结论

本轮把v1/v2的新增残差子系统推进到实际已有参数：直接编辑原E6的w2前三行和b2前三项，保留原状态编码、belief、terminal decoder及其他参数；真实保存、重载完整checkpoint、执行原Actor和实际失败回滚均已完成。Direct对固定二次代理的实际保存参数达到约1e−14的全局最优差距证书，显著小于同目标4096步Adam的约.002差距。

模型质量没有因此通过验收。新的64个test world中，selected Direct相对E6的均值略升，但调用次数和尾风险同时增加，原NDU式J下降；selected Adam的mean/risk/calls三门均失败。两个research staging候选已自动恢复为原172,222B gzip的完整before bytes，原候选、全14臂结果和所有失败门保留。没有生产采用，也没有证明无梯度编辑优于传统训练。

## 冻结、隔离与运行来源

预注册先推送到hepta-private-ci/main的61ff275323f68a5f520acc704f79b832ab46025c，完整PROTOCOL.json远端回读与本地一致：92e49767ee21056f70d0c089ac52e8128aefe40284f01abb3a67c24b0b1fde3e。随后才开始科学运行。固定19份源码、原半径、ridge、四价格、三alpha、32/16/64 split和所有选择门均未改变。

正式Colab上传成功，但plan因NO_READY_ACCOUNT/AUTH_KEYRING_LOCKED失败；最终三个Colab账户均locked，三个Kaggle账户均HTTP_ERROR/ready=false，未派发科学execute。root据这些正式收据授权本地有界fallback。同一冻结cloud_entry和私有packet原样执行四阶段，真实设置单CPU、nice15、CPU soft45/hard46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、core0，全部阶段exit0并在限内。实际环境Python3.12.16、NumPy2.3.5、OpenBLAS0.3.30单线程、zlib1.4；后续阶段与fit严格核对。

fit及select只读剥离nominal的161,922B实验base。选择seal生成后，materialize才加载完整原E6并按已封存recipe重建full checkpoint。新test seed在seal及full物化收据核验之后生成。independent law只作评价，动作始终由learned模型和真实保存Actor生成；它是独立nominal CTMC模拟law，不能等同市场真值或新Pocket4交易。

## 数学与机器语义合同

编辑支持集为3×(48+1)=147个已有坐标，原w1/b1、第四belief行、tables及其他字段受保护。固定R=708199901541993/1125899906842624，ridge=1/65536，eta=1。调用影子价格lambda={0,1/64,1/16,1/4}仅用于teacher；alpha={.25,.5,1}只在固定菜单选择。真实评价仍用J=mean−pooled CVaR95(loss)/4−inclusive calls/100。

teacher固定原F64合法terminal winner与最低索引tie，设其score为m、风险效用为U_t，风险正尺度为A，continuation目标为m+(E[V_lambda(next)]−U_t)/A。三块Gram共用一个全147维球乘子，Direct用EVD/一维乘子求解，没有优化梯度；Adam对同一冻结二次目标做每lambda4096步。双方都包含同样的teacher构造、相同半径、固定alpha菜单和真实参数评价。

写回使用真实F64加法；actual delta逐词以Fraction(saved)−Fraction(before)计算，不先做浮点相减。实际球约束和实际二次目标另立证书，planned及realized均保留。证明对象是编译后的F64 Gram/RHS所定义的精确实数二次问题，不是整个网络动作/NDU的全局最优。

每个unique checkpoint和world均重跑原NumpyPolicy.predict的w1/tanh/w2/b2/sigmoid/decoder；仅缓存完全受保护的represent输出，并以三个完全未缓存predict逐词资格检查。full物化另作72次原Actor比较。zero147与原E6在完整gzip、全部64个world动作字节及两个law的PMF完全相同。8个raw和4个selected/noprice命名臂都实际改变147个保存坐标。

## Direct与Adam的同目标代理比较

以下是实际写回后的目标和对共同有效下界的gap。planned证书、实际Fraction范数及完整LDL证明在原工件中保留。

| lambda | Direct realized objective | Direct gap | Adam realized objective | Adam gap |
|---|---:|---:|---:|---:|
| 0 | 0.025833247344 | 7.43e-15 | 0.027826370152 | 0.001993123 |
| 1/64 | 0.025302878143 | 7.482e-15 | 0.027294123405 | 0.001991245 |
| 1/16 | 0.024425236753 | 7.871e-15 | 0.026394064386 | 0.001968828 |
| 1/4 | 0.025439790438 | 1.036e-14 | 0.028018925519 | 0.002579135 |

## 选择与冻结候选

16个新selection world上，各方法只在mean不低于E6、pooled CVaR95不高于E6、inclusive calls不高于E6的候选中按原J选择。完整24菜单候选和每个失败门保留；没有根据test重新选择。

| 命名臂 | 封存选择 |
|---|---|
| selected Direct | lambda=1/16，alpha=.5 |
| selected Adam | lambda=0，alpha=.25 |
| noPrice Direct | lambda=0，alpha=.25 |
| noPrice Adam | lambda=0，alpha=.25，与selected Adam相同checkpoint |

selection的E6 mean=.157748842、CVaR=1.194036248、calls=3.110744844、J=−.171867669。selected Direct为mean=.187897785、CVaR=1.189887104、calls=3.009398049、J=−.139667971；selected Adam为mean=.185282499、CVaR=1.191719534、calls=3.077856341、J=−.143425948，选择时三门均通过。seal SHA为0425d40d619667f7815957ab610751bc04caf19b296a2c0e3a95eecfa7ee77f9；full物化SHA为cf25ff4f0f4929548fe4a2b453449860d42263b4de8aff0e08b7dc845b88501a。

## 全14臂新测试结果

l0/l1/l2/l3分别表示lambda=0、1/64、1/16、1/4。raw固定alpha=1；selected/noprice是上述selection封存结果。CVaR和calls越低越好，mean和J越高越好。表中小数便于阅读；原结果保留精确有理数或其身份与严格浮点包围区间。

### Learned law

| 臂 | mean | pooled CVaR95 | inclusive calls | J |
|---|---:|---:|---:|---:|
| e6 | 0.201976212 | 1.171182435 | 3.063051889 | -0.121449916 |
| zero147 | 0.201976212 | 1.171182435 | 3.063051889 | -0.121449916 |
| direct_l0_raw | 0.211669341 | 1.238972836 | 5.742915843 | -0.155503027 |
| adam_l0_raw | 0.192372229 | 1.246629976 | 5.504203459 | -0.174327300 |
| direct_l1_raw | 0.204719302 | 1.234280092 | 5.446176386 | -0.158312484 |
| adam_l1_raw | 0.190889547 | 1.242988832 | 5.383374037 | -0.173691401 |
| direct_l2_raw | 0.190873806 | 1.208142931 | 4.376585884 | -0.154927786 |
| adam_l2_raw | 0.182414764 | 1.207819562 | 4.480371629 | -0.164343843 |
| direct_l3_raw | 0.127308925 | 1.059854900 | 1.463892862 | -0.152293729 |
| adam_l3_raw | 0.145110963 | 1.058237162 | 2.196358499 | -0.141411913 |
| selected_direct | 0.203041819 | 1.211174627 | 3.852532365 | -0.138277161 |
| selected_adam | 0.199435717 | 1.216798430 | 3.868607169 | -0.143449962 |
| noprice_direct | 0.200653338 | 1.224620802 | 3.800312007 | -0.143504982 |
| noprice_adam | 0.199435717 | 1.216798430 | 3.868607169 | -0.143449962 |

### Independent law

| 臂 | mean | pooled CVaR95 | inclusive calls | J |
|---|---:|---:|---:|---:|
| e6 | 0.087624244 | 1.172934420 | 3.057973438 | -0.236189096 |
| zero147 | 0.087624244 | 1.172934420 | 3.057973438 | -0.236189096 |
| direct_l0_raw | 0.110844706 | 1.242347075 | 5.756729320 | -0.257309356 |
| adam_l0_raw | 0.086259972 | 1.250278644 | 5.517887767 | -0.281488567 |
| direct_l1_raw | 0.099908100 | 1.235001743 | 5.456882379 | -0.263411159 |
| adam_l1_raw | 0.085933137 | 1.246047369 | 5.397263568 | -0.279551340 |
| direct_l2_raw | 0.068841254 | 1.211739317 | 4.386412162 | -0.277957697 |
| adam_l2_raw | 0.062952406 | 1.211199007 | 4.482090508 | -0.284668251 |
| direct_l3_raw | 0.003708733 | 1.066305550 | 1.464577023 | -0.277513425 |
| adam_l3_raw | 0.020207205 | 1.059940228 | 2.196555187 | -0.266743404 |
| selected_direct | 0.088421564 | 1.214576972 | 3.859198140 | -0.253814661 |
| selected_adam | 0.087495240 | 1.220278822 | 3.868088293 | -0.256255349 |
| noprice_direct | 0.085378612 | 1.228298239 | 3.800839517 | -0.259704343 |
| noprice_adam | 0.087495240 | 1.220278822 | 3.868088293 | -0.256255349 |

在这组有限64-world混合上，所有12个非baseline命名编辑臂的J均低于E6，两种law均如此。不能把点估计当成总体劣化证明；它足以否定本轮“已满足质量门”的说法。selected Direct在37/64个world的最终PMF与E6相同，但只有7/64个world全部state action bytes相同；selected Adam分别为40/64和10/64，不能把根结果相同误称内部电路相同。

## 预注册配对统计与主比较

4,000次whole-world配对bootstrap对所有候选/law共用权重，每次先混合PMF再重算CVaR。下列是pointwise近似95% percentile区间，条件于已冻结模型与选择；不包含训练随机性，也不是同时多重比较保证。mean/calls另保存Hoeffding界，区间较宽，不据此宣称总体非劣。

| Independent law比较 | 指标 | 配对差 | pointwise 95%区间 |
|---|---|---:|---|
| selected_direct minus selected_adam | mean | +0.000926324 | [-0.009168928, +0.011008263] |
| selected_direct minus selected_adam | pooled_CVaR95 | -0.005701850 | [-0.030983106, +0.023719314] |
| selected_direct minus selected_adam | calls | -0.008890153 | [-0.157181091, +0.142518109] |
| selected_direct minus selected_adam | J | +0.002440688 | [-0.012424809, +0.016016206] |
| selected_direct minus e6 | mean | +0.000797320 | [-0.028130602, +0.023810844] |
| selected_direct minus e6 | pooled_CVaR95 | +0.041642552 | [+0.015253639, +0.078308769] |
| selected_direct minus e6 | calls | +0.801224702 | [+0.420613925, +1.208300970] |
| selected_direct minus e6 | J | -0.017625565 | [-0.047939869, +0.005766083] |
| selected_adam minus e6 | mean | -0.000129004 | [-0.029070787, +0.022645060] |
| selected_adam minus e6 | pooled_CVaR95 | +0.047344402 | [+0.015174499, +0.089651221] |
| selected_adam minus e6 | calls | +0.810114855 | [+0.450799660, +1.227197464] |
| selected_adam minus e6 | J | -0.020066253 | [-0.049242452, +0.003502701] |
| selected_direct minus noprice_direct | mean | +0.003042952 | [-0.004970630, +0.011783756] |
| selected_direct minus noprice_direct | pooled_CVaR95 | -0.013721267 | [-0.032482999, +0.002768494] |
| selected_direct minus noprice_direct | calls | +0.058358623 | [-0.042970782, +0.187907934] |
| selected_direct minus noprice_direct | J | +0.005889682 | [-0.003904089, +0.016408179] |
主比较selected Direct−selected Adam的J差约+.00244，但区间跨0，不支持Direct模型质量优胜。Direct相对E6的mean差约+.000797同样跨0，而calls差约+.801225、CVaR差约+.041643的pointwise区间为正。影子价格版本相对noPrice Direct的J差约+.00589但区间仍跨0，也不能把离散菜单说成预算最优对偶解。

## 实际拒绝与字节回滚

selected Direct在learned和independent两law上均通过mean门、失败risk/calls门；selected Adam两law均失败mean/risk/calls门。自动拒绝后，两个staged文件都恢复为原完整E6的172,222B gzip，SHA为da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。inverse返回已核验before bytes，不通过减delta恢复。

被拒绝的immutable full candidate仍保留：Direct为162,022B、SHA aceda1cc5d8e85126374beba5f3684babda4ba3c10151e51eb9a104990dc8408；Adam为162,024B、SHA c0cd7b22e28c08eb99d997c7546275bbcdffbe195b70929707c41dc50e11d190。RESULT和STATISTICS始终报告原候选，不将回滚后的baseline重新当候选计算。这是实际科学质量失败触发的research staging回滚，未修改Pocket4/生产Owner。

## 完整成本与执行范围

| 阶段 | 本地外层CPU秒 | wall秒 | 峰值RSS KiB |
|---|---:|---:|---:|
| evaluate | 37.606551 | 37.803609 | 130672 |
| fit | 17.550332 | 17.659709 | 41200 |
| materialize | 5.492622 | 6.128398 | 37220 |
| select | 22.411548 | 22.889011 | 69964 |

四阶段总CPU=83.061052158秒，总阶段wall=84.480726909秒。包含源码解包、NumPy加载、全部科学阶段和结果打包；不含外部dispatch、准备、审稿、独立功能资格。四次Direct solver合计0.011101761秒，四次Adam合计0.463866940秒，精确LDL=1.982689084秒，证书/真实写回=2.504363008秒，统计=0.558510730秒。solver时间差不能当成端到端算力节省。

fit使用15,803个physical encoder rows、16,526个augmented states、66,104次精确teacher argmax检查。selection使用7,615个physical rows，191,575次真实原predict（含1,200次未缓存资格），400次候选-world评价。test使用28,341个physical rows、29,826个augmented states，342,396次真实原predict（含2,304次未缓存资格）；896次logical candidate-world评价中128次仅复用完整checkpoint字节相同者，768次实际unique checkpoint-world评价。raw参数、原预测和模型质量均未用新增残差评分替代。

## 已闭合与仍未闭合的问题

已闭合的是：原147坐标真正写回、zero identity、实际圆整差球约束、planned/realized证书分开、原Actor执行、fit/nominal隔离、seal后full物化与fresh test、完整失败臂保留、真实整gzip回滚，以及same-objective fixed-head Direct/Adam比较的执行证据。

仍未闭合的是：符合原mean/risk/calls三预算的端到端质量提升，原编码器/固定terminal域之外的可修复范围，对Pocket4当前模型的外推，以及全规模训练的公平替代证明。当前比较只覆盖该固定头部和4096步Adam，不代表所有传统训练方法。

另有只读TRAIN结构见证：两个实际state的hidden49+mask相同但lambda1/4 teacher的唯一最优动作相反，详见HEAD147_STATE_ALIAS_SCOPE.zh.md。它证明147固定表示域不能逐状态完整实现teacher；两处在该world的teacher根占用均为0，不能据此推断正根损失。WSP规划器应记录这种支持集限制，而非无限增加同域优化步数。

## 可复核工件

- HEAD147_V3_RESULT.public.json：全臂数值、全部selection门、完整统计、成本、编辑与回滚收据。
- HEAD147_V3_EXECUTION_ORIGIN.json：预注册commit、云路由失败边界、本地外层身份与资源限额。
- head147_v3_local_run/evaluate/work-head147-v3-evaluate/experiment/：完整最终实验目录；包含PROTOCOL、FIT_COMPLETE、FIT_DETAILS、CANDIDATES_SEALED、FULL_MATERIALIZATION、TEST_PMF_RECORDS、RESULT、STATISTICS、RESEARCH_ROLLBACK_RECEIPT及所有不可变checkpoint/recipe。
- head147_v3_local_run/{fit,select,materialize,evaluate}/results/：每阶段原双zip和wrapper receipt；同目录LOCAL_STAGE_COMPLETE.json及stdout/stderr保留。
- head147_v3/：冻结科学源码；后处理报告脚本独立放置，不改变19份源码pin。

本报告没有调参、重新选择、删除失败臂或重采测试。后续新方法必须另行预注册并使用新的选择/测试world。

