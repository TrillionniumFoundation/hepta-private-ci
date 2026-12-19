# Q1保存H2树：预固定affine-yz只读reference合同

本候选只计算已经保存的数值记录，不导入归档M/T/codec，不生成媒体、不选权重、不执行Rust，也不修改原CE∧B决定。
已读当前affine core 1504ec8113fdb711c79f2dd6a654448e18d07fd4全文400行；原T a7a224d1490d709f61f760cd1213bbcb05403793与codec1e6ede的构树/质量/费用范围及W f0d5d3f的实际保存接口。
正常草稿修正保留：κ=4超出core的|κ|≤1/4，未执行；最终冻结κ∈{0,1/4}，不扩大core。T旧schema由W实际扩为neural-media-complete-tree-payload-v1，本源按实际W输出核验。

## 1. 固定输入与参数

ZIP恰22907415B、SHA d6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87。
外层ARTIFACT_MANIFEST.json恰18826B、SHA c94587908cbfb8714233b185589e0bb9df6120c1d9247196cbbc7ef9e5fdf4e3（Git e1f96f393b716caf43ac8b45cb52069e1ce56945）。
119成员＋manifest＝120文件、原字总38832479B。32棵树的独立bytes/SHA全部嵌入源，合2286115B；另外只读取1954B原decision和53289B原verification作为角色/来源数据。
四cohort依次train_initial、round_01/actual、eval_initial、eval_final，各8个固定context；每树9node、76payload元数据、73leaf、8first_branch。
Δ=1/64秒，n=15625µs，r=0，β∈{0,1}/秒，κ∈{0,1/4}/sqrt(秒)；四profile顺序为(0,0),(0,1/4),(1,0),(1,1/4)，不根据train/eval数值选择。
每个generation action条件下原σ各1/2，W=σ/8：Q16 p=32768，W=±8192，β=0/65536，κ=0/16384；E W=0、E W²=Δ完全精确。
ell=1+κW为1或1±1/32，d=1/(1+βΔ)为1或64/65；两个tilt均正，原支持不变。
冻结utility费用c0=10/64（root新左端启动费）、c1=5/64（首generation右端）、c2=4/64（次generation右端）；Q32 raw为671088640、335544320、268435456。
Δ是预设scheme时间、费用是原目标中的utility charge；不宣称已测物理时长/硬件花费，不把离线搜索CPU加进旧目标。

## 2. 有限步含义与必要等式

条件在已选中的generation action上，ξ_±=v_±−c，Z=E[ξW]/Δ=4(ξ_+−ξ_-)。
因此U=d·E[ell·ξ]=(Eξ+ΔκZ)/(1+βΔ)，恰为core的隐式g(y,z)=−βy+κz步；64/65不是连续exp(−Δ)。
二原子点值余量ξ−Eξ−ZW恰0；不把区间余量或整个STOP混合的余量冒称0/连续PRP。
\[
 V_{h1}=\pi_{\rm stop}G_{h1}+\sum_b\pi_b\,d E_\tau[\ell_\tau(G_{\rm leaf}-4/64)],
\]
\[
 V_0=-10/64+\pi_{\rm stop}G_0+\sum_a\pi_a\,d E_\sigma[\ell_\sigma(V_{h1}-5/64)].
\]
先按保存count/16随机选action，给定公共history的action随机源须与下一chance创新条件独立；generation选中后Δ已知，STOP立即终结且不调用core。
这定义随机化semi-Markov有限组合。总时长可为0、Δ、2Δ；整个STOP/generation混合不是同一已知Δ的BSDE步，禁止以平均时长替代或伪改RandomMacro标签。
β=κ=0时逐层展开，root逐路径费用为(10,15,19)/64，故每树V0严格等于Σ_leaf count/1024·(G−fee)，八context再等权平均。
源重新用保存的四payload quality核G=Σq/8+min(q)/2，核fee/reward及原nearest-even reward_q32_raw；不重新解码/打分2432份媒体。
原T对FAIL直接reward=-1，因此本候选要求全部canonical complete；任何FAIL/非法STOP/费用不一致都报错保留前缀，绝不丢概率或改奖励。
固定βκ0等式属于未量化E[R]，不是η=1 CE；不把新profile数值作为旧训练接受结果。


