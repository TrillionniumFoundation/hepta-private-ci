"""One bounded R4 checkpoint run; retain partial files on every child failure."""

import base64
import concurrent.futures
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

CONFIG = {'seed': 2207, 'core_b85': 'P)h>@6aWAK2mk;8Apjq`N1a{|008YG001Ze003ieY;0v?bZKvHb1!l;Uvp(;WHK@^H!pHCFHllXR8K=sOfG73Z*HAhYmeNv75(mCK@3pTcIF{zMl+f&QgmZG$rf>9*hbL8*b0<L&2U!|6+L!$oaVpxTvDPmo6Q5=56(!UE_q+)o_m#_pD{K|cq8Ll9#qrHT8g-;b*odI$Ehv~)z1FLX2EWkq#Hll2|x0@XtR$J-<NBVMOn7lgt+p8&33<^%}HQ-l<94yRoTYPkq6-xB7VjLJo0^SO#-uZ;)l^TNWvi4gd+7e(K^`(Kl33lO`~wL_tt^ui8S)%Zp&q`3HF|dHgsc?gk~ei3j%LP^0r=>WnLIbu}QrkTkk^YhkLP3_gN-H6hymJhH@Wd-gdW*cGBAknPt0e8u1-Oc!Rw4+VhRVn<NW(l6gUzMLVdx3!)&An{_DD#LI--d0DcT>3)aJLb+b^wIA|yyA|swke-}D+%MJ`xsou1;H@-*y<ofWgGI3GZKcb$)_E@LxZ*W0Bz(|d;l|r|W`VrpdB<C&%h8HFZ9AUF^q%gFgMKI_Yk7T;?IOulDOdv+9(mKMl=aJ4C2Rb?Ulm%&eAP%P=B$ylYb#k+>w?J#NM7Xpp4GDH^0rwHb~)cMrkC;0Pn|4NQtOjh#TaSl2f@w@=lz`-6i0lu2qqzC?(Q^1AZvVp1I9|s%;oj4c}_dulUaNZfBkI=PhHxxK#;7fTDF6wW^aDNff+q)n9!`$EmK96pO_Nxhf49V)wi;2n66pH+hfDJQouw)Wf}6IY#9vEtV9iSq`E67)-X<kahn)6jYnOu@48<?YP(Ewp6lPGfUw7CPjuEFWv#Lk8*`AoeI3qOdz2+^rn(j^>+&4OD4=80NU;)fykH-`y+oEV4!<WSIMW`NB{I{sgmQJG%EOYq!w<=>UjK^~{GiemlCzSlT$YFSXnha!kdRv5$h2k9Q6ZQPWT8SeB*e&fh9Et=Du*#!Y0W@Bn!Td!tw83ULx?)45@rvghaj>CC9n27HtI7pi5?=B<(jwaz&^ZJ?NOEN?e|w7J}%iS=**$gusqErFIlA?WX=%nM`>SRh#01G!G5UP*Vq-duq*9;8Ej0(Whu5+!iK+;pXHLhmzAy&DHKi(Y=B^DE?6n=@P;Z87wo=Pt+^1glK2M+V3UWl&$8Bi4vlIXUo6>c8-leg^j)tv;jUo1#8DJZ)d|&344XlRgr~Q$f#<HKAetT9wrc*iTIr@q)uK<WX4$Nlyx^a8iGW=qE>=Z}Kw3?Nsa!UbD8#MS_ih&ofgqcO5)bP|M;=)oKA$Zk0D7ok2;^8HLOR1fOSZwDs=+=CeI5ue2r>@f%=Y1Kovq!j=52_MO|;?FzzhAehb90g@L~TZIX?Ua(c|mM<+c0$%lwgkIZtG6^z;9;eliXAz8?q?@{D_1-%n-a2|wAP7?9$>r{8A(XZ3sf{LdcgF+&gmqGYU-M%H%@++O|o`s=?otg7L_`oxYJK#$~n|K{@b+c!OAGz9o2Z4qK7LjTRnl6@y%bqG0aUSc)?ObX(mw(!|3*+*oDDjRDVw@+mj_h<@my90>fJ;XdkyF#|xh-4q$0c85KUpV+R`NQ3!{<%FHrDKicYgDVT6IBa>9nS7$f_qq{HS%uBF59+NNryY5I&%O+t;&+qf7@Q4SH~JjpsOP`{U@Mf$-e4PAfeoQAo_3!fGt)TiDV}vqS1{51axLIb3pM)a-vLggYb>+>eQsx=wp|q0G?x)n1oF4L<S%b#=d=eCb>>l1t-K`S<fvCF^R6H<Wwh^Cq1t26uET}p~{uH-QOK>!S1uHPP1O-wNs!3)1W{yxC%`(xQ{9#l4jHr<psJ!JwpC-^gw{sT}8^owRtuxyP`TRYgk?vOOPuL{y@*z^LMYl*=}A;6`Q>Mm`Th&IS%2^-N9lwwT&$|xIU9q>#D-(VvRa13AOD}XWwfuqC}oFB7tJdI?C1&Mv4*b!2y<2X>i6Z743v4D14?id&~7?L8%pzu~CPDquy!t*!2wSNA6><gY(OcyShFTTo*i7pT`W>C2CH~I+UV_(ltTttWVpGiEW`w>Ln)@gyESA8cA=2z#?EXB<eLWn66YH1BIz<2V{iN!BnvaBq*(b=x=xjUn8L#4yrWZf)KR-P?c>VwOkYLyK`OOiK=MjCvWawk3xr?DLAcJ8BtnD|NED)?gb;OUl3tMVIOwEdlvEteW<)Q003~$dr1_B9#6z2s%_4UVCjKjfrf;DGH}LWPv9472OTn^!kcK~3J-({m!H)9=9+!UEFF6OX}t_zsyY4pTz%ocxIW_q?9<Ks<_rJ&#R>~9tW6@ke98V{FR;l!*yZwLPvTN!`P7JH*DU94D-9=E6#PclXDXm{P%p+2;0<V|CVZ7mj29<-lY+0UJNc`!(F69A+<^=YJ1h@cA8^!4H4dQ`=g6@-r{#^zt@b4Ck{FhQ4P>X~Gzf@3(@gjw-j{p)%`Gh}H8T}?VW|&TiA`8SdK+>JavVaAS8bo3&nB9I$CRiAaRRV7Lc!b7#h}&TPk4jpwt+#pV6Wbgmx&Cjvg+&+=cdfmRMv!S(pmwB?qq&)<UZ@#uBL{#YfK1zOI4&c4MRp13DN-nM@^*F0`5pDQ7tl6lQAS0PU4N}b2472{1o%NI&uRn15lhlPYuOY4KmnJN8%MdYnqkvJ|6lh+95vlT_t(ry$vfPY(dn$B+FWFtcDt9mN?pr+SY+I3+o-)IhTgA4o6`2P(vqS(NpOA5^*e6)L2NTWu>bwx6orM{Q&6SYINFy&N2w2LWs7j%uiFd8CR9;>gsjxE#5S!DfDn|iZX(Xqq#K)CQlrp2C;DxO`g4=`0C23$bI-1iY?387ddEr&JG=*AGtg^`J*~#Lkg#ZNi%?tFaWaX0c2&0z{;W)c5FK`^qdW)Xnr2o(^z)<+3a*}<fMl5!BFUeI?#o6XY4p?DcdnAA1$Tapjz4J?6(&UU0D47`&gVn15_G+y$;SB?#VF7zCMJLJF<(-p774Vp%739C4W<y$47cvr>B+p{ZqSH3z+0*S;mis3*(7s`ebF&+{pf-iO;iM_1Qs|R6g~iVT_Mv$4+C+>|`9o3@HPC0;)|11ft#<8?1wIP62y0sjh6Qnn?<?V2aQ}gDrW@-d?^U^i1>4q{=uJx?qS!WvTzlfFz!;;F`{0@k%2@3V>$4x?26f?sa`@a{Qif3QwdP@#H6me3L<jjXpP>xFT(RFL3?W?CPU2Krp%W;o}eQa5LQR9k-d$s(moMaW%YmhTsK%P(@e7Nhd%cXh}3qbWE8u6OoTJnpwD1HV`G+BU&ee>;YR@%#B;${Z#(Na1*_Cd27hLytiW>b~BFTKvj{RDKR~2j7N8x-n|44SO(U^p)ES5s@Rz2wpEyNAK(BWB3}SD+auyerIh<1CilP!M!167cGsZrwJG73r0EoKmo(?9aHU7r_q-OS%A<N3uiu%daqO?(rRL<#J0c{k?m*QpU>CqD#ZKSDxH*=B^M}4-=Abzqjs0Pq6;j&4MJu9*S^@Y#TV!E4C5j@Wnq`Uw%@e^;gd|iLWDkrjHu!DElEci$5g$4^P1>+wc^Hp%FV*2_LUCr6Lem}z%$#Q!PMKEGF;SQ11EI9E%Dz5kQ2%uFzfNepWi2~QR1XJ$o@3wN=|j&qo1QlsG`CZrfk~L{K<`vNmd*hOXm+?{Z;2{T>k$YEyyFPSn3^sl(O6Q&Uk)jeNoj_R7AE3?)1V=g3vb&mIG_at?$}zp$o1hlB}k9CFIFVav4=K>-+I>!0k~kl-h#bk{lIsCshB3DlNHS%v=>7X{ZBU2zWma%ylaSg?qdU#@%RQmzgWLC<T$>00a8tqhxleO-1!gX^b;$G#&I@L%hYHaW$aDdA9aLao2bth&>cq@)qXJvfuW$-EEvC2%($PX**4s5<ywSWbfLaTw=&#BS+e2V^>&>k3Eysoj5eOP3s6xq9;9L72OEEzM9J)2{!lq5p@y(ZEl;vZK)ZfrI+40SY9OP>5jEn>GHE-t?<v#;F_U2nFcFI>@4qLWGLH273>e4O<U`s_=K}a!id>pe!OEO*SyrD%Q|FFW`ra-YXSa@5ngqyHyRs2tTPai6jT#0Kk$0+}cu<G10vMYPqff}?xLrTn-$etPaPHXqf!upLSa!Eb6HcFHA}RfSy4`L95X-f{6B}<IZZjE$X(+Qzw%>+A>@yLq!z>(KPJ~(Y;NH99+pEjC$BU8T(9l(u0;@8fH?ltw-9^2qxCIH&?<(i1e7uY%VZ0naLYUs9FCYnMXL>xVAybT|YdD|2M+k%V4&cX9fJPN(Mo80F4bDvRWlHv_htn?%9y*@DF2A}O8yh!(icK(qlW^nbsRBKm7*>H~H09}6T9#A|unH1ul4T$urcV-f<Y3l1!#9Y|f}0jpf(kE7(JgJ4;^>y^SC($rcIVIfw|nCBwXtF!V}hpo3yU`d!}Q(2APRFb=XNQoh7mq=IehwQY%CJiO0y@@712CpNKcU0v&k5+Jw2ZH%77&@rmGTTcUGF3b0^u91Jl@7TMpu$7X*eD@CYL*li9l%#i!-Z>EgfU*$ei($7B0w0cd~O!y{3>7sDWMoD`ff^#5NGIv;z)^Cx=z+2aqe{qhg=7!^4qmxf&pp9<H(a2FDM({b-7cLIB7Kir#qh(+b84HVS2y+*6<d4n`#7Lp&i8;#11eSDPV;Vylzqe?UyFn;=UW6SZ>w*Glq9%^71eLbXkVN3%zVgrsW98aj@u5-cGyiSjga@RU3e#|pUUG~EjYOC|U5e74?Y}&XHf5t(XY4(vyRka4^p+7a3H8tooH?Ogp8X3YRtOjv(805MYQ(gpj)E9^)V;gd&-T_<cn2Ji=Cm_waTy^NOESG=$6?*fV-<!|cT^t*Fca<5540W%g36*osYC<P_t~$WWeA2c}X2+&qAZRj!N}6oZE@xOi=sscC=YyfK?RFCzI^LCK#)hmj%L}T!YgojL0U4^79S>fh1C;I?D#Ftb*sYWmLtx~JdP{iEgr#ws`#%j9!?(?rx$s?{Q*}anZU^L^L;9{Hs}UiC^QLk14zXc}xj2U-6Qffu#)wHEmpG7H<vL~8y7b>;QN42X%>75x^UcrO_b?2f{qpR8P)h>@6aWAK2mk;8Apo4er8xKm0021+001Wd003ieY;0v?bZKvHb1!l;Uvp(;WHK@^H!pHCFJ*XTV|8?CZ*DGdd97DXZ{s!)z57>8d6F7Mahz?to7P2J)LZ1xY_RL?#V`z7rffD6sghJ;qsV{n@WZmCXwwv^f!Go`d^7Xr4apEf=2UH&IbRoCY(R6dE!cTQ%?{X}Wwqf_KrR)S9fJ+a3aZ!!-hcZBw9L(UB@3P%pi(mD1xpDbqY*DFsSJp^tPVgmh-x&-l`P>;$%R>!a>EJ;M!$Ui^|#qPf%)wByV=K|=bt~$Mx)V&<)CCy$l62|RkUP=DV=~^Yo;F9X2nHSn*>S>or?sN*y0z<nPMVi-a~vn0{mb^GnWSgP0Oml;L(r^#DhnUS=ziXb5=3@5~jdpxDaS|TbFk>GhTATADB)@4)8;W0bC3k(G2Cn!AQk199qEps|l=SEjCmgzK2J~w>z|?mfsqe|5c+S2PP|~sHIp#t(gN6?9tJCq!ex?7*`_Th>>NiGU$DMKx-VxYmr%i^q8&t-NO`VPpPI#(L>bd4X5%#QgbzlojK28pXwd07)+-ST~6L6fxaWyesL=WOW=ChU+|S(kN~cUkpK|VSa`0HV{TZqk5gI{(cqjfU(1uC99j5-7B!nGB~^sAt5|09MepF3H7f8GaI}UQ4@i7cUT4$3F5KL)BvbhNo*fpG>*X~(Shr5<IFy7}tn5jEDf%ci=7Q;?O{%djMq3p{WP3s4Cx^XDz!V8^>pOBNi}BLoHjplmbhS}5H&KWsfqm=)$I7qininWLW<w0tw%<y+k4)jsjJ#(8r?ICZY=AV|NuIIja-2Xl?O;5^J>W7YfT&})aF9!Ht+63cDhhiL>uwayP#o~hckd<%$}E9}SHj~CMG6HIk+Y292bi1+nn_{U-kg#M1Cb@kI!l`D__maM6Y(NMYd<-ordEyw)D5o9s9^&Cq9_0*1MIW_1Xj)#nUHHBN=k!)lev9C=9yZ#_nXr@Cr=BP$FhOYne-7f!Ti*c#DY{81kSvpGa#w2CRqk9aqI=-HK)2UZ9MYavu=A418>Idhq`88{fk8UWG%+&c$q*Haybu;62nD%<82e?ino(`NMTo2U_*iQ)_ar0iNNmW$ZttA8*W5=9US@b!aKqMC*yI0zzWT}xmz4AYPK2@a!*DfRoi)A%=R_Jwl>k|G94q>P!!4F=qu@*{2z2$(HtF2VeHt$@f*@r)13Gje28P*v|D_y8E#RwSzP0v<Zs{LY}$9*YH@9jEjA9_b%litjrHc;<n7bK$9|GHmd0-3xDG?GA$kM1m$$U<gB`a!BgEs~o;5%}hMPoJG0)GFPvH&_{5^14V25aT^6sd@bG6>sqt*rzYU<ACqa$*vNn3?qA7waH$D_VaOWA`>!jk4%A887kA@S>RAOwh~2KhAqaA#Y^rM~iYLJR+pbP{$S(km6(_C_q2>kpjr52?Y6oHkKBgg2B_6JmF`!Fg&IEhOU=*e#K<$0UB89rrMQJ3F0<#BTFpRFUL(q;z}Zl}Bdd^uHdRFV_6aXK1J13nFYLzT!)pwS5}0a}zzf?Sf&ZTRUc#>YE<b?nc62qMDa<%U<HzT?0~D*~@a|qK$`k3Vqr?d^h8$53H>UdmZ$n-8k2Z(R(+7ck5aSY!ioqlJjWorsy}2O99`XUn{!GCZRLJHHX;$c-oscPIWeT;!?Mc?C;a)A5cpJ1QY-O00;m803iU<Q8_El3IG81A^-p>0001EZ)|L3V{~b6ZgVekGhcIMWn?lkFgGu9GcRgyX>N31ZEs{{Y%Xwl#TsjG+c@&Oe+5sUq*hU6Hx1fgy+C#^-79drEn4pZ2O}_Oi?+FuB}Js$WcT{tZ-zrk)FWwH9B=^=OB~Mo!QnVT5M15yjb>X}NG(os{+a2T!%MMa<(BEaU~kUPSSEK;E4CAbsJSj{#*2)pa;w><EOcGwxu}!LWU-fuRdu<QxnRdC<60;~V|o@(U#0A*MCK8xc+C$&i&`0aXK{L#I)alHn6S6NTj_GM=Ss^BtIAw%?iujnxhk2s6Pu$3%Iy}O=l6_jCX218MX?ddBnX1ZL>{WL)~q-lDu63iRFlcJE)T30pMaBC@w(<fnYLZxON<h2K$8M~CzHw5;*!nTEJ-JCuCCzer8qgCEUtcifA!&V@%sl{N|W^E<fq^N{>#+@-azp*o&5an<KiQ{{S|y%yn7#9u$Ql2&teuV;PLg09^b<A^lUau;l(^pQ+i%Fz?aECFaLe@VfFDJm+!9(xe0@x08}h9a6t+i!xunoI(rqx?fMMYr{^(yF^ghC(c(_8_JU^y1Z<|~h#?PrCz|#1Gg|jhY5}q0vwEE(UI#XFG+TB=_W|TCaOOB0>@Q&ROl%njsO0&ojf?QJkh{HBu?>jm!m#q93heX6tZgCM3RsPq+Ve^PG3FaGf!IH&&=PP6>bTv?yBOlD5*v&!zzV~FxCWLKh#v-P$rUVwW@VXP$5G_b!k-&)57M9r>^TdP0R9sB&aO{9KMLGeC0v<MbUH49z;%p(ZC-MHein5Q<(6<0Qtxl`R%q0`)QBk+WqD|}MhPTI*b@_fApMnK|H3_2bzRnB@U{R9Ihwf_3{?T)y7II>SO&XOyX6`*BPlm!bsrK2NKW2c2A^f7_rWzvKTXpy!QIXSuXnNtu0838QeQa>U;(PdPAZTGUJV;$K-7Y$7a`?QS4Su~<n6jF(bqHMXTAjzD}0}N@6x<~WAISQrD?-2>O|7i2lSjY5+&9!sKE7-SpVOnr9Bz?;WCm24~I{6`T)vkIMqTQ>%t>ot4Fi2Dxe^$u-y<dD3J0K*YcB4R>8&`-(Nr+2^as30yY9rdPC~#7$zogzgJ)W=P}!IuO5_l7_(nTZ-t-s@gNM9(4H$I3`JaW)E>?6U!_u}O{sx9G%f6pQWpB;0RGKee`DcMfeQ|G%yrkP0QP+97!Un9mUL~DVs&ec(d1XA?<v39Ohj>e$wv?0lz9(l9d>J@h8U^TWRImS&8FKSo-u%Kj}qXkUCpz(pCNvl5doWGV9n3G&Jd&8hbGOy;cF%8Pa<2%0v#VSD%~*y`&M|E9BVQ6x+kkAG;2Q{WsWVK=^?Q_gf>-{1-6%KzLq(30{}Qu2v{zRxUjOw?-OkJj5lbl<GO)Z&Oy*}xY!H{mK2#hpqpmsBD+S3IHj{{_6i}nC@e<A=FkIn{59fSyO+HCw1bQ=fl>j+)As|lm%qgz%yrPH(C10UkH*CD{9)kUJNp6Dc}zeTdw3x@vCTQLI`zm{u?p~nXRC=>#Q4df`Qvp+1&u=AV@d%>nd5e1h&@<e!Kb5eDo7q*YC9k2>&a$_%%FVs*V4eDCz=;~a4PZGqr$Y;>&N548sbw9TGKRi?5Clo^O(upBiZ)xG22HiS+9{t0JX+Yg3Wpg1azLD!w&o|jF4uc<nB<)%rb%&2{!E$$Z-tzFodL?n%h8>tm~3z8@OrFDqS834PtX&>ZY7Ph&7v6y2N*JFW@Y|v&iA5kwwOXYlVFS=maFZi&q%#&G})dJ0<$EL7y`w8!lT06_O1>^S)Lf0yxozLgz9A*7L;z4vp0)&5WHT(v<_c$l9aZx#x@!?l{06)K9m^N;)m&cd6N9IMB38S6g9H8LMeEFh5cs3ysu@<&amXc3&Oe6tT~$k1YF`J+U7}ew6J{A9Ft)*NH&!pdar3R6U~U<A$=i;1ws#Ut5|Qod(s(L6S8uZbaq^;{%OcQy51(HOt%BMQuv*wUNTLl^r*Fd7GDJM$|JfB>bPEE>)|gx#;-xPnbKGo<WzGr0mo`eLA&)dH`hNvFwE@dQ%ohVVn(lVq|Z-;5HVbBuDe7(N`ttWoE-c4me1kgZyp|*0Fyzo(}fG1>3th3+W9jcpBKM(yYn6jmn_HNeh<!paSjTQJY6;o~3r!xQiYddeSYeq(`sgeAv->k3G0ExVL2lE`7Mq$M-hu@n3;T>tcYlFFr*25KGyOl7RC;7Cc|&{Bvm9)wb<i;IuM*4!0cpiyuJgQ034?H>h}%fyK5pJ#y@|^&Yk=2uas`qUq7*RFVy^B{~JN(7mj5=M7wQ-2{BhHux)B+>T*dJkKH{i_(&Gy%*GO>Qtzuz>uo&9Js@Hu2P6mWJAFV`8up&5yo+)y#uhp@1f5g3TQh9?QKuJl4@q7zHl~mPQWOUo0oRsV67JYZ4<!*eCe|><JGXY6Sh30w$$BlDz{r~x>mOk15)2pM8ORQ5?+A!a=sS17hrb0eu~x4TwdU^a$$y4&9s^v$O;@vgXuN`Z(f#Q8(SR)-TRFLc@v=6hm%a5nDAoL4-UKt5w-ThiuM4C=GKFRI*{%pXY8h7sM(7TZV2rX`+-5F{Ey?uenf*Oyl}IfF`DYQHkWMDh%VelQ@8<(ov6Ea9a+#mvPI2{ooPj%atU*H94niN7IkXA7a=3KAp;$=IQNH8d(K`Y7~q8E!%ye-DN)Bm$nT_@pFnGHBSZ!FO*LQC&I1`lUglK*Td=Poj-8u*2qt?2T3*ELH)s-Lc0m>3piJ){W+;{ULsCS(7?Im*&NtxwjF~^Q)u%av22l+WYtG(|k(Uk!Z^y=Bju23R)JG@w2bQ-+R?1nFyql4cNk_|%_RG$G*@wF-<ciO&`=;eqb~`y!dTzg^!|me})$b=jMX6O~tQdLf`A%_lY0dR!zbe;%02~TPXXfeV9-SJ}PG=gVd2oPJu7JjAwA1wlLndNzn5sE&g_CvuhUd!NrJ;;8G)+F@q_UySf<o*JnN=Zl@Mt2wYsegqO0zY58Y(8yJ5;E=VXuqF(h~>328qh=e0-$Uon#RLs2ej||M6-)Y%t=d9TTG?5>xC;4d%qz<&A*jqPbmDb6r3z*lA|pvX&h_9{5Jlr-EwL&OmEuX25mrWX%u(*@t6L@MG)Y?o850pZjkKVTjDD<F!D;!aghB(#U{?3%^x;#?05HcCkU?cgB_a2)$Tn3rk0AI=IZlE^2v^>6XqWIO`lNJ%_%>lOH;T6a1q0nH4lj#9f7xn5NvJEJGH~*glVTZNQ|f{8y<P|8>Ntg#lgPdQYIL`cxHB^({L>#O=pq8&}wQvnwxUOsSL^QuIC1sT6QjI0%CyR<M%}Q_{`5Qxy-6K9OHCnC_YC@&=C_=)~UR*xXhbsHJw=>JQT!!MqV`mEhGAkGi!AyCx)lU<D8k67)wl6DQMIpZ#Sm^&U!*+*sZ}4=x+{Zy8dNPGx-n^ZqHaRtB$rwZx6WYreU`_zj!7mPxFYb8}cYJ9+qI<+e>X#m1GHRW5IYDTCIML;zlqFiL2s8WPR2|LvSBIOa<i+<|q*lvP)0zWC>~=>>ex#f=8Bt%H>C{?~vl1F}AFAg{D6{tHk`0|XQR000O8001EX*UQHu90vdZTp9oXD*ylhV{dG1Wn*+{Z*Frhax-6ZWo2YCGB7tUax*V-Wp-t9b7fy)a&lpLE^v9ZS#68kI1v8sU!e;W?5^YPZc9HbxU_{U92}(_<-RN-D7ND0;@CM!-k1LRn~`K&lAY`x+XfaAN%LstnbFKhyI3r~c870|M6f$1BqO4$nIzj*5Vd2ZWJOH{E6J8OT(M<M@5zQYR6M?a2O^SDQS8W}Em@sK(f1u25K6w?GQk?fse&;^>m?O}J|gs?tEnXHj@BJamV`G0Xhs0!k(6!Jv?>H?yQbt#mBP3z1cM<-567Ab)RRlzHZmnv^H%T*Fl+MV?KS!I`Hw7GEEZA3564z0(sYO8BLO9vV-!Ut+Y;Fw)~a309X+zR613#7ZA$d-<R&8U=|@QpVi}d%9%n5KZtIq+_wN$D{(i@6Hb`Zl`+<BQHEUuQH9#JggF-QV;4;57X!HSC&57#3;FxO<anO(dV8|Z>i<khGEH>d=GneP&$^gI!VmxzKT$++SV@FV1=HErf3=HtziDs05DA1gleSuAg7%9moB**N9^sd(!K<jlZS-njOx}K$g^>4=kV2x<`7g|dgJW}+y%;Usi2*olj<+E>rLh1(*3pNlJHxR3-j?qMOIQ~W&`{lqDPGp{f0kk&<8~DEgdegRb>}nAJSh=rl!y-NNQ7Wo<abRlKmIHM~%S6G9r4A$34~7%a7vjGG`KDi*8W$vl0juV_#fTiQ(6Sty(!#kB&JOxFD5#aST9`GV5(eGz(S;GttR{m?2SNPUZEJeil$2CA!5K^)r)MU*lGF##o18;%wCEucYyWyJwDDk|rNQN;VU^`&N;!^_*JOE>UAiK&+nl7*mAoL!8Acr-@k}Hip~rQRAkqE`@4o&C-VH%s>TAFoA)a!)=0!VRe;X+ql9|>$Ow%X$2vVR!$b^F`b9V^rO`Is$h?bTGmFhXFK=vEf10}Ib#6+hTA3;}5EEfhs7Y$5hPSMZ_-BH>rVS+Z5M+4T!Br#=*LkgBUGn(`jXpIZfB*=Pt5R$mEDbH+!qe(Ka0wu3Vpn$Fk6iWfFw3hbP9=p2U&|)7~j#2p0<w6aH`;+(?P$hI9tc*4IbQyjsQ{dRckv8QT;m{8>@fKV6hmN0fSoCE0IyIlWHNXEd6VW{rel*l$yz-`G4~~Ur>4P)T)wZqr!9*+9HQ&3j5gL!nZ?i13`>e2ond8T-e3Ahd>bbT;%<aPZ;PfZMbZCI5LYP3O`2x~f40VPqNuPQRUT_R~b!d4R>H{$}1XH}ku4yA(rII<#?;&xz+>;MExl9Qv@y6(Kfxr+H2=5KO#LC`0*V@p^cB>BbA+%EN_!e&wx!WWz-GhKaI>47#vn_4F0J3F4!}&Kk3C_$J$p1&eK!6v>6<87v{3Pf04cO9FoQ%(Y_T}Me0Q@|_8@L$S)%T27JGdQfICWE=I~;T&W-3X&K`lN=L&7zy+|>PBPOh=<4pZRm@@j>Xo`jjXS_PSia;O}C<BH#fXhppEQ`-W`;n=A+2Eo)+a^UhnRk2%4gUAWQkN&pb;i#Y~=I8ThKVPw{V2iMC>WQ9fLNJJ`k)#CF`{>f=uA5_Z(xjnj=h}(U^sp<_O%HAMto+4s6VC?D+xft`zBv^+H`l94`Nlh6U?57zGvb%4bPn};m4vl%5|N)ZOZJd?f%!(0axywqyJz@9a?eY(gBH0{Ac`bT6`4&L&}l*TSwOK=Wva^k@&kU|FH*1b_G0m;M|+^he$=A`J*r^)r_X|ew*jj*3eW)3v&lOK9*F_|xlc8VVttVO<bzZ)MT;GqGz2I5AMXej`+F)TlK7kyoDLn@Pe$us_FeIak3#(u3Bkr*7PN){Za4q1Lh(E1L~1KaXhO=A+(CbDYWwX9U83TkCD#k|qt3J?hlWT`VBc+lrY*Oj#2dD2Gg_8$kKuQq*v^}PP01SJ^<$9@;prYmNi*#OX*u^D$epw-Wb}Asjn!kc-hgU1%|0tZWCNg#<7EDMtbhDM_3h(t8QU%At~b4+_Fgu%vS=H{n~qII6)M1`c|(o|s3fCx9Y&D$iH@Q#s4;J<Z!O&EY&5~n1_hii_#F-6CiG4Jtasi$sJP&pPVu(!Ul&o{(RZFm$5a<-JS1jg_vp;u{7xSpZHI|eI1H5Bi?*p83QW#lOm(tb+mP@K1$Et7@4D?yTzF#kwH$^Ds#rs<Kc#&DSYBCo>cQcntrJdPk<FQO!%r{nU%5e%SGgI2D(RGIJ<rMtH*2?BNCq}7Tt;C$YiZ|(ps0XofI|clMs$F<Fu~y#Vbo!D>gJysw0y+O;V(Qec$Gx$WX-{1BsN(=uUw6WcuUQe*v{znBlhgAzq+;m1kiVEM^jBspDyf6_i%f4vTIKsEOVdqhsPw>ySF1fQ;JvC?fQ{rtl?UZB>E3fO9KQH000080000X04H2(;=&IA01q<&04V?f0Ap`#Y-M9~X>V?GFLE<qb7f^@GBPkXFLE<4baG*7ZeMC|X>N2baCyaBS##XD5q{UNVDLoRBkD-9yER#*N?FT^D?U`VoR`@t6hvZXxaJTvLF%we|2^G}gW!-lyv{LI)(k<Q(cS3dYXD}9y)15I9<|qMUo_k3H&s+^bS;bZrj6Q06jf2JXHlo&D^g9dE-F#_7g3|Gb)>5DHf4<M?G@WvHEkrCbuAh#_g0PCM!9HZTWn=y-@4~ngnz%NO1g0yp*Ll5=^lU6s&c=THpFVtVi!m293EYlx)kk7HCy-GNUgdi^VD&+y*=m=@hj03;<5ymswigf&d=Wd?e*yg{`TV=e({g@XQwYduvx_3y*b})dh^fMgQjG@7r{sAR906-qpF3cy^KyGcGN4S>bCW5By?2OzKyiaw<?z<zM;pxy}ewnBE1pEfBqpxdF>>PY`dm%N=j`9)PU)gHd5sL^0t*aPLgyZZ}MU-bsHy^<aJZDlA~5>z%05FWhX85>!RI60Wnp}DrPqzw5&3f!(yMXu3hc_#1dq6BdWZVW+;A;YMO(HF%g~F4l~ejF01zBcou1pn17PD`sAX)9-=JOHLpZ<@=}yqCZ3iVni9J)`?X?DfC5Ps?QI+~PQO9dRh<f*Dd@27RHsGL2-lJNZ9qG+fsUS49e-t@#agm?R2HBp>YY+k0*jruxAe|5(^IP3=5AM%BqbHeIC)^5?DWs0OZMv_gKtB%RSzs!sbE2!uf>g0?JTMr)v8RDz=V{!)j_eMr>IgbnzZY)VBj-fWW}?M%s$m*Y}ik;WxsMjUd!lT$jw>Ps3vB=_}+%<H5#o#hgyS{WFvECB?XQ^p=34q+q4qH&`fU+0%lzJ@FKD0f}ypsB@OJk>_;<If=zd55C=_H9r&T}ZpDy2{uTe;VFM!vN~`({BZ9Rmi|m%Kic$s?uZ}?prOetwRR`3ikUB-HFrzR+82^wrHFN_FV3>$$>e*xRnB`{6Wac$I@rip`LyF-#Svm`_xR{puF_M9_lU&;Op24KIfnpeMqCcE?+2?~f$HwxKEDSVMcdd8OXj|y5XtT{cLQ_W(h;Y(}8gN%MZ>Log4C*5LR7x8UFwBT1+Z0zpoPp#aU@gCb^UdAc1w1U%Ox3q>LaPVQxMcQqiW<>(&QVH;Ye;3miX60nvOcn;nB>?JvLB5F#=ENc+{us%k=ddAkc+*W%B0b&7dpy|)k-#OLQ|p1JXKvLk?Zf!n6VlcHjxn>TAE2Zt-OJ#l?1j5j%_^)HF$J*XnouUM^w|y<hvB)Zws_f(TJ^t_@ZOW_RP)>!FUBTw|3$M+XBKUD$ubFl%j@gm2+6fHDrB#UwXr4o7lut6Wbse1*yZPxyO<kSbvzobhicGi!YL+QN{SjGPqS+NrBHuif=$pYGliFD@7G2gZ%Q9VL;;<W+*depDbk^n^6hGI-}sTi&IQzNP}C7b35NKqL?m_L-PWIBdke4-IE`(Hk`&WIz{($CrXG7o}i)QTD^>p(@M5GU9n~P&<rN5LrN%%N{WVWMW%OXP}99c#7(j7wlGd>F40r{XpkM=;+MG8o|eYAupb?zhe?v$*)^7E8h~;8%-vh|%v!!N;8}EuL6Qe%P!}?j=&y^VPe!^G4dwMlRBIU@&UPcs1Reb7R@Fes41XT<@jc9Jsd1m!ETieBE`P%ec_l~8F8~x`Rsy1PoMHK3RvLc{4H&-0<s1;Q?@Dng%kP@QsTUAeaV1a;ZT)d^ymZ**x(|!6tYGySELsKs;sxo2f}}wM_(;Ht^tBwsOw+bFT;7G=iR5RK?ryDQRkR!muGmJuUBkdA3elw5&LYILjmRMCtFDDCYgd@GgPpRv<Msgr!YU`-D!^;1DzZ2+RaOe25xCSGA1qGwON?q@t`xE1!TI;hf-3Itfb~mo#x*IHp6?dGsWI5zT)cJ-(j8_S8=X;sRs$&n*ew8IqsCRy=r&xRFS1b@9Q%{Bpnif<KlhNBmKf9iQ`9bHz}X|R-Alv!B2aP*ykLE^OP7EQsI&ps&($^s%Mo4Ka%hkH)(>DTA0$AMDg)y^K0N;6==k`@!#^1_S|+{4JCnqO{w;B;XK~e)B`?KwkD+<UwVBE#VwlC)EF_5-w-+EA`YcV5yR=AWl)>$f8JMQLvNmZg1&tB~gC^r93`n!N@s?-Ltb})oUo8%GVS{FFUo8f?aEYieaE23a{E>u^5$z90Q5Nb+%UWfCH8xNgspi&3VhMb!2BHrya#R9@>;=eyU4hR-<T%S@-I5FjIP`o&99+;pJ4q{!X7mL$w5)Yes%mI7*n=%+J59&KCOguy4rN>oZ_5JIo^yP%Y##coL)`XR=V(X_-eK;09vuY<heXCot6HbEY_?r1&_Lpybd?MTppIM$@)dsHeL<bVQTOLW>Uv)~#7_ax#^hJ(>Ql^ahFlItl?n}U-H5zE%oK5i!{3lB?X2IL#oT8nV|r>k>GC^gajx!#Nd|N(1@3#&qappdX=5<i*aXn%nT6XawwX}qqoC7VN-enAkqn801L6h)kS+8Iy<EmP-_GLU$COepkqd}e=eP*Aq<X6=Gt^H<JhS0UIuo=Ruq~<>U|VR^>r!0;<aMJtj^^khVCM%Bp+AKY2DpTYRw^c4Bq=a*yCcugv7VoR5<por_0NPBhde<q>~u6}4IzfNs<A@c_LpPZpq6Jw&{1zntES6|2`$hyXnY=_Rshn{yTq;Ph>ppqA)#ZOGiV)9I`)+ArPx3w8icjAtRyt5hL?clF+XwaW5P8|k&@SHEbL;oK7i_tqIFMzeyOsQBMPI*dj%Wj_fHHz&!RX`&cQ%A5V2|H60CsYNuTp>66j?><TxPm+y(b!L~Fu5b~sK_C_Li{e=(|k+-JHPx8?I*6K3ZIXb;)3Arb^?2vGT?X7eCJX)rNUf-zesbBfJ2JUzUL6)}vpID$eh8#p608xLgYUz{u)r^4^MF_(Q|6EZy%=Si?5Q`@?fh<%Ng7-s8`=3P(pe+aVh^WOnBq!|lPkT^~9a|orN=9T+L$KeK|8!)uNe#|VuOOEKwn9XR!_rh!ZSVZP*U~H)Y1iMtKjNNlG29ZxT6*C7Cu+uO0kCp+Ey1`5^Jb}0m$$kUF54aR_hR6HuBERmg39v-pFW7yVFpxXijO+Bq9DUeg4fl$S>6_mVIRGy3cba|>e?o<MTZb0^dsHm=T_UI70LSkr(kubDYYAOF%(tal|Hk8f=0GhWS=<1f_c(Vnfe&y575czAKoHP8cpg#lYe(Dgs49L{=%RJ8H{9=jHi6?u1YOAE;9FZ-QAnXzQgeXyNFM0^@%V5w>{4W(u0@mgd$~MQU1d$lov#&N<PaYQZtM}_SW_Mk<g#o9FOS2`xgL&^ec3eb_7+Tz#AJJH0qXC=$RQ}BICT#cNhbIY;K=_`fTu`M-y?x{9Dg`6AG$l(?KR*KZtxBo-|lV{NaXgdcB#7^D%#E(5*Th?0gYhGYeLT^<IvG9dsVGugZm;7Gw{e=M^1`;JPnA<PI2_+^cS5%C2kL6a3T#V%E~SWTZNFc4<QM4ht_@2K)i1tfr=`RR1KZMqMN?}IO&gbUcP>JexPeSJ{9?us9LcGY+4E+oTtoWDO`1MsxKV94O5BC<I#2ron}%>!sSYyKG3fcMpH+n$WQuMfJFPyZBLx~I|5^hE~V00DNqX$mD~5ECcDSkbQO$UyCNJO{i@N!@7=jXnyFzg-G0goJY9rEZrve_ya7hJ`V?L)Fn2+;V;awvHbT?h=iQ9{G1J9G?ptP0vu}ePb<?8~TiQd2nY9E?w++(zw%;$MOC7dF-pH)ORA!%PWw_ZvFfHfr-(9@><=tzm+MNk$D-|c5N8zmxPA71jCn@?ZaTVjA#6TtdiEbV;eHS7&ON+GWjzH-k)6TlsVQcx=S@5~gI%+pqgzc9qqk_WRK=4PbEW|>lX?V6c;AU{T=m)y|6@@3a{ef*LVxQ^&9@dyYx&}+gKe!E?i?cW9XYWrhKE6N01Kz&BLCPG8w6Ocx#pz>8cw=t!Kxps+26G<(!QmM%slu8f8{GI{gH!KW<c|srYJ&d53nHYt-CH8mNN2L++1$x1VJ;soEMhC%eTe%aPT+-jt-=x0YGtlqV0f{O{oJmX0gHaj190)41CrlSEPbO8;{ZAlKSOzjJCqnS>3Z4VWM%q1Wv6g=3j`#F#%4kn9k$?J+`~sme&t8!NP*B3R*`}27Fg$kLPg0!cXA92Wm+!An3sHJr~5$U$w5=Tbqed$;Ho<RBA}i3sTPETtPbhfxD{^v0c0)61`P7nVMGO)sBq9gWh)RPY@mt~X_a>=@wx9Pr(P5LI4Zq53Qit+?T(Nb%OGsgc0rp#Pj}xjt<-hwt~{pjE=dcpGu3PX0n)Lzxz#XtD>x=>L%F@eGw+jHUja}i8de{sl-{{KH&IQa`S?0|N-S>}bUy?s50cW*mnaqW2<B;kHOyP_z#GHN`j970G4ALDxOFG;ObnvVwA5D0U`Jv?dB)bA`ko}Lf!^-YUc6Imj%v)Q(lWVwa3-fthkANO^+OA7@3PvX;IFK{Z8r)H(_OJmO$$fxg9kily>!2o(djC8FF1!6ZqQ)7{SiO19Z2k4mIC142C+bI&cT&ie@<`fn(w>OdpD(#t+?S0fKbOb?<!MWyGzFDTDDE60p-WO>HWtKr++`=AI@ICOwy*~Km=$^P!EeHekoxB6MH$K@#!)u1k+=R6UEg1gh%Do4mO{l-xuTds+QdvrN~&_#>U7NQ$_nS`fGGZ%Qd#id#nElFC1KRj8Iy(oNkxnTm<l^0;Punv?GEm<?q}b9sc-JpFQyMI@&=<o=~Ugz{K(HhM%YRwV+Dc0T92OzJ2lP#pwku`>DmvGfFxWnU>)DR#e3bN;~!h>MvitKI3mr-@bZz_Tj=2|4P@|Y>Z-bofusW8({$<wWL@OgCLl^eC7zQdrrm>cMH~35NHM=GZ;M@EWDuBfG|dr6`Jw_gcKvHyut0s=#0K#De!h3U8<TtMbc9c^#y<b@vRq=(O_;bW#d;&EeXUMl%9f(yS0Tk5zX7l05i_w4<%PxFw`l2Pt)tq2oR3A3+2|Xli5S&8=f8@;(_8BRO)1+ZF>$@0u>`?b9cu^(?PrYj~3}^v+gilpVJ$ge@wSj<j9nHAG7^^tPnt-sKAqRx+vMm&t1{TJlN8`XRI&d2IK9ml#_d_(%t&@!8vGYEPcA{`gHb;{X8lh?n_t-^o2Aq>g@d+P)h>@6aWAK2mk;8Apq7^d@Jz_001}{000pH0047xV=qurPgGAsPfRXqb8l{iS=(~lHWGc$SD^G{yJjTZcuRI49B;fyRUEq<=P8wCfj~o|%^@cwN3s&<-}eB#jTF107mdh9qc5jVcaQ%3im{8q-q68Ze9bOy=s23o)}1c>scH6OZ|b&gulI+p?Z&R9%VUq<wrehL#l<e1wM|X!SUNLOP$0QX_d@PvHoYEfcZ@IIYS#7jb={gxEpxTGZo6Tu?bj?^$UL5pv~SEEyQY?UGj{!z?b@;LnudCI-5VF~V|Vp<!-lc1?Z_UO%AWU!`hCZYwZWIx(&c2y(e%O4o^ETpD=YF{PbGaMdm8Jmg^6Q-qA2P6?hk6qUX??4>MfPFI~?jUc#)e_WJ!?<A@d?PQW-;);ojNY`^=a`2%8EwJHIKirge3Q(V4CyGns-8t*Z=&WmfsDkUXW-Breld;Y}_o^;p+r)BqKK;ssv8CF%z%P2ZdQ%j11e?tKAEWR@nPvPE8KPB1K~oGG+WnWHMt$ncC5r84DC_`>I8$%-NosVw59(EYxv5wt_+sF^kEBGrX8h8J8^na(_pTUW_E$*nXtO_WTkT;(3GrA@M2D@TRZN-IRB5R2wD^t0a7Nd@rOA}Ne5q=LyRPm{!@-lRP7sfIJ&dubAFb0tisD=tVHZh2<>YH<WY8SP$TVMGO6kTzarl`=(QGR~{KD6H^KS_Gq_TvfbC^GsMOoDqphWs(zFXUwAc&D+=SUcY$#<K_Dy0_Gws@+x(jpk4q02B0uPB$*W|wH2<>l~E!SxzQTQ)`)GQMQRFev@m&f0lj}sRdhr4!!gEsAaWtOzY4+Cj!DV09aD;n-=gFLFb!mya=0-vNjErzbHO^3W=2adlt?`p>t#_%;+{L8BK2@Ep(=x&StS7jmui<KsS^e$bct1VaXVNL^(EXWlfZ7LrA*+8b5H<H+VWha3CBk&a_ublgkL7lBpz#(@w7@-eZiNQaH}+ARf61_OnQyz6~a~A<z8r*uDo$d7L*iKZYZ&t!=+9GYM#<8*`gOnqedjwz{L2i*gc@`FLn!->En^?NUm&YyqIEo7SPYfa{BA69HPoVcQRE7nUKc$V4NzrOABA*xwc7eT%oN)Y_!Y(V&f`JMgzX7%W_I`w}6&?*0`WQp#uDpQs%%BMTIIL<Uu4}+d>p7&6Olg$|rfHbjtCg(!v#}a$TsxUqtnPJ<Q~ny%ElHo$yLm9_8%FWtH(<>fCWf!ATUQciwnuJ;36#ELW6OMU|!~F#k{9s60=E<fOI9HAjSeo_fWrL|ErNDovo2Ew}inP@7IW^2j_8kShzj9(pt5=!@QDDFUwx(q8Gr+f*xVEGGb6;O5MewMOL9c?s}4UMZWXq_7szQ@O~+KY8Pvk-Xwoa3OLoEANfWb)}0u)DubAS0Q$Sr>F@9f=ykLa#0|eg#pXY-mEBI+GDx2vJHkSEH4Tnso+@(`qs7r!FUOl5`|4uEy;V(jnlk9ZYWP|LSEzE#JR$|TqQnPim>nQLXilb<?E9sHtKgb#JaY*XGcOO9pNy#@;Jht9c${A_8^_!-Z0b*TMGvd8w3Yz&W_#j)R;)@>^n53`>C^c)%zfDOYF8D>TzHO4}%q~Zr8~G9~||UTV=<_v&8|^hp#6ye`)QFX|G}3Tg6_cn)TqqeQbdYt^LmQ?rLs~;qL=%8g}fZlCWf;{+8UnZjYytRo$s|roZ1|oamr4Oe5@U<QVC241>t2Cw9q`%e8-vVPcY(eE!=Ll@KgLj7(o1jKyny8A_5TOK;kAO)r-hzWxYcZMWihkBCe{au&h_V-7UJrI5KC)jYpgN2T(ihz2faku%i~WKf2i$l=)FdD)P;r6D>KLj*A;H>qKav&Y5H?_R&bhomSZ$n_mQ7IOOdL%clL$1dV$!KcsfmKSHJKaTaG{)750%L|>an2Pfw?djGuCx8tp!|*o^L@XA|gaXqa20%9;E8u!U*J%ht;RsO27*E4uWkw))h2%HP-gF&+62yjsiFu!h1Q`BkFk{m1C%`ipKm(vQ;!<`_I4dlgZV2JIIFM<l@Uh`^DA(W~4Qzi?;-=9sP|B0NeD)+LugCl8=^jXWhCA^rN|zzzPoFLqEF*BZ<i)I&p)e{_)j>%do?~$$<#l`NPQ!lI&rn?Tt(jbIJN!8sd$VJ&AW7_n>6?y4`vwEOvEpryT-Y5uASrXymV}{LaWCN-SBETx!kuk&b-!h<rR#X*!~@@*urW9UXPxDjLu)$9cu_f1lv?0FJ;hvqI?MzUw7(2WV_uMI<mLeTFFiv3WReegc(y5gdKI8?$>Ooaf+3`cO+w4FXHT|6@yyd5n94RMx8VtlC1r%!>iNNZEV04#(Y{!O>FyD#M>>Y*D{)lDegKN?htebKT_1~nWsE+Y0ZtI#HWuEms3ggM+wQ9mz*m%;Yj(Ll(36<uOx%jfm6Mj|A+O>5v`WojE*)9W=@3Xt5Z1Xz&?{RIYB{1|^kKo8rT7Cb+p-CO3^lxN?fu`*ESk4%E#&n1ya%%A6+4^;6cJn+{QdN(e8v9t?=^j>l3~E3J+seDbG$LnK7G3W^yz<+J^$%H+kpVq+ZyFiPPf6xa3-3uw5sXCVKhBJ0fsqDlmNbD_SA<3l5O<4CVdQ@vRxth^Vl7k8MkG1^?JvQhp-f&koR$zm~I^6KHGsSVp9tU+pgJ#LW}1_$`;ev2C_@`Q`epc480Y-DpV%Asf%2&VvO83?9?u!%+>7FKCT{&`o8Oj5U1E7p=PWDCWolQo4SeN7|rlu^*vSrw(7XSOhg^H?lewpy6_%b_wxy2tn)LC!ostVvbQlX%*0#R-A$n7c*k;(KH9J$O^JyeB1B^<u2p$IpIm~lIJz*ntGx$<Rrfg22TM&m;b3v=<{qWA+Eq?758U$zFD(-jqS77U`-GR}?b_OoA$|ysqZZrwUDtm=YjxM>t!|!F%B_QAZg|*wg}}VG)X5_MU{ZK|K%u@L$&cL#Lp~!aH{HwE2w#xJn$Pt*EP@@nww#Z|vGFeS6F3@rkvj#@;Pf15M7}mvLu?w3u5QQxhaJYtkVed_=`@V(*OHl)1ekz0x-b=TR*^Lz`E`P0@lfc;zn{=?LQ7i|Z1@Dxmoe+nrD*_BnMzk;K9g7(WfsM#lJP{P{1My6Bdf5*!0>?TACPi+rhk!C>Ty>%HsGbHmOdx{SaD3zgsU}C+jj_IDoeP`3N4acuiv+X=0z?f3xqLc0+$mA=4^bpT4sfwLIMK8?AX$O0=Zl@-E}y!)CNlY7?nJC=CJoYp)6rHvV2RSojq6@LJ{oP4_B`vqacgWSpP9^3vXkwvT5{T(f1v@!>_9sZ+>BzIw+nx5Nh@whl2?tHTQu4*>D6agu;LM<LfufxLebX<{AXl7#wtGJH^Us=X=G(c=2n4I9)D;a<;Zi%rQ+?*tBXJfr?oMaS34zUorfRkj{o}yryj*+NPi7@zi_bHCI!62<y~TX;*P-2%;veUP}`=OF7=P-M&5`mA4d05Uezw;<bUfPg6^v`Zz`(W^xLtzlQgdT;$n@U#G6q<g)6q@TJqmGJiY-9+n@}bew-*x3s2c+Oc47%wyp7Kn>fm2(T$`0U)UJrn?jWt-p;oZ(S%pSMpW;?Kh!8Ag`fi*2CIKcB~Dt45Kf8O?enQXj!IKGsko|HRBm1>Y-aF${7;aJZpbn_Ob*ipMU8#Jn90o;Qalp6mir?Wd(lp=1@2HkJ|>wFVuI?hAT^`9K$7t7E{tA*_Q6gdF=_Jk@m5nVuU$iUg$A~yGJLs^}9R+LphhhBjM`?b>D0oVHv{|)|JnSfB(bt^~;Gej1<(mFNh-U=$|1k%T)Ag`WFJq2IK-qEcI>Z;z-}Lnf?9W1MTSmhOlQv7`~VQQRt9#<bFW)#X*2RB6i`(TX}^|(AWJi?zh0PDG@+T8_F;4@@H?`I8cNyCAzy7T?{UP{pJFis%81NN5srme|`0TP)h>@6aWAK2mk;8Api?FF(60^003Ac000&M0047xV=rxQZf|sNZe?F>Wprq7WG--drCM2U8#xkw_pjjgQ_GPwc4m-WDB}Rx!FVwbdtflw7ei=JElOhCS4g&PCD4E0Dqc-?Q?dsuAW5r9)?Hs!QOUCGzOO2>;|*7AQPF2ow>4`N*$cYm_&}R2kxKAV5mt8`9%w~Ai<*CF39mcRJ~2G7%(Cq23SP8Ak(#Q5|I+kzcO+Djrn|bj+Oi$liS`?7in8sFc}E4UnPNiDR#yZ*g2}#8<c@ql>F>K%kVkf$lP6mBjPQmGN0uOTEpvMkKU4^Mgu_j@q*8y$^|_hf!FOiUa;uIVBY)9*cU4Q(ho1=WYFdSFxHLA&_2$`<R#nJHOG>$9<iAM%S0P%FXTQF5tW<1k?Md!|<RI;eWaJ&{G6-XoeSmjs5ZcJ4&63=*luYd^x|jL00P=VDw31dc!Bj6AyBW+}R#ZxYzWqB@<>8;&sYZNo)Gvp=dF0KWlx?F#TS-#0x)n##Hr4SXVNVR6!Os<JfM-e6fx%<lRiFq_pm>9)K^*ONq>6qm3RJr&a>=UQoP23{qvm8w6`ey!h&^xSWP{=qqJ5TkKfVtPibt0Agnl;1^rJhgzYGMxVz01>sXw>k5#uV`fmsS276mFPvlY3S6Z6`|eXtTa-G4H}MsF*qf<WxR^OjV&=Ipk;M9fHoGLQC?%u6&~JzWj97ky*xK13W?h6(;e6@OyzrEIGT;?u^>VEeM|8_c+h84}v|4;kNP>nLyRzB_V*i8A)a&*b*C{P+yn)u5q{q-(pr0>RowBTUyyj#82mLz77UjX^pv2<Wdp7ohEI>dS|u$57BfYr;TRGIjZyyt^Z}o~VaAh!04$6+*x_CR$lk{E=A<c@q|$k^=k-^!Cj3X{jBhFp3}6bNJ(zk&9HYh71I4_AI}d8{<!MU<650wH*+wIXF^NcsD*^3C-eTgGtj-J+hWp!X=wC-<;UQ9MakHZZ}^b^uQo_7@k42y=3bLE%OSMSWgor*bCeCOpOkN8!EbCRdU^e#Duz+?=CYHFpHAsE_jY@2j0e#fhBJ!8a7_QktR}phMZYVc$x&c$JzsM`X98GO_bjnILEgha~Il(wl-(8sUzf)b{%WBhBLV)xekSe38dLX<UpONT(Az%p2x18VX4H|lZu^IE6n?Uxa{(0F^weI^4*S!kv{mbiG~T__@{Y+sIi!~P#&nM?Sru4LZZwks3eR2pYxxGl}*)_kBJ5#{6x$#;Sw^TXJglrA5s~u(ORSZRD2CPE?zW<yafz~!jk}l;LN#lmB!^{-O~(0C1d17fWvIt$-Xx6F1;0ow#nd-2Xp9jN~%}`fAR;kfH5ZqT4$kF+hsiqgHOMDxLKb9gC+poc3&0}V=x>_v|gUn=peo<8Es5m&qJs*MH^%p5%lqKiSk6U!eR7;&mSV}meZPzML<2@z`lsfLt4el62unWvPQC^V%t3vn*W%mEqPH)I`$@9(*ZbtOGK~7GJe0l_Q#-c^E(TOsAnp+g^{<WB{r7%z#32?Vlsm?zy0z3&0pV73spc?V51HMBeJos*W~?&o135hmY^eH&|q*N`^6D7_9QUVZTk{B6Eh9$C<hBK^f-X|z+wI~8bUKy@rF?tM!4xOJN+;8Yj7S~JE?oS-+uTvVJ~IXZ`t-E@lAyuFeDfnLqM_Wh-QSz0xWy7gQA@;bA)JMJ16#`u+h*8T2^ds#u!>cT(g?1JIqb+AblE=BYanaP#pRMreDtdRP?*?B1OFxprK@X%6a0@nlfxr0pCBGQ3xc58rCrZo~_YP3`agN4EC9zM|oi7qo0icJ94ZyH_#(HQ6Dm@XXv5?xP#W&)uedOhL(@`_*m@Vdn?S|$d~q9+<y!doW-PK9klbf{oJDNQpU7#NDj!=^rZj>LU-;G3393VgKeBBw@B#x5nR3f@H!t}_jREJ$R`W1^gtu#nli>zf(yiO@B7;jh9~`tE9V<1F%ZP=`onRs4Gh+e2EYspN1j0su9=#<lftxakgBC%RI)4_>>3E7LbVW5v?=w{j=w;D`<@g)r;!}I)Rf0yV<2;~3-uO2sYbrnuOOIiUYpsR?vNA>+w0;@+D`GBe>3Bom&dd>NZ8n;?1j+9#y%9TdWZKvHUwvLqVHhxD8px0=XDEd8r32$amRgLEz2)%tq)-9R=}J`%aS2h=?uYnMN!qekqw7)A4kQehbp8B_Hv-T#PTqdDZqnPY;znC1D9DQt`XC#p+6DIT%03N#g4*Nd&UQ!7iJh7FJ$i7?f}#?z`7hY7}mnG%TYIYgl?prM;2t{uTMdGzAf0-sX+ZKB@?KS_39r0&L+AH5__VgJfJ<cP<{-88*zemC5zO;L1!}gIQ_M5%`qQ3^I+nzn}&C=Ioz1Ic04;^ocScimw<yETTB~^k>JEm8Sv8ZqAlnMhZitkdkQ69!&cObn+yiA@XH>0kNwPuu@4716IC*wy%I+un>WjTAIeO$gf@i)>jZ<6uIQ#>fi|HQ@~coW-zX-+hT?o?M%!|qazlQFy{!g@?-?|5VB*#24l)Y?237-F?vi3<lXu$QfwoV)?PcLH%pZwzaa@RC9sfCvyaPsxYU;V-wH{wcS->0)411%U8>owq!#%zg8cyn|Ai5l5FCAFDQD<Q8QsWRyN2~5Y$=&&m==yRmc75$-iR1HtDtqWlwS3o>`E`^|F_lSlXr&505<`Kx5FJh`c<mn3H_w??bY+BrgH}RN0A9l1^S1}mDZWO~vd+yvF4Az6=mpb1?#zj4$)iCUKhInp5Zjm#7(Fb<pCIlsz6S$gbHoii`8SCRnqY#rBBn2Kv~cd%7Z2R{b>ZC;UB8U)Sg;C=q1aTo0EGQzv1T{GUqWtgpA5`me?-!!hC&r*4c<je>6jyNqov<XFP@Y*rfmb0SJz6Nfd<#Zp1@K|-(!JYVkCE@X6CBj5&o3A6OB~x9iuyw+@7|9`y_3uD`?|?bTIa^VLhP)vn#}XqTJw*nhYP(+y~BjxY0Xj%c8&zxhSAj&P>M)6M|ig!D)cNJhVnoc(gskHGpVH+OxKpY#%kvAy&OIzpQ6(!Ky!tQ6oG`L)QO+QD-O`oA@IUW@U~fENt4g%H4MuSu(+Ne+lisbvA6WPp8R+tUH*vk+tFvC}g-#Hl7`+rf54k8_zP+J6tPed_{7;&2gW2e?Fd=CNqQkOe4k{`a;k|<S|ZSc4s3$JKOx&`1XOl8oaScY#yTXG}S5YVQg2McKgs6HLZ<WY)p+_XBs2CgO2?EDZUUJ&%5L4=yz>$K$PJ>a?~w|*fzZ6>PVge&p`8vD*uD4yV=ZwL1{IFVJ0leLSKKKZ!w*menV>7kKGshT27sf?m#2Lig|!HcBqC|ZibI(?xEMBjbdPEcm3(DqUX?s|KANpRCf#7wBb+IIMY<^hE|K=7cEaZJ6-(`P)h>@6aWAK2mk;8Apppl#a`_W008_k000#L0047xV=r`aVQFq(ZEtRGbZ>5DE^v9xTU&42I2L}-uh8mAo>A0kyO)814B)oOPIlWQNYVus8G~RX+U7)-TvAHn2Kn!M&LJsLvK%|R^RRiSZHhePxqas%HVnfLWnE+<3oid0REo<&7V{vJd|s5gl4(#DffhW+3Gain6tkI3r6?*L@FELJCFio>xmlWoVR&#Lm#b1$0ax=CS6Up*RJjZ?UWrOBMPQ%0-*JHdelH8*)-AYR<nq@2G#@aK)RoNL=<m8L-1jA~7Vdkg&2}pogEelq3vbFQ=hduKOZQs|UDhgX_Sb9ezT(ji4q$S??zxiuHiz>UK@^@}9G`voJh@_LU%#;HUoVd*pRU3<2+zM<^oPFu^K)ltG(HI6uhfYs?xiY=n}+r@I10kItptmDxmpKY2gT~(;2;w-(92xtDnjlo9VMz-6;5c0UhsE+`D=vynpuewJY%=(O6X`bN*3bL(imBiG6QAGY8~D4ycU)!eTUN&tAy*cgbDMytTk7PyNNV!0mOxZiKvexgY)X>DTG6;L^uv|3H#9OgoZ{Sj;vbKGc!!T5?!h1IMBc{yAx}Dbgh6sh$k&G5shA8({BG`a2x*iQwX1iYE{0#?}L(+V0c~<P#pMtKgenkc)}}JqKLvr&?B7&T;nLLtJ&et;RyAz02j!GS&Dy+6b#p~oe+c3pp=i^^|_1#p6BHQD|m5q!gFoKN}{Eu2^}{Ie=9=AfadptktVd|!2Ecbh1=m1gMyLXcb1mR6?lRcS>z7=!w;6Q-8e77l9pvw=OQXNx~^x3dL>e@gRZwGILgo=*-Ykw<z>n%36l4g(`rL?bG;ci6p&Vg|ClA<ruMPEL2~Fk=67?R1WznfA|Bxs_Tc8DV^nsPVX}NEn85?EpN@+?;Vxt6f+S&P*kYpurOt2yu{LVeh<^wmIBc+ESr%mlc*mBaT9jF`S|dylelqvW4qjZIU!Q+G|D2#<g`;PCMpYLPpsUlkuDGg176<97X7&dN1Hmh?1Z5hH4ALemRRV9C;ScLvNGmDpYE@Us@-CAKOh+NaTN@RR;K;1J^G$RGt|-u)NmMZe0-mDLq+mP}!JVOYHJUz<)rf3nE^~kb3_gL|p8>n(+tV{quGG4<PfH(`cNEh+2X3k|EprD!sByhrIem#5bgaZ9;6qDP&WuR306~KMP;YLdn=oC7^lnwkqGC8fhtqLK+n`7-f`1_Z94l3-DE!#02#BQAL{*77$W<tjh3(#8j3Ngy0_K85E8wf$nVyBy*c&QWphx*#sBqelfCsrq(a&HtG189c;0>6ddQV43#02b(8fHBisP{2O#yZC%cog3RusV$ULo_q=R<l-fUB^-HVF5Ww$1hrzz}dfxg0&>V>9emIkM^IAUS79LF_6)ixlI&=Q_f~WX-^}V{g5#OD^?=F@yE&8r_)c9>tl9xJhA5FpVD&MEFN_a3#V*7g(jJh7EW)v8rjLi39(JdnIlL?-o;YaW14er^$41B6O!Fbk(t&-K#lgH@o>iq&T7@s;RFAgWlJC>3p1Z=9F!>^MaIYr(9jfX=D@0`Rl~{T^z-p2cKP+pc{G6)#{OM`J1rnc%Pg1;2oRu|!x!$!%;4CK@f}ZJAjb_|xA250iP%T6)1}u#hC<S$2|Y`38FssRdK0?Mcky^$<m;eXh+rj)LiE#h%=8f>5s-MAidEHtBFZEnLBO+n=W{vBN~U+YurUF13$D_IycgXwp%f7VAmtgm88`4_3ZS%FM+OAoH)4Q&oZy-CvxjGO(FMXmnW*wXdngE^)uM`Uf0F1^C^L+yj}&cz9Z})8oZkYbKBHOXkSO8w8=N_%MP_UJ3`9{E@>?zZS?#o)y4a9CoVeZL^pm!pI$(5eiOKt12$hI&jc|L3yc4WVa8bT^>;%%uCAdciQuo;g*fiey!lc)Wz+{+~@qkJ<G}qQA&CxuOAX{CI=vR}ixj$QXh-#MexsE80?&sKD_iWr>w+?D@G??Nizx@;r>}Y$&F_7+gz}g|J#694&P40mxh05+IEpO`$$|-t>qd{hJ1xLdh>ry~qr-#Y$^~A$pz(0ev=Hbclu@BAyvOB=!To!^OG^d{5xxZ%Z_3@XB<IBnQ*Gr!USRs($kXZ|VqmSoT*H_-Ov;;5*H`_A`mbbrSQgSce;6luzARoqF#fE3K%0>rz?wA)>%Wg^nwpvMm8_z;|w%*SVBBb$S5GKXyd)Tc8#3Pg@CPnv>$~GC;k_X%X#jccPw;zB~YiKvIwIxib8X7wO-0_C$UQ9CD4$wx1F%B@J1o~ZudnJK6z!8b8Gp`eGY-Rh3NYmA-+r@gFO%5sMY{sJPL8!}#u~8_Fz_TH7X9XCkj(VHMK@VlDu5`V0%@9b~yExV((LmbBbA@Kx4dWZu**^#znpHN^Y$k)Ia%)9(Qs?;xUZsmK<r4I3;2|ccje7}OTc<!wcCN>6aWOODcmQjiGtFS1CV)duWy=XKIkFRtFwjjwHe-8UBci_SNBjHl^Ts~745T27=;f6$n#xhmm$w-Y=t$j@nv?X&$K6?2RkdgLjxde;<ot(i3h#A+y!su%-iQ*?XS<LvsG;iRcWo!EN8$AB^!jx2nSDI}axu9)y*jtqHPq-G!!y;uxGe=Bp<0sFgngmJ-noDg?>YR6yHq#8aQrHy>`{Z%gei!OKqWkpN>e#c^+m9$U9hf9s5o!|lX!{yOj}cBt8!K6)X_rXlRSU>)8Bp`NV3rvf)aA^5CEkihOHd2lvM-)zNmU3j=-?57m&gnn{=d&Jao-HzHfih{dIbaUh9?)vb#r#fz31|eOAaK=Za?-8zP{rNHTHY#(ErXx8NvrOPFg>G~`CfcR=PmdOvEztGC6#ks9Sjx)Q6nMMV9I1G)03IS|qsK8r{HU=#his0X$$e=l3e(`8=U#*IZ|xdf%(i)a`{yuO<S;+RY-?rJ0MNn#%ixV}UL`1SPa`uy_W&i&o_Zo&mr*`-<!BK(YMvo5DfP~WU&)l9Nnkb@j`pq&Cp)Nbg9zi$5OQ3`(P%4aAm<+r-C<j~^^PKf}JF*CvXKZKQEyhvwy6K%Z1EE5}fMY?8HnS-Ggso0XUPP7&Z_i`O5NVFwZ=56m`#wEUOqcR9Yc-Wvw)60dF>x~jC0TKCD=9qvv>2?Hz<u3}+mcI_ng790-bJKu@NS<o*sp+$Ts+fvlUaTW5dVzpf31f7{sud6vDYtpbKD?d~DB_ET9Q4@o1&I+P6i`4y9KmeJ&F~vm+oPSb5@fA`*nqdocJ?9K*l*4sELmzKjDxlZfNx4r8qWi+P!}nH?VN%!&~BUGzM?v<Z7Q^Fe-otrhqs6NTDdX}P}piSZZ!$MWg^IGh2!`_g+$vmxWS(1w!Yb37Sog+)Un*-6t1Nlx1|u;YSV;t?T_y6?b*HV^d2SB3+FXbwI?=(5s~c|n&vH7rv@-((yo&ZG?n)(B45u<3r-z|I+b2y^4-3+_fEh;-O(1$^kyOoW5VA{ya42u98;|Y1Y@2QS)Fts^00Y-)*Rvx50Tuz4da1qwU>4(KveM5x=M|I(*=d3C?6tsM<Ib{qeSWwFA(qwU#j(*-s9$#SeJPJ?L<4jHO?4|BM&98r#7|@)FZdy_Cu-ii`dX3xRDC~A-VSeIJb0tXxokFqiv*ph~As{2CnzXw}}hZv11eeKtV1zv0Om-(9{Pb4Z)nIXSHogUp%&s9&eP@jXF%w)-RS*_Q{JSRev%YF4JO9M9mC8QyVrKRhAV?vBEmU%Q#71&Z7?95eUC&Gj3Dl5EXCl7ipNK%x25>;KOGDGJ8^Ol739~HMzFKt==P48CdEP=-O(qovJHd)p|qs<_tD*W2P-53S$42*=djPTohO<m5PBiR-EPUoGA1+RYmk|hRvv1UIK*S4G{PdIW^qeO<_|jG59fp>?U~EyV3B9KWeQ}5O(+vG3+j(dkPw>T&VWmgria40ljyB{}+7h!^mogkrtsT&s_r-kc<mnFqeme#)$=lnwus&pC&j7a%)V_aXRMa-KjXzPTS3yq0?YN+rQU6!Zh@H%Am7MqOD>e5e?1gkh;2aN4%-3Jl7k&YBT;Qm-Uii)xrd3E6rZ86FkKatn(Z<8sA_Y25*y}KtInt1wEANE^PXW5PCI2cQzL)>g)1>Lrtp%@~PRa0F$t9@2QRkBK=D@=)d-QPM4CqhC_FDb`k8}*#Vl~O`naB^2iiSb+;T@4IY5%b=Mq|xu{gF`CLTJ(B;>w$=~rN!{?JxqH2)qBhctkw$~LcwmyZcb+sU<b6X{5gyHKdyyS(3OIH|S4(Nlq2aLf3x2Ut;e(8&SL;trq2VpGmssgfR8v5Ri%6?D(f4i{x+&7p)JTQUqOkmHj5@dK5I0`k$;x^rT$NZZf8ehT5nH25R!7TCJTe^=2MX?6@GrpAhde_o<4f#@039z5Eq$`$f;OIZ|LPpyL-`)xuy6Y0#EPb&3lM67RLe3xq3-_RZa{Bq0eVLq{o*Z9YH=Sm>jbg42J%x0k6K#d?zrxfTJ{Z19!BnW1^-*o~JY+*?6t3XHHmAt^!(h#&@c!Fqgy2q_NlkCgqLE+TL;YDr-8-+Fop2lY2XlefB^NJv!$1yZ6mzrjWEu}9TW<Qsqv<nv@GP(O!raL9D>=LnX%^C`c*GM2AHV{R=_~dyxef@M$NQK-?;g)SZyLzp&?d}P#E>>)_I@#bL^Lu2<Uunc*m1!E%NFyrpD1ss=JqemT>76e8(8p$Bei+Vi#DmvhyWknE9d|Y*sQ*iGoDre?tt7v-IGL2i+(pI?G9wvc&y>`kBnu5G+zp5o|jQq;^5!_MCUXZ909&C02c{SBs7La|H(j^tB&+NnW%Y<Vd{dO*xRCJTEa7Y|74y=;o+foH4=;tt>);0UOg-Et(Hn;p6zcTK?&Y}yO`|SuBG>^`!6-#vvXs-Eo>>!2hzZn?ZJNlP)h*<6ay3h000O8001EXAG$}KUJn2O?IHjGC;$Ke0000000000fB^si003ieY;0v?bZKvHb1!l;Uvp(;WHK@^H!pHCFHllXR8K=sOfG73Z*EXa0Rj{Q6aWAK2mk;8Apo4er8xKm0021+001Wd0000000000004jiqz?c9V{dG1Wn*+{Z*Frhax-6ZWo2YCGB7tUax*Vwcx7XCbZKvHE^v8JO928D0~7!N00;m803iU<Q8_El3IG81A^-p>00000000000001h0pSz?0Ap`#Y-M9~X>V?GFLE<qb7f^@GBPkXFLE<4YHw+7bYE?6WMynFaCuNm0Rj{Q6aWAK2mk;8ApqCQ$08gD003MX001ih0000000000004ji_8$NMV{dG1Wn*+{Z*Frhax-6ZWo2YCGB7tUax*V-Wp-t9b7fy)a&lpLE^v8JO928D0~7!N00;m803iS;Tx#ON4*&oUGXMZ700000000000001h0b3^k0Ap`#Y-M9~X>V?GFLE<qb7f^@GBPkXFLE<4baG*7ZeMC|X>N2baCuNm0Rj{Q6aWAK2mk;8Apq7^d@Jz_001}{000pH0000000000004jiWH$f+b8=%ZP*P7+PeV^kE^2dcZcs}B0u%!j000080000X01G%VAV>-T09Ydc02TlM00000000000Du96LjVACa$_%TZ*FgNZ*FB@ZDn+5Z)7fTc~DCM0u%!j000080000X0LYrfUhNJ50Q@lk02KfL00000000000Du7iP5=ONa$_%aa$#w1Uu|!0Z**^NWiD`eP)h{{000002mlBGcme<bAYA|e000', 'core_sha256': 'e1fb68373612327aae4097a13ec8804c86377f8b8c7a75a1d287207343a9140a', 'core_members': {'src/monotone_method.py': {'bytes': 9048, 'sha256': 'ed7c5b3c76db9055eb79b89956eed3b5e05030bd036d3c8f3ff8b0ec7de71ddd'}, 'src/train_monotone.py': {'bytes': 12796, 'sha256': 'a9712272232126184a44214a5b591c34c358ab6af8d62d46121d713b4c9949dd'}, 'src/PROTOCOL.json': {'bytes': 6456, 'sha256': '00caad405664b0e18b46712e4529c499ad3254260f8446d37e2b8bc45c19de88'}, 'collections/r3_seed2207/r3/reverse_array.py': {'bytes': 6748, 'sha256': 'ff91c627651bc98940ec615bda94137deb87ea07e3e6260d1f9f8ecec1951629'}, 'collections/r3_seed2207/r3/joint_model.py': {'bytes': 8950, 'sha256': '49649caa0901b747f260cdb2858c2ac65325b838f01b2c57843de9c434361d91'}, 'collections/r3_seed2207/r3/execution.py': {'bytes': 3385, 'sha256': '6d23026c959ac92394038655d6fa605f64765fff2a54c831a74b01e2a0c07af9'}, 'collections/r3_seed2207/r3/train_joint.py': {'bytes': 13071, 'sha256': 'fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa'}, 'collections/r3_seed2207/r3/PROTOCOL.json': {'bytes': 8941, 'sha256': '798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b'}}, 'input_manifest': {'src/monotone_method.py': {'bytes': 9048, 'sha256': 'ed7c5b3c76db9055eb79b89956eed3b5e05030bd036d3c8f3ff8b0ec7de71ddd'}, 'src/train_monotone.py': {'bytes': 12796, 'sha256': 'a9712272232126184a44214a5b591c34c358ab6af8d62d46121d713b4c9949dd'}, 'src/PROTOCOL.json': {'bytes': 6456, 'sha256': '00caad405664b0e18b46712e4529c499ad3254260f8446d37e2b8bc45c19de88'}, 'collections/r3_seed2207/r3/reverse_array.py': {'bytes': 6748, 'sha256': 'ff91c627651bc98940ec615bda94137deb87ea07e3e6260d1f9f8ecec1951629'}, 'collections/r3_seed2207/r3/joint_model.py': {'bytes': 8950, 'sha256': '49649caa0901b747f260cdb2858c2ac65325b838f01b2c57843de9c434361d91'}, 'collections/r3_seed2207/r3/execution.py': {'bytes': 3385, 'sha256': '6d23026c959ac92394038655d6fa605f64765fff2a54c831a74b01e2a0c07af9'}, 'collections/r3_seed2207/r3/train_joint.py': {'bytes': 13071, 'sha256': 'fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa'}, 'collections/r3_seed2207/r3/PROTOCOL.json': {'bytes': 8941, 'sha256': '798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b'}, 'train.npz': {'bytes': 211074, 'sha256': '912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5'}, 'collections/r3_seed2207/result/joint_moment.npz': {'bytes': 142451, 'sha256': '21df0450b4bf858ded7baf0248d03e12ad940fdfaf2cf756f7783e7b9b661b2f'}, 'collections/r3_seed2207/result/joint_expected_net.npz': {'bytes': 142497, 'sha256': '3885120e44a8404c5f86f30b51cdffdaa1c07c0cfda39c1d4def8ae9e583c450'}, 'collections/r3_seed2207/result/CANDIDATE_SEAL.json': {'bytes': 4286, 'sha256': 'a50a3a5a8bd4225554ddb76f5a4c081650f5ae984dc0fe84da87216543706b5c'}}, 'candidate_downloads': {'collections/r3_seed2207/result/joint_moment.npz': {'bytes': 142451, 'sha256': '21df0450b4bf858ded7baf0248d03e12ad940fdfaf2cf756f7783e7b9b661b2f', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/joint_moment.npz'}, 'collections/r3_seed2207/result/joint_expected_net.npz': {'bytes': 142497, 'sha256': '3885120e44a8404c5f86f30b51cdffdaa1c07c0cfda39c1d4def8ae9e583c450', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/joint_expected_net.npz'}, 'collections/r3_seed2207/result/CANDIDATE_SEAL.json': {'bytes': 4286, 'sha256': 'a50a3a5a8bd4225554ddb76f5a4c081650f5ae984dc0fe84da87216543706b5c', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/97a738a244b7ff727bf79206e6a5d74c324481b3/experiments/multimodal_output_portfolio/joint_training_20261227/results/seed_2207/CANDIDATE_SEAL.json'}}, 'restored_parts': [{'bytes': 480000, 'sha256': '49f7d8b1428d975f8bfdc3b19a708f8054658167a02428fe77d7079d3364e17d', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part000'}, {'bytes': 480000, 'sha256': 'fc5e03c4ded160a03466a23abeafe8c26a32e8a154fd8198d675c09fb072e5d2', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part001'}, {'bytes': 480000, 'sha256': '383bd4224630d7f340301f6e46f7a93b4ac5872af024969cfbd9a3b7b341a8b5', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part002'}, {'bytes': 226288, 'sha256': '33b63a32289946a22e9708fffd18f9ec9560ad1a6cec3570049607d6748522bd', 'url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/6e802aa9b714ecb400f4489b619693816728859d/research/ndu_portfolio_20261226/evidence_parts/frozen_digits_entropic_run_01/RESTORED_INPUTS.zip.identity.part003'}], 'restored_sha256': '8a442f04a64c857d8fc73f288a0a9c4b812ac18ce0f09dc58d453db4ff9cab78', 'r4_source_commit_declared': '6fd1319f87bfb5ccc57a26c3f9bf8d2e746a0329', 'r4_source_binding': 'Embedded exact SHA; declared Git commit supplied after parent review and publication readback', 'builder_sha256': '8974323a394e3898e3506d2c4c868cf897e4c70ec178602c5af23c998e9b4544', 'scientific_qualification_sha256': '7fa66fca4a2f3caca4f18350e1f1ef96c791e2f0548a4d13f3716621829bb8f7', 'worker_qualification_sha256': '0243d2cb18bda2f5959a733f542a84c4d28ac5e1f9e28f681994510ba7aacb6c', 'release_index_sha256': 'f961ea8cdcbbd86c4497c9debce45eca3d79a628c5fe19339e8fe9ac98493245', 'new_evaluation_data_read': False}
LOG_TRIGGER = 65536
LOG_COLLECTED_BOUND = 163840
PIPE_BOUND = 65536


