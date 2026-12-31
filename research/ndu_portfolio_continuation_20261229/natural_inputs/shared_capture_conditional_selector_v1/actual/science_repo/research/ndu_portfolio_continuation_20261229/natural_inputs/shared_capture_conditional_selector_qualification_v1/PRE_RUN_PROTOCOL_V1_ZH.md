# 真实同 capture 条件 NDU 选择器：完整资格协议 V1

## 状态、问题与不可外推范围

这是新资格源码的预声明，SOURCE_ONLY；尚未导入或执行本包、Torch、候选图、数值根、native、媒体准备或训练。它将已审 selector V2 接到原实际 JointOwner/JointForward 和原 image/video decoder。旧数据、旧核、旧结果及 selector V1 均不改。新资格须经 root 源码/实际输入/运输独审后，由 runtime 单一执行。

目标严格限于一个固定过去特征 cell 内，10 个可执行、前加载、并行固定计划：image absent/present × video first 0..4 outputs。每个计划有8个实际 generation/WAIT 槽，随后真实 cleanup/close。不同 interleaving 会改变贴现/费用；本轮不枚举它们，也不因没有新外部观测就宣称全调度最优。known-past image copy 是目录外的合法实测参照。只比较冻结像素评分与原声明费用，不称通用语义质量、自然全局最优或已学真实 critic。

每次NDU仅在 setup 之后的实际 controller+decision 两票 admission 成功后读取 train bank、验证本 capture 的过去、计算特征、建图及调用原native。native 始终 DENY_ALL；owner事务负责真实权限、资源、版本、snapshot/outbox。决策成员物理四轴quote为0，独立计选择固定费、owner操作费、实际native工作单位和宿主墙钟；绝不把0NN解释为0CPU。

## 先决、来源及信息隔离

selector核心源为 source V2 / generation 384ca841151c9cd948baf0a8111fa14bfbdf710e050a452a5038917e93e90dff；原13Py/3文档固定，唯一修正为 terminal_ticks 的空求和使用 Fraction(0)，确保 image0_video0 与 image1_video0 全有理。本资格实际建图/独立参考必须覆盖这两个计划。

同capture data源固定58件，freeze 248ef289ae44395f31eb1bc013a990169437b67501fc3d6d164bc37d113edc1d。资格开始之前必须已有原34个capture/window0的真实完整采集、独立terminal评分以及21行 train_bank。政策目录只含past0..3和已知frame3灰度裁剪；future4..7只在独立scorer目录。各文件的真实bytes/SHA与bank canonical digest由一次另行批准的实际输入封存提供，当前不填造。

原native是已通过26有效+22拒绝、36 Fraction/139 Decimal的23738064 B ELF，SHA16c438c52bee83a2459d6a69160c3bb1ee5e16b1080e5aafa8ef8f60e558aab2；保留该source/QUALIFICATION/FINAL_SCIENCE_RECEIPT，不为本轮重编、重复旧科学或扩大原门。其单文件超过普通Colab private4MiB上限，不拆binary、不提高cap，不把不兼容路线称busy；runtime按真实合同选正常兼容路线，必要时使用已授权ROG。

代码的 ActualInputs 外部manifest钉住collection/scorer原件，但选择之前仅读无future标签的collection先决、policy元数据与实际train bank。SCORER_RECEIPT含验证/测试损失，故其深层检查明确推迟到全部选择/轨迹封存后；future文件完整身份复核同样在封存后。PaidDecisionAdapter仅接到当前past与训练bank，不接收终端scorer返回值。本版是受信单线程API的信息流合同，不冒称操作系统秘密隔离或对恶意代码的访问控制。

## 固定真实请求与调用预算

按次序固定 bear/train、blackswan/validation、bmx-trees/test、scooter-black/test 的window0；皆为已有开发数据，不是新外部确认。train bear在估计时排除自身。排除后空cell必须保留unsupported、已付3次owner操作及unknown value，不替换capture、不合并cell、不改阈值；覆盖门false与执行完成分开。

