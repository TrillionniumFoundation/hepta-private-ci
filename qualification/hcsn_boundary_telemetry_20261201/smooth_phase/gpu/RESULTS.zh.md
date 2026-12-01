# Smooth circular phase：六臂真实 GPU 负结果与数值审计

## 结论

**这次固定协议没有显示 HCSN 圆周价格反馈的准确率或训练时间优势。**
18/18 个训练全部完成，使用真实 Tesla T4、PyTorch 2.11.0+cu130、FP32；
同为1138个可训练参数、同一初始化矩阵、同seed小批次和128次Adam更新。
native圆周模型的官方test准确率均值为 **38.57%**，普通tanh RNN为 **83.11%**；
native的128次更新平均用时20.445秒，RNN为0.539秒。
原价反馈也没有超过无价格plain控制组。全部失败门槛、较差结果和数值问题均保留。

这个结果支持“已实现可微的有限时间圆周流，并完成真实GPU、梯度与冷重放核验”，
不支持“已经得到优于SNN/RNN的编码器”。本实验通过BP训练，不能作为无BP训练优势的证据。
固定合同的A/L只进入内在向量场，递归传递的是连续phase读出；
本次未训练自由边界、未把独立A/L两通道同时作为跨层消息，也未训练多模态模型或Transformer。

协议：[PROTOCOL.zh.md](PROTOCOL.zh.md)。不可变输入及源摘要：
[build_manifest.json](build_manifest.json)。原始结果及逐样本logits按原字节分片保存于
[artifacts/manifest.json](artifacts/manifest.json)，用[reassemble.py](reassemble.py)
重组为`result.json`和`predictions.npz`。独立算术审计：
[analysis_results.json](analysis_results.json)。

## 一、比较对象与数据边界

官方PenDigits原始ZIP的SHA256为
`1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`。
保留7494训练/3498官方test的写者隔离划分；训练内预先分出6744拟合、750验证。
mean/std只由6744拟合行确定，原始数组、索引和全部算子表在[fixture.npz](fixture.npz)。
这个官方test此前已被仓库研究使用过，因此此次是固定开发基准，不是独立新数据确认。

六臂共享24宽输入、24×24递归矩阵，以及mean+last的48维非仿射LayerNorm和分类头。
原hard-phase放入新的1138参数外壳，并不等于历史610参数完整模型的直接复测。
circle-native、circle-plain和circle-plain-rate均用每token四步RK4，token时长.2。
native/plain的onset位置匹配；rate控制另按无标签理论常数γ=1.17873395926匹配近临界周期系数。
它们的全域周期、初始速度、状态数及计算量并不完全匹配，协议从未声称这些相同。

所有超参数、种子64003/64019/64037、验证阈值80%/85%、官方test检查点64/128，
在本次分类结果出现之前冻结。以下主表使用128步固定终点，不挑选test较高的检查点。

## 二、准确率：原协议完整保留

百分数后的“±”是三个种子的样本标准差，不是置信区间。

| 模型 | test种子64003 | test种子64019 | test种子64037 | test均值±SD | 验证均值 |
|---|---:|---:|---:|---:|---:|
| circle_native | 38.279% | 38.107% | 39.337% | **38.574% ± 0.666** | 42.400% |
| circle_plain | 41.023% | 38.393% | 41.195% | 40.204% ± 1.570 | 43.956% |
| circle_plain_rate | 38.193% | 39.022% | 40.395% | 39.203% ± 1.112 | 43.244% |
| hard_phase | 58.491% | 51.973% | 54.803% | 55.089% ± 3.268 | 57.333% |
| tanh_rnn | 83.476% | 84.048% | 81.818% | **83.114% ± 1.158** | 88.800% |
| lif_surrogate | 52.773% | 56.547% | 54.831% | 54.717% ± 1.889 | 55.644% |

64步的test均值依次为29.007%、28.940%、29.950%、44.140%、75.348%、42.291%。
因此结果不是因为选择了一个偶然较差的终点而翻转：在两个预定检查点，RNN均明显更好。
native与plain在128步三个种子的正确数分别为1339/1333/1376和1435/1343/1441，
本次每个种子native都较低；这只描述本协议，不构成对所有价格动力学或超参数的否定定理。