def artifact_budget():
    terms = {"parameter_and_gradient_raw_bytes": 34 * 18220 * 8,
             "parameter_npy_npz_headers_and_deflate_expansion": 34 * 22 * 3072,
             "final_training_law_raw_bytes": 1078 * 6 * 8,
             "final_training_law_headers_and_deflate_expansion": 6 * 3072,
             "all_json_source_provenance_and_exception_allowance": 2097152,
             "all_child_logs_allowance": 2 * LOG_COLLECTED_BOUND,
             "outer_stored_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["profile_artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["profile_artifact_limit_bytes"]:
        raise ValueError("Complete-artifact bound exceeds the resource profile")
    return terms


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or not path.parts:
        raise ValueError("Unsafe archive member")
    return path


def checked(blob, expected):
    if len(blob) != expected["bytes"] or digest(blob) != expected["sha256"]:
        raise ValueError("Immutable byte contract mismatch")
    return blob


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-r4-training"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return checked(response.read(contract["bytes"] + 1), contract)


def write_member(work, name, blob):
    path = work / safe_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(blob)


def materialize(work):
    core = base64.b85decode(CONFIG["core_b85"])
    if digest(core) != CONFIG["core_sha256"]:
        raise ValueError("Embedded source archive changed")
    with zipfile.ZipFile(io.BytesIO(core)) as archive:
        if set(archive.namelist()) != set(CONFIG["core_members"]):
            raise ValueError("Embedded source member set changed")
        for name, expected in CONFIG["core_members"].items():
            write_member(work, name, checked(archive.read(name), expected))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, entry) for name, entry in CONFIG["candidate_downloads"].items()}
        for name, future in futures.items():
            write_member(work, name, future.result())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        restored = b"".join(executor.map(fetch, CONFIG["restored_parts"]))
    if digest(restored) != CONFIG["restored_sha256"]:
        raise ValueError("Pinned original training archive changed")
    with zipfile.ZipFile(io.BytesIO(restored)) as archive:
        write_member(work, "train.npz", checked(archive.read("old_bundle/data/train.npz"), CONFIG["input_manifest"]["train.npz"]))
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)


