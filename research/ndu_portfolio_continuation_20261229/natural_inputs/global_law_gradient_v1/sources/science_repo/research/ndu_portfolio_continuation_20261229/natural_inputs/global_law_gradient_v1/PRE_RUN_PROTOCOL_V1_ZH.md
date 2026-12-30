# 同一有限 law 的分块全局 NDU 梯度：固定八前向资格 V1

状态为 SOURCE ONLY；本目录源码仅经标准库 AST 与字节检查，没有导入、模型运行、标量求根、反向或训练。独立资格通过前不采用其梯度更新模型。

## 固定问题和来源

每模态沿现有四条训练样本、原 checkpoint、CPU FP64 副本与原内容损失。两个分块固定为样本位置 [0,2)、[2,4)；图像、语音各自是一条四原子有限 law。样本行身份由原 INPUT_MANIFEST 3e555ab3b57b123e918a5c1f2b06b1c407fbe97aec383adddc525f208dc08b6b 完整约束。未换样本、排序、mask、模型、权重或训练集；没有新的共同语义数据。

image Y=-.25-MSE，speech Y=-.25-.5×有效样本 MSE，概率各 .25、rate=0、Profile(1,.02,.005,.1,4,.02)。两个模态的单位继续独立。原完整 batch4 的 28-forward 实际结果为唯一数值参照，不重新运行其完整 batch 来制造更多实验样本。

原隐式核 6398B/74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535 逐字继承。分块模块使用 V2 8635B/ef926648041d4103c2ec5f47b843d79b8424c03a878c1151150c98c59ff784bc；V1 的关闭 grad-mode 缺口及两行修订另存，未执行过 V1 科学实验。

## 唯一新模型工作

每模态第一遍在 no_grad 下依次运行两个真实大小为2的块，保存实际重建、encoded、latent、四个状态、loss、Y、输入与有效长度。第一遍图不保留；四个 Y 按原顺序拼接，只调用一次原 NDU forward 和一次原标量 backward 取得 alpha。

第二遍相同两块启用普通 autograd，用同一模型、原输入、mask、相同 CPU 算法路径重放。完整输出和各块 Y 对第一遍必须逐字相同。每块只构造 sum(alpha_i*Y_i)，执行一次真实 autograd.grad，同时取得18个活动参数与该块输入梯度，累加后释放该块图。alpha 不再微分，不同时保留两个块的模型图。

每模态四次模型 forward、一次 scalar forward/backward、两次 model backward；两模态合8/2/2/4，全部 autograd.grad 合6次，原核固定二分迭代合160。没有 optimizer、参数扰动、重挑种子、native 或质量训练。

模型 generation 绑定实际状态字节、参数 flags、所有子模块的模式、模型配置、全局 RNG、原输入/target/mask、完整 source freeze、Torch版本、分块。参数对象与版本号另作进程内守卫；每块前后重核，不用名字相同的字符串代替实际身份。受信单进程下使用，不能把这些检查扩张为抵御任意Python或并发恶意写入的隔离机制。

## 旧证据和真正的跨布局比较

固定读取四个旧私有结果：image.base.pt 65161B/d390dc7e…、image.AD_GRADIENTS.pt 626898B/5222e4ba…、speech.base.pt 208009B/583444c8…、speech.AD_GRADIENTS.pt 2607186B/4c30abc8…。完整 SHA 在 global_law_state.py 与 PRIOR_MANIFEST_V1.json 中。它们合3507254B，均与原实际 QUALIFICATION 的私有身份记录逐项相符；源准备仅做原始字节哈希，没有解码Tensor。

同时绑定旧 content QUALIFICATION 67358B/f353c465…、RUN 21190B/a7d8f4e9…、公共独审9421B/ccf1d7cc…、Tensor独审288539B/8287be69…。后两者仍为既有994/3331检查，不复算、不当作新模型执行。

