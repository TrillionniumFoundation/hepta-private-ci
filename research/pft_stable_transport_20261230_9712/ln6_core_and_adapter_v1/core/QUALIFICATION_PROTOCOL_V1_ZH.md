# 六对整数包络：最小纯核与一次有限合成资格 V1R1

## 当前状态与范围

本包仅源码准备和AST检查。尚未import执行核心、资格、参数提取或模型；不得将本协议、freeze、测试设计当作资格结果。根全文审阅后统一派发一次合成资格。旧proof/science/auditor不变，不回放旧suite，不读取真实参数/NPZ，不fetch checkpoint。

数学依据为 `layernorm_integer_envelope_design_v1/INTEGER_LAYERNORM_ENVELOPE_PROOF_V1_ZH.md`，SHA256 `43c28411bae8c1c79dfed8d4212515273d26d16c2398172a9e6fd54f31240c37`。本核只给理想LayerNorm＋精确softmax的Phi以前的二次风险上界，不数值求Phi，不声称native总体保证。

## API 与严格合同

`bound_three_row_head(parent_rows_f32, candidate_rows_f32, gamma_f32, beta_f32, binding, trace=None)`：四项必须是exact bytes，长度依次1536、1536、512、512；固定little-endian有限F32。d128、词表50304、三行按[0,2502,4797]排序，outside为其余50301行。0号slot是outside概念行，不与可编辑token ID 0混淆。

binding精确六键：schema=`pft.ln6.binding.v1`、core_version=`pft.ln6.core.v1`、word_format=`ieee754-binary32-little-endian`、scope、lineage、inputs。inputs四个同名buffer项各为固定bytes数及64位小写hex SHA256。lineage精确四个SHA字段：parent_sha256、candidate_sha256、gamma_beta_source_sha256、invariance_evidence_sha256。核心用有界规范JSON返回binding_sha256；不把它称为认证签名。

scope精确匹配源码SCOPE：理想实数LayerNorm/exact softmax、固定维数/行/词表、outside非空且全部未变、body未变、head bias未变、对角仿射/零均值/方差除数d、epsilon严格正、温度字符串`1`。类型同样严格，bool不冒充整数。

**四个buffer只能核自身身份，无法证明body与全部outside未变，也不能独立证明gamma/beta来自所称checkpoint。** lineage与scope是外部需证明的调用合同。真实adapter必须核相应来源、完整不变性及参数字节；result明确`scope_evidence_verified_by_core=false`、`native_population_KL_guarantee=false`。synthetic中的来源SHA仅标识人工fixture，不冒充真实证明。假设同进程串行、已核源码及标准库，没有宿主代码任意改模块全局的安全沙箱声明。

trace仅接受None或空exact dict；非空/错误类型在修改前拒绝。有效空trace从入口记录attempted、stage、哈希/解码/整数操作/逐pair尝试与完成。异常保留已记录工作，returned=0；成功完整构造result后才标returned=1。无内部clock，完整时间/资源由外层计量。

## 数学工作和结果

按位解码，先新−父精确整数差，再作pair差；禁止先F32重舍入。固定六对，A=Σub，C=128Σ(ug)²−(Σug)²，逐对一次isqrt并核q²≤C<(q+1)²。平方时上下相同，否则上界q+1。分别取max得[L,U]/2^298，KL上界U²/2^599，仅tau1。

result含每对A/C/q、两个检查平方、完美平方标记、上下整数分子，及全局M区间、KL上界。M下界不是KL下界。返回全部为整数/布尔/字符串/容器，不使用浮点计算参数界。C检查至1126bits，successor平方至1127bits，最终U²至1128bits。

成功的主要账本固定：1024解码、1158减法、2323乘法、2322加法、6个乘d左移、6次isqrt、10次max比较、6对。该账本不包含每个输入门、bit_length、解码掩码、hash、JSON、对象开销或isqrt内部步骤，不能充当机器指令数或实测耗时。四buffer哈希4096B；binding哈希另计；整个来源读取成本不包含在4096B内。

