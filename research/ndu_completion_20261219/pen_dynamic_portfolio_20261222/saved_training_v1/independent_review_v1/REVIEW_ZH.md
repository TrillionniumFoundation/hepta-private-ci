# PEN 两阶段 saved-only 训练与评分桥接独立源码审阅

## 结论与身份

在本次明确限定的源码、数学接合和静态计量范围内，未发现需要阻止当前冻结包正常路径执行的确定缺陷。无需因本审改变科学核、两份新 Python 源码或最终元数据。此结论不是实际资格通过、拟合成功、校准改善或原生动态执行通过。

被审最终 INDEX：736be524ac0c51b17a0a9cb9b647625c0cffa861，13715 B，SHA256 51bb87c82735307a5560aabf76231943bfdda26cfa7f005978f023476a4d62e4。
被审 MF：0793c9c564f5c592e32c1ee73bd995b3f742168b，6934 B，SHA256 7745f6cdcb3b4383d6f07639d2a33b5d82e8abdc931464a85ef7b25d5327eb6a。
冻结科学父 INDEX：a66856cf89bf62abad44a0abd582b9ffa712b2be。
入口父：run_saved_stop_readout.py / b1b1c902059dd2fc88d1a107b08e6468037a3bf3。

42 个不同 Git 对象、424785 B 在首末两次完整读取中逐字相同。31 个最终 payload 为293960 B；加最终 INDEX/MF为33件314609 B。运行源是21成员加SOURCE_FREEZE，共22件232409 B。审阅的额外对象是科学父、定义/计划和精确差分父源；不能把42件说成运行源。

本审只使用 Git完整对象读取、不可变审阅对象写入、文本/JSON/哈希/整数计数及精确差分。未调用候选函数，未做Python解析/导入、八例运行、NumPy/BLAS、训练、模型、Owner、H、宿主操作、普通ref写入或任何UJI数据/标签/结果读取。

## 1. 科学目标和真正的阶段冻结

定位：pen_dynamic_two_stage.py（1b0eb6ff65297982399f4208f3c212cf58c91c4a）L170–278；pen_dynamic_saved.py（7cc4d86eb6b8949371699ebc496444c699f1206a）L209–245；run_saved_dynamic.py（1beced5653e74721b5c3d150c07d35dc7f5c5482）L148–166、264–280。

三次拟合的参数目录固定为：
- suffix64：两个候选终点84/66；
- suffix46：两个候选终点66/48；
- root44：先选择到64或46，随后执行对应已经冻结的suffix选择。

训练API仅接受B256，即原fit pairs[256,512)、global digits[512,1024)。每个stage为224维输入、225维含截距设计、6个输出；lambda=1，只惩罚slopes，截距不惩罚。原_ridge签名与新调用一致，三次均是一份225×225矩阵、6列RHS，没有cal/test拟合参数或候选搜索。

每个末端标签向量是同一原pair上的三项：joint exp(-5r)、左错误指示、右错误指示，其中r=(correctL+correctR)/2。三项保持共同pair索引，不用两个边际相乘替代联合错误。训练moment原子是原FIT固定F64字，不被称为数学exp的逐位准确值；最终评分另用原exp160外包。

STAGE64真实write_new/flush/fsync/close、父目录fsync/close和完整原字回读成功后，freeze回调才返回其pin；STAGE46相同。根目标随后按冻结suffix的实际side选择取terminal[i,left_choice]及terminal[i,1+right_choice]，未重新按真实标签取最优终点。根44只拟合一次。STAGE44和DYNAMIC同样持久化，DYNAMIC完整reimport并逐块等于三个stage原字。完整FIT写完后才调用cal。

这项顺序解决的是本次拟合目标固定及其保存接合，不证明拟合器达到全局最优。suffix和root使用同一B数据产生经验targets，其in-sample误差不是独立验证误差或统一Bellman残差界。算法参数类的pasting闭合、状态充分性和一般递归NDU最优性均未由本包证明。

## 2. Teacher、数据分工和索引接合

定位：pen_dynamic_saved.py L33–53、161–208；原pen_pair_verify.py（5150e3dbbdd4f4aac245beb70a10b3a86d83aa98）；原pen_backoff_saved_inputs.py（f8016216c5a33ba22081cfa8009e50ba7d6dbd8e）。

原37件输入目录和所有pins保持不变。本次消费13件元数据及16件Teacher分片，合计29件、13401302 B一遍；八个test分片没有调用。源明确承认完整INFERENCE/LABELS/QUALITY包含历史已暴露的cal/test材料。因此“只用B拟合”是算法入参隔离，不是这些文件在物理上从未读取；FAMILY的exposed_test_read=false应依最终PLAN的明确限定理解为本次无test分片/新test执行。不得据该简短字段宣称盲测。UJI不在本包的输入根或回调目录。

