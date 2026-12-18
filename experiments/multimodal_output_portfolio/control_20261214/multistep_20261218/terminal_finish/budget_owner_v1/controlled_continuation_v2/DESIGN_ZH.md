# controlled_continuation 科学源 v2：旧数据 schema 修正

原科学源3f3d8dc54d84d20ca6395e4d7c3d6cd887e95db6的独立执行v2已经失败，完整19件证据固定于60fe12c5643b9b25c54468599022e7ddbcc72f7f。已实际付出的2 batch NFE、16 sample NFE、1,097,859,072 MAC不退款、不折抵后续新路径，原failed owner不恢复为open。原更早launch的历史unknown和未来fence继续保留。

## 精确修正范围

旧RESULT的checkpoint摘要为file/bytes/sha256/step/state_sha256/u，完整metadata在NPZ中。新runner只修两处错误访问：validate_prefix及FINISH后状态检查直接取摘要的state_sha256。另在旧admission.prepare（加载Torch和模型）之前调用schema_admission.verify_prefix_data，并写DATA_ADMISSION.json。

新的数据准入先核对最终63c8b equal协议的完整SHA，再据其冻结manifest校验原RESULT和12个原cohort的24个k1/k7 NPZ：文件长度/SHA、摘要六字段、完整NPZ metadata、float32 [8,1,768]几何及有限值、state/clock/spent/remaining/context/noise身份。若Torch已被导入或任何身份/字段不匹配，直接失败，发生在模型加载和decoder调用前。它只读取旧资产，不计算质量、不训练或重新生成前缀。

原实际文件已进行一次只读定位，见旧失败包的execution_v2/LEGACY_SCHEMA_INSPECTION.json；该事实不改写旧失败结果。新模块本身在源码冻结前仅经AST和身份核对，后续实际执行必须保留自己的DATA_ADMISSION回执。

## 完全复用的实现和条件

continuation.py与audit.py逐字节复用原3f3科学源，分别为0d2e5e92bbc23d0973a9a970fce629a969538e90和9d1ebe95d464814156318555f36911e6d42709b3；不复制修改其语义。部署时将这两份已发布原文件放入新隔离sources目录，与本目录的新runner/数据准入/协议/设计同位。原owner d996e591与adapter ff0e8f60、最终63c8b六源也保持原样。PROTOCOL给出每个复用文件的仓库路径和原commit。

新path_id独立，从相同原noise/k0重新开始，inherited0、cap16、reserve2。固定continue1→恢复同owner的新cursor→continue6到k7→FINISH，新增实际费用仍为2+12+2=16 batch NFE。旧k1/k7及旧k7-FINISH字节、三route、六零调用拒绝、37层整数账本和独立12组audit不变；不能把旧2次失败调用并入这16次成功路径。未来实际成本须单列旧已知失败2次与新路径的实际费用，更早unknown不伪装为零。

科学成功且源码未漂移才运行原独立audit一次。DATA_ADMISSION是新增事实文件，原audit仍从科学结果、原NPZ和raw trace独立核对；没有改正确的NPZ metadata读取，也没有增加控制情景、改变费用/容差/资源或恢复失败owner。

## 发布与独立执行

先发布这份新源和精确diff，再冻结一个新的唯一执行请求。源码先静态审核，不重放任何旧key；新namespace与owner身份明确独立。原SCIENCE240秒、AUDIT30秒、外层300秒、4GiB和单线程保持。所有source/hash、两个阶段raw stdout/stderr、失败/部分张量及原生回执完整保留。学习、质量指标、HIA接线或扩大动作范围不包含在这次修正中。
