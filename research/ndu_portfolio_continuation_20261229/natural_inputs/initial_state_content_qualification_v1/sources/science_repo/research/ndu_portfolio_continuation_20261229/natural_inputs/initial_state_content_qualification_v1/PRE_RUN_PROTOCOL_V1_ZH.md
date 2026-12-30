# 固定初态编码—真实内容—隐式 NDU 资格协议 V1

## 1. 范围

这是一次预注册的源码资格，执行前所有源码、原检查点、输入与既有实际回执必须冻结。测试 image 和 speech 两个相互独立的 train batch4；不把它们称为相同语义 context，也不使用新 holdout 或追加训练。原 HCSN 主体、原 state-only decoder 和原验证选择的 step100 检查点不变；载入 weights_only 验证22个 float32 state_dict Tensor 后，只在 CPU float64 副本执行。新 initializer 为固定种子的未训练 Linear head。没有 optimizer、参数训练更新或 native 调用。

本次分别判断：真实输入是否进入有界初态；初态是否传给真实 HCSN public state 接口；原 decoder 的状态读出是否保留；局部初态导数、终端 NDU 链式导数和有限差分能否分别被观测。局部连通不蕴含长序列终端导数数值可分辨。原图像/语音/视频不利质量与成本结果不变。

## 2. 精确依赖和原输入

24项科学文件包括原内容资格14项逐字依赖、本次7项资格 Python、本协议及2项 root 已审 adapter/conditioner。原标量 V3核心 SHA为74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535；沿原六项已执行标量依赖；另绑定原28-forward QUALIFICATION/RUN、994项公共原件独审和3331项已存 Tensor 独审。这里只核既有 JSON 的身份，不复算其模型或根。

复用8项固定私有文件；INPUT_MANIFEST SHA为3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b。image 固定 train 行0/1/2/3，官方索引31757/9225/47149/11167；speech固定train行0/64/128/192，PCM有效长度3942/3249/3629/3028。原 uint8/PCM16 先按原 float32 归一化再 cast float64，target.detach。所有源、输入与先决原件在执行前后逐字核验；本次不再次准备、重抽样或扩大来源。

## 3. 三种条件与真实状态接口

原模型使用固定 b0=ready0=.5。legacy_half 新head的weight/bias全零，sigmoid变换精确给出.5。learned head的固定种子：image3201、speech3202；在 fork_rng 中构造，退出恢复全局 CPU RNG。head形式为 T×32 ordered masked embeddings映射到2层×2状态×32，共128维；状态=1/16+(7/8)sigmoid(logits)，落在[1/16,15/16]。

每次新adapter实际执行两次原input_projection：第一次给initializer，第二次由原stem处理generation stream。initial_only的generation是真实全零Tensor且requires_grad=false；initial_and_stream送原image行/经PCM mask的speech帧。两者共用同一已冻结新head，不能把dual条件的直接输入通路当成初态通路的单独证明。

image消费真实两层最终状态；speech先mask无效PCM、initializer用帧有效mask，然后从canonical cache blocks[0]/blocks[1]的b/ready按floor((length−1)/64)读最后有效帧。decoder仅接四状态的拼接latent。原decode实际传给Sequential的是2×latent−1，故真实decoder pre-hook核其shape/dtype/逐字值；不要求该新Tensor与latent为同一对象。初态Tensor对象逐个与真实stem state参数对应；保存实际初态/编码/latent/状态与hook Tensor，排除带整数键的raw cache容器。

单个learned adapter参数量：image原68592+新114816=183408，active181296；speech原285024+新262272=547296，active545184。末层原gate/out共2112 inactive参数不改。运行时每模态同时保有legacy与learned两head，四adapter共享这些模块，不能把alias重复计为新参数。原模型参数不扰动；仅新head有预声明FD暂时扰动并精确恢复。

## 4. 固定正例、方向和完整计数

每模态先4个完整重建：original；legacy_half+stream；legacy_half+zero stream原输入；legacy_half+zero stream改变有效内容。变换image为1−x，speech为有效PCM符号反转；target/长度固定。核old与legacy_stream的完整readout/U逐字相同、零head初态精确.5、局部初态对输入导数精确0及零headinitial_only输出与内容无关。每模态增加1次局部autograd.grad。

每个learned mode固定：base1；weight/bias两个方向×双步长×正负共8；image反转行序1，speech有效内容符号反转及仅padding改成.25共2；恢复后再forward1。image共26、speech共28，总54个完整forward。即使终端弱，也继续所有既定条件；不根据结果更换方向、seed、步长或添加forward。

weight方向由独立CPU Generator固定种子image3211、speech3221产生标准正态矩阵，再L2归一化；bias方向固定ones/sqrt128。步长严格为2^-10、2^-12。每模态两mode复用同一方向；32个FD端点都执行完整模型及原标量根。

每个learned base做3次autograd.grad：U对20个active模型/head参数及17条真实图路径；显式alpha×y对20个参数；I=mean(initial.flat_state)对head及5个局部路径。共4 implicit+4 chain+4 local，加legacy2 local=14次autograd.grad。标量54 forward、4 backward，共58条Trace记录、4320固定二分迭代。没有higher-order或训练更新。

预声明实际计数：

