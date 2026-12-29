# 四模态训练：两个科学阶段与独立读回执行合同 V2R1

状态：仅源码和静态准备；本 profile 的科学、目标、codec、encoder、native 和训练调用仍为 0。十一核心保持 Stage464 原字。最终源码、执行器与本合同的身份以同批清单为准，实际运行仍需 root 的逐阶段发布绑定。

## 固定问题与来源

固定已曝光 development ordinal 2、3（P18_08、P31_06），按原元数据顺序选取，不按新质量筛样。P17/P37 保留前瞻范围；P25/P30 负结果保留。历史 whole annotation CSV 访问不被删除，不称新 holdout 或人群泛化。

原 23 块 829287 词 owner 固定为 f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66；完整旧 NPZ 原字恢复。独立32词 kernel 只取保存 compact 的 kernel_weight/kernel_bias，不解码旧 G/M。8组 F32 raw/unit pair 来自已有 encoder 返回，提升为 F64，不重跑 encoder、不重新归一化。

公开16文件144846 B 已由 root 检验。receipt 是18238 B、SHA c12206ba14ec460a0a4a0a4aa1728640e99d1ac77a35aa461d75b191b27c4e02；新观察 identity 必须由原 media.admit_packet 实际返回。

新增生成残差16140词：共享与 Direct 同有16120个实际输出参数；共享另有20个物理 drive 参数及115个 critic 参数。不能把输出容量相同扩张为全部参数或实际训练 FLOPs 相同。

## A → R → operator release → B

A、B是两个科学作业；R是独立只读验收作业，不增加科学矩阵。

- A：inputs74＋generation1028＝1102次命名调用；两行各16 static subset＋8 signed paid endpoint，共48 bundles/192完整 payload。0目标、0native、0训练；完整typed和byte seal后结束正常作业。固定handoff标签 mm4.stage_a.complete_generation_return。
- R：读取A实际normal四控件、完整science/control两档，逐成员CRC/SHA/EOF、全部typed原件与192 payload；恢复同一handoff的27类字段/数组/顺序/别名，并与原保存字完整比较。不新构造 owner、不替换已有 identity，不运行 forward、codec、native、目标或 optimizer。恢复后的 Owner.validate、table.verify_closed、kernel.check 会重算已有 seal/hash 完整性；此项另列，不能称所有 seal 调用为 0。R失败不能由A的passed覆盖。
- root：只有A和R的实际正常终态、档案及读回均通过后，才从desktop受控搬运2 descriptor＋8 target。该operator I/O单独记2＋8完整source返回和10安装验证读，不冒称项目目标接触为0。
- B：重新准入A与R真实原件，恢复A图，不重放A生成；一次科学目标释放，baseline评分、新shared和独立Direct两提案，再生成shared192＋Direct128并完整评分比较。

A的192是本次第一次科学释放前输出；后320属于post-supervision development。不能把512全部称为blind。B的ledger严格绑定A job/result/generation identity及R job/result，验证operator source access发生在独立读回成功之后。A授权不自动授予B。

## 实际生成、训练与独立Direct

每full endpoint实际root input/initial/readout/four heads后运行四root残差；16静态子集复用这些合法中间值，但各自真正compose/serialize/decode。不能声称16次head。

T/I/A/V四离散动作各两个原innovation分支，每支真实16 q.step；末state进入原learned readout/four heads，再进入选中模态残差。其余三模态carry previous output。所有stencil/slot/raw head/output/codec原返回保留。该有限动作模型不自动等于连续Merton资源份额。

初始新增残差和critic为确定性全零，只初始化新参数。释放后的baseline目标只留内存；共享与Direct独立构造一个同时生效的有界提案，步长1/16、逐块L∞归一化、盒投影，无LP/FD/全局VJP/重试或额外搜索。

T使用最多4个输入缺失ASCII位置的有限byte-Levenshtein标签，再给保存特征上的softmax surrogate负梯度。I/A/V使用实际raw/可见stencil和缺失坐标的bounded Huber raw surrogate。所有目标原整数返回、归一化/atanh/截断返回保留，不把代理梯度当hard codec真导数。

共享每模态用root和该模态两个paid终点，两行共6个样本；Direct仅两行root。实际训练分别41和18个命名调用。二者同输出残差容量、同允许推理预算、各一步，但实际训练工作不同，不能声称已求得全局最优Direct。

Drive对比是固定硬收益的预注册启发式方向。critic两次PB只给固定状态、event law、费用与hard payoff下的routing部分梯度；不含物理/初值/生成器或event law的总导数。接受必须用新全部同时生效输出的actual hard quality与recursive NDU/external CE；不能只凭分块正交、margin或surrogate loss。

## 效用、费用、停止与比较

原ψ/state/driver和旧owner所有参数冻结。baseline_score与shared各用一个fresh worker、8个LINEARIZE，没有旧primal/factor复用。recursive NDU的C0/action/context链与full physical-path external CE分别计算、分别保存后验。