def checkpoint(work, state, started):
    artifact, pending = Path("r4_artifacts.zip"), Path("r4_artifacts.pending.zip")
    with zipfile.ZipFile(pending, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for folder in ("evidence", "src", "logs", "result"):
            location = work / folder
            if location.exists():
                for path in sorted(location.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    if pending.stat().st_size > state["complete_artifact_budget"]["total_bound_bytes"] - 65536:
        raise AssertionError("Frozen artifact-schema bound violated; do not claim completion")
    pending.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update(wall_seconds=time.monotonic() - started,
                 child_cpu_seconds=child.ru_utime + child.ru_stime,
                 child_peak_rss_platform_units=child.ru_maxrss,
                 artifact={"name": artifact.name, "bytes": artifact.stat().st_size,
                           "sha256": digest(artifact.read_bytes())})
    receipt = Path("r4_receipt.pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    receipt.write_text(payload)
    receipt.replace("r4_receipt.json")


def run_child(command, log_base, remaining):
    """Preserve all emitted logs; stop the owned process before its pipe budget can grow."""
    log_base.parent.mkdir(parents=True, exist_ok=True)
    pipes = {name: os.pipe() for name in ("stdout", "stderr")}
    for read_fd, _ in pipes.values():
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            fcntl.fcntl(read_fd, fcntl.F_SETPIPE_SZ, PIPE_BOUND)
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            raise RuntimeError("Cannot establish predeclared log-pipe bound")
        os.set_blocking(read_fd, False)
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=pipes["stdout"][1], stderr=pipes["stderr"][1],
                               close_fds=True, start_new_session=True)
    for _, write_fd in pipes.values():
        os.close(write_fd)
    selector = selectors.DefaultSelector()
    streams, counts = {}, {"stdout": 0, "stderr": 0}
    reason = None
    for name, (read_fd, _) in pipes.items():
        selector.register(read_fd, selectors.EVENT_READ, name)
        streams[name] = log_base.with_suffix("." + name + ".log").open("xb")
    try:
        while selector.get_map():
            if reason is None and time.monotonic() - started >= remaining:
                reason = "wall_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for key, _ in selector.select(timeout=0.05):
                try:
                    block = os.read(key.fd, 4096)
                except BlockingIOError:
                    continue
                if not block:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    continue
                name = key.data
                streams[name].write(block)
                counts[name] += len(block)
                if reason is None and counts[name] > LOG_TRIGGER:
                    reason = "log_budget_stop"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
        status = process.wait()
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()
        for stream in streams.values():
            stream.close()
    if max(counts.values()) > LOG_COLLECTED_BOUND:
        raise AssertionError("Owned process exceeded proved pipe/log allowance")
    return {"exit_code": 124 if reason == "wall_timeout" else 137 if reason else status,
            "termination_reason": reason, "wall_seconds": time.monotonic() - started,
            "log_bytes": counts, "logs_truncated": False,
            "stdout": str(log_base.with_suffix(".stdout.log")),
            "stderr": str(log_base.with_suffix(".stderr.log"))}



def verify_output(work):
    import numpy as np
    result = work / "result"
    manifest = json.loads((result / "FILE_MANIFEST.json").read_text())
    if set(manifest) != {path.name for path in result.iterdir() if path.is_file() and path.name != "FILE_MANIFEST.json"}:
        raise ValueError("Scientific output manifest does not cover all result files")
    for name, expected in manifest.items():
        checked((result / safe_name(name)).read_bytes(), expected)
    seal = json.loads((result / "CANDIDATE_SEAL.json").read_text())
    expected_sources = {name: CONFIG["input_manifest"]["src/" + name]["sha256"]
                        for name in ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")}
    if (seal["seed"] != CONFIG["seed"] or seal["source_sha256"] != expected_sources
            or seal["training_rows"] != 1078 or seal["complete_leaves_per_input"] != 320
            or seal["new_evaluation_data_read"] is not False
            or seal["frozen_r2_r3_candidates_modified"] is not False
            or seal["frozen_21_comparison_family_modified"] is not False):
        raise ValueError("Scientific result source/population/scope changed")
    if (not 0 <= seal["accepted_steps"] <= 16 or seal["termination"] not in
            ("gradient_tolerance", "no_acceptable_step", "iteration_budget_exhausted")):
        raise ValueError("Invalid bounded optimization status")
    initial, final = seal["selected_initial_moment"], seal["retained_moment"]
    if (not all(math.isfinite(value) and value > 0 for value in (initial, final)) or final > initial
            or initial != min(seal["initial_moments"].values())
            or set(seal["initial_moments"]) != {"joint_moment", "joint_expected_net"}
            or abs(seal["retained_root_ce"] + math.log(final) / 2) > 1e-12):
        raise ValueError("Retained full-training result is not non-worsening")
    if digest((result / "retained_parameters.npz").read_bytes()) != seal["retained_parameters_sha256"]:
        raise ValueError("Retained parameter identity differs from seal")
    if digest((result / "retained_training_law.npz").read_bytes()) != seal["retained_training_law_sha256"]:
        raise ValueError("Retained complete law identity differs from seal")
    with np.load(result / "retained_training_law.npz", allow_pickle=False) as rows:
        if set(rows.files) != {"id", "moment", "quality", "macs", "mass", "net"}:
            raise ValueError("Incomplete final training rows")
        with np.load(work / "train.npz", allow_pickle=False) as train:
            if not np.array_equal(rows["id"], train["id"]):
                raise ValueError("Final training row identities differ")
        if any(rows[name].shape != (1078,) or not np.isfinite(rows[name]).all() for name in rows.files):
            raise ValueError("Final training arrays have invalid shapes or nonfinite entries")
        if (not (rows["moment"] > 0).all() or np.max(np.abs(rows["mass"] - 1.0)) > 2e-12
                or abs(math.fsum(float(value) for value in rows["moment"]) / 1078 - final) > 1e-12):
            raise ValueError("Final row moment or probability mass is inconsistent")
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)
    return seal


def main():
    if CONFIG is None:
        raise ValueError("No authorized immutable R4 inputs are bound")
    started, phase = time.monotonic(), "materialize"
    work = Path("ndu_r4_work")
    work.mkdir(exist_ok=False)
    (work / "evidence").mkdir()
    (work / "evidence/RUN_CONFIG.json").write_text(json.dumps(CONFIG, indent=2, sort_keys=True) + "\n")
    state = {"schema": "hepta.ndu.monotone-worker.v2", "seed": CONFIG["seed"], "status": "running", "exit_code": None,
             "worker_sha256": digest(Path(__file__).read_bytes()), "source_input_gate_passed": False,
             "scientific_execution_started": False, "new_evaluation_data_read": False, "HIA_executed": False,
             "complete_artifact_budget": artifact_budget()}
    checkpoint(work, state, started)
    try:
        materialize(work)
        state["source_input_gate_passed"] = True
        (work / "evidence/VERIFIED_INPUTS.json").write_text(json.dumps(CONFIG["input_manifest"], indent=2, sort_keys=True) + "\n")
        phase = "full_training_armijo"
        (work / "logs").mkdir()
        command = [sys.executable, str(work / "src/train_monotone.py"), "--collections", str(work / "collections"),
                   "--train", str(work / "train.npz"), "--seed", str(CONFIG["seed"]), "--output", str(work / "result")]
        state["scientific_execution_started"] = True
        child = run_child(command, work / "logs/child", max(0.01, 540 - (time.monotonic() - started)))
        state["child_run"] = child
        state["scientific_exit_code"] = child["exit_code"]
        if child["exit_code"] != 0 or (work / "result/FAILED_RUN.json").exists():
            raise RuntimeError("Scientific R4 task did not complete successfully")
        phase = "verify_output"
        seal = verify_output(work)
        state.update(status="complete", exit_code=0, accepted_steps=seal["accepted_steps"],
                     initial_root_ce=seal["initial_root_ce"], retained_root_ce=seal["retained_root_ce"],
                     candidate_seal_sha256=digest((work / "result/CANDIDATE_SEAL.json").read_bytes()))
    except BaseException as error:
        state.update(status="failed", exit_code=1, failed_phase=phase, error_type=type(error).__name__,
                     error=str(error), partial_files_retained=True)
        (work / "evidence/FAILED_RUN.json").write_text(json.dumps({"phase": phase, "type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "partial_files_retained": True,
            "new_evaluation_data_read": False}, indent=2) + "\n")
    checkpoint(work, state, started)
    print(json.dumps({"seed": CONFIG["seed"], "status": state["status"], "artifact": state["artifact"]}), flush=True)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
