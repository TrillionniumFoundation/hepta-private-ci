# 五列 full-joint VJP 接口与固定资格协议（未运行）

## 状态

本包是独立 source-only revision。没有 normal 的实际发出、runtime许可、模型/梯度/区间/FD执行或新目标读取。它不是旧 Joint R1的重新执行请求，也不是 active-mask版。原 R1 241成员原字保留，本包仅增加八模块及说明。

本机只做 AST/compile-only和源码SHA；不导入候选。结果、timing、通过数不得预填。

## A. 真实 Joint positive-gain 局部端口

    primitive = JointStepPrimitive(base, packet, retain=complete_sink)
    budget = {k: forward_work()[k] + 5*reverse_work()[k] for k in WORK_KEYS}
    tape = primitive.forward(owner, parent, gains, duration, budget, keep_live=True)
    batch = JointFiveColumns(primitive, tape, retain=complete_sink)
    result = batch.pullback(seeds)

caller必须先准入原源码、环境、输入与新预算。seeds依次为J,H_T,H_I,H_A,H_V，每列包含：
forward_identity、definition_identity、output四数组、raw四数组、state完整四域。

没有种子来源闭包时只能称边界敏感度，不能称任务J/H梯度。局部端口不猜actor、C0或encoder。所有gain严格正；零gain按原源identity分支另定义，当前拒绝，不按未来active-mask补算。

输出每列含八generator参数、gain4、duration、parent_raw、parent_output、parent_physical。四candidate PB后一次readout，五列共20 candidate PB/5 readout PB。forward仅一次4candidate；reverse不重新生成。旧预算若只留一次VJP，会在移交前拒绝。

未选中坐标保留raw/output两条identity边。文本合法dr=do，dot应相加两类bar。不得用原with_raw的“重算tanh”方向代替独立product-state方向。所有候选、unused candidate tanh和prepare成本保持原profile整块收费。

## B. 原真实 N2 递归图五列

    bootstrap.configure(exact_joint_r1_source_root)
    result = full_live_columns.forward_and_columns(
        base, owner, rows, fees, admitted_native_adapter,
        actual_scalar_terminal_provider, actual_four_quality_provider,
        terminal_definition_identity=scalar_definition,
        quality_definitions=(T_definition, I_definition, A_definition, V_definition),
        retain=complete_sink)
    matrix = parameter_columns.new11_columns(result, owner, shared_critic,
                                             retain=complete_sink)

bootstrap是stdlib完整240payload身份门，不授予实际环境/输入/native权限。

- rows必须是原两行完整生成图：root、common四步、Stop15、八paid frame、critic/policy、kernel及trace/tape。仅摘要identity不足。
- 一次新scalar forward调用原mm4_live_reverse.forward，新建8个native LINEARIZE；没有旧B2 handle升级。
- 五列事务将LiveTape标记consumed一次。J有8 VJP；H不经过C0，没有额外native VJP，不依赖同一handle能否重复调用。
- H用同一actual policy、event p、context log words，但每层明确normalized CE；J保持原raw CE/费用。
- panel必须由本进程已保留provider原返回构建，绑定同一live与完整panel identity；不能手写posterior替代。
- 旧23块/kernel/eta/beta/固定偏好映射不更新。诊断bar不是训练授权；16255×5只映射原11块。
- caller负责一次关闭或失败abort原native会话。本包不创建进程、不篡改native limits、不调用H。

H provider接(i,key,frame)，严格字段为：
output_identity、definition_identities、value_source_identity、kinds、values、
output_gradients、hard_gradient。
values四个[0,1] Fraction，分子/分母最多4096bits。四kind在18终端上保持一致。
retained_hard_constant梯度必须None；其余两类需完整连续数组，绝对值≤2^20。
None不能解释成hard codec已经可微；定义/source hash是绑定，不是数学或目标授权的自证。

直接给四hard常量时，只能得到条件策略/law及其它显式图路径。不能为非零generator列填1、把SSE梯度假称hard梯度，或把target-free probe假称真实四质量。新连续质量与原硬接受指标分别命名。

## C. 已实现的固定有限资格

### QG：两个actual gain context

