# Direct 硬文本不动：既存原档最小只读诊断

## 当前状态与目的

本包只完成源码、依赖原字复制及 AST/compile；没有运行 extractor、margin 函数或任何候选。根是后续一次只读正常作业的唯一启动者。旧 Direct、joint、N7 及我方已暂停的重复 Direct 草稿全部不改。

已审 compact 包能证明：独立 Direct 的 T weight/bias 共 6392 词全部更新，text payload 在128对硬输出比较中均未改变，文本硬质量不变。但 compact 43 件没有可用的 `BlockTape.features/original_text/text_output` 数值。不能用非零梯度、参数范数或已有质量分数倒推实际 argmax margin。本包只从真实已完成的197206803 B归档提取原字，不重新 forward。

## 精确旧来源与准入

原 science job `1a2b8ca3700-49c7-99e`；原 source MF `ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155`；完整 ZIP SHA256 `2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4`。输入为该单一 ZIP、science 与成功 reader v2 的原 STATUS/LOGS、3333 B reader RESULT。reader v1 的失败仍由既有独审包完整保留，新包不取代它。

`ROOT_BINDING.template.json` 给已核大小/SHA及已知归档和 reader RESULT 路径。四 normal 原件的目的路径必须由根真实安装后填入，`source_manifest_sha256` 必须填本包实际 MF；模板未绑定即拒绝。入口不下载、不重传、不搜索另一个归档，不猜新的 target 路径。

启动命令的形式是：现有带 NumPy 的 Python 解释器运行 `source/run_once.py --binding <实际绑定JSON> --output <全新输出目录>`。源码可逐字移到任意完整包根，所有包内依赖均相对本包定位。固定资源上限：1 CPU、每进程1GiB AS；child wall120秒、内部110秒、CPU90/100；parent CPU20/25；normal建议150秒；每流8192B；child产物8MiB、完整raw及ZIP各12MiB；输出盘至少32MiB。这些都是上限，不是已测完成保证。父子CPU分别计，不把它们写成同一合计CPU预算。

## 最小数据路径

1. 完整读原 ZIP 做全SHA，核10648个唯一成员名和12原科学源的SHA。该全SHA是完整输入身份，不另冒称逐10648成员重新CRC解码。
2. 只定位 `evidence/INDEX.json` 中两条 `mm4.direct.complete_endpoint_return_before_checks`。按实际保存顺序绑定 before/after，再核各行 actuator identity 与原 `CHECKPOINTS.json`，不能仅按同名标签推断新旧owner。
3. 复用原 `GraphView`，对这两条完整保存endpoint图做完整inert typed验证。绝不调用 `admitted_classes` 或 `restore_live`，不实例化模型类。原四个 reader 依赖逐字复制为本包 `source/deps/`，不会导入旧科学模型。
4. 每图两行，取 `row.common_static.steps[0].actuator_tape.text_tape`。这是实际 text actuator 的完整返回，不是 static15 frame 上不存在的新增tape。读取四位置、16features、原/输出logits、affine/scaled和identity。把实际 text owner 的全weight/bias字与该phase原NPZ相等核对，把features/original_text与同一row.root的原head tape相等核对。
5. 核 static15 的实际输出text确等于该text_tape；对已有原compose返回的text decoded值只取四位置，不重跑decoder。四labels仅来自同档原 `TERMINAL_DEFINITION.json`，与joint冻结定义全SHA相同；不打开任一private目标源路径、不重新对齐、不做DP。
6. 每个小原字投影先create-only保存，随后执行跨绑定断言。随后仅对四对保存logits做Fraction差值与固定盒界，完整返回再保存。保留失败prefix、两流、source-before/after及整小档；不自动重试。

完整typed验证会读取原endpoint中已经保全的历史字节，其中含旧目标缓存返回；不能把这种原档读回说成从未接触任何历史标签。本包不访问新目标，数值诊断只用原四labels，不使用数值目标数组，也不更新任何参数。

## 要返回的八个slot诊断

逐row、逐slot保存：before/after first-maximum ASCII、runner-up、目标class、目标rank、winner margin、target margin、目标logit变化、94类最大绝对logit变化。所有margin都是保存binary64词的精确Fraction差，不是小数打印后相减。first-maximum平局规则为最小ASCII，并核对原tape及已有codec返回。

令 `delta=max_c |l'_c-l_c|`。若原winner与runner-up之差严格大于 `2delta`，则任何两类的相对变化至多 `2delta`，原winner仍严格最大。代码同时报告这个充分证书与实际winner是否相同；证书未过不等于实际winner改变。非零连续梯度可提高固定label概率而仍未穿越硬argmax边界，必须以保存词实际诊断，当前不提前宣布原因。

## 参数盒的可达性上界

原 `text_block.py` 是仿射残差，**没有额外tanh**：固定输入的feature `f`、旧head logits `l0` 和正beta下，

\[
l_c=l^0_c+\beta\left(\sum_{j=0}^{15}W_{cj}f_j+b_c\right),\qquad |W_{cj}|,|b_c|\le4.
\]

这里的beta来自该实际tape原F64词，before/after必须逐字相同；不得猜测为1/8。理想实数的每类半径为 `R=4 beta (1+||f||_1)`，目标 `t` 对其余类的乐观margin上界为

\[
l^0_t-\max_{c\ne t}l^0_c+2R.
\]

它允许目标类取独立最大、每个竞争类取独立最小。对这一**单输入**的分离参数盒，这是正确的乐观界；两输入共享同一组 W/b，不能据每行上界非负就声称两行同时可行，更不能推出本次1/16步可达。

源码另外给原顺序binary64算术的区间界。round-to-nearest-even是单调映射。对每个乘法，其区间端点为 `RN(±4|f_j|)`；按原16项先乘后加、最后加bias的顺序单调传播，再乘正beta并加原head词，得到每类闭区间 `[L_c,U_c]`。因此任何合法F64参数词的实际该模块输出都在此区间内，不依赖BLAS/FMA等价。用 `U_t-max_{c!=t}L_c` 给机器顺序下的目标margin上界；负值证明当前固定head/feature参数盒不能选该目标。若上界为0且有更小ASCII竞争者的下界等于目标上界，first-maximum同样不可能选择目标。普通非负上界只表示未被此界排除。

该证明只针对已经固定的局部 text affine 图与原逐步F64算术。不是完整400-state/encoder/codec的IEEE外包，也不是固定finite-sample函数之外的弱导数主张。所有计算只用Fraction和明确的binary64舍入转换，不调用原forward或产生待评分的新候选。

## 失败与输出范围

如果归档身份、图、owner、labels、positions、原head或before/after共同输入不一致，输出失败并保留原前缀，不改门、不找别的capture。若正常返回且某些label仍不可达，这也是完整保留的诊断，不追加训练或放大盒。原19个隐藏字节质量等整体指标不从四slot标签重新评分。

`HANDOFF.json` 给最终MF与AST记录；ROOT后续执行原件须另存，不把本SOURCE_ONLY状态追认为已诊断出实际margin。
