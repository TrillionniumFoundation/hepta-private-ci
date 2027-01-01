# R17 公开无输入材料与同PID bootstrap

## 明文源和身份

构建器只读固定六源a38fbc612f75d3eee608ac9e146e5cc0f2682879、科学manifest及runner最小收据绑定修订0bb611260b04213ad7eb85ee2db888bd8ca5007a。科学manifest SHA为bbd1760b343668fc36628feac1d8b3c0923efc941708661bedb8fa83a05c3b37；runner manifest SHA为a17598cbaa0a26411770dd75eb83b7050665d5815beed110aa8f602b2714c5e7。

十件运行材料为六源、科学manifest及三件runner源/说明/manifest；无普通输入、模型权重、网络取数、输入压缩或拆分。完整明文Python payload≤262144B，包含全部十件内容及两份bootstrap模板。builder对四份Python科学/执行源码和最终payload只做AST，不导入/执行它们。published prefix/suffix必须逐字等于builder中的模板，运行前后均读回。另保留源码静态预览；它不是实际builder或科学执行。

builder为单一有界准备进程：原起点25秒ALRM、AS192MiB、CPU20/23秒、FSIZE4MiB、CORE0、一CPU，外部可35秒/256MiB。源读取、AST、写出、字节数及wall分别记账。已有destination拒绝；普通异常保存BUILD_RECEIPT及已写前缀。预览/AST/实际builder的执行身份分开，不能将它们计成0准备成本。

## bootstrap与原120秒

payload最早记录time.monotonic，按剩余量设置120秒默认且解阻塞ALRM/TERM；实设AS256MiB、CPU75/80、FSIZE4MiB、CORE0和一个CPU。记录PID/start_ticks/原clock，十件源按清单物化并完整读回，再同PID os.execv至-I -B wrapper。exec不创建子进程；wrapper保留同一clock及资源，只能重设剩余时间。完整科学runpy加最后receipt与stdout刷新≤60秒，整个源物化/科学/ZIP/终态保存≤原120秒。

bootstrap的R17_BOOTSTRAP_RECEIPT.json路径就是14件产物之一，--bootstrap-receipt显式传递该同一路径。--payload-path从实际__file__.resolve取得，wrapper逐字读回并与bootstrap记录绑定。wrapper额外比较原bootstrap前后身份及ZIP内BOOTSTRAP_BEFORE_EXEC原副本，不能用改变后的新hash替代原件。

exec意图不是科学成功或0科学的终态证据。若只剩原意图/UNKNOWN，保持原身份；默认alarm/OS终止只能承诺已fsync前缀，不能保证RAM后缀、全部ZIP或最终收据完成。

## 正式无输入接口与产物

Colab：public-ml-600s-work1g-art32m-v1、普通CPU、timeout120。上限600不是本请求预算；不登记private-input-manifest或private flags，不伪造private attestations。出现private输入环境变量直接拒绝。ROG只在两云明确pre-submit不可用后用同固定数学源的rog材料，实际CPU0及H MemoryMax384MiB/一CPU quota另读回，单进程AS仍256MiB。不得据历史401或库存UNKNOWN替代fresh正式准入。

用户清单恰14件：R17_ARTIFACT_00.zip至11.zip、R17_RECEIPT.json、R17_BOOTSTRAP_RECEIPT.json。本public无输入路径没有两个自动private attestation。12卷各≤3MiB、合计≤31MiB，全部返回件严格<32MiB；stdout/stderr为正式工具保留名，另存原输出，不作为用户artifact登记。科学157件/每件3MiB−8192/合计30MiB保持不变。

collect须逐件读取14件并逐ZIP成员核名/长度/SHA；独立保留post-ZIP stdout、provider权威退出和release。不可只看总ZIP hash，不能把ZIP之前状态当作最终收据。

当前仅冻结源和AST预览，正式plan与唯一科学须根审放行。未声称参数导数训练、金融内域新解、HIA或多模态模型资格。
