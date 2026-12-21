# 共享 Q12 drive 的真实 HIA 学习小闭环：执行前合同

本文件固定有限数值资格的范围、ABI和验收；没有预设执行通过。
目标为 native forward → terminal loss/adjoint → reverse VJP → sum/update → 后续 forward。
宿主只负责固定调度、独占buffer、字节拼接和独立oracle。
结果不用于声称泛化、在线eligibility、完整cell生命周期或RSI。

## 1. 固定问题与原内核

冻结lambda=1（L=256）、omega=1/2（O=128）、初态z0=(0,0)。
每轮使用ticks=[64,128,64,256]，即delta=[1/4,1/2,1/4,1]。
target固定y=(1/8,-1/16)，Q24整数(2097152,-1048576)。
共享drive从v0=(0,0)开始，固定32次更新、eta=1/2，不搜索步长或修改target/时间。
每个新drive均从零初态实际执行四步forward。

旧forward的drive为int16 Q12、状态为int32 Q24。
旧VJP的beta/梯度为int32 Q16，先round beta，再round delta*beta。
两个旧kernel完整复用，保留nearest、half ties朝正无穷的规则；
只使用既有selfhost_elf module-header编译约定，旧合同与资格不修改。
B3固定679927字节，SHA256
8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a；
compiler固定ef784f65c50bcc3c72ffffbb715caadcf0f96b44。

## 2. 参数域与稳定性

记J=[[0,-1],[1,0]]、D=I-J/2、B_t=(I+delta_t D)^-1。
平滑shadow为z_t=B_t(z_(t-1)+delta_t v)，z_T=S_T v；
S_t=B_t S_(t-1)+delta_t B_t。它不对整数舍入映射求导。
r_t=1/(1+delta_t)，||B_t||<=r_t，
||S_T||<=1-product(r_t)=59/75<1，故F(v)=||S_Tv-y||^2/2的Hessian<=I。

本固定时间序列精确给出S_T=aI+bJ：
a=4579364/6416429，b=1547282/6416429，
a²+b²=3641380/6416429，sigma_min(S_T)>=7/10。
eta=1/2时精确梯度迭代收缩系数kappa<=151/200。

drive域固定||v||<=1/4，即Ux²+Uy²<=1024²；坐标先检查再平方。
target范数<9/64，故||v_star||<=45/224。
第4节的更新噪声nu给出全部轮次的保守界
||v_k||<=45/224+nu/(49/200)=747790079/3699376128<1/4（约0.202139511）。
每次native仍检查候选域；越域HOLD，保持输出原样，不clip。

终端状态范数<=59/300+13/(6*2^24)<1/4。
终端Q16 adjoint范数<1/2；旧VJP的范数8域覆盖全部反向步骤。
本时间序列每个drive梯度范数<1，满足以下累加器的域。

## 3. 新增两个小 ABI

共同入口f0(readbuf source,mutbuf output,mutbuf workspace)->u32，
六个pointer/byte-length参数、little-endian、ctypes.c_uint32。
所有buffer互不重叠且由调用者独占。完整检查及候选检查后才写output；
输入、workspace、guards全程保留。

### terminal_loss_adjoint_q16

source=16字节：四个int32 Q24，z_x,z_y,y_x,y_y。
output=16字节：adjoint_x:int32 Q16、adjoint_y:int32 Q16、squared_distance:u64。
workspace为空。z/y分别要求范数<=1/4，先检查坐标[-2^22,2^22]再平方。
令E_j=Z_j-Y_j，HIA计算：
adjoint_j=floor((E_j+128)/256)，squared_distance=E_x²+E_y²。
loss=该u64/(2*2^48)，是实际Q24状态的精确平方损失，无loss额外舍入。
差的坐标<=2^23，平方和保守预界<2^48，均安全落在i64。
success返回16；形状/域错误返回0xffffffff且全部字节不变。

### shared_drive_update_q12