完整逐样本配对正确/错误数在`analysis_results.json`，未把同一个test的三个seed当作
三个独立数据集，也未假定同写者样本独立来计算显著性。

### 预定 time-to-quality

只有tanh RNN达到预定验证质量。三个seed均在64步检查点达到80%，
从模型构造开始累计wall分别为0.2893、0.2872、0.2845秒；
达到85%的检查点为96、96、128步，对应0.4366、0.4324、0.5721秒。
其余五臂共15个训练在80%和85%两个门槛上均为**128步右删失**。
不把未达到的质量变成“已达到但更慢”，也不将阈值降到观察到的准确率附近。

这些是同一个已启动GPU任务内的累计模型时间，包含此前验证；
不是18个独立冷启动云请求的时延。

## 三、计时与资源：包含准备、检查和回收

下表是三个seed的平均值。CUDA事件列为更新起止事件区间，
不是剔除host发射间隙后的纯kernel活动时间。显存为PyTorch峰值allocated，
包含共同驻留数据等，不能解读为模型权重本身的大小。

| 模型 | 128次更新wall/s | CUDA事件区间/s | 构造+训练+预定评估/s | 最终h/2复算/s | 合计模型/s | 峰值allocated/MiB |
|---|---:|---:|---:|---:|---:|---:|
| circle_native | 20.445 | 20.438 | 21.965 | 1.010 | 22.975 | 65.031 |
| circle_plain | 8.839 | 8.833 | 9.389 | 0.360 | 9.749 | 31.602 |
| circle_plain_rate | 8.845 | 8.838 | 9.389 | 0.356 | 9.746 | 31.602 |
| hard_phase | 2.102 | 2.096 | 2.274 | — | 2.274 | 21.777 |
| tanh_rnn | 0.539 | 0.533 | 0.581 | — | 0.581 | 20.178 |
| lif_surrogate | 2.329 | 2.323 | 2.531 | — | 2.531 | 21.211 |

native更新wall约为RNN的37.94倍、plain的2.31倍。
参数数相同没有消除价格查表、多阶段积分及反向图的实际代价：
native另有8192个固定FP32表系数，即32KiB非训练buffer；圆周一个phase状态与hard/LIF的
voltage+trace状态也不相同。这里没有进行kernel融合或最优硬件实现搜索。

共同开销和原请求全过程另列，均不摊成某一个模型的独立冷请求速度：

- 缓存官方ZIP的读取/验证、分层划分与归一化、价格表构造、独立数值检查及打包：0.2372秒。
  ZIP复用先前已核验文件，本次没有重新下载它。
- 云端NumPy/Torch导入：8.9156秒；数据解包、传输、CUDA初始化与矩阵乘检查：0.5881秒。
- 实际Torch价格/梯度/RK4与Adam短预检：6.9219秒。
- 18个模型及最终h/2复算合计：143.5659秒；整段任务脚本记录：**163.1785秒**，含产物写出等。
- provider日志最后的notebook转换记录为其时间轴172.5146秒；该平台收尾没有被计作模型训练。
- 原计划建立至ROG完成回收和资源reconciliation：**354.3367秒**。
  原execute claim至该状态：**335.2313秒**，含提交、平台启动/排队、状态观察、下载与校验。
  观察粒度不允许把这些开销差额全部称为纯排队时间。
- 主控继续分块将7.18MB声明产物传回当前工作目录，并逐块和全文件核验，
  完成于2026-12-01 08:33:39.787 UTC，即execute claim之后约715.047秒。
  这一实际工作流时间包含工具传输和期间的分析准备，并非计算kernel基准。

plain theta在分段常驱动下还存在解析Möbius/矩阵指数流。
当前协议为比较拓扑/原价作用使用同RK4，并没有测最优plain解析实现。
不能把这里的RK4时间说成圆周模型的必然下界，也不能据此声称已超过最强plain实现。

## 四、数值与梯度：通过的部分和保留的失败

### 真实CUDA与短梯度检查

