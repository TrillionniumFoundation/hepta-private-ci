# 保存数据支配关系：固定精确算术审阅入口 V1

## 范围与输入

只读已存在 RESULT 的 binary64 标量；不导入原训练源码，不加载私有 PT，不执行模型、原生前向、自动微分、训练、采样、sqrt、标量根、provider 或 H。
固定仓库 commit 31c70c29434b8b7a9a356b827a359b0cbcb4e429。
原文件 research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json；
Git blob 04d40769c513e279ea3b4175e9b48ccda83dedda；
391831 字节，SHA256 d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080。

原报告的执行状态、24 更新、72 试探、384 backward 是核对原报告字段，绝不算本次重新执行或独立重算私有梯度。

## 固定八组

顺序：original_mean、original_ndu、context_mean、context_ndu；每臂依次 validation、test。
每组保留原 continuation[0:64] 图像原字值，替换 [64:128] 为同 split 的 mean_image_silence 基线保存 continuation[64:128]。
不是取 mean_image_silence 的图像，也不是逐个挑选最优语音；替换策略固定为零波形。
源级同数据顺序由已阅读全文的 training_data/training_baselines/training_evaluate/training_passes 合同及原审计支持，本入口不重新核对未加载的私有输入。

每组128个原值与替换值全部记录 JSON pointer、binary64 十六进制字、整数分子/分母和精确差值；
64个语音另记录旧/静音 MSE 的全部原值与严格差。八组共1024 atom mappings。
每个检查均使用 Fraction，除原 JSON 数字解析为 binary64、有限性/bit 编码外不引入浮点算术近似。

## 数学前提和结论

原目标 F=mean(Y)-beta*(sqrt(1+Var(Y))-1)，U=H^{-1}(F)，rate=0、delta=1。
beta 是 binary64 .1 的精确提升；H(u)=a*u+lambda*logcosh(u)，a 是原 Python host 已形成 1.02 的精确提升，lambda 是 .005 的精确提升。
不将 a 偷换成数学十进制1.02，也不将其偷换成 1+Fraction.from_float(.02)。

全部端点值须在[-9/4,-1/4]；每组共同完整 cube [ell,hi]^128 宽 W<=2。
s=sqrt(1+Var)>=1，partial_i F=(1/128)*(1-beta*(Yi-mean)/s)>=(1-beta*W)/128>0。
替换每项不减，且64语音逐点严格增加，所以 DeltaF>=(1-beta*W)*mean(Delta)>0。
v<=1 且 sqrt(1+v)-1<=v/2，F>=-9/4-beta/2、F<=-1/4。
logcosh(-4)<=4，H(-4)<=-4*(a-lambda)<-9/4-beta/2，H(0)=0，a-lambda>0。
故两真实根在(-4,0)，两根之间 H'<=a，DeltaU>=DeltaF/a。
入口检查所有有理前件并输出这两个有理下界；从不实际求 sqrt、logcosh 或根。

同一保存 law 的 within/between variance 分解单列为诊断；不是同 context 多模态联合风险，也不替代目标或执行证明。

## 保存与失败

输入精确 pin、两份 Python 及本协议由 SOURCE_FREEZE 在执行前固定。
create-only 输出，单文件4 MiB，总12 MiB，保留256 KiB最终回执容量；
源/输入 finally 全部读回，不修改原件；任何失败非零退出，primary/integrity/final-write 错误分别保存；
最终 RESULT 落盘失败时 stdout 保留有界结构化摘要。
每一完整已写产物以成功全字节读回为完成条件。
此合同不承诺硬杀或 stdout 本身不可写时还能保存。

命令：python3 -B AUDIT_SAVED_DOMINANCE.py --input RESULT.original.json --output actual_saved_v1。
输入为本次从正常 Git connector 读取的既有原字；不是重造丢失的科学结果。

## 不扩大的结论

这里只证明保存标量的精确实提升目标被固定替换严格改进；未声称未运行的新机器策略结果、部署/初始化/硬件开销、波形级重新评测或全域泛化。
浮点/libm 的 U 端点误差、真实新策略费用与可行性仍需另接。
validation/test 均是原研究已使用的 development heldout，不另称新盲测。
