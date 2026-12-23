# 完整 VJP benchmark 的静态容量分析

本说明只根据已冻结源码的数组形状计数；未执行 `--benchmark`、未测量新的梯度、未读取任何新增结果。它不改变正在准备的第二次 qualification-only 云请求。

## 可核的旧观察及其限制

第一包的可见工具见证记载外 ZIP 为 26,059,656 字节，距离 32 MiB 尚有 7,494,776 字节。但该原包已随环境回滚丢失，不能重新检查其压缩目录。见证中的 51,195,632 个唯一原始数组字节只是一项历史观察，不是云环境的必然大小。

完整 benchmark 必须再保留 108 个计时配对与 12 个 warmup 配对，合计 120 对。两个模式各 60 对：

$$
6\{1+3\times3\}=60,\qquad
\sum N=6\times4+6\times3(1+32+128)=2922.
$$

这里六模型为三 seed × 两 arm 的 epoch 4；warmup 固定四行，正式批次为 1、32、128，重复三轮。以下每项原始字节数均以 binary64 每元素 8 字节计算。

## 单次保存内容的确切形状计数

| 保存块 | 每角色的原始数组字节 | 说明 |
|---|---:|---|
| 完整四步 forward trace | $12608N$ | 11 字段：states、margins、channels、channel slopes、inputs、两个 messages、drives、全部 RK4 stage states/RHS/slopes |
| Primitive VJP | $384N+224$ | initial 与 input；28 个 raw body 坐标的 per-sample 与 aggregate；包含固定 U0 的零诊断 |
| 三组 dyadic seeds | $512N$ | 16 terminal 坐标、全部 top margins/channels；只存 reference 一侧 |
| Whole loss-and-grad | $1024N+47520$ | 128 输入梯度；5914 encoder/head、24 active body 坐标；loss 与 initial-cotangent norm 两个 scalar |

例如 trace 的 12608 字节/行逐项为
$640+256+512+512+32+32+128+256+4096+4096+2048$。
Whole 链的常数项为 $8(5914+24+2)=47520$。

全部 benchmark 共新增 240 个逻辑 case：

- pullback-only：60 ×（forward、seeds、derivative）=180；
- whole loss-and-grad：60 × derivative=60。

对应未去重的角色/字段引用数是
$60(2\times11+3+2\times10)+60(2\times14)=4380$。
资格流程的 1901 个逻辑 case 因此增至 2141，不能删去 warmup 或重复轮次以满足容量。

## 原始数组增量的上界与条件化复用

若完全不利用去重，新增数组内容合计 89,134,848 字节。其中 dyadic seeds 由整数运算与精确二进制除法生成，同一 shape 的字节必然相同；它们只需保存 N=1/4/32/128 四组，共 84,480 字节。只使用这一确定性复用后：

| 模式 | 新增原始内容字节上界 |
|---|---:|
| pullback-only，含四组 seed | 76,036,608 |
| whole loss-and-grad | 11,686,656 |
| 合计 | **87,723,264** |

这是成功流程中新增**数组内容**的上界，尚未加入对象头、JSON 索引、ZIP 目录、比较记录、日志、环境和源码。它也不是压缩 ZIP 的下界：重复、零值和 XOR 可以显著压缩数据。因此不能据此声称完整 benchmark 必然超出 32 MiB；同样不能证明其必然能放入 32 MiB。

再假设同一模型/形状/调用的每轮返回字节完全稳定、已有 N=32 资格结果全部可复用，且 N=4 的结构检查中已有 candidate forward/VJP 字节全部可复用，则新增原始数组内容为 23,841,216 字节（pullback 20,496,192；whole 3,345,024）。此处的重复轮次与现有结果复用是假设，未通过新运行检验；不能把它作为云 provider 的容量保证。数值容差相近也不等于压缩所需的字节身份。

## 执行结论

现有事实足以支持按旧规则准备 qualification-only 请求；完整 benchmark 的 32 MiB 可容纳性尚未闭合。不能通过试跑后删字段、降低精度、忽略科学入口的 `fits_32MiB` 或把退出 1 提升为通过解决容量问题。

若推进完整 benchmark，应先核实可用 provider 的明确总产物上限，并为更大上限或原字节分卷形成独立、可审阅的 transport/packaging 请求与新冻结封装。原科学数据、逻辑用例和容差不变；原入口固有的 32 MiB gate 也不能被暗中绕过。若需要改变包装层门槛，必须明确版本化说明与预先冻结，并保留旧门槛下的任何真实失败。科学执行和容量探测都需 root 单独授权。

第二次默认资格验证继续使用自己的四声明文件总 32 MiB 门槛；本分析不改变该请求、不授权 benchmark、也不提供训练加速结论。
