# 固定一次开发分析协议（仅源码，作者未执行）

## 输入、版本和科学范围

新 profile `ndu.modal4.absorbing-jump.local-dev.v1`；旧 B2、N7、文本流水线、
Brownian/native profile、价格、模型与各实际失败原件不改。
唯一旧输入为 `inputs/B2_RESULT.original.json`，完整1311551字节/SHA
1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a。
它包含已曝光训练后的真实返回，不是public-ML数据许可，也不是新的target输入。
运行地点由root正规准入（预拟ROG）；不能静默转到只允许公开输入的云profile。

两案例固定 P18_08/P31_06 的 shared endpoint；不依结果替换行/owner、选择mask、
重新训练、FD、原模型/codec/native或读取目标文件。每行只用 static15+8 paid
质量。原192payload只保留其完整保存身份和上游资格引用，本次不重读payload。
本次所有数值是新的 exact Fraction/risk/QP 分析工作，不能记为零成本旧结果。

## 固定新数学参数

独立首次事件吸收 Poisson定义；原两质量exact归一化；rho/kappa/A固定沿原同根
公开保存数值的binary64解释；d=(1,1,1,1)，上限r<=1，18轴原账本的保守
single-capacity embedding，B=1。原common费在新值求解后外扣；仅原incremental
费入吸收Y。anchor=保存Stop15 gross。共同盒[-1/4,1]、child monotonic gate
2A*5/4<=1。rho/kappa耗散位置与旧C0层不等价，协议不声称等价。

a/v保存精确原值；24bit nearest dyadic只用于256bit QP接口，完整误差E进入
最终真实模型区间。正energy用33固定节点；零energy用1节点；不自适应加精度、
加节点或重试。严格risk的s<=1024、exp<=64、192bit门完全不变。零速率可返回，
无强制正收益或紧gap门。ODE与全时域最优不执行。

## 调用上界与计数语义

| boundary role | 上界 |
|---|---:|
| saved_input_admission | 1 |
| original_resource_budget | 1 |
| build_jump_model | 2 |
| local_global_solve | 2 |
| risk（包含grid和candidate energy） | 132 |
| original_qp | 66 |
| sqrt | 130 |
| exp endpoint | 260 |
| 合计named boundary | 594 |

这些是实际被retainer包住的函数边界，不是Python每个内部函数或每个Fraction
算术指令的总数。原resource helper内部调用及QP内部KKT算术均在相应完整父边界
和总CPU时间内。expected requests/attempts/returns/ACK 分开实计，分析失败可形成
不等前缀；不得用上界填实际数。全成功普通check为16；另有8 moment中间返回、
最多66 energy-node中间返回。实际zero risk分支不补虚假sqrt/exp调用。

## 正常执行和资源

一进程、一CPU affinity，CPU soft100/hard120秒，AS512MiB，数学wall110秒，
finalization最多30秒，absolute140秒；normal180秒。资源门是上限不是成功保证。
限制原记录2MiB、5000记录、journal20MiB、raw24MiB、完整ZIP与receipt合计25MiB、
工作产物加原流64MiB、现场free128MiB。完整input允许2MiB，其余单源1MiB，
manifest最多48件，归档最多128件。严格门不足时保留失败，无自动重试。

调用形式：`python3 -I -B -u source/run_once.py --output OWNED/first_local_v1
--expected-manifest-sha ACTUAL_FROZEN_SHA`。output、ZIP、receipt均create-only。
root在出版并独立审阅后唯一启动，作者只做AST/compile与字节身份检查。

## 保全与成功判据

源/完整旧JSON先写原件；每named request先file fsync+whole readback，实际返回
完整typed保留后才check。新目录项同步在ACK前完成；typed包括Fraction、tuple、
list、dict、严格Interval、int/bool/None和原字字符串，不伪造F64数组。
unexpected float先完整hex保存再拒绝，不作原NaN payload证明。

close后每条记录按offset/length/SHA/EOF完整恢复，再做严格typed roundtrip。
源前后包括旧输入完整SHA，ZIP逐成员streaming SHA/CRC/EOF。来源绑定失败、
模型域失败、risk/QP门失败、资源/IO失败均保留已ACK前缀；不把pending记完成。
返回之前仍未捕获的Python错误不被finally中的return吞掉。

RESULT中的passed_before_archive只是阶段状态。最终必须同时有外部normal
succeeded/exit0/完整两流、最终receipt passed、无finalization_errors、源前后
同字、完整typed读回和完整ZIP。原普通sourceprep成功不能被称为这两个case成功。

## 后续实际审阅最低内容

完整读取INPUT原件、所有CALLS、全部typed returns/intermediates、16普通checks、
source前后、archive及normal。独立读取已存a/v/fee等精确量可验cash恒等式与
非中心矩关系；从已存g/g'区间、QP dual和cover数据可复算局部gap，不重跑模型或
strict exp。上游完整B2 journal资格仍按原审阅范围引用，不靠新metadata宣称再验。