source=24*M字节，M在[1,16]。每行原样接收旧VJP的六个int32输出；
仅最后两个Q16 drive项参与计算，前16字节是原生回执的opaque内容。
workspace=8字节：M:u16、reserved:u16=0、Ux:i16、Uy:i16。
每个被使用的梯度范数<=1，先检查坐标[-65536,65536]再平方。
output=24字节：Ux_next:i16、Uy_next:i16、reserved:u32=0、sum_gx:i64、sum_gy:i64。

HIA以i64精确累加所有时间步drive项G，不求均值、不饱和。
U_next_j=floor((32*U_j-G_j+16)/32)，即Q12(v-(1/2)*g_hat)。
负数除法沿用旧kernel的floor修正。
|G_j|<=16*65536=2^20，更新除法前绝对值<2^21；
候选平方前有安全坐标界，所有算术在i64内。
success返回24；输入形状/域错误0xffffffff；
合法输入但候选越drive域0xfffffffe（HOLD）。
两类拒绝都保持所有buffer原样，不能先写累计值再判候选。

native输出到下一输入仅作字节选取/拼接：loss前8字节是终端adjoint；
VJP前8字节传到前一时间步，整个VJP输出组成累加source；
update前4字节成为下一forward参数的Ux/Uy。没有宿主计算替代数值链。

## 4. 舍入预算与条件下降

S=2^24、Q=2^16、P=2^12。用1/对应Q作二维nearest误差的有理上界。
Ez_0=0，Ez_t<=r_t Ez_(t-1)+1/S；
终端Ez=13/(6S)，各时刻最大7/(3S)，Ea_T<=Ez_T+1/Q。
既有VJP先round beta再round delta*beta，必须使用
Ea_(t-1)<=r_t Ea_t+1/Q，
Eg_t<=delta_t*r_t*Ea_t+(delta_t+1)/Q。
delta=0的旧kernel为精确identity/zero项，两处新舍入项取0。

精确i64累加后：
epsilon_g<=sum Eg_t=767/(450S)+602/(75Q)
=925439/7549747200（约0.000122578807）。
Q12参数更新另有向量舍入<=1/P，
epsilon_eff<=epsilon_g+2/P=4611839/7549747200（约0.000610860057）。
更新噪声nu=epsilon_g/2+1/P=4611839/15099494400。
Q16→Q24的精确缩放性质不用于原Q12 drive入口。

所有界、reference、比较采用Fraction或整数；显示float界向上舍入。
对真实shadow梯度g，实际候选满足
F(v_next)<=F(v)-||g||²/4+epsilon_eff²/4。
接近量化极限时不保证严格下降，保留停滞/微小波动，不调整协议。
真实native loss与shadow loss的差另界为
(25/64)*Ez_T+Ez_T²/2=1022361769/20266198323167232（约5.04466478e-8）。
shadow下降保证超过两端loss误差界时，才声称实际native loss的下降受到界支持。

## 5. 执行、验收与成本

科学路径固定132次forward（33条四步轨迹）、33次loss/adjoint、
128次VJP、32次sum/update，共325次native调用。
每轮使用上一轮已实际执行的新drive完整轨迹；最后更新后仍执行forward/loss。
保存全部before/after bytes、guards、Q24状态、Q16 adjoint/梯度、精确i64累计、
Q12参数、native/shadow loss、误差递推和条件下降标记。

要求32次候选全入域，所有整数/oracle/界成立；
至少一次参数改变和一次被界支持的实际native loss下降。
不要求量化极限附近每步严格下降。科学次数与ABI控制次数分列。
独立Fraction矩阵公式核对全部梯度、舍入和更新；核对旧kernel字节身份。

控制包括形状拒绝、非法最后一行、输入/候选越域、正负half ties、
零/相消梯度、M=16和零时间无信息轨迹；它们不是新增训练样本。
B3实际编译执行，失败前缀全部保留，记录全部次数、计时及宿主开销。
本切片没有durable owner发布、采用、服务配置或权限改变。
