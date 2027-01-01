# Saved88 route A/B：独立 CPython3.14.4 profile，SOURCE_ONLY

这是一个新 runtime 合同，原361文件tree ccf9ff0d280865ab7a0a70aae854b07bd3ee50c0及其CPython3.13.18门保持不动。新namespace为pft971240-native-saved88-spawn-batch-runtime314-v1；ROOT_ADMISSION.template.json仍authorized=false。未执行新native、模型、HIA、VM、编译、安装或adoption。

## 改了什么

仅三份逻辑源码发生明确变动，完整11项字面替换见 RUNTIME31318_TO_3144_LITERAL_DELTA_V1.json：
1. 显式新CPython3.14.4/GIL/sys.version门；解释器固定/usr/bin/python3.14、7477160B/SHA52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
2. 仅系统解释器读取允许明确uid0；原source/inputs及339文件闭包仍必须属于执行用户，regular/NOFOLLOW/不可组或其他用户写入等门不变。
3. owner及两个arm都在前后读回完整解释器并保存身份。共6次、44862960B，实际计入io；对照成本已包含这些额外读回。
4. 新owner namespace，原2arm/89helper/176route计数与所有失败/UNKNOWN/late/cleanup门不变。

原sealed ELF、88 query字节和顺序、generation2、6272B packed body、339文件Hepta闭包、byte-only preparer及owned_children都不改。不是从原3.13.18延迟推算3.14.4性能，也不声称完整OS/stdlib镜像锁。原helper仍使用-B -E -s -m，不新增-S；两arm在同一已准入runtime中执行并各自核完整route/ABI/readbuf身份，才可报告这一次路由对照。

## 固定资产和恢复

references包含原ELF22224B、body6272B及closure76439B；vendor/Hepta/hepta直接复用原339文件/5242035B子树。FIXED_INPUT_RECOVERY_V1.json保留533fa7f9发布的79段原件完整映射与82/82 GET回执来源；它们不是本次需重跑的科学。

Root已将原完整R2 Library包恢复到私有任务主机；本次另一次纯字节提取已得到nested ZIP40195346B/SHAea68766605f2f85b1fb5a37fde22bcbefe991773e511d43b2507a97e4aafb37d，CRC、原outer SHA和落盘readback都通过，1900成员目录核对完成。实际主机路径/SSH/原工具记录只在private hepta-papers保全，不在本公开合同抄写。

inputs目录仍须由 preparation/materialize_saved_inputs.py 从该固定nested ZIP的177个JSON/body成员作byte-only物化，必须得到SAVED88_INPUT.json150421B/SHA8b90c36f6200f88d00eb75a3153436a6006b9a59537da506e119a5ea87d66095。该准备文件未被本次运行；它不解码任何F32数组、不量化、不调用native。只读原ZIP而不是再下载模型。按原 SOURCE_FREEZE_V1.json 的四输入pin验收后才可进入route试验。

## 审核后的入口

字节准备参数：
<PYTHON_STDLIB> -I -B -S <ROOT>/preparation/materialize_saved_inputs.py --model-zip <FIXED_NESTED_ZIP> --elf <ROOT>/references/ROUTER.so --closure <ROOT>/references/HEPTA_SOURCE_CLOSURE_V1.json --destination <ROOT>/inputs

路由owner参数：
/usr/bin/python3.14 -I -B -S <ROOT>/source/own_once.py --source-root <ROOT> --hepta-root <ROOT>/vendor/Hepta --admission <ROOT_REVIEWED_NEW_ADMISSION> --output <NEW_ABSOLUTE_CREATE_ONLY_OUTPUT>

Root需先审准确差异、runtime与完整byte custody，另准入独立new output。外部最终deadline300s；内部owner240s，arm105/观察110+清理5s；单CPU/nice15，owner/arm AS512MiB，native AS256MiB。CPU继承保持原已解释合同：owner soft15/hard88、arm soft20/hard88并显式默认SIGXCPU，原helper A hard1/B hard88；不是整树自动CPU配额。完整树成本由wait4，内层children rusage不得再加。

## 成功和失败范围

A=88单case helper，B=1个88case helper，A先B、warmup0/repetitions1。原值逐个校验，源/输入/解释器前后pin、完整owned tree和输出inventory全部通过才完成。收到失败/late/UNKNOWN立即停止，不能换key重试。原helper缺少每个native的原stdout/stderr bytes及独立wait4 CPU/RSS，这些仍null；只能新测每个arm的完整wait4范围。

生成结果cap16MiB；含小inputs、源闭包及所有结果的最终artifact profile32MiB。原40MB输入ZIP不重复塞入该profile。R2完整模型、自由解码、全词表和恢复证据不重跑也不因新微基准升级。保存的recursive未来query只是已有数据；不能把本次batch等同于真实decoder提前知道未来query。

新源均Git逐字回读，无AST/import/执行。新profile不含主机账户/SSH路径，完整只读环境记录和原件恢复回执由私有材料另存。Library原R2包不改，新的源/附录目前由未引用Git保全，未预称另有新Library上传。