- full_forward_entries=71，其中17次为预期被拒的adapter wrapper入口；full_forward_completed=54。
- stem_entries=54，decoder_entries=54，input_projection_entries=106，head_entries=52。
- completed_block_events=20160；completed_dense_macs=192657408；completed_output_tensor_bytes=4322304。
- MAC只统计实际完成的Linear hooks；不代替非线性、backward、标量、I/O、失败核内部未知成本。
- 原single-example image312832 MAC，新adapter增加139776；speech925696，加393216。所有64语音帧的实际运算计费，即使最后有效读出处较早。
- meter记录上限4096、阶段证据上限256，不抬门。

## 5. 数值、连接与弱信号门

两模态分别采用四等概率自然训练样本：image y=-.25−MSE；speech y=-.25−.5×validPCM-MSE。单位分开，不能相加为共同质量效用。profile=(Delta1,rho.02,lambda.005,beta.1,M4,R.02)，rate0/logits0。图像y∈[-1.25,-.25]，语音y∈[-2.25,-.25]。

完整隐式AD与显式链式alpha=p[1−.1(y−mean)/sqrt(1+variance)]/[1.02+.005tanh(U)]逐Tensor比较，atol2e−12、rtol2e−10，并保留五组的max绝对差/L2差、每Tensor与每图路径的finite/存在/大小。五组为initial_matrix、initial_bias、input_encoder、hcsn_body、output_decoder。允许真实终端梯度为0或极弱，不能将其缺失/非有限伪装为0。语音input/output padding导数以及局部初态的padding input导数必须为0。

同一FD两端同时检验局部I和终端U。数值差分为(f+−f−)/(2h)；需abs_error≤2e−8+2e−4×max(|AD|,|FD|)，且relative_error≤.002，并通过独立可分辨门。局部两端差门为64×2^-52×max(1,|f+|,|f−|)；终端取该门与8e−12的较大值。门作用于原始函数值差|f+−f−|，不是导数差。若表达成FD导数单位，必须再除以2h：终端8e−12部分分别对应4.096e−9和1.6384e−8。未达到门为WEAK_SIGNAL_UNRESOLVED；达到但不同意为DIRECTIONAL_MISMATCH。

8e−12是预声明保守诊断分辨门；原核2e−12浮点残差检查也只是诊断。只有在真实方程残差已有严格实数界tau且H'≥1+rho−lambda时，单根误差才能界为C tau，两个函数值误差合并为2C tau，导数需再除2h。本次未给出完整浮点舍入证明，不把门标成严格实数证书，也不靠宽绝对容差掩盖弱终端信号。

每mode分别给interface/graph、chain、local initializer、terminal resolution。总passed要求所有门通过；只要一个终端弱，总passed=false，但完整54-forward与所有其他已成结果必须仍保留。不存在“功能通过所以终端灵敏度通过”的合并解释。

## 6. 固定35个负例

image16、speech19，全部在源中列明：构造kind/mode；输入dtype、shape、空/过大batch、非有限；length合同；conditioned helper的mask dtype/shape/全false、mode、非有限；conditioner直接embedding dtype；head/model dtype临时注入；speech额外0/4097/错shape lengths。

逐案核准确错误类型与guard文本，完整model/head state、requires_grad、training、grad buffers、全局RNG、输入/长度/config及实际meter前后。仅adapter.forward预期拒绝案使full_forward_entries增加image7/speech10；所有其余计数不变。conditioner的Module wrapper本身不假计为head执行；只钩真实head Linear入口。dtype注入finally恢复原FP64 state/flags/grad；取证失败不覆盖原异常。负例中没有标量root调用。

## 7. 恢复、取证、私有边界和失败

所有初始模型、新head、方向、原输入、54个输出/初态/hook、AD/chain/local梯度、FD端点、恢复state保留私有。大参数证据按head/model拆分，原Tensor数值不进入公开JSON；公开仅身份、标量、统计、图/费用/拒绝/门结果。私有保存器沿原有限类型合同：Tensor、string-key dict、list/tuple及None/string/int/bool；计时/浮点元数据留JSON，不塞Python float到PT。

每forward先保存实际输出与继续值，再做route/标量门；每base先保存AD和显式chain，再做差分。逐阶段PARTIAL.jsonl flush+fsync；mode和modality使用finally恢复所有被暂时改动的参数。全部源/输入/依赖/全局RNG前后核对。普通异常保留已有计数、live records、trace、private identities和原异常；硬kill的不明物理工作或未运行finally不能补称0或成功恢复。

执行完整但弱时，写完整QUALIFICATION(COMPLETED_WITH_FAILED_GATES)，再以失败退出；运输仍须按原件归档全部可用public/private和失败回执，禁止自动重跑。未完成实际门时不得用预期计数填实际字段。

## 8. 资源与授权

固定1CPU affinity，Torch threads1/interop1，原2.9.1+cpu，逐进程RLIMIT_AS=16GiB。内部180s，完整科学进程树240s，外H600s，请求H memory2GiB另列。AS/request均不证明aggregate2GiB，只有真实外层资源回执才可报告其范围。新执行前正常检查Colab/Kaggle正式合同；任何不兼容/拒绝留原件，再按已有授权选择隔离ROG。模型执行仍由runtime唯一负责。

本文件与所有候选在根审/独审及运输冻结前仅SOURCE ONLY；不导入Torch候选、不反序列化权重、不执行数值、模型或训练。此阶段不混入另行研究的persistent-C stream方法。
