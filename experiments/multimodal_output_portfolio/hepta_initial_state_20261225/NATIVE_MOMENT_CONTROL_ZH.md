# HCSNC001：当前全状态 moment critic → 实际 QVI 续算/输出

这个独立研究资格接口将已经冻结的 visible-moment ridge policy 接到真实原生
HCSNQ001 carry。控制器只读当前合法 law、已累计的 readout、encoder held input
和实际预算；每次只执行选中的 Continue 前缀，最终 Emit 才计算双头。静态出口
也复用同一个 cursor。它不改变旧训练、选择或确认协议，不授予生产调用权限。

## 原生入口与所有权

`HcsnQviVisibleMomentPolicyV1::decode(bytes, &model)` 校验策略与实际
`HcsnQviOutputModelV1` 的绑定；`policy.infer(&model, &observed)` 再核验绑定并运行。
输入仍是64个可见棋盘格像素槽和来源digest，缺失位置必须为零。没有label、完整
目标图、未来state、返回值或真实最优action参数。模型、策略和输入都通过只读借用
传入；实际carry只在调用内部。非法artifact/输入在物理执行之前返回错误。

`OutputCursor::advance_to` 在候选carry完成全部指定ticks后才提交；非法逆向/未注册
深度不改变carry。`finish` 消费cursor并计算一次42-logit投影，代表分别计费的token
与image两个输出。静态调用不经过critic；动态调用每次实际访问stage才估值。
输出包含原model/NPZ、策略NPZ/envelope、来源、实际input和初态身份；权限为DENY_ALL。

## 精确二进制合同

`HCSNC001` 使用160-byte header，整数为U32 big-endian，实数为F64 little-endian。
字段依次为magic、version=1、ridge tag（0=.1、1=1.0、2=10.0）、HCSNO001 digest、
原model NPZ digest、原policy NPZ digest、eta=4、reward_low=-.0355、reward_high=1、
budget=71、maximum_steps=64、unit_price=.0005、feature profile=1、stage_count=4。

四stage依次为0/16/32/64；每stage写depth、action count、UTF-8 target ID长度及原串，
再写center415、scale415和row-major coefficients416×actions。前三stage行动顺序为
Emit/Continue；terminal只有Emit。共 **6,232个原始F64字**；实际ridge .1/1.0文件
50,652 bytes，ridge10.0为50,656 bytes。最大65,536 bytes、ID最长512 bytes。

所有数值必须finite、scale严格正；错误profile、形状、尾随数据、模型身份均拒绝。
coefficient在合法F64范围内仍可能造成推理溢出；该情况返回Prediction错误，不通过
clamp掩盖NaN/Inf。decode→encode逐字往返保持negative zero等原F64字。

每个critic身份按原fitter合同计算：
`SHA256(target_policy_id UTF8 || center F64LE || scale F64LE || coefficients F64LE)`。
target ID逐stage精确匹配
`model:{original_model_npz_sha};depth:{depth};ridge:{ridge};child:{next_critic_sha}`；
terminal的child必须为`terminal-Emit`。这保留原离线backward fit的固定后继关系。
NPZ digest是明确的来源绑定声明；只有结合原NPZ/导出回执才能验证其内容来源，它不是
新增训练真实性证明，也不自动构成生产adoption。

## 415维可见特征

| 半开区间 | 数量 | 原生含义 |
|---|---:|---|
| [0,8) | 8 | `2*(boundary-LOW)/SPAN-1` |
| [8,328) | 320 | cell-major active mass |
| [328,392) | 64 | cell-major FIFO age mass |
| [392,400) | 8 | escape mass |
| [400,408) | 8 | upper4边界的累计均值与当前值；depth0均值复制当前值 |
| [408,413) | 5 | 本输入encoder的held input |
| [413,414) | 1 | 当前depth/64 |
| [414,415) | 1 | **本次controller付费前**remaining/71 |

400个law存储坐标仍受每cell质量守恒约束，不能称为400个独立自由度。
critic执行`[1,(features-center)/scale] @ coefficients`，再将有限moment截到
`[exp(-4*(1+.0355)),1]`。价值显示为`-.0355-log(moment)/4`；选合法moment最小者，
精确ties选Emit。浮点接近tie时的跨实现一致性需要有限资格检查，没有普遍稳定性承诺。

## 实际预算和费用

先付encoder1；每次controller1；Emit双输出2；Continue依次16/16/32，每次需保留3
给后继controller+Emit。terminal64仍收费controller1。完整路径如下：

| stage | 估值前已付 | 估值前剩余 | Continue本次总付 | 此处Emit的总work |
|---:|---:|---:|---:|---:|
| 0 | 1 | 70 | 17 | 4 |
| 16 | 18 | 53 | 17 | 21 |
| 32 | 35 | 36 | 33 | 38 |
| 64 | 68 | 3 | 不合法 | 71 |

恒等式为`work=3+exit_depth+controller_calls<=71`。moment训练目标已经含完整路径
费用；估值时**不再减一次当前费用**。这是明确的抽象encoder/tick/controller/head
单位，不是实际wall-clock计价，也不是MP1/Q24的支出语义。这里没有生产grant、
dispatch receipt或安全部署变化。

## 有限资格计划与可执行文件

`export_qvi_moment_policy.py` 从原模型与policy NPZ保留F64原字；
`generate_moment_control_qualification.py` 打包两模式各三个冻结ridge候选，每个四张
预先定义合成可见图，共24请求；另加四份明确未训练constant-moment fixture，共16
请求，覆盖每个退出。不会重选ridge或读取确认数据。

`hcsn_qvi_control_probe` 接受model/policy路径及精确564-byte HCSNI001 stdin，depth
字段须为0；它返回实际所选出口、完整state/decision特征、概率law和8-bit mode-L
像素。它不编码PNG。`verify_native_moment_control.py` 独立解析原字、核对后继链，
对照既有NumPy实际lazy inference与之前已执行的静态native前缀。冻结scaled容差
`2e-11`；actions、预算、原字和u8像素必须精确。

NumPy参考另记录实际`q.step`、`critic.choose`和head matmul spy。旧lazy实现会在继续
stage调用零行head matmul，所以同时记录总invocations、nonempty calls和实际head
rows；后两者必须为1。原生`head_projection_calls=1`来自consume-only finish结构，
不能把该字段宣称为独立外部spy。尚未完成的native门禁/比较不在本合同中推定通过，
实际结果与被测/格式化后的源码身份另记。