设备报告为Tesla T4，实际设备矩阵乘结果10416通过。
全部六臂forward/backward有限、梯度非零、单步Adam有限，初始化参数SHA完全相同。
五个有普通导数契约的臂，FP64随机方向有限差分最大误差为5.13×10⁻¹¹。
LIF明确使用fast-sigmoid surrogate；没有将它宣称为硬阶跃的真实导数。

GPU上的FP32价格值/导数对原解析参考最大误差分别为2.1621×10⁻⁷和3.3426×10⁻⁷；
FP64相应值为2.2306×10⁻¹³和9.8117×10⁻¹⁰。
FP32单token相位对冻结NumPy RK4参考的最大差不超过4.241×10⁻⁷。
理论原场为光滑圆周场；实现采用Hermite表，FP32系数舍入只保证这里实际检查过的数值精度，
不能把它标成整个浮点参数域上的精确C∞算子。

### 最终权重的h/2复算

9个最终circle模型都在完整750验证和3498test上，用同一最终权重将RK4步长.05减为.025。
test logits最大绝对变化不超过 **5.603×10⁻⁶**，9组类别分歧均为0；
对应验证结果也逐组归档，开销已在上表单列。
因此本次低准确率不能用当前已测到的RK4步长误差解释。
这仍是已训练参数和给定样本上的复算，不是所有可能网络/输入的统一误差证书。

### 字节、预测算术与独立CPU冷重放

`analysis_results.json`的完整性检查全部通过：官方原始数组与split摘要、源和fixture摘要、
18组完整性、同seed相同小批次、108个完整权重snapshot及全部预测一致。
从归档logits独立复算36个官方test检查点的CE，最大差为1.535×10⁻⁷；正确数全部吻合。

[replay.py](replay.py)不依赖Torch，从原始坐标、归一化、价格表、最终权重在NumPy CPU
独立重放18组完整test；结果在[replay_results.json](replay_results.json)。
**18组所有类别winner均一致，但预定2×10⁻⁴ logits门只通过17/18。**
circle9组最大差不超过3.398×10⁻⁶；其他通过臂最大差不超过8.166×10⁻⁶。
LIF seed64019出现 **0.0545713** 最大logit差，虽然未改变类别，仍保留为数值门失败。
不能因为accuracy相同就说完整浮点语义完全相同，不能在看到它之后放宽原门槛。

后续独立同权分支定位见[LIF_NUMERICAL.zh.md](LIF_NUMERICAL.zh.md)及
[lif_numerical_results.json](lif_numerical_results.json)。唯一超门样本是官方test第1152行（0-based）；
NumPy在token3/substep3/neuron3处算得`free−.5==0`，按`>=`走hit分支。
仅在诊断中把这个decision反转，全test最大logit差降为2.9803×10⁻⁶，
该行十维logits差降为6.259×10⁻⁷。归档没有GPU中间state，故这是贴阈值分支差异的强间接证据，
不是直接观测到GPU阈值裕度。该反事实诊断不替换原模型、不用于正式预测，原重放失败不改写。

## 五、只用训练/验证的开发诊断

[diagnostics.py](diagnostics.py)和[diagnostics_results.json](diagnostics_results.json)
在看到本次结果后新增，明确标为描述性开发诊断；不再训练、不调整模型、且不读取官方test。

1. **工作区没有充分进入发放段。** native及plain最终在750×24个验证神经元序列上
   都没有穿过π；native最终最大phase分别约2.907、2.835、3.003。
   总输入时长只有8×.2=1.6。plain-rate有578、99、199次穿越，但分类质量仍低。
   所以“没有脉冲”是本次工作区事实，而不是唯一已证明的失败原因。
   官方test同样native/plain零穿越，rate有2829/524/931次，原诊断全部保留。
2. **不是可直接归结的输入sigmoid全饱和。** native最终token的输入sigmoid均没有落到
   [.01,.99]外，drive对preactivation的导数中位数约.293–.301，上限为.35。
   这只能排除该简单描述，不能证明不存在其他梯度或可辨识性问题。