每个支持请求依次真实执行NDU路径与五基线：no_output_wait_to_deadline、image_only、video_only、original_full_parallel、known_image_copy_and_video。每条路径新owner、独立完整Binding；common_problem逐字段比较相同capture/past/model/物理限制/评分/时标，不能删来源字段冒称完整Binding相同。模型只加载一次、原权重FP32/CPU、eval与requires_grad状态固定；每case及整轮核参数、flags、RNG。

全支持时24条普通真实路径；bear再执行一次独立崩溃/恢复同路径，不再另跑普通bear。四请求NDU最多40个learned roots；五基线每请求0+2+8+10+8=28；恢复最多10，合计最多162。对应完整四轴的保守模型上界为41354752 denseMAC、162 learned roots、7980 events、888896实际输出逻辑B；任何实际prefix均按hooks/quotes逐项记账，而非把上界当已运行值。copy自身0learned root、输出3136B；实际两次clone共6272B及验证/序列化/存储/宿主费用保留，不记入神经MAC。

每支持请求正好两个native组，各5计划；bear恢复原运行再两个；一个真实收费失败注入再一个。总尝试上界11，成功原件按唯一 invocation directory/RECEIPT计数，不能累加stop时重复附带的factory/history。纯parser/owner拒绝不执行native。每个原native内部仍30s、1e7 ticks、2MiB输入/8MiB输出；host单次communicate45s。目录最优选取实际跨组全部lower/upper，含终端floor误差1e-10，报告模型gap≤1e-8才可选。

## 执行、恢复与失败资格

qualification_owner建立真实四成员 controller/image/video/decision；setup一票，选择两票，之后每槽controller加实际服务成员，所有动作先admit再进入stem/decoder。独立pre-hooks读取实际pending batch和全相关process票，检查remaining=initial−所有已预留cost。每次成功后保留owner/四成员frontier/cursor/实际history。readout只取本模型历史，原输出经durable outbox读回，读回不新增owner费用。cleanup包含所有unfinished模型和decision，close真实提交后才结束。

每个成功NDUpaid plan立即再调用一次plan，必须在新费用/NN/native之前拒绝且实际owner/RNG/参数/flags/read-log不变。20个独立owner拒绝：epoch/revision/state、非法control、非零coordinator、恢复的5个Binding字段、缺成员、未admit调用、资源不足、copy四种错误、非零decision票、pending恢复、错bound past。两个故意pending失败fixture共6个owner操作，保留1 denseMAC预留但实际NN0；它们不混入策略成本表，也不称这1预留为物理执行。

另一次故障在真实admission后调用原native一次，输入明确无效。必须观察started=true、正返回码、确切错误 qualified native returned nonzero、decision poison、owner失败及不退款；随后local retry与owner restore都拒绝且全状态不变。无法从失败原件确认的总W/value为null，固定费与已保留owner次数仍保存。

固定bear支持时在slot0实际complete_batch返回frontiers之后、JointForward更新本地状态之前exit77。读取真实snapshots并核payload/state SHA：DB conditional_slot=1，本地=0。fresh进程仅得到原DB、相同policy metadata和9个原model资产；6个raw policy文件、bank/native均不提供。四成员epoch各+1，revision/state/status/Binding不变，持久value/已付W不变。余7槽实际执行，raw/native次数0，后继原NN按实际hooks记账；不能写成0NN。最终输出、选择、generation区间、W、setup、资源和操作数与普通bear一致。bear不支持则恢复coverage missing，不另选capture。