## 3. 数值reference与原请求域

终端G先以floor/ceil作Q32外包；每generation的continuation区间先减右端费，再按正ell求U上下界并外向Q32。
Z负W项使用上端点作下界、下端点作上界；随后每个actor的count/16外部混合再次外向Q32，root启动费只在最终左端扣一次。
每层精确Fraction真值必须落在对应区间；所有Q32端点核i64范围。complete G∈[0,1]给Vh1∈[-1/16,1]、V0∈[-19/64,54/64]，因此正常continuation远在core[-64,64]域内。
保存quality一般不是Q32点。Fraction结果是同公式的精确有理延拓；这些值应由原Rust区间请求包含，但这里没有执行Rust/context授权/owner代码，也没有制造native receipt。
原费用未知/Pending不得当0；本次只接受完整固定费用口径和all-complete原件，原始费用标签/digest本身不证明实测成本。

## 4. 完整性、产物及执行入口

每树核原branch次序j=2a+1_{σ=+1}、node j+1、stop_leaf 1+9j及四对refine_leaf。
逐叶重建payload_ids/path/depth和count：64k_stop、2k_a l_stop、k_a l_b，sum=1024。相同公共history须保相同保存actor，不把σ或隐藏context变成策略输入。
原HOLD/accepted ef11…与拒绝proposal95899…分离；verification和decision都从原ZIP逐SHA读取。eval_initial与eval_final同checkpoint且每context四profile真值/外包精确相等，否则失败。
应生成128个tree-profile、4608个generation U/Z记录；另32个input identity、128个root结果、16个cohort mean、4个train差，加header/final共4790行JSONL。
steps含完整U/Z真有理、输入ξ和continuation外包、输出Q32界；32树媒体没有重生成，所有诊断都不是新acceptance决定。
仅正常执行这个独立源码，stdin是≤4096B JSON的三个I/O字段：zip（实际已收完整本地路径）、output（新的绝对文件路径）、source_sha256（冻结源码SHA）。
源码自读核SHA；数据参数全硬编码，I/O路径不能修改β/κ/Δ/样本/费用。建议正常python -I -S -B -u执行，由ROOT选择并记录实际解释器；此包没有H请求或权限操作。
输入ZIP同一个打开句柄前后完整SHA/size；120成员无重复名且目录size全核，32树/2元数据JSON各自完整SHA和ZIP CRC检查。不解压到文件系统，不从归档加载源码。
其它原件只由完整ZIP与outer manifest绑定，不将这次32树计算冒称重新核过120成员独立内容SHA或2432 payload codec评分。

## 5. 硬界、失败与实际范围

只直接import zipfile/hashlib/json/Fraction；源码≤65536B、单输入成员≤4MiB；无网络、子进程、Torch、模型、RNG、求解器或AST。
保留的每个Fraction分子/分母≤4096bit，受检结果/序列化检查累计≤2000000；该计数不是每一个Python整数指令或CPU时间。
两个4096bit分量运算可临时产生约8193bit整数，Q32缩放可临时达4128bit；不伪称临时整数也始终4096bit。超域即失败，不静默近似。
输出单create-only文件≤8MiB，每JSONL行≤65536B，平时保留8192B失败尾记录空间；所有已写行保留，容量/位长/结构错误不改成完成。
完整成功需final.passed=true、进程exit0及完整输出回读SHA相等；硬外部中断或I/O错误可能没有完整final，此时只有未完成前缀。
无内部时钟/资源系统调用，有限work/字节界不能替代ROOT外层监督；实际wall/CPU/RSS和全部数值结果当前未知，未填0。
连续模型/离散化/critic/owner误差均未知、DENY_ALL；固定有限树不等于连续总体或共享NN全局最优。本包未执行，无模型/solver/AST/H/ref。