入口qualification_ports.joint_n2_once(pairs, retain=...)。pairs为两个不同packet、同base/owner的真实正gain context。已结束的R1 context不重开。若用历史parent作固定输入，须先完整恢复/准入；未来新调用的8个candidate收费、原返回均如实保存。

每行四个诊断函数是模态output均值 + raw均值/8 + (m+1)/256乘boundary和；第五诊断J是四函数之和。五列固定，不是任务目标；无数据选择、训练、FD或目标读取。

两行共40 candidate PB、10 readout PB。逐字段线性关系固定atol=2^-30、rtol=2^-20。
完整五列先落盘，再保存比较原值，最后断言。失败不改容差/重跑。
它只检查有限seed组合关系，不独立证明每个底层导数正确，也不证明hard收益。

### QN：一份actual完整N2生成图

入口qualification_ports.full_n2_once(base, owner, control, rows, fees, adapter, retain=...)。
诊断终端为固定affine：文本scale256，IAV scale1，q=(1+mean(output)/scale)/2。
范围不满足即拒绝，不裁剪。J scalar终端是四q均值。返回诊断Fraction字和连续seed，不读目标。

固定调用数（原生成图已存在，其生产成本不能记为零）：

| 调用 | 次数 |
|---|---:|
| 标量terminal provider / 四质量provider | 18 / 18 |
| 新native LINEARIZE / VJP | 8 / 8 |
| H event log pairs | 32 |
| H normalized CE cells / raw CE调用 | 44 / 88 |
| J原raw action/context CE | 3 |
| critic PB / event-law PB | 10 / 40 |
| paid generator PB / paid physical PB | 80 / 80 |
| common generator PB / original head PB | 40 / 10 |
| root readout PB / initial PB / input PB | 10 / 10 / 10 |

这是接口次数，不是硬件指令、计时或实际返回数。每个paid physical反向对应原16ticks。
不再跑旧scalar reverse作重复资格。新完整返回16255×5及block布局；有限数组/计数闭合不是独立方向导数证明。

本包不更新权重、不调用旧train、不改step1/16、不选方向/步长、不用评价选模型。
质量向量资格仍需实际J/H及误差输入，不能拿本诊断标签替代它。

## D. 保全与资源的必需缺项

complete_sink(label,value)须保存完整typed请求/返回，返回
{durable: True, sequence: positive-int, sha256: fullSHA}。
新接口对旧直接retain调用也包装ACK验证，不能用无fsync stub作实际保全证据。

每个原函数返回分别保全，最终可按完整manifest引用组织。不将全部原图合成超过旧1M节点门的大图；不能删固定head诊断后声称原字完整。R1 lossless tuple/alias格式仍须相容consumer。

本片没有复制旧3GiB/256MiB或public600/art32MiB为新准入。QN有120次完整actuator PB，原函数每次物化四head weight/bias；不能凭零值/CAS/预期压缩率承诺旧上限。仅此类稠密数组的小计：
120 × 8 × 17 × (64×257+3072+16000+12288) bytes。
其它字段、原data/trace、typed请求遍历另算。静态报告只算确定表达式，不把它称RSS或全部证据上界。

根实际launch前须另冻结：
1. 完整parent/N2恢复入口、normal/archive/typed readback来源；
2. 当前host/NumPy/原native binary准入和新键；
3. 全请求/返回/alias保全的总上界、文件数、磁盘预检；
4. CPU/AS/日志/数学及关闭绝对deadline，到期不能继续隐式归档；
5. root唯一请求和失败consumer。

可调用核心及固定资格函数已经写完，host scientific normal尚未准入。上述资源字段保持pending，不填旧budget。这不修改或扩大旧门，也不把当前源审当实际运行。

## E. 接受与研究语义

矩阵没有统一导数误差界；50/90旧界只适用固定terminal的policy模型，不可直接移给generator/embedding。把F64矩阵转Fraction只保留数字，不证明Jacobian精确。

H为lower时上升不保证H_hard上升；H为hard常量时generator梯度缺失必须保留。任何新权重均须重新完整hard生成，在原授权开发范围核J/四H/预算及既定接受门，两行开发不是holdout。

作者本次候选调用0并非“全局历史同profile从未运行”的断言。未来实际研究使用独立profile/namespace、真实观测登记、披露曝光和未知历史；同key执行未知仍须解决，不能回写旧gate。