3. **读出特征的有效维度很低。** 以验证48维特征的中心化协方差参与率
   `(tr C)²/tr(C²)`计，native三个seed为1.716、1.683、1.657；plain为1.773、1.702、1.658。
   它们90%特征方差只需2个主成分；RNN为4.512、4.532、4.572，90%需5个。
   这是低秩工作区的证据，不是“提高秩一定提高准确率”的因果证明。
4. **固定原价在共同初始点只小幅改变了读出。** native/plain初始权重逐参数SHA完全相同；
   验证特征相对Frobenius差为3.31%–3.64%，逐行cosine均值超过.9993。
   加入价格没有自动形成独立、丰富的双通道表示。
5. **训练确实下降但没有达到任务质量。** circle末8步平均训练loss约1.71–1.80，
   native验证CE约1.72–1.77；RNN末8步训练loss约.41–.46。
   归档只记录训练过程中最大裁剪前梯度范数，没有逐步范数或裁剪比例；
   不能把一个有限且非零的最大值用作最终没有梯度问题的证明。

hard控制的语义还必须保留：其`trace+2v`在reset时两个跳变严格抵消，
段间满足`s′=−s+2I`，无bump部分本来就是连续线性滤波。
平坦bump令单token常驱动读出可以平滑粘接；跨token切换仍需分析隐藏相位与事件灵敏度。
新circle的明确构造性质是全状态没有reset，不能把hard对照描绘为每个阈值都必然不可微。

## 六、原请求、产物与闭合范围

- Hepta request：`hcsn-smooth-phase-pendigits-20261201-v1`。
- Provider request：`hc-e4dd170804df81220a30291059076f5cdd22b2bf`。
- Kaggle kernel：148773354；原notebook/version1身份核验通过。
- 原源SHA256：`0bb97a3b963fb7a3fecaac8cfe3c325d235dc30f5b1a74483ddfeee2ecf9f7f8`。
- result.json：1,041,572字节，SHA256 `d8b37ca5c8e6c20625f0cfb68643e0cd0dab3f731a01c407a7a641bed4943a7e`。
- predictions.npz：6,143,007字节，SHA256 `fd382105ac6bae1f3f36dda4e5021c1a79d1361c5e430d9668b97ce734de4b79`。
- 08:27:19 UTC账本为COLLECTED，记录artifacts_verified_and_retained及complete_and_resources_reconciled。
  既有Colab未知allocation未改写；本任务没有换账号、换key或重投。

[dispatch.json](dispatch.json)、[plan_receipt.json](plan_receipt.json)、
[execute_receipt.json](execute_receipt.json)、[terminal_receipt.json](terminal_receipt.json)、
[provider_receipt.json](provider_receipt.json)、[hepta-execution-manifest.json](hepta-execution-manifest.json)、
[provider_stdout.json](provider_stdout.json)、[transfer_checks.json](transfer_checks.json)保存原过程。
为满足原CI单blob512000字节限制，原始result先用gzip(level9,mtime0)无损压缩，
得到591755字节，再分为2片；predictions保留原NPZ字节分为15片。
每片最多409600字节，均为原生binary；没有将125个base64传输片放入版本库。
在全新空目录实际重组后，两份完整文件的字节数与上述原始SHA完全相同。
clone后先运行`python reassemble.py`，再运行`analyze.py`、`replay.py`及`diagnostics.py`。
已存在且摘要一致的完整文件只校验，不同摘要的已有文件不会被覆盖。
一次在execute持账号锁时的inspect返回ACCOUNT_OR_REQUEST_BUSY，按原请求等待后恢复，原失败未删除。
分块读文件一次helper传输错误仅重读同一版本；最终每块及全文件摘要均独立核验。

真实执行、固定协议、产物回收、资源reconciliation、circle梯度和最终数值重放已有证据；
**性能优势仍未成立，LIF跨实现logits稳定性仍有一个明确失败，原始全模态/边界通信/无BP目标没有因此闭合。**
下一实验必须先提出独立可检验假说、冻结协议，再用训练/验证设计判断；
不能通过追着本次官方test改时间尺度、加长训练或更换阈值来重写这18个结果。