## 十组新增控制与预期入口账本

1. 全零增量：M=0，全部C=0。
2. 正负零原位不同但实数差为0。
3. beta-only：gamma=0，三个行幅为1、−2、3且beta首项2，M精确为10。
4. 非零常数ug：P投影必须令C=0，beta=0时M=0；防止遗漏均值投影。
5. 最小次正规fixture：C=127，独立手算root区间[11,12]。
6. 两个相反次正规坐标：C=256，非零平方根精确16。
7. 最大有限正负F32：独立闭式F=(2^24−1)2^253，M分子=1024F²，最终平方触及1128bits。
8. 19项来源/版本/布局/类型/长度/scope拒绝，均应在解码前终止。
9. 四输入分别放+Inf、−Inf、quiet/signaling NaN；核部分解码尝试/完成数，isqrt=0。
10. 非空trace拒绝且原dict不变。

预期总31次public API入口：7返回＋24预期拒绝；30项使用有效空trace，另1在入口拒绝非空trace。七个返回用手算闭式逐pair核A/C/q/上下端点，不复用核心reduction或isqrt作为测试答案。试验只产生synthetic bytes；没有随机扫域、浮点oracle、真实参数、旧控制或多次重跑。

## 单次有界入口

`qualify_integer_envelope.py`在核固定五文件source freeze、cleanup硬SHA后，只运行一个owned child：`python -I -B test_integer_envelope.py --out <new>/CONTROLS.json`。不得直接调用测试绕过这层。源码freeze本身由root参数传SHA；输出目录create-only。

固定预算：1 CPU、256MiB address space、CPU soft10s/hard12s、wall30s、owned cleanup最多5s；主wait最多1600poll。正常及异常统一finally调用旧已审cleanup `68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2` 原字节。未收终态时完整CPU/RSS为null，已观察reaped成本另列；cleanup成功不冒充资格成功。晚观察终态超过wall预算也拒绝。

源每文件≤64KiB，总≤192KiB；freeze≤32KiB。CONTROLS≤256KiB，两个日志各≤64KiB，receipt≤128KiB，总返回读取≤1MiB且cap探测字节计入。文件read返回字节按实际记录，不宣称物理磁盘I/O。child禁止额外进程和socket，外层唯一子进程的wait4 CPU/RSS与完整墙时单列，父CPU/wall从输出目录创建后计至最终receipt序列化之前，另列且不重复相加；不包含后续最终序列化、receipt写入、终端摘要和进程退出。源前后SHA必须相同。失败保留输出，不覆盖部分receipt；仅一次stdout完整receipt fallback，不自动重试。

准入命令模板（只供根审阅后执行）：

```text
python -I -B qualify_integer_envelope.py --freeze <SOURCE_FREEZE_V1.json> --freeze-sha256 <exact SHA256> --out <new qualification directory>
```

本阶段没有actual参数读取request；合成资格通过也不等于真实来源或native风险通过。

## R1 来源与唯一修订

原 V1 freeze 为 bff8878cc5682fe510b397ea28245ef4bf27c446cc4191cf65b3ecfa63b1ac4b，完整保留且未执行。独立静态审阅指出：read已返回而close随后失败时，返回字节累加不能放在with退出之后。V1R1唯一Python源码变化是把Reader.read的bytes_read累加移到with内、紧接read；reads_completed仍在close与上限检查成功之后。数学core、test与cleanup原字节未变，预期31入口/7返回/24拒绝和10组不变。

新operator：11562 B，SHA256 c72e363d83577974192d098ff40929c8bc1390be418fa8c809b1732eb0a720cb。唯一源码diff见 R1_ONLY_SOURCE_DIFF.patch。本修订只完成源码/AST/身份准备，未增加或执行测试、参数读取或模型；根须核新freeze SHA后才唯一准入。
