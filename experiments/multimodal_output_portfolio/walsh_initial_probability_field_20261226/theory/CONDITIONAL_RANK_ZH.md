# Walsh初值投影：root独立秩推导

状态：理论推导，尚未执行新数值。候选每cell使用1边界+48自由质量logits（第49固定0），8个cell共392坐标；学习392 gain、392 bias、8混合参数，共792参数。取自然序Sylvester H4096/64的前392行、前3076列，输入为四个768维embedding与4个missing fractions，尾部补零。

## 固定missing的精确4×4判据

令A_e为前3072列。前392行在每个512列块正交，3072含6个完整块，故A_e A_e^T=(3/4)I。令E的四列分别为四个embedding放在互不相交的模态块，D=E^TE=diag(||e_m||²)>0，C=A_e E。固定范数球切投影P=I−ED^{-1}E^T，因此

A_e P A_e^T=(3/4)I−CD^{-1}C^T。

Schur补给满行秩392当且仅当K=D−(4/3)C^TC严格正定。只需4×4判定，不需392×392逆。实际F64词和±1/64均可解释成精确有理数，C、D、K全可精确计算，再用有理LDL或Sylvester主子式判断。它判断声明的实数参考映射，不把浮点程序视为实数可微函数。

若允许missing环境坐标连续变化，完整Gram还含4个missing列R的RR^T；不能把这个域与固定packet的域混用。真实core不能通过编辑离散mask来制造missing方向。

## 显式秩亏反例

四个单位embedding取同一模式：本块局部索引bit2=1的384处各为1/sqrt(384)，其余零。取w=row0−row4，则A_e^Tw在这384处为1/32，其余零，完全落在四个球法向张成空间。因此P A_e^Tw=0，w≠0。四个missing列3072..3075的bit2全为0，故R^Tw=0，即使允许missing连续变化此反例也成立。ambient行满秩不蕴涵单位embedding切空间满秩。

## 显式良态锚点与开邻域

各embedding取本块第767单位基向量。四个全局列为767/1535/2303/3071，其低9bit为255/511/255/511。设U为四个单位法向，B=A_eU。B的两种重复列范数²=392/4096，异类互积=(256−136)/4096=120/4096。

B^TB非零特征值为1/4、17/128；Γ=I−(4/3)B^TB的最小特征值为2/3。切向Gram最小特征值为1/2，所以投影切向最小奇异值为1/sqrt(2)。

若四个单位embedding到该锚点的最大距离≤δ，互不相交支撑给||U−U_0||₂≤δ。于是
||B||₂≤1/2+(sqrt(3)/2)δ，
λ_min(A_e P A_e^T)≥3/4−(1/2+(sqrt(3)/2)δ)²。
δ<1−1/sqrt(3)时下界为正，给非空显式良态开邻域。真实数据不自动属于此域，须实际检查。

## 初值层与反向

候选采用与415不同的显式profile：
r=(1−λ)r_old+λh，b=L+S sigmoid(r)，q=(1−λ)q_cold(b)+λsoftmax(v)。
h与前48自由logit由投影坐标的逐坐标gain/bias给出，最后logit固定0。

λ=1、所有gain非零、有限raw/logits且S>0时，边界导数正；质量前48坐标的Jacobian为J=diag(p_0..p_47)−pp^T，其严格对角优势p_i p_48给λ_min(J)≥p_48 min_i p_i>0。因此选定392输出坐标的初值秩等于投影切向秩。锚点取gain1、bias=−Az_anchor，令raw/logits为0；任意missing∈[0,1]^4下|Az_anchor|≤8/64，bias满足[-4,4]盒。该命题不直接延伸到0<λ<1，那里旧r_old导数可能抵消新方向；λ0保留旧路径。

设bar_b、bar_q为完整cotangent，逐cell/row：
β=bar_b+(1−λ)<bar_q,q_cold'(b)>；
rbar=S sigmoid(r)(1−sigmoid(r))β；
hbar=λrbar，r_old_bar=(1−λ)rbar；
vbar=λP⊙(bar_q−<bar_q,P>)；
λbar=<bar_q,P−q_cold(b)>+rbar(h−r_old)。

只保留前48项vbar。合并392维a_bar后，gbar=Σa_bar⊙y，cbar=Σa_bar，ybar=a_bar⊙g，zbar=A^Tybar。旧body/adapter/encoded只接r_old_bar；新直接embedding/missing bars与旧input桥返回相加一次。λ0固定兼容模式直接复用旧initial/旧pullback并跳过FWHT；trainable λ0为正确单边λbar仍须计算新分支。不能把本版(h−r_old)边界项误作415的残差式。

## 成本、表达力与下一实验

FWHT4096有12层，每样本49,152次加/减；反向以H对称性对392维bar补零后重复FWHT并截前3076维。还需归一化、392 gain乘法及softmax等操作。对照415的每样本1,230,400 dense MAC与1,230,808参数，算术/参数差值得测试，但尚无实测速度或质量优势。

固定投影不能学习稠密投影方向；局部满秩不等于与自由稠密层相同的函数类。8cell边界/边际质量也不等于任意跨cell联合后验。不得据秩直接声称全局NDU最优或自然数据增益。

下一固定验证应包括FWHT与显式±1/64矩阵前/反值、λ0原词兼容、端点与λ边界项、上述反例和良态锚点、实际保存N2输入的精确4×4判据、16tick/完整树反向、分离capture开销的实际成本，以及同数据同成本训练比较。HIA的控制与资源合同可复用；当前所审catalog无F64/softmax原语，数值后端仍需明确实现。原415数值资格和全部失败保持独立。