旧PRICE名义1/2000、static/dynamic base6/7、Emit9、Refine18、setup、visible copy和extra-root词逐项映射；9×PRICE及18×PRICE按原F64乘积字解释为Fraction，其他名义有理费用与F64部分明确分开。新增每whole-modal block1单位和critic1单位是新profile规范效用价格，不称已测硬件时间。所有离线枚举、训练、fsync、读回、归档另记实际成本。

constant static bypass无critic；可见Stop支付已经运行的四root模块和critic，但不付额外1单位dynamic入口；continuation才支付dynamic7与Refine18。root共费和critic各一次在C0外，terminal费在C0内。不能利用非现金可加C0搬移费用制造增益。

完整有限菜单50项：baseline16静态＋policy、shared16静态＋policy、Direct16静态。每static模式对两行使用同一个mask，不部署target oracle。普通保存F64比较要求CE不降且NDU较原static提高超过2^-24，否则保留incumbent。动态不优、候选不改hard bytes或全部不合格均是有效完整结果。无生产自动采用、无全图IEEE或严格实数增益证书。

## 完整矩阵与保全

A 1102；B targets22＋saved-score463＋training59＋shared1491＋Direct749＋summary1＝2785；总3887命名调用。baseline完整1491等于A generation1028＋B score463。两个native成功callback各39：
worker-start2＋HELLO2＋8×(LINEARIZE request/return2＋scalar request/return2)＋QUIT2＋terminal1。
总16LINEARIZE、0VJP/FD/LP/encoder/compile；两个full合计512 ticks，6root，38 readout/four-head，56actuator，128hard reward。

每相位含admission/final-ledger各1：
A inputs152＋generation2216＝2368；
B targets49＋score976＋training171＋shared3187＋Direct1597＋summary5＝5985；
合计8353逻辑回调。物理分片/frame数按真实返回报告。每个逻辑ACK都需所有分片/索引实际flush/fsync/readback，不用pending marker冒充durable。

每phase独立Store，最终总结果只引用closed manifests，不把完整百万节点图再复制为一个总图。旧物理图250k及Store3GiB门保留；新lossless分片每逻辑≤1M节点，完整顺序、类型、别名、数组字节都保留。

## 拟定资源上限

这些是待根审阅的上限，不是已测耗用或完成保证。

A：science work600s、child780s、normal900s、raw3.5GiB、science ZIP4GiB、现场free24GiB。
B：science allowance为1200s减实际A work；B准入/完整A读回已用时间也扣除。child1320s、normal1470s、raw5.5GiB、ZIP6GiB、现场free14GiB。
R：独立只读480s、normal600s、raw64MiB、archive128MiB；其元数据I/O单列，不算3887数学调用。
所有主进程AS≤2GiB、CPU1/nice15；native各20/25 CPU秒和128MiB是逐进程门，不是全进程树合计CPU。每流2MiB；外控制ZIP256MiB。operator等待独立于科学work。

每个失败保存原请求、实际返回、异常、已完成前缀和source-after，原key不自动重启，门不因结果放宽。B不在A/R失败下读取新私有目标或运行模型。最终实际source publication、input/normal/qualification绑定由root完成后唯一启动。

## 原件、恢复与运行边界

本地中断时的 IMPLEMENTATION_CONTRACT_ZH.md 实际不存在；工作区恢复后先核验，再由保留的 8526 B 远端草稿重新写入本合同。远端草稿 SHA256 ae7a4e78dc9a872d318561561ce37c795a0b87c4d395dd88c727effd445bd48d 原样保留，不将此前未知写入记成成功。

retention 四模块和27类 registry 逐字继承冻结 manifest e7facd4e91171cc12c9371f66c3e89c0aa95e45f3f36b3ea4ee09d033af9c12e；其实际 pure8 资格须由 root 绑定。A、R、B 分别有独立 normal key/output/publication，不共享自动执行授权。

R 的原始输出64MiB门在归档前对全部实际文件生效，新增 FILE_MANIFEST 属独立128MiB归档上限。其真实耗时和 I/O 单列，不假称 A+B1200s包含这个独立只读正常作业。A/B输出和归档的最后完整回读也属于实际 normal 总耗时，不以科学work结束替代完整作业成功。


## V2R1 独立修订

原 a89e91d61ad8b4a2057d23fed335fd3e36ed6fd5871f696bba25f0a73914004c 包保持 HOLD，未正常准备、未启动 A/R/B。完整 peer 指出的两处首次目标入口错误已在本独立源修正：TargetIO 与实际 baseline_generation 192 seal 使用同一相位；TargetIO 显式接收实际准入返回的 operator_release，核对完整2+8转运与独立 R 的同一 generation identity，不再读取不存在的 operator_preparation。首次目标快照移入已有失败记录 try，成功回调矩阵不变。

R 的 zero 声明限于新 owner 构造/identity 替换及科学重放。GraphView.restore_live 的原零 forward/seal/sampling 字段只适用于该恢复函数；后续既有 seal/hash 完整性重算单独保存并验收。新远端根及三个 normal key 均使用 v2r1 后缀。数学、四模态11核心、retention四件、训练方向、费用、3887调用、512输出和全部资源门均不变。