纯接口拒绝在封存后执行37条：7 bank元数据错误、1明确标记的合成空cell元数据fixture、5 query错误、5持久value错误、4 step错误、15 native输出错误。合成fixture仅将拷贝bank的全部features置cell0后查询cell1，以触发确切unsupported分支；它不经过实际factory、不被当成真实capture/bank证据、从不反馈策略，原bank字节不改。每例先保留输入，再比较真实owner/模型计量/参数/flags/RNG/native原件身份；必须拒绝且全部不变。真实空cell覆盖仍取固定四请求的结果，不能由此fixture补成支持。

## 先封存，再独立数值和真实终端审计

所有24实际选择/输出及bear恢复完成、guard/failure证据保留后，先写一次不可覆盖SELECTION_SEAL，绑定原native输入/输出/RECEIPT/VALIDATION、真实RESULT、owner/费用/输出SHA、源码freeze。部署代码不导入参考。只有seal之后，qualification_numeric才导入独立Decimal100/Fraction参考；所有参考输入来自已冻结train loss bits和原图，不喂解析解给solver，不按结果挑输入。

每个支持NDUpath的两图：独立解析原profile/8层费用/完整paired终端，独立逐动作/逐STATE最优值及选定policy递归包围；再逐一独立评价10个quantized与unquantized计划，验证both k=0、floor误差和跨组regret。每case312次固定280二分根，100位，残差≤1e-70；native端点对照容差1e-60。全支持含bear恢复共1560次参考根、50计划、10个k0。这里的Decimal数值对照不是新正式浮点全误差定理；部署严格向外界沿原已资格native。

独立score子进程不导入Torch/NumPy，只在seal后读当前真实future4..7；按实际output entries核F32字节/shape/order/SHA，缺失项损失1。所有共享神经prefix与原同capture完整collector输出SHA逐项一致，copy是不同函数，其已知past图像MSE必须0。每path独立重算实际费用，既评价同一个插件经验law的generation/full-setup，也单列真实单capture ex-post像素分数及确定点效用；后者不是条件分布或风险估计。

full setup使用同一outer h逆且各自真实固定费/owner/native W；native_work=0只表示无native算法ticks，基线Python建表、验证和全部host成本仍实测。每path18次独立根，全24paths432次；两后验审核合计最多1992个参考根，0新增native/NN。审计自身成本独立计时、不反向塞进已决定setup形成自引用。每请求报告NDU对五真实基线中最佳完整费用值的差，负值照实保存，正优势不作为通过门。

图像已知past的当前真实重建误差是确定量，插件用cell平均作点估计，不把跨capture图像方差收为未来风险。视频四维误差按同capture成对原子，保留covariance。真实full-past条件核误差/独立统计置信界均null；21train参与decoder训练，不套独立Hoeffding。估计图的有限最优、完整费用比较、实际算法成本、真实single-capture误差是四个分别报告的结论。

## 资源、保留和执行门

完整科学树固定600s；full内部540s，crash100s/host105s，resume85s/host90s，score115s/host120s，均共享同一次outer截止而非相加为新预算。1实际CPU、每process AS16GiB、实际cgroup总2GiB，入口和每fresh子进程读回limits与成员关系；Torch2.9.1+cpu、Python3.12.3、单thread/interop。native不另建session，完整进程树由另审transport的原subreaper控制；失败/超时不重试，全部停稳后才最终hash/打包。

结果使用EXCL+fsync不可覆盖写；普通异常逐字段保留live owner、部分hook/native/trace、primary traceback，取证失败附录不覆盖首异常。硬kill不能保证恢复未提交物理工作，unknown不猜。输入、输出Tensor/像素、DB及sidecar、fresh复制权重全部私有；公开仅明确数值/费用/资源/身份/拒绝/源码清单，详见ARTIFACT_CONTRACT。每JSON4MiB、单失败context1MiB、native原输出8MiB等已有源界不能静默提高。任何归档/分卷均须满足同一次正式job的单件/总字节/数量cap；不可拆多job绕过，也不可删失败原件。完整source/input/RUN/transport需额外末审；此包没有实际RUN许可或结果。
