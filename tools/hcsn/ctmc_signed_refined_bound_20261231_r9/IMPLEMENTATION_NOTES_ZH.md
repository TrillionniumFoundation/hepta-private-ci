# R9 科学源冻结说明

本次只物化完整源并进行AST解析/哈希/字节读回，未导入科学模块、未求任何新jet或积分。c2156de2协议开头的“尚无源码”描述的是其事前设计时点；当前科学源已经写好，包装与执行仍须后续审阅。原数学对象、Lambda256、q、Omega、N、误差门、466新中心jet及180/240秒合同不变。

## 固定依赖

- arithmetic.py 与原R7r2/R8算术源码逐字相同，14487字节，SHA256 a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149。
- model.py 为原R7r2 Transform，17198字节，SHA256 43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5。
- legacy_signed.py 仅是原R8 signed_qualify.py的文件别名，27722字节，SHA256 7ddc056d353f7ddec21628ceada64b001f9c25270c031f0c29e30437e11e5f47。新入口仅复用输入树准入、原语检查、资源记录和JSON辅助函数；旧main、旧Budget及旧source_binding不执行。没有运行时修改旧模块全局LIMITS。
- refined_qualify.py 为本轮唯一新增科学驱动，29200字节，SHA256 82e6ad58595ae4781b7038e03b14fa7e5f2ce2535b6e382ad4c4132777d2c6fc。

SOURCE_MANIFEST严格绑定这四份Python及原THEORY/PROTOCOL。别名文件中的旧CLI和文件名集合只是保留的原始字节，不是当前执行入口；当前唯一科学入口是refined_qualify.py。

## 数学接线

prepare_configuration按原最终叶分成75/76/82低频父叶和10/11/12中频叶。父M2以精确Fraction用于S0、S1，K2使用原local上端和q²+b²；中频、原高频尾和上出口各自独立相加。

refine_centers对每个低频父叶的两个新中心真正调用Transform.evaluate(center,center)，保存完整三分量复jet，包括实际计算但未用于新余项的中心Z_ss。两个子区间余项仍继承父整格M2；原raw不可变。233个父、466个子与jet逐项记录，之后精确验证S0/S1的四分之一身份与完整[0,256]覆盖。

evaluate_time_cell的J0/J1共享两组相位和三个解析矩，J1使用s_c=q+ic并保留-z1*A2项。实际区间值、斜率、频率值/斜率余项、时间一阶/二阶费用、中频费用及原tail/exit全部保存。全384格和768通道完成后才判断六门；拒绝仍保留整个固定面板。

## 记账及失败

Budget沿原R8结构记录高层请求、底层操作的started/completed/failed，新增上下文/父/子/jet固定计数；request内部异常也加入failures列表。成功路径必须精确满足466 jet、59648频格累加和119296 quad phase请求，所有实际原语计数不得超原硬上限。科学空间jet完成数和尝试/失败数分开，不把失败代入0成本。

R8原结果的单次固定文件读取在preflight中记录read_attempts/reads_completed和时间，源绑定与准备同受外层240秒；180秒科学计时从完整v3树准入前开始。它不产生模型调用，也不作为第2次旧输入admission伪计。科学结束无论成功或异常都尝试两输入和源的后核验，并保存各自完成/失败记录。

父/子、时间格、通道记录先挂载。每16个父叶/时间格以及阶段边界保存PROGRESS；caught failure保存全RAM前缀。OS强杀只能依赖已经落盘的前缀，不能声称未写数组已保存。直接入口构造输出目录失败可能无科学收据，外层runner必须先保留独立请求记录。旧R8资源/lifecycle结构将在独立包装中复用。

## 仅AST的实际准备成本

H job 1a2cd60e255-13a23-54de，实际succeeded/exit0。准备UUID731dba76-374b-4b33-a478-00dc5c033871，0科学导入/0模型调用，四Python AST均通过，三个依赖哈希精确匹配。源码物化、AST与哈希主体0.04384324900456704秒；实际单CPU0、AS128MiB、CPU15/20秒，外层H25秒。详细原件及完整输入在preparation目录。该准备结果不等于R9误差资格通过。