旧完整 batch4 和新 block2 的 GEMM 布局可能不同。Y、U、重建、encoded、latent、全部四个状态、累加的18参数梯度和拼接的输入梯度均按 atol2e-12、rtol2e-10 比较。这个跨布局诊断不冒称逐字相等；同布局两遍重放才要求逐字一致。所有逐Tensor差、原门和结果均保留，数值门不随结果变化。

每模态实际只加载2个旧 Tensor oracle；另外读取各自2个第一遍新私有结果作逐字重放核对，共4次旧oracle反序列化、4次新结果反序列化，均 weights_only。字节哈希读取不算Tensor反序列化。没有重新求旧根或旧梯度。

## 接口负例和结果门

只在image的已完成 law 上执行六个固定、零模型/零根/零反传接口负例：no_grad、inference_mode、错误generation、错误原子顺序、重叠partition、缺尾partition。前两项使用此前已创建的 requires_grad Tensor，故能真实覆盖 V1 缺口。必须 ValueError，原标量 Trace 不变。它们不是六个学习实验。

完整科学通过要求实际计量和调用数吻合、两模态跨布局比较通过、同布局输出/Y逐字重放、全部活动梯度存在有限且原三组非零、speech padding输入梯度严格0、完整partition、实际模型/RNG/输入/先决身份未变、全部六拒绝通过。非结构的比较失败在完整预定工作后统一 false；结构或非有限失败保留已完成部分并退出，不重跑凑数。

## 实际计量和费用

| 观测 | 预声明总量 |
|---|---:|
| 完整model / stem / decoder入口与完成 | 各8 |
| 完成的dense forward MAC | 9,908,224 |
| 原block events | 1,472 |
| 已返回FP64重建Tensor字节 | 312,320 |
| 标量forward / 标量backward | 2 / 2 |
| 真实模型backward | 4 |
| 原标量二分迭代 | 160 |
| 预定接口拒绝 | 6 |
| 完整私有Tensor文件 | 14 |

计量由原 ForwardMeter 的真实 hooks 汇总，不能用协议表覆盖观测。dense MAC不含非线性、scan、反传、根、hash、保存和Python；完整wall、RSS、环境和阶段日志另列。该资格同时保留旧oracle和多份输出证据，不把整个进程RSS称为纯单块激活内存，也不预报实际内存节省。

每模态7个私有文件：ORIGINAL_STATE、两个FIRST、LAW、两个REPLAY、ACCUMULATED。原始state只保存一份；最终字节不变由实际generation守卫确认。14个文件的单件4MiB、合32MiB是本地资格结果门；partial失败文件仍保留。正式运输合同还需核全部输入/输出文件、归档及自身manifest的完整计数和字节，不借分卷或多job绕provider限制。

## 执行和留存

固定单CPU affinity、Torch1/interop1、逐进程AS16GiB、原Torch2.9.1+cpu。科学内部180秒、独立整树240秒、外层H至多600秒，外层请求2GiB，实际cgroup独立读取；不能从请求或AS推断aggregate限制。优先正式Colab/Kaggle，但版本/资源不兼容必须保留真实观察，不就地放宽已冻结科学条件。版本迁移属于另一项明确资格。

原8输入1473682B，加4旧Tensor oracle3507254B、4公开先决386508B，正式扁平输入总16文件5367444B；manifest和公开科学源在source packet中。运输把原8模型输入与8先决分别放独立目录，所有字节不改。各文件实际准备仍由后继RUN冻结核对，本源码稿不宣称已经传输。

执行源清单为旧14科学原件加本阶段模块/协议/先决manifest；新source freeze独立，不修改旧资格。原旧helper和已通过的源码边界保留。完整身份读回、唯一新actual目录和受管整树静止后才能归档。科学false、stderr、PARTIAL、私有Tensor与所有已支出完整保留；没有自动科学重试。

通过后只关闭“同一固定有限law分块后仍实现原整体一阶目标”的实现问题。扩大原子数、学习概率/profile、跨步权重更新、真实跨模态联合law、训练质量与全局神经参数最优性仍各需独立证据。