Projection先逐行调用原Teacher，再接stop4/6/8的voltage/filtered/sum/last四数组；stop4与common_four严格逐字相等。原Teacher验证输入字节、全1280顺序行、Emitted成功状态、原15维付费操作、spikes、stop、loader及原完整stdout/footer。Projection共享原Teacher工作表，未另造可通过footer的独立计数。数组存于全局row.index，再reshape为640pair；B与cal切片分别是[256,512)和[512,640)。

Teacher的post-Emit状态是保存的数值观察，不能变成未经付费的Ready恢复。本包没有调用PortfolioSession/原生forward，因此未获得计算节省或完整实际资源资格。未来native必须从真实begin/Refine/paidEmit走完同一输入和选择路径。

永久HEADS的14168 B /6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27已在固定源/头头部/数据digest中绑定。只使用新stop4/6 F64头；stop8使用原已付F32输出。没有再拟合decoder。原HEADS失败校准、原science H1/QUALITY=false和reconciliation成功的不同含义保持分开。

## 3. 校准：同一根μ、联合矩和两个独立风险门

定位：pen_dynamic_two_stage.py L280–331；原pen_constrained_backoff.py（bf08e33166929c42cb980e983518fd22f1d3eaaa）的gate；pen_dynamic_saved.py L226–260。

cal128只接收唯一已冻结candidate。实际预测全部完成后，标签才进入外部评估；标签不进入feature、Stage.predict或choose。静态对照在既定84/66/48中选择：先要求相对hybrid48两个错误support非增，再按robust moment interval upper和固定arm tie选取。源码明确这不是“真实值最优”证书。

每次比较的整个经验权重族是μ_j=(511/512)U_128+(1/512)δ_j。joint moment差先合并相同exp参数的带符号系数，再用原exp160上下界向外代入。若第k个正确数原子的总差为D_k、顶点j指示差为d_jk，则系数为(511D_k+128d_jk)/(512·128)。负系数使用反向区间端点，保持相关原子的抵消。单输出差d_i的support是(511Σd_i+128max d_i)/(512·128)。

候选必须同时通过candidate_vs_static和candidate_vs_anchor48；两次都要求joint moment差的全部顶点上界严格小于0，且左、右错误support各≤0。候选不是只凭预测风险比较或联合scalar得到真实风险资格。局部clip后的三个预测分数仍只是估计器，不是置信界，也不自动组成一致的4格联合条件分布。

本包使用固定终端entropic任务。一般非线性recursive-NDU的driver、stopped-segment算子、条件风险资本和非矩形根不确定集不能用这里的终端评分替代。四次gate均在同一根μ目录上比较，没有对64/46各自重新选择最坏μ。

若校准不通过，consumer正常返回cal_rejected_parked；完整H0可以表示一次合规的负结果。后续原生运行的外部合同要求adopted=true，不能把execution_passed=true当质量通过。没有人口保证、独立泛化或完整物理成本通过。

## 4. 四对保存参考和实际原生接口的边界

定位：pen_dynamic_saved.py L60–136、161–174、191–194、241–246；ARTIFACT_INTERFACE.json的SAVED_PARITY/native_future_mapping。

固定参考为pair256..259，对应global digits512..519，来自teacher_06每片80行的rows32..39。该全局位置与本次B数组local0..3、FIT.head_records局部pair索引一致；没有复用旧pair0/local0错误，也没有把原生失败actual输出回填成参考。

每对参考只在已冻结bundle上重算两次顺序critic预测；224特征为raw32再左右实际stage192个F32词精确升为F64。两次阶段为44和实际选择到达的64或46。保存六个raw/clipped score词及side。终态新stop4/6 head词复用本次FIT完整head_records；stop8复用原Teacher付费F32logits，原生参考生成没有新增head预测。

参考feature的F32 sum/8用明确整数round-to-nearest-even转换，保留负零、正规/次正规边界，再拼last。其代数与既定RNE序相符；本次静态审阅未执行全FENV或原生词对照。所有真实native numerical profile、路线执行、trained parity、完整费用和最终外部交付仍为后续实际条件。

即使cal拒绝，四个预先声明B参考仍可作为诊断保存，但candidate_adopted为false且不授予运行被拒策略的权限。未来native加载器的原FIT是science_numpy_v1/FIT.json 13686 B /1311fd2f1b8810d09f8b7096703b5cd370e895ee4e39ab10ac49ca5747c48bde，不能用本次新FIT替换target-loader来源。

## 5. 源冻结、运行时、输出保存与失败

