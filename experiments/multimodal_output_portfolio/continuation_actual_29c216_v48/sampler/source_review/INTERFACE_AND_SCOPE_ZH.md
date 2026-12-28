# 可运行入口与当前推理链

## 1. 纯库

所有大整数以 canonical 十六进制或十进制字符串保存，不走 JavaScript Number。可见绑定含 packet/node/owner/source/observation 五个 SHA；它们的真实性仍须调用方用实际来源准入。

| 入口 | 必需输入 | 完整输出/范围 |
|---|---|---|
| prepare_log_words('ascii94',...) | 原slot0全部94个little-endian F64 logit字 | Q192 exp原返回、完整正机器律、理想概率外包、TV界 |
| prepare_log_words('action',...) | 原五项log-policy字；禁止动作写None；同一个allowed mask且Stop可行 | 不再乘inverse_temperature；保留raw质量偏移 |
| prepare_event_words(q,p,...) | 原q/p字；原p范围及q=RN64(1-p) | 精确有理归一、正计数、严格TV；0exp |
| prepare_log_words('event_log_reference',...) | 另列的两个H event-log字 | 可与实际event sampler比TV；不是C0 raw weight改名 |
| draw(law, bytes16) | 已准备law、真实16字节 | 完整partition中的一个标签，精确N/M、随机字原文 |
| draw_system(law,...) | 显式要求OS随机源 | 调os.urandom16；均匀/条件独立仍为外部前提 |

retain(label,value)必须保存完整canonical JSON，并返回durable、value_sha256、value_bytes。Q192每个weight的完整exp内部trace单独保全；普通失败保留其pending trace。硬终止只能保证之前已ACK的完整记录。guard是协作检查，单独调用库不产生绝对wall保证；正式纯资格runner另有不可捕获截止。

## 2. 真实GC可执行接线

`gc_retained_route.sample_and_emit`依赖已经实际准入的GC/Full94模块，按原函数 `gc_forward.validate_row` 检查一张fresh actual row，不制造旧live handle或通过图反序列化冒充fresh graph。

流程是：

1. 保全原visible policy和实际offline generation ledger；按原gc_budget为所有allowed动作检查finish预留。budget不可在随机结果之后改变mask。
2. 取保存log-policy字编译机器action律，读取16字节选择Stop或某模态。
3. paid分支核两实际physics的signal/actor相同；同原callsite算q=1-p，编译event律、另取16字节选minus/plus。它只是模型内部声明的计算噪声，不构造未知目标posterior。
4. 所选真实node调用原freeze_support：位置由输入missing描述决定，支持完整33..126。编译94律，另取16字节。
5. 只把整个94窗置0并将抽到字符置1，使用原compose一次。原13个Recorder调用为1compose+4serialize+4decode+4visible；全部实际payload返回先保留再验证。

这个单次原compose与Full94 family指定字符输出相同，依据其已冻结构证明：只有该ASCII窗影响该missing位置；长度由packet既有values决定；numeric输出不变。它没有读取任何target或评分器。

Stop耗32随机字节，paid耗48；没有失败重抽。调用方仍拥有全部row/live资源，必须在普通或异常路径释放；本库不接管已存在的native/active context。

## 3. 预算、现金、时间分账

源码保留原18维资源向量、原full-emit预留、已付common四块和critic。paid的whole-candidate P已在原terminal费内，不再加一遍，也不按概率或gain缩价。Stop规范现金为static15+critic，paid为dynamic_root+current+terminal+critic。

`gc_forward`此前已枚举八child、256ticks；采样器不退还这些离线资源。它另外实际执行Q192编译、整数分配、随机读取和一次codec，明确尚无硬件价格标定。原冻结路径价不是新增算术成本的实测值。

原16ticks的DT字、C0 h=1、flow duration1字段完整保留。抽选并不证明退出时间law或连续Brownian状态律。本接口一次输出后终止；不允许把旧root-reset函数当作多步carry实现。

## 4. 真正lazy/多步调用方尚需的最小差分

可复用旧函数的计算部分，但需要一个新独立profile：root+common+critic一次；选action后只做该mode的实际kernel；选event后从**当前parent400/raw/output/cache**执行16ticks和一个active candidate；保留原数值返回与完整work ledger；codec一次；释放自身句柄。

现 `physical_child`把event计算和已知sign后的物理推进放同一函数。不能先算p再直接调用它却漏记重复kernel。新caller应显式拆出原actor/signal计算并把同一实际结果传给推进，或把第二次实际调用完整计费。当前包未实施该差分，亦未预测与全枚举端点逐字相等。

再继续一轮还需真实parent carry、重新计算控制输入、剩余资源与stop reserve、路径history、可用新观测及其law。原kernel clock仍depth0，不得把参考clock当剩余预算。encoder压缩是否控制充分另证；内部随机符号不是新目标信息。

## 5. 训练和验收

冻结Full94的实数目标是完整softmax，机器N/M只近似它。整数计数没有光滑梯度。可以继续用理想概率伴随提出bias试验，但需要完整新端点、同owner范围、同payoff/ψ/fees，若要严保证有限law改善，则消费独立strict root区间和本包误差预算。

原raw J质量偏移留在值语义，四H可另外报告或按明示规范设floor。此小包不会把四H逐项不降变成原始global NDU目标的普遍必要条件。

## 6. 当前真实范围

纯资格仅运行八组标准库/Q192算术，GC adapter完全不导入、不执行。真实row/随机源/codec调用、两行新输出、原式费用/资源比对、lazy分支、后续状态充分性都仍无本包actual。存在源码不等于这些工作已通过。
