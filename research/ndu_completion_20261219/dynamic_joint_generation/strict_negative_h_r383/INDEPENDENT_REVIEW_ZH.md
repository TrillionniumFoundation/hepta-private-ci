# 严格负 H fixed21：独立源码审阅

本轮0 AST/import/candidate/reference/H/risk/isqrt/model/provider，0普通ref。

来源包e8e203395e421ccbb11fee3a6130c6a4e4e1983b，64094B/1eaea841f0dcc3621d8e6af12164c57aaa6bf63613d41d9c10b5dbab5d967c31，全部11成员pins已重核。全文读新核、21输入、证明、原strict_h/dyadic、合同/README/index及首错patch。旧历史初稿仅保留并按patch接合，不声称另一次逐行重审。runner V1 e1396a7dac3de3382503520fd9a4ba60ea497bb5及V3 7ae8fa69fbc23dac52383d1b1e135a35719f1871已全文读；V3为15214B/de2fc997ce92231840b82ceb26aea95b8c5c211513fb992bbad4d2ba0677124e。V2未读，不作为本报告接受依据。

## 核心结论

两固定target分开，m=a-b>1、a<2、0<b<1/128。负半轴a*x<=H(x)<=m*x且m<=H'<=a，因此根区间[r/m,s/a]和[-2^20,0]域有效，原[-4,0]核未改。

H=m*x-b*log2+b*log1p(exp(2x))；L=-s/a给exp(2x)<=(1+2L/64)^(-64)。六次向外平方确得64次幂；log1p(z)<=z给[(r+b*ell-b*E)/m,(s+b*u)/m]，方向正确。log2正项余界9/[4(2K+1)3^(2K+1)]由几何级数得到。amount>=p+8时exp(-amount)<=2^(-(p+8))，不是精确0；否则<168，至多5次减半接原[0,8]exp并平方恢复。log1p两端单调及clip有正确数学前提。

继承原Horner/log1p证明，9次平方指数宽<=7678ulp、log1p端点组合<=7720ulp、log2<=161ulp，b<1/128使1024ulp门充分。该源审不是独立超越数值oracle。

dL=r-Hupper,dU=s-Hlower时，
low=c+dL/(m if dL<0 else a)，high=c+dU/(a if dU<0 else m)。
四符号分支正确，外向舍入+嵌套交集保全部根，空交集拒绝。
Wnew<=bW/(2m)+(s-r)/m+2epsilon/m+2*2^-p。
p=q+32、epsilon<=1024*2^-p、输入宽<=m*2^-q/4给收缩率<1/256。源码2+(q+31)//8等于2+ceil((q+24)/8)，最大21。初宽项在理论n步后<=tol/16，常数尾<0.252tol。

外部2048bit、固定系数<64bit、中点dyadic<=161bit，逐加减保留carry的保守分母乘积估计给送Grid的proposal<3000bits；原4096门充分。rhs差可约4097bits但只作宽门，不进Grid；Grid.maximum_integer_bits不能冒称所有Python临时量。21H及一次log2的Grid粗预算<200000，低于1000000门。物理内存/CPU和硬杀保存仍是外部义务。

## 菜单及独立检查

N00根0；N03=-4m根严格>-4，N04=-4a根严格<-4；N00..03四旧核overlap合法。N09..12零中点analytic-tail为预声明期待，不能在未运行时当PASS。13正常/8拒绝、21候选/4旧参考保持。

runner独立重建有理log2部分和/尾、尾幂、残差、舍入与交集；不独立重算每个H真值。其proof_replay_scope准确保留这个范围。

V1确定问题：目录fsync/close双故障覆盖首错；最终RESULT持久化失败覆盖已有primary；只验IntervalFailure会接受不相干拒绝。Root V3已分别修复primary+secondary、终态fallback、8项逐case准确消息，另加INPUT_CONTRACT argv SHA和前后核，未改算术菜单。

V3未见新增数学或正常路径阻断。stderr fallback只一次os.write，须按best-effort解释，不能在短写/二次输出失败时声称摘要完整；若合同要求此fallback也exact，改短写循环即可，不需扩菜单。最终原流/exit与RESULT三者应共同决定PASS，不能仅见部分写出的RESULT.status便接受。RESULT若封存后目录fsync失败，stdout会指明失败，已有文件不可冒认为durably sealed。

RLIMIT_FSIZE为单件上限，并非CASE+RESULT总量；runner没有独立wall。外部正常H owner应绑定完整双流、工作目录及wall/总量。INPUT_CONTRACT读取和rlimit在START之前，须由外部保存预准入失败。该外部请求/真实解释器及输入合同尚未在本轮读取，本文不替代其物理准入。

## 科学边界

p=1时F(Y)=Y，跨动作费用跨度不需beta*span；随机law、跨context、真实目标和训练梯度不因负H扩域闭合。SOURCE/PROFILE、机器读数、提升word-law、真实未舍入MSE仍分开。本次仅源审，未执行或继承任何实际通过。