入口完整pin核源码、SOURCE_FREEZE、AUTH和byte reader后才加载本地payload。源目录精确21成员加freeze，运行15个Python code bindings及14个本地module路径逐一一致。AUTH模板仍approved=false、source_publication=null；请求中的最终AUTH SHA待Root填其完整已批准原字。新source/output/AUTH路径不覆盖旧source或失败原件。

原NumPy Epoch先于NumPy导入检查固定critical files，之后完整loaded modules/maps文件字节和实际线程/舍入设置首末比较。原recovered_runtime只复用Reader定义，未调用旧Torch/旧venv的runtime_check；显式当前NumPy绑定仍是原接受profile。目录/内容漂移会拒绝，不能由静态审阅预判当前机器可用。

所有save是固定名、create-only，先登记attempt和字节，再write/fsync/full-readback，完成后才返回pin。十一件资格/科学输出在RESULT前再次全读并核同metadata。尾读只覆盖真正visited的29件，不为“完整性”打开未访问test分片。HEADS、来源、AUTH和profile也完整首末核同。

RESULT序列化前脱离可变输出/consumer内存；后续write记账不会改磁盘RESULT字节。MANIFEST、最终stdout、原H终态和双EOF必须联合接受。RESULT先写出的execution_passed=true不是对后续fsync/close/超时的豁免：任何晚期异常走outer失败出口，H不得按早期字段视为成功。已有首错不被cleanup覆盖，部分已写文件和attempt记录保留，无重试/覆盖/自动扩大帽。

限定：八例run_checks的局部passed列表只有正常返回才交外层；意外断言时外层保started/returned和原异常，并不承诺持久化内部每一条已过断言。硬kill也不保证当前RAM数值前缀已flush。完整成功门和源合同没有以这些未保存内容宣称通过。

## 6. 独立静态计量和精确父差分

入口14 hunks +91/−53、runtime metadata2 hunks +4/−4，合计16 hunks +95/−57，正反均逐字重构。旧、新EOF都保留LF。科学两新文件create patch为2 hunks +441/−0，同样正反逐字相等。十三份原saved父源和三份科学父源在最终map原字复用。

独立重算正常路径：
- source/AUTH首末46 opens；profile2；HEADS2；saved29件首末58；输出即时回读13和前RESULT复核11；共132。
- 在完整1MiB分块加EOF、AUTH≤65536及全部文件上限下，283 read calls、53943796请求B、53943664返回B上界。小于192 opens/4096 calls/128MiB普通门。
- 13输出逐件帽合计19567544 B；写总帽明确16MiB→32MiB，RESULT明确6MiB→12MiB，16次write cap不变。该差量是明示新预算，未假定免费。
- 原byte reader的128MiB是返回字节门，外层按每件expected bytes+1预约。若发生任意短读，重复request总量并非上述正常数；4096次且每次≤1MiB给另一个4GiB请求上界。Epoch另有2GiB请求账，bootstrap另≤196611。不得把混合计量字段解释成每个系统read request总量只有128MiB。
- 三次normal-equation dot terms预约39916800，residual dot terms911250；fit标准化坐标172032；三个stage与bundle保存86968 B。
- fit/cal/reference共1032次feature、776次critic prediction；critic乘/加各1042944；1536次新头预测，头乘/加各737280。cal四gate共512顶点、1536原子项、1024错误项。
- 这些是代码显式逻辑账/固定循环上界，不是CPU指令、BLAS内部flop、物理耗时或能耗。源码中的risk比较/clip槽预扣与Python短路的机器实际执行数不能混同。原Teacher、词转换、JSON、哈希、NumPy及I/O费用均未写成零物理成本。

本审独立完成144项字节/metadata/算术关联检查，结果全同；未运行八例或任何训练。H600/work480/final540/512MiB是待实际验证的固定上限，可能阻塞的solve只由外层H提供最终终止边界，并无逐BLAS调用硬反应时限保证。

## 7. 后续接受条件

Root可以在其完整源审和AUTH/材料化程序之后派发唯一冻结入口；此审不产生批准字段。实际接受至少需原H完整终态/双EOF、全输出原字和MANIFEST、资格8完整返回、三次attempt/return、首末runtime/source/输入/HEADS闭合、无first/cleanup/late错误。cal负结果须保留，禁止因不利结果扩菜单、重拟合或调整门。

真实dynamic/native阶段另需accepted training artifacts、cal adopted=true、原模型和HEADS身份、独立新native source/ELF/profile、四对参考的逐字核验及实际两个决策的paid状态/费用记录。本次保存数据桥接没有证明该后继已通过。UJI标签/结果在本审中始终未读。
