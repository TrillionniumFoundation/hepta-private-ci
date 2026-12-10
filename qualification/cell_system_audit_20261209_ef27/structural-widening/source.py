"""Self-contained Hepta widening numerical research; no CI or adoption authority."""

import argparse
import base64
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import time
import traceback


PAYLOAD_SHA256 = "5594f4f25ba31d7bcabe6fb66d9556c792836839886a3ba03470b4fc859ef437"
PAYLOAD_B85 = (
    'ABzY8000000t38#S$C>jv+jR+Z?n%{iekbZV_(>dZHx-Y%^89UC|y+S_Bj9jRMnglut`?d`+ncPSYss-VK!AyJ=M(OfBsr~{%Zf%'
    'fBny2jpm1{Rj2A`_@7tz|I~;787%S7)?&Y^l>hp#ztl^^-^H(SFrPV-wsu;!n~of>B-#3Wmp|)eS^jKR%+GP9yLy-Bk|xjfhP;>z'
    '<+&%lzFrpce5J^-ev<nyOF6pK<i0nO7g8Yi14n*MLOBY4(LMSVS(f!d-HA5v%rNRs!%xeKlF#Edc`fwniEbr{o&?FFvK_4)XZ7+H'
    'Z009(^RXRVox*79Tn3w#XHK2ds4?`-_PA(Hm+pMil;<0FGnCBD{OWGa>1N}oYENFg$d!KEm1FN%>Am=JIZ);JvR7L*dD(W4mRB3k'
    'wpz14Z8}q3*_!&v!Evh1<wRSJs*e5<&-LZnE)5Sb&w<=ee0lx?_pPidX3$cb!(dz}9?iD4FPH1}da|&0Fm8XeiVw-8yje|t?UKbT'
    'S$V&L)ua-<EOhr}@_I;K-Zmrp{OvOds!_c*Gxg%hDs^3}dGPH(_N{t@uS@B8RIl4aEk%3vJ@k8yW0jVPX{gRz|2W#6kJyr4;hIwq'
    ')_o{PpZI?j{(aJ(%<FHohfxs2xD~k~b!D>-bNL)q`qB~RB*8p<t9_o@?Q^^w!Ms<Kvh(8AHY2YPz38f&=mS4lsJ>U5%nDnOjfo`7'
    'NsrID>x>q*w_51?(WDZ;th%48RUg)2=e<mRg)99KjBvgSBZBquCbjFb-71)xa#-lg%iO^6%WFH(uBP6)%q7Q>=an^%i{>+bnbUKe'
    'U38SgAn5%H{7OFv)zEieOM!1Swnw=XY}8KREkb{{D+Nv${=L5YVQ&NL7KU-T<h#~-do%~Bd{^f6i5yiTxOYwLCp>Q}TkX2qcKx|N'
    'c1Vu<m$^K@=&~6^@OuyC1Li!6SNc1w%>?G9?MHg`I9fQ#DEQpq`fX)@+31c;W6b4=em55Shi~I&^@e|V?FSpV0dv^-v0C!IzU6OB'
    '!*}QJeqvcLpHTcA=jeN?6>R6Q2Jt(7CkW^7v0Db&=<aFXE9ywWy|46N%*vuI(;CWk_+fH|zx!}a1!W)hJdxuC$i>SC=*0-vRxb=A'
    'Q-1}WX>}|K^dQjoR$D3I+RP+(Z|d?D<$p384rX5UGH5g<W8y~3&d15VM#sL?x~$s1)DM)4c~MSgdwv{DXXnABd>T&Yg~22weXQ>*'
    'Z?k%;_qbPn@(J^nH~yw;!CoE1Ae#D{a-Zf5e}nIJLeC2QW7P3?3%F*{@b~>4`(Ak$9U?<qA05k`Fa}jPc8~rpqID#_aVtCD``n<M'
    'M7weabm|zm>RS)iqYL{!CcUse1Cj-6b*c0!2f(d{{3?CG|F&%Q25Pglo$Ce1(v<_ON5KaCg0aR<w-M|>w2zBTbbJN*i>|)A*a(?~'
    '@%K?~VXv<K2F7vh8lb}){M$C^MZF3Dp=>4vkg*Ej>5kzH$o*n;k}Ind%BEbd0JeU%)d8#@%9npI=eiu?cqbhLbpPB192%$%^#u61'
    '?6uv(vQxW`yf?sy?hzmxu+mS=(jc+)^Q9lwE~YWO_Dl2g;JQ7o^j2bC)${zK$ar74#|Ez1nqElqr58VZD;yqez)L$&LOW<3>`P6@'
    'u}%Z6Xm9=T?1FNko^Rx$RJ&Lb;56W<6)dlPz_q2(jqT1LnM;GC-EN&sqq{Z(e{UM%cl9{fz`Z6)u+YzbAMt#%+zf)*b$%Ug22$4_'
    'G`3|^pO@yFL3t2#w}W7C9ZFrduhm?;tzG!onap{EjoN4?>PX*iR=RpfR_o7IFh79)dWqgTB>FFR<ps`av5Z!L%}&&lD>-||Wdrp`'
    'ZEp~ZQEuZPZbW|hmyqFY(vO@8?oHykn~^@=u7b|yWmSpEo=wW$i~jDzy^YqsH!hxI%Rj#k>Zh~ODXvzMYcJcdsRrOvr?59Vt@BcE'
    'ZR^|NdL?c5i?E;=?V<}d%QH7E%e=Usy=gHvCS|xE*v;+0kw0I+HhYF_y|h68U*)I`vZE^~<H8=OjSjOV-D$8Z{{s2j`J4EcADWFI'
    'QrD3Sn7QwE5MRR0t^v9OvfU#Y-X@iCukN3%de~hrro}g-bNCzucC_%e%0fFU>qhz1Z=Gq}YI6+ZRd8=%%*w?Ac`=Q{cA>Yz^~Ajx'
    '(l!>?*0)V%T$Ew{%1Ld0tX7x8c`fFZOe&jXG2dNkjq$YDH6*m_-KcvlM&nB(@S+{qf_3QatN?H##Zj-{2>e|`%nM}rP*X>Xo(KEj'
    'fZhE}QdxL)N3bu6F7IFTrTYT==j{C5YlwO+zR&GU)w!165hDwrBT=3YfGruzrZfgS+X2oqmv<wLJ~yQfu7BN$ZT%G6w&aJF-i%h;'
    'LHw?ruVDWU^NCyO%?7yVMX)(Nqx0dyY{WJ6tX?OI$CtBh8=7lYqi8uB#IU|wt2B<5c-_P;^531M=QsNBJYyUY52&c#Uaoi!a3Qb-'
    'FLA~6ii9t_#I5ufSF{&^EtVYB!%BY=3H%{@VuAg@IrhCi0K;CkF7J#-OhU3J{RHG}@-DxA{=)CmXRk?t@dDlc9Fbm~okSla-=Vel'
    'Y7NlEW3m#w!F$=h=q<3PW8?_Lo4gv$8}W^;nG&0IkjKwyuvzpGcR7CU;=n}ix(oLfaHU>}co6UjzpuMTu(Lt9K)ko$dayASkogMQ'
    '3&7@2(B*DS&rxAq9%6!5o6QY>Z<SOBZD^&psL8u_UFeqD20i2JR`)ieNE)selUfDk`Lr7-*U#Ywes)&A0>8hb9SRPwYk#Y5;>Zf4'
    'W97I#TE9ro;_eRhi{=oTz`b9sa1V9~>=^3k{ol}bM9yo8aOSjYp7|QLfkVDVxPHK^P@XIa9yeMo+<L9@KCJ>*lU(9bR>gohoKl<s'
    'n?{(%Fd^_^;`wLvt{uWpCLhQvD-*DlTafiC@uB%ko%m(s>BzIy_7Ze`cC<?$_&;zb2{`{GqVFQ#j6nvidK38&$P#cnP`YvezgEBw'
    'SDJ8NhtDYq6Xa3c7w~G)`*ezWr@l`Sf6w8&wm<b7&HcbTUHgsdelR&*`i<d|WEba$Sl2<EDqQ$It!T73#PwR^T|0F9O@E291(;$@'
    'riZREd86y#yED08>4UvE4m@1*U*R6WAX>ae(P9(E{T;*4a*22at`+ALX!B#IvI!20*U;I)UdxSe7q1aVw#RuX3|=>|G1r_;Qqd;i'
    'TupaU>&*Na;GOV$f{y#LntfK8y;yCE8FsXm>y>wiG)<}Wq%QotO|iqiyUu3UUGO>^t^@pD5{3t5CB+%I&hqw=?VrJqQ3`6?iQzj5'
    'e#gq)d(kTI-Y3qvZ$tunoJIXm5kFg=z--X%N$p&YJaq*wi|w70^@MbEo6NV&hWK`9l$wfGRL%_7=oyYSfiX{uHF*Bb-{&6v-7`w9'
    '4BO001Y-@~b+<wKi#`?n&hHV83oQ+=htKJMl8snzshuc%H{u3ii)SnL_MQ2P^STK#*ah8agMV|(>?qjJ-RD@Y05?P~Uw1F%=+j)('
    'ea(={fUA=x^6VSjj3+YbR;TZI@itntG+0Z<M?fde&+G;BnVC-wc)XP($-{eEFh*<pPC6Q@jW8*1{A0WZ8&_p(xi#0T;<>PBYlZn_'
    'sQ~wD^gB-cJ~P*_$B}7#xV^TsU)6JVf%v}%zB<ead}HwS!}NF5&&;<U0H#-&4d7UBCKcdB3&EYir=Nm8gB`520TV8jIm}<g0W5t$'
    'pOrr)yf^qB5#Wi;{5gyPRIhz6i#-5Gbxlc0=HQ3Vio+rJd_fX}zo2#ylep}hU8_@z=F?2p&3Y=Qjs-dZ{$;YLyJe8CGU-VDPL4Hx'
    '4=t7XU9ZtR812^HZo6(T{d+kfok33UAioaEZ#lKg^_tg(-`{n3UNg1lj#;-AvpGob<8`;rb=M5v?aFzKd_ymT49iSD5hp+EC0tvS'
    'ZNu9uI9|FAcqRCmz$quMo7Jj$NP_Biq%XJNce*d+U)#WI-uxBX(p40Jjdhb%?~p9OpBJ2$_zhy0pTtwduFyA`&-~fz_<&kLh(1lP'
    ';Rk?c;9nw-3jOY{!0V#F1M3TZgk7q+b7|&OdcZN~t9KZ?1v1e98QG_L19FaXrM5r(xzv&Y>)xG&d}YqPa4b<zy$qaT9rY*|Q#pZO'
    'l#AD(jN*OZ<D%6WJ7dWt{e}C3o$f6`UUjwIg)tpGwEcwT{bUQeuIMFazi1&ZIB$^;1id$BRVUvK^$9Tf742}CyiUPha~TWF^&*p_'
    '3heW%8N>?7l4O3aCz(8%*Gvw3o!Br+hr-+_?B>4m3g1_H`bVKx;(rgt-@8h0aw5D$d{41ew^M92{kL;ZTH2QM0X(J_7*|!u5OQ&6'
    'OtOaYDLa~I%C_Ge#AMU7`@c71k}a~i-a&1T9nyJNGtkv2)nD%Cq&V3G-=o=DuNuWJx1kxXOY?KTJ-_t9hQL4XD}2YX+++MREMEb}'
    't<cwDaUu=uVWnGS_gMLG{fzJr_G(IT5Wn}!-$p0Llv)K7o*mBDfDg=<5ubBkAcva{*sJBL2fl;h9U3&J;G=-HW0S_P^sS!+4dAVU'
    'lXCsSSe^bJpnnJ7Azp>NM#L5KvU_2Ag0UVe{D_yGt+VWOUGSe{@bQjTUhaVs3!71yw+(rBd4G&WwKnuUuebr(-Y!_Y%m=)QO!S{f'
    'pDD%_M19~O$VseU7$@ZZ+B~)Oy5#KVTG22h2jwv8O|pGiO^Xujl}s|8`d^%%tQISG6jT9I%un>AJoaqR>9)JlljCY4hc8|N0#Z)k'
    'Gno6<)a5nc`5~33wxbM3z4mtND5E;+9dOQ9i^uE=jvZ*5rO~}$Y^5H!u?hNafo;Hj2HOVs%GPy>>xa()-w@-Hz!6m!eviqo^S~+a'
    'x_gSR>Md_X<B?#T92fQXn0&yySim^$p<K^=`E@ZE8Q_CE6z4^qv4Si4aol%On|<PdN9)a*Y*l4~n3{6diE>2VR<HHmXXGo^-)D?R'
    '6CQz1f!!iMxCb@@^waI(_h+r#-<$mJGzW|w$ljRoK<%<zFB-*~A+=x+-CpW%x785#RKY!+c*0MN4X{V@`>YGtli5eqzZL1<R^UnK'
    '_nVF`0dHuxmcWlA{2%beg>`%JUvza}uSwu@OOu4_Cm+vhVk^sSTu<d@3a+K#7`st~d_mw#CdY)mQ8cHR_BJscX8`>B#)iyaJ}c(u'
    'yNJWGd#oztw{UJk`Wp@bYd?H7)mMzY1hzwdr|{`L7xuk&BpW(;1$kwApUNr5J%L}84U)yUXFHnYIAYvj;|64F(9f}6=9OOMq_&na'
    '`B>HH+(%!r*9QL6{>8Wt!v&ZN%6&ojJv@f(Zz9Xzy!Kf<(xjLm#j?ZRhR63ek)whWs#?Bl0haY&!MB*9%|crhc=HnY7DxD-0lr0_'
    '`>}@&_^}{A%=en>!@@#W(7!+*{8xanDEuGSXuOLfuziR5p6M0Etn}6nbY#PDuI9dw-=&%c_~DZVJhOpg41&cgJaZ?;i7{*uTgA91'
    'afGn@3;7)GFZ~^S?KqA$QB*c!cV1%t55)#j|8Dy}C0%jfr+wTD5#vUiOmUaRwQyA_Ho$a(VUpkz_-|$H2oql30OopYu=7#hap3>('
    '6S25aD5#wiatuXnBL39gkdOEjpIa=$7m=^<I-kjEwqNO$*sHzO!_%QZDZce5g~Nz`E>za_!l6Hn@iXV6*wyg9gXuuV|A&q0HTOG='
    'qeePyl!jMp0?%yB`RB7DUB4MP>uUVQ>;`_`EDh+ou{@e&zmwds7&maTUzh_)IkPRfu8sb7RDVUE{>Bdh-=!SY?KFlt{{&pC58-c1'
    'kk<~#@=NN+gU-pXFR%1@#?K|-=W!fc7ze!1w~+n{{}*I4Oe(fB1{t&_4esxraIagRBebdMe$By-oZOK<_C^bJJ4$16JoktBCw&Nb'
    '4cFk$!7@x1hv;QeiASr-@nunsUseg=(qUV#&1k+jKQRyVy9Sjq;MMH9<9Wb&fH8;<IciTR|7Bg?!EU2&j@0IPy_Ec|IdS27^qbCW'
    'D`;KpKq>X$J`9H^ic9%C?|6Xm179$Az`sFuOK9goHZAzO4s&~rR-Uv!?M4aX8gNf{)q7z!AGmB4u;3lWI>a~w{Cq|~Hsue1E0j+K'
    'TOne$6;p!G5=meo>9%3I3`=Vg#+w8tsvXslKQC?;2T7C^J7cL)nXiU*W}{2+y`xRGR9C~59(tGB-jbHUR|ZZ#??y6mHx~J`cSLzo'
    '+qMFBvp%i=@;tQ*_Y5g^6}(#D=al@oywCC_=%ZA37$@=f^9JBS$M+WGiv-7VBRGIrh3|&D-j&6j0rR*lrTIPX3sR1V=YqmbWP?9t'
    'Q?3s7z4$(D`F)Z9<!eBCFED$w@OCet-wFCrv=$+*S4FK41a`x`#M-d9(P(i*zw5YKES(p?QsRP`6NT^dn7+{jz5+Z;?Er6;BBigL'
    'ec=CgzjFwI(@U7IUALESz2e!oJHyy&E6JMs0H7nF3%Y#3IBAl*w^u#b`%1~YyhZfgw@Q)8<LVRU5k)I~g?WWf%Bxln*WEJgU)(pd'
    'blP2avzYOA#DB!wAn=pLKAO}5tJE#cjV|yv%+D?c;2$nfA6fiWKLP%YdENpzR<9b4Rtaz>)Jb7G50+F!ehavaW2Uv__tHnm1$V2}'
    'tMlS1Xn(*Bt%l<r`CMc}<|V)`%$GGVw;<xO@Nb&RjaJ$!1Jr+=%YERx_61|WYxGBXd~|-R4=k^a9BjWMT!FotaGsnXS4A93_aE#<'
    'V4+P301}vNtbm^5I%IpWSuG@Q6qqr^n7m)$zm|63XFEx%(_Ohd0>7$wv~(>Y{fSo;JE`<v=BYo-@_Si49r-=x=tX>#YAhxu;L=gV'
    'q7VxJhtGh)#7}ZL;qcJwV=j?6%if$h)<luA+#%LI2)~ZUlwOmj+?Q;@X9Z^=8QD-Q@&tUEW3-TmG-f|jQ~3aXJDOBBAOrBX$p*Ng'
    ';5NujfV%|y&kk{#Se=Gj@W-OhUzD%q`IPY33z64Qo)+u|eg}BqFUAKe?-*;{CK2FBUwn6dpLYd(c*nRb=8iEZz&SS0cVG;QV^kVv'
    'd%eVRJb3}G?1;F&+6JDV{vGep0$*YE_PJWjj$X|>?fN2L<_E7B1Bw7^4CE*r$Ewa;I>&as0mkwjxk``x2C=8YCYh2!W3uWMmP<?k'
    '{{iPK^#XhbJXZ!fXM!DB9X!lI5?4jN_D;^rLOWzO5^Sk{23<UW{L0a2HF96T4kday8KDnG{B0Y)AP*9?0ukyG)gj1nQoz_>#k^E;'
    '4KU7alg@Zm*xNPO;!5zsx%A|h@63ONM_A*~T;txv;73Ps)FIz3>aW>8$kXjHI&xlzSb_Fh%maR3;h5<63Sb-fiUPOD55rm?u$`z='
    'FlOMLfEnDzB5p0_psU<x!~Cq6x4;$RgTFwp-Gp!%ZLoKAM|=&Po!~BlQ|7r#u!&I4Hk`XqJm2@?Bl!b7HWoO&HQR5nQ9kHhP~HL0'
    '#rlj6en;4$=rEtcn&jjAHs}<_6jF|fI@Q`!o(u6i<wJ}+R3oZa!nzz;PRb-d!iR{YHR$n~{1EXO%5+6~=}Se|mi9*;H{1(5e{(I5'
    '&5~?lK5OyvCTg*mf1c(jLqo)pr^T7!p9@y0>KGuO^Wf|nrGvc$9<ppV!}X*#z~Akl;1GW@3X#?lap=^y6txc`UlJT%kKh+jJ`4RH'
    '@*~2Y!|pL@2%Zbq@0h<YX|XA}1rbN2c?rFOe=yf~5QtcQl@=^s4SpKN-+{lV&F)xhje8=t-7gJsJ_obZb<MU9_6vN=-pfJm2Urs|'
    'BE4Mb2IZ|dPo!8P=Vz70=K!v+rMWGvv6<^<Tw}F8Jc3QV0!CqMW;AW0EHry!4>3NuY!5Nl__`sxgS=}|btbj?to1RYc~M;!a4pKK'
    'NeR`Rv~horq6Q4tE{<ZbksyPBfnYB~;Zq%xG|sCp{Y%XRE<2y0emBjFC3Su9CX0Zdz8e`~j5e3*ZN`q>!FnHzpYD-IRYblTc(7-+'
    'TWh^h9B^5PQduZ&<C)L$_E}CQ0sbj%seW!!(|8{8wA9c0dC=M{E-d~!UbTx(z1Ha#6-{lvyN7uLZ2{9!;C&j}`F`YlT$XF?Qfrhg'
    'y^8UH`j+Br^clt$@$YIA_*N18ju*J+2r#6$q<k*$x|$(%;NDesAMoiX3BTqP8><PwPm+$sSgi<ycx*_oZC+N&j`8IXKKIn-j_!vt'
    '1{@K1p30xgxxlBikt^+l<v3pq`4zA}2Hh37yJ%OarV==2&bH^{@1zSF_#G^#<t5PyeVvsZzM$WW+={q5$&8wE8G8N&?nU*1+6d>='
    '@B{gEd+ar^9>RAm!fo(})A}lso57{*kPlLUF>_l9oZpozm@g*zj%2G{1^M1DjH*NRN+6$%H;e(}c+6{rV*^~P*AD&C9P_}wP5kYQ'
    'xz*Zrr=I!${CD(OgAn5@_#9SW#o_}L7sc8GzHX$OEN^_y+f~Fl`ds9e(f4ajN6DyHO9Vf|SQ6U%-2Br0=&j(Mo{4&v@+I6Kj5BfU'
    '<o@M~`<8vU-;r{HVr<}V(Px%4f&IRwd3Ma_;rd}M5w9n!lO6Lq2hxiMj1$+VM7)FYk+f#SVP9ibp9J<2_kA_mQ=FRY2LD}fRnjr;'
    'yS-;Q`}xZ*U9SqsqwtS=U&&|6AJGSDYDMHWW?OSD?&tQ6;R*P*uXeDmEB5CwUckDV*=`+pjsScCuj-ONA$;~l5BvsYk31UZ1YEM$'
    'nt~p||0~$1x1LP$IubRpUgNl;m^{|fg6uD@KJ!m_EMB+5Wby`nS?NG>$M+dA8t|F;E@E?h0dD=0kS)mPZ=0-Mw-1zl*;1~{wsxY}'
    'V{Sbv>Z;CpI<KRJy%c&~S=Gp1ZkLz2{t+W59ZMK5@O>L~`8AC8iw@RyZjbSi$HU6pz6rg3#6`}LSsibAA~BhtoHN}3uG&vFG!G$r'
    'u&-*TdPMGzw#_t{KedbAS!|{Y{&w6C<JU&)e7++O63-DaydYc{kz0uz5%XX+bIR+9gEh$mU&nOq3R&GV%;lWCP;KycHOx6)<RCBV'
    'ezLrQ;;+!BSabn%J;1kK1iWZR`<jcz(f+RbphK$2EoU(v$6<C-)B>b&!VYjv;8*CI>RWe2wPZ&8LON7)DPMtOr<gYIMtnZ`K3Eer'
    '!FcJG<d5pKU!xb#{jBb&t}KdQgTSI%8RUXkPYQOqljDzl@KJYE=M(leq9zn&1NVYzTG4me#XIDe(eASpCgpd38(l@6NWT6oU*n24'
    'o9zwC_iKW-<b~?8gf8du_wuLb%4Vfc`v|y2F+p5ESvPO|Lgby571Mu=17iG|)wTts0~N$s#5`RUb^QW6>&fDBe98HW45Rqk<ND${'
    '>OIoaMCdo=kO((e{9yGOGv5XA4EgXVUU^{zoZd??MyQweaLwjL?<9nMv|m`4UW!*t{|V#gUQD`=@jx+m@_PX5)zv5IlgM!jzZ~Z^'
    '*K2^$Wx29=g|(~_Zu2#P`2uzXm5RA4urmxVz`MOZ!%DdSVo|@r2eL<uztxl67*_%Mbjp_e0Q8ZFuZ6Hi+&=&v0zKH%S`iQ7-xdCi'
    'h<k&*z0@`sKQbpQm%?}x`K7_;GsGAf`6yi1i8q2wF}Zn7OseUi8iU~;bBQc|sc(Zs*p!8HctQMSF*5Mq9Qb?*>(9rGdl}RL-(~NG'
    'VpbUQ;Xax0{b)bi;FH1rVQd}sEX~b;Pp8)c(npjBy%*3~ft42ET8+UssC39T@Kg))2B;fC&x9XFG4Rg_d3HYtdsk6cPV?PGVX%q&'
    '(XL`p9AQU(yTBm0WE6NV^FMjrKH8i~IbJQC<H#F0U}p|h;<QxnqBaK3Leef)pzZCqkumUU!1c8)#Wm5dn^YxON7oxoz=Ov1p_t)|'
    'cd1@frWcIEfh`3;;UF-bY<}nc7Wd7>A{%7Zn`%RKsGbe{3(O~5p(bL#WV`VBL6UN>i>aG{y;?GtaK0@bpT^H|PaorV$UExc672kp'
    'omFUk9Qwr%iTPQN`~hr#(Q2PP-~l`GjiUN1@<p{VKi$of>30Y1Qtit50s1_9@Z%Bh$J+_kAeR8^#?GP*_OY$y>a_Db2-k9Ph*w<R'
    'yjp<gMHV<;qqd(LEWVM(x<&mF#@puJPW~K$yubM39Lb^k3-n~|Z&V}jDp&s~Z=&6<n#D;TV`Q~7Hiv7}=J{zDqnFwa!A}-t&{v8p'
    'dR&&1-jwC%v6i?z7hHg?&rRHL0k?0fw626fVDp5ocCe0qjOVGQa$K<~Cyn!5NOSUySgdleoiMqi{Ua_1{AU5azO_ok-w?w9&mv~u'
    'xjjJ4LR)}!p^M46(x3R4>jYk_@pZ$RapDjG=H+&jk0kuzb`N7g(Gj^v`Bm7lG~bE&LEjo<p8o_sCDsGIIV138UIg#cYk)b!h~lzd'
    'Da#k}SgcpufZkkIW32hM^YS8W1Ll)}E3!N<aFQncO~hDc3B~NO4xi$@ye`W7<p7=~fIZP_QQN%)CfFK~y{yK{Nd(8l+N~1Izv)=I'
    'zXiPoT|@ho=Cj^ElVIXeZL=7YcXU=5%SyROF5WIUP{v=$r@{CF+7sLdaXw|ICvq8S`>0AB7v&o46#9_kOYvw2AH+Se{v|FS{hhgv'
    'yr?hsgX{v<5Ig;=sAtW6*6dXlJ@l<qc@Fju<?A(BqW$Z?kUhZpBsiyCg86jJ17N;%(F5K5@F-8RD0(ngpXRt2?h=aIiL-oVm}l;s'
    'l)esGE{I}qc%Dn-m($u=X3t2rJiv1J8Fe*GWQO&J`7zqbhTym&ClG=zho9wRW+&zw;<!<NjrJisBiFwy(pV10*D$vw&ce0vEZoV#'
    'HLmnVb<&yLLY1TT5w6(-CwRrbi8FW<Z^J#pxDz<w6}1h%<YYtq0y#-k4|Dm{^PpaKDyC#ottE1>&w82iyA?~+gZsPBP8_HP#>K^)'
    'f~X8@ggFw>Cy@gPD<Rl6gVp7wHSfQIq|%A7;5+~z<Mr<p!xTAVUQdH@AdEe*IMo+1N6M?QIGU5yjIx^Y{27S6UEnoUcm5ywa8$4J'
    '$<J9F&3DWh1b(y*qQyJb6M(-G;(oLGe!!G${A9~<?pWsp`?(9e#Tx4j(%MDfJc3J;t^eyk{<1CyJOf)SO3K@R{Iz!%l3e-gzy7kz'
    '^14u}tZYS+R%_+0vXJbz(h~kqkk+qnQc*72rPAAaT~wr3$*#ODm+R$f`C2NMrIl2Y{`!Ca@z+PQ+88t+&(eyziQ3LIx(S{sCA`<='
    '*a~bAkESyZl%f@o@0=|4BG_wxgEg;!DMhn`HFO`*!WdvZEMN@AEW5JWHsNQjf@g%_-p{@VG61%v?fPn4xh(W0Jg>E9vAEMiZEe3A'
    '!<bALe9!`~KX9#J%<2gOZL4-ZO4g+awiW$aUhmaz6^MuE#dukbo#Cby4BO-D2<sIZ>SdsJ{ZXS@9!T2OY-s*aYI%dH?~U4nk{Jv)'
    'Be0pHb~UMQ{Q~DR?n0NZaNk62Yh}#kft@=pjqV2Q;|cuHPgB&gz%{U5fOUQd-*K&at+O!3&RkLsfX9VC;qmM^56;KAN8de~A=ce~'
    'M347^IbLdsb*VZ1U>Psl)xFyOIO5t`fl|QuhG~F(hxJ&t-(bIHxaI-+>o9Iui{Z{HX@!2Bt(n<YeESq9ShqPZb$zNyf_*jv<znf$'
    '2g5F0djNR|VJvu#&V}!sIFG|U_7@;CeXj=VuN3WI=o=EP&&86?Yca=py%ytha2%sc?pk=J38qTa9GV!5xYP;@;B+86u_^hq?@Qo?'
    '@Z1aXh<WH2XuguX$9g~F#jRyDhczYH3%kb^TwizM8Q{eQ#tm|T^(KB9*1)wT?K<+{869|bD(mMf-zUb6FV(_e!q#ZGu@kigYg5uL'
    '$WNDbQGdl^Bg?ka!x|>FL;D4k|D%XwW?1!bE$UDK_}^xM&y!{}UTac?z56&)jG?Kyc$PSgYqVLsq8`E+BrS%uxH1{P<>O1Ew#EIk'
    'FDKF^*q;FQ`U3O1Sg<Zwr)cWF1Y;~LrMKMmH6P?R8aZ)ZMib;LR>|J09mcU?{5bB*+^|u0PYYP590$C=F3YoH9-vc0%mDX__O@qB'
    'tpmz7Ji~?W7tkJoyq(n6c+dA?1K)>xl+$(S>mXO9?iR;~wPLKs0(=Rh2E5G2`<E8RM@02{9nH0>G4mm~4ajmQFeZliG$z9RHsDli'
    'eBkx2C#y8{L8d`|d>B9ct4E*1P1Uj6t_*TS*hSAD$3?r1wQJh7=S8Sv$E7Y8P)^ytX7Vr(G^}6n`%)`_>o3f|z&tEqY6$y)I`717'
    'Ji`U+0`lQYT=oGI&3G=g2m?SLX}{FAOtrPRPp}toKka1V`SeN6Uv+Bxg^qQ*XPNNIs1<RHD$H+rit!vQtRv&@VqB;juqKH0k67H!'
    'Vvc=W=eBZ%=YTC3MtJU)^fFMku)l~2>GSGaT6>V`CgGjk#@Z6l#geuGS-#qmSp-?TEKxt;nYI`U$cr7AAdf{_`@ytYPWKgb6y+N0'
    '_{V;2rd4Bq31eL9Y<=u&<O~~m{Xu!EN`pF!1;ajpK9jC)7Y6F}nC0igZMGN8N4}D8$a8V9{(Gx4cm;VV++Z%9EBLseUBkQ_tzBab'
    '<CT4z#hF1~&U^b(b~IX7vO~Ns8ZZsM&u|y?6y-_6ePX&q^W#{Z#W_jeg`UJ{4@|?vF>hd95?FV%cUR2K+aQBWo^$B~SD(SYVIB4o'
    '?SkY2o*b?uvjO4+>;>>g;pd=@z|U-^TL)OXE9i%hSd;oN9ahH**Aiyu_PA%meCDtwB<qL)FjkNk*ryMYF^+@WKA+tc$S`78KF68M'
    '@9ml09Tq@#;rrUQ9*`Y6ER2}VU6Nt{<s$3LP~PX{<pyW?9$&?nZ|n>_8?nmvmRH2v1=e;mTX!_U_Tm3l8*qYSIX^Qf_TognAdIfW'
    '$B^SS*dM}0>;^l5_6Y4rxi<~8aGvgm0{RG;(Lvh=JS80;j9XG@&A3fLY&>CagKVzDJ@%kLnS=cnHV0%@K_3fs7;WYrbsBI2b=OC%'
    'B;4hgit_)Je@|n>G1FR<oez{ZxZcL|`PG=@lkX>s?OeFc4Ya~s_rbo7h0cXs)^WWGz!5;tTM1$Tt`U45TZ{w2XRzOO`4hMT<52J%'
    'yeHGS9Pa2Q?JKT5azgQJOX|{I;Ijc&n;%-Yt8H7e$xIpb!#L{ChNFH^g#8#6ZNf{kt2jpVkN168Ph2CEn}rVc6Zb~Kx~<gK!*_~U'
    'cUVDuv;yEI<2bO|3dXq-^HMxnAXiJiUvumq0CR!yZ7t+*r7_);_8z_qYmfVac`ID!!fLvwbw_OBYna*WQw(D)0tYQS3yz&ReUDZ~'
    '?MQekq5T>H7am?mf+v^!1I`IKILZUVAFzJ{bC_KP%qsU#z5&yD%(i%4=|$jz9~WGYCCIZyI`6`LmrOnlwD($IGQB~rL2?Oe1M7h}'
    'f6nYGU<Y7<To3YCS_BRX`vGeLGPwnR#7BRF;cDx;xS(C}_wXFVrz_$f;3#rUm_ODDXaSA^KeHqg)|6xlc+VO5(-3(=f$h!dNiQ10'
    'j0^4s$mC^p%TEsCd@%4?w4a=hgFdyo(@DxhVGO!LHW)eZY7CewX~h4n0BmvUBgiM@Le_;a#kB}mKV-^JmQ0Wn&@;q}ChTG7!<~gB'
    '6UdnwFjsf(DgC*=3~~L(#hM0KRiqfJKI1wLT$1}H3j=)zIed1nSqpt?u<K;g0nah6UPAkU`=fzem>^?ktef!rPCT;6)&Tb`b$5O4'
    '$C!qT+!*w{yEnmK1Ki&%q*h3}jOQH4_kb~h&0GR!x1<)of7iDSEk>UWWMaHRU6aZ^%g}H<9&%~;ALR#ruU`9`=85CR2yE>b*6*-{'
    'xv6;eF#ucyKXSqHcm<So!Mo75(Rzjhrn|_e!LER=!v20lIjq_s77DCFU&0DC^nH+f?S;G&PXaqI4~Kw(CSjRXVpuwb>t}dwN<7m$'
    '_2!{=#}_~!b^kzn)EOdHTusDY)L~o`W}}aQuOW;r&&m0`tC#*}kPKn}CLp7r|2@z}<ojqd0L#q)#(ZUZc5B~Yj_0M0zPaG$w4Qh$'
    ';%zJ*$JPUQEbwpUlbK+v>Osw!gDtitr)PJ7;{zrPE-4pFY?ya{QgoLc&{yyY8J=hf${t`T=$&@3JLAKkQ9Y~m!U1#(<kEzF8t3B-'
    'u-+zp5AI3V_QBV-Jvm%CF+9K8<9;#8Ag(#dvaS@D#D%J#z0J6YF=xb1vorYYc_-nMfKD-efq4T)`3d3(j1%?_IVafxSa;%Vh?TwZ'
    '_FS7?ly@7(Gu5iNM;FFd7|)0Oxni#*^tCCD<<)ALeJ9*3qK^S`6XJDfKL%6vlp7!5XDg|Le$BCtvO_vd{x|vZx(POB87=E4)HB2-'
    '!AF?Q<$eOLG01$p<b06)dE8T@RWwmY2oJh|s~{^RXUm9VX3=afec&R<WwtyvF!|7i+LZZXDd$GJj<sx9D~>!3o_SgtGzRbqeZ*W3'
    '#tSkuJ93+R!vXD!lKO;w?nmZ*vVM-&Gh1s4`Sj7Q*{Hv?Pt*g5bPxHj<uRWU>;qtoCZVq_I04wOJAMN`jYM1*agFQ@`dgU{0k?s*'
    '2R;IO>>h2DO&B|1e!{s{kNh*Vx#))?7j0v$8SWYO0vgK5`I-Hc**?HC%#!9J&w+dS#Ct9^>@jm7{0x|G=J&Esu?rYmyG1@0=Qo6H'
    'u)mq?<2rcCbp?BD0xu`o2HB!@$2bt^B=<w<d<5D&wK*JXEVco-0X_}#OxU9lkGqKR5bq@Y!gZy6K-@T@4b1%HZh`YQuxlSz^0$E-'
    'Q7i`iVC2I3DXDLT{->A&euL_Oo?n-3v9=gbD;90OW?=tHXfJWU!Pe5=Qk*Cl`eZ+l>!RO6m<cut_6&WTDaD1@Ty8O}7GjMf<2_m#'
    '@D6>{HRxz)(tew`*4(a>{kx`q{5Xy%HmWI`g{JtcwuXJCWP!11ysQIu*mL5(M0_0lqYvQ&PAARgaa`Eqo+ikH!C$?Q{-aETFTbqD'
    '<R`*2F_r>+;NTMnAlvC5us;;?N8DGyV`t(I->2ZGq8|s(7X0}N*KH_Xa3MJ>uo#A11RewHIK;RJ_;DKg>MRCmxX6n(fQ7hj5#bPw'
    '2V;M5&lBUQz=yw%1G-DJ-C$>yoo&MM1vMS*ripQ0?hEC3I&x3)*@2h$!OuQryqn1ve5ZglIf!TAE5kmKjtL(kAM=s;bI@*WE%GDe'
    'BYn?6EFX)$c|D8zB&Kmb)IW?h9C$o6J6nSIT>@W;`TaMs54IOKekaMolFgCDhdY?Z_5<cmq%mQE*Qw20AfE;K?~`8)a?-{aC)o}3'
    'kx=K4wlpMr3eU-N(H_Ri5QA;0C6QkM`pA4$<wAV@*56=p%xm=kSQ{ede2|P35!YF~2L0-g`?}#E^;^Nm&c%SRjuQC>;8TIc9MQgH'
    'x{I~Cg*=afpIarhoz<I(v1Df=%Dsuf<Irfk1Khjl6Jsi{7U<(5FDM|6Ay34;Mt_Ofuyk!%ZQ9LqSgggCW~5*BASeIz%*UcV;x>l)'
    'FdFV1`YM3Mutq2cOrC)E+OXb3x<A*i>m2ze?jhjLybb&)fIY3oC(dQBLKaq<0`>=S2<_>BxKf_;Wb$4(4H`}4QCJ^9@|(YocrNfR'
    'SdYU)TyR=F4JOQACazYEdRoRQFE9trm%9|>CwxV}mB$!t=KHfaPCA~lGtKeG95=)LIG|q&zGyxUNU=UKHq>_$ZDfby@W@RtKY_Uu'
    '!LiUzNGACx*oO(@BUo?lqRbaCMy}GCGu*E;_=@Z~<j*k72<$+qpv^}dL;0YXMV&ATWE*`KZBN%To9~;C{y64Tu1kHm!QO(v(*=f2'
    'vEL{9y1?OK48mWB`Rnq=1mBMR{bRid6c6oz%KW%%niFa(9_eLgAnY)+v4$IiT_B$s?9YaCbBsI3OovaoH5@R`2KIA~IzVgmJlE7`'
    'u`Zm0WAYfyjB|Cd*DQXq#MlPL{`35u<uRIFZ8AGIjbgVoE+~@^9)kf}*M)UWW35>ZrUpEa@iOpTL62G_A13&j^Af{`ex1iCotWb?'
    'tP%G|Z)_9g4L*vfQ(Q0em`-tGf#VpzW3fQeSKRLc$`NA9nC%N&-xApzm-<Mi_V6RNGrTNNo``W*j7^`gpDgp&Fo&k0O^o?{D8>Z*'
    'tgg-c!AA?$XEuDFZO6$X9HK20*b?O8N&C5hI)gGz{;`ZPA`>`0$rJ3qC7l>|2xPh@r$2j)kAQzoc$wK!^keVyjz!Q%88C+YXBac`'
    '#sP6eSjT{PYtF{PdH`2w73Puy^8Vldo#mY6S2>?@UKH)O@_JRVY)M)z3R3B{XxWv5qLi1VV#QvSq*bX>DlV;pQZ6VZ#V!}*b)~X;'
    'T`BTnEy<X2j<MgV9r^#c*+=0`+Ie+~9JSu%G^Xi|ysEcgCYy)V!R<!VS1*<r{bQlET!>H_OkkP3s-uQ{DKtzK&gou%E7e;U_p24{'
    '5JXFw(Y-!WkuC$31y}`FV#z~WNGHKfp->gu9(MdQ2j3!0%pd@kpQvw%Zz<5CrKF)7FG98`nmmQY%q_cbnm!OIy2DMFck&PlPgL*J'
    'Q|ndF3KXCV=K`3cE2i+wiCTfRud(pw(9OG+x1kSg!EwH!b4U?T-7xI4Kv5&A{N?)O_D;}Jf<dA}qO~!$CFt|k126}KgXyeL*t0Z$'
    'no_0li7+M3)n;b(mBWO~!{FG)_%aPJ{DQQtSe#La9@bp)PedpAx}@ci7g&$h-UGL^2%kA>khRffzYl}?rMv7`nar|OF@2{nm|$Ck'
    'rTA>Spb*QDQKL=dFgXXAg6G>E7!&+$aG~ep^)6pGl(P%F2VM&<X{QEmDLkVwU@}Sj$WlRuB-+j3=i~Hqk~vKgX#l)uIlCth6BiXq'
    'z5MPTkJmUb=9(hr2~<3j9Us#aux1F^FhBiT-K&iz{8RThezlSReJIu{gYlw*;ceF_QOO{VyD*v#%CNSyPpLdTUMCM5gNwM1=rHNr'
    'at)LWAkJL_okDXD6mmfKee!IdQXHM(8eJ_z(oP`PN3%`3FQt19E-lgt_*`OC6W654_pFPq0HxCmp60#1ZpLwC>DobYJx3YVlr)8G'
    'lxn{1104X!Ci&p<N$D5B3X$S8N<7tTh_SXV7V2_?<5oU3<|{6xQE@*`4>FJ|yPbKdj8IvvwnqAn<s6g(Y-Qmat~WSe(refUbWPUU'
    '^J{o2UryUoz&x{(D<{Ivw0zuJ8QoW;f$&@^)xdEN`8p8A(=pWXvCdNQ=e1R$5JtShbuY29UHaapDsX&{;TZa!C_O2ld-t(sY2D!('
    '%<UT8Z}ELBO#wIg!eqXA8r8WBw$Cn_X;=?VowPNjX<LeiG-H8n&q$AJujx9|-jB<Dp;xq5^V6EkEC0SbmsnVl$rn%*3B&P}4q^6('
    'Q#!!$qz^g=_a=%>rPyHN7eM_G|6qO*9?P~_dLb(Z$c5N|f?VyQ0(1FTQy8u@$moqoIp?W=;1}51R7H8oO{$-}%iKk$bh}8ei!?T+'
    'L>Miq?Uz7JSehO~KsS_@yK|_EU7}$?kqS5lDg(f9Ers~bdr_i|w43c!+2Lt=LC081ypxrrp=-GelpWbCO8fgPP1oUccDi>Kyp)KA'
    '>znEG#aMCeDOC>ijfMTx%*M7c)W@*LCVPx~T}=j!>Xl<eR({a}SFY4OkgV7Fb(`6v4x<cq_ClXhxueu%TiK$ls{y0apj%ibb?yhO'
    'Y{<UIL!i_?@FYx)t(mN-Db6GBm`{m!o%);Y-QQL5cX>2P^*L<=LKvmb4qP{AY#1gn80RTacpb;KO;eMsWQmu)<kG{G#$>4?6XbwO'
    'U=Bd#bC{H2hCyW$+J)Ua4N>RIeO~X&dGckRqf1)e<e1X=IKK;TjBe8|>9w45ocdDXxb#>^2(AV9y_%+G&6{$AE|qd%seo3`%_R`J'
    '+r?IMz{So-a62xXk5Nc5f3%seS(c{0DJP(`?E%*Vbsoc<`SKo2S%AER3*<!@N~M+~Gv^}<y*IKFB1}n<%W_lNBQW#X5ybnn1G=&7'
    'l^CoHYR=0((=}vRu*uSbU!|bS9?IhSiA}f3CNWH$u~IT}=|T56{{=gPX;*mubbB83S?cGopw_4@dPM|&hGEkMrh>uEyFaea#?}IN'
    '+b5e#E_%MCrGp_OaE04GmE3`Q4}2FpAOj9%B^WG~gJ}tzA1lS$V~M6HOJn@RN%4b~&|vAo5cyP|r+2Z$V4+hv)=jAn_bYBnbg~jX'
    '&fPZqEChQq55Xk{j(9c;tI#nORyxW<>=>3{Wu}-KChWN&K2eDi9&w;@w=T%?fQRqV7GVp03Ssi_J1^5pb-T;M9=-&8lk<5+aPbs#'
    'R+x&)*<4-*n$szc11%-5e``_hlj9>dpJOQ1kj}mteymw23OL>*!$*`k7#rS~)&h9}t%atD*TIkt#WVupYwGv#5`pZwx&0}wSvdjB'
    '1AIDo{t@hKfv}sUwzw~rjU$&TTW8pC!0{I-v`|zs%xWoI-<FJ<<nf+La)CoiDF<Zb54vB$^|%>VDYt*&P&^A?d4nltmWs*EZw~m0'
    '94mds-S^pCO`KztTSp9kZWgVtxM=FrKOWPi@6d7XE7*iRa5A(3g+(jf8!8FK@Mhj7fxTteb|XJosM{zpeondo-vPdz@G=*Wbrt;|'
    ';ky9FVA%3o*##Ruyb`A?F5%fNlrh&t876(x5?gwZ72Jy>_zq>nz108mm79`5c+S1Qc9|Q?wa|S-N=vvNxjo`0tZDulyq7T%u>w(='
    'M&o3qX)S#95n!;P0cUA}Kc)bW1O87bwruYJm(S*;Q2uU>42jzA6NZm5HIBTg#EyedcupE#kkebFM;Pv9$H;6dCltrDSy&5v)D2)2'
    '>@Su&b?JCQ`ph&&pkV1a4?maF@F<nA)lX?z_Fe3RA9EC?Ba|*>sq40nWlks`8w?qz_^ks!lg^Y{1m3vEy(T?Dt^_t{Fl}<51oQ{P'
    '%P<b3^l^mwUns0he6j2Ir`yyg!Z07m0=7)u=QtG)n-0=A3Z-N8Gqvtz<NYYCjGEssfxP4Yg~5SRGlqH~{G8OV1jog)C@S4G(((uJ'
    'b4ho>hM#5ROQ!Bqn3SbnF&%l1SvfwXW-vYn*W)#4S1`qzOQ&}3aV^FE4Pe<?lvQwFTKLF-X9x6ODLqX(TuRF($cG;aS=C!*xTa_k'
    'CVyZmI<*hzyAQA6zcn0b$bC52GYNbX-~?2%OTL=WBT?F7l+tn#<ndUlPqO;HDX>zcOjq$p%L#A{{D^ZrFKy{M4So1rX;QwFN^Qd4'
    'X*D@Zt7GX6YmvC5G&0I2#*WGq)8Zw@=yPCu_mYK2MRXBo#Ls_RQk0e`4ZJeU1GrWJ_7Cna{3<F*;Ie(kzZpJ*+yc&Cn4enonJj))'
    'rbc1;n^HB9C9vfz_GyYEM_O9G#>;b9>BT~yW1BMYiO2Wl7I~};QHHY8Cfd&c^x$faVQd`{TM#85a4qO1_`^(({H&bhq2xxSuBdeO'
    '>r$9p=?ps_!AoLtr4DQ#1%^r5K9{nA`(xQak*z_!2>hMLfxUc*Y+7oGa>b4iv=#3r25k(BFs5r?@P^<vjS4coA-{mq6T>x?RF($J'
    '$KzZKaB{mOylI^lSnfc_R9GBl!1affPIlK>>7;z~d0Iy8r*;_DwM(%<e4SSQTCgF(vV-;(?F{f5u-)`Jzs}9Lu<Qcwi76)JH~Er-'
    'Y`;@HfIUO|nsQWznXsRGTN3_tYs=zB$c0)(e61ql*9!5s4bOnR;?MTMwqYE613G?$IZb8-AI5qHc`D>&Emm&RDCO6RluM(m<;rUD'
    '3e&B;TJo}7Tu23bRhFc6VOe-9y{$^6MP)536?wf{ETp%BWH0UY;>}(z7RtIP7ch;oOTz!ViLC#OFSkecJk|T)Wtbv`D~>_s%kWr='
    '?&Am;ioREJbHt;AsXN%uT-j+FlOg-2di6AYN5|Jrt8t9!*MrL9mkbZcHc+~m{9%R%Cstx*#OR0hM42WXXOmpeH#PUS_=;s#JY7m9'
    'nqZ&2+<nLRw|bENjy_O<N^r*6`0SE@&0Rxd%m0o!1CUAduX`{r(2qHm|Ho*zS?tKAXM=u9u)jrfvaK*1Q6qh#^=uT-mjd1(6VF7O'
    'fwHoy^Y4b@_v%iqs|hRdKwVYi`+N06mXZZ7;IBI4h>bzsqHVD+E*}Gye8Biy%FYCQdDk#Mh9$o~D;;SRF1-mpt81h0pi-({q5Hp2'
    'x*+58!>Io3*`kDM7P0wk(=`Fx8e>V*$YFK>k0&ncRYh&pV9%Y%D6-ex8O67l?t`2#m_@ybjD8l{SBBGVk;{PZB9{bw?_Us0v;yTr'
    '`2EH2{h+wRm|c&TFay8ez0a6l_QrfHS^Cs@pVU~Inr!38wO4m9z?BPX{f%swko$f>^5wz!h;xYb?oGCAoSoF)$fZ+Z%uFs5O5Jt_'
    'Q7<=#?C4_=@EL3;jQ0o6DPTDe`b(?~kL-v`{Hvt^FPh<;NN)Qf9fw+H$CI46Ur#@yR~6bN#B<a&N9-@R2V=Ys?DMeD6SkZ^A4^;g'
    '^J(EH`BrhSWVva2{W^OU>e3h}YDj5o%x`8~;dUJ{7pr7@b++#Fw8rFS?(VWt%wY$XQQA=sKN7(H4Xi8XbEt%Cjy?R+_#~6<G(QaX'
    'WYKP3hSRyiO0IyTd9wK1?LKDm#N)>*$@E-L`6TXNvcU4ewjbg?_v&fPl*!~1Sul`)Pu1dZQ>3&!;u&BA`<v%PT&Iq=vE3G6Ht?;|'
    '_-~Kp_6P;$K62$tMFr$<xU;VXJks~2-G86r5o6?>lxIq9CVlT_zwwp0R92V95WtpT{Dd%uKPNku0nad5zJ-ou@Xx=q^U6owe)H!('
    'v-JWeFprUzDf-XvC5{BYYlo%474XHjaL-FWJ-T;t^7$r=fg*Q8{MU;Gu$>15uC)yQ{X08?{s@&yqm0eA+EkmJX96GknVt&0MSfhs'
    'yc@<s-zU`z|2rO0tmNm;Vv9bN{-RI&O!o9km+;xXbe96db9zE~RGdd%55#e6)vF%a{fnTpg!iDU+k||Ymg21_1|je!_pjaETat>n'
    'b0_c3Xzq1^zbhWtL#KyjR~<FN@~$3nh-M6Wjd3NMdqlRZt$IeI3fJ!)j8o1ZWxjVirz-gk`FpDMrjpJh=*pC@@(WZN^b8Zec#fk^'
    '3wXrIx3s;7?FI&$nI!JRj_+69cPzCAT!nR~cp&@xv$f}V0X_znDQZ+!rM0Nk-E&f#f=82SyxEbr3ST?%9O4=<j`&vh1)l<6(;#0H'
    '%cxE_SS9j(p*TA1GGBIDOzgV6HcG+|g`Y7_9%2c%&t7{gu92{;Ory_*@BEHs@D~<KB_F5yeD3KugwHLBvTXA46y$LI;O1|8%pJmf'
    '3HRTP?B{-%{d|vukN<eAL-MIbg(0yuGD@}B+7vwQ8*|<K;yR4Y8yKfDF%F_wVKo6Rl+GFWkn;}mqHfe=a48ovfAx!h$ln4VY`J_8'
    'z8YYy54>%3(=sFXx^Z#Dk;kgIk9q6wlYh@*JV93D1H5E>W2<q$7-z-$6!a<U4&gQGXU;xhEd$s9Dows%>jxXS?9IJ+88G7%EsBSm'
    'jb@USU#A?L<t3|Mf0z70dgZdY$$hV3ZiheqE*(37?@>zzp%X1Sq6EH9Yd^+#Qs9UEXRoraMtM$wH9ds+H(UmNS{-A!R66Y$H*4YW'
    'wg_MgFrI*MM&LS&3-HOhOZNl)O=I=xv1%WWcf);+p(WzAPd^j2M1J8n@}8G7@m+D0sJra*xxrY3twNm7&poT_f%&7X1FmEKz+Fw;'
    '9M{@=W=Esr1iUPK&Fue>><>O?+3`<+9WnR?H+VJ2H357AeU|};qMo*|^mEU>T~`r9Cyu=7`)Idnh(~~Dg=l`k<1}szoZ{Tm4kJ36'
    'Rj*cV?=dVRKUmfIbHf<+TtUBKi?)XC7ucV4|F+1v@fj4G2fG*De$KCNJ9qjpEbG^Ji_bS(bZkHWJB}ak>96z|y$&+B2HS`GNMl@+'
    '?a1f%$$n?+0Q14xqq)BHZ`M|7;`OfBJIYa(fIqe!v?Fex=gtj@{SLfxf43$#pTqSLt`XSC+dY(8)+hj(Z^Zn17x&zq!(NJdGMx9K'
    '^}F%5tVJWrbf*#X`y9kLaNZH0ce;M_$<6w?w;0!Tmqi8k`{b~?Cbk}P!$~NXF(IGIolj)MUHO(*)L34{a4i$Z)gD*KXW{pO{S@QE'
    'xkttXWonRUsP7kfcFR{=bo3hYt*Kwu94IKW<7qKn4;V{h)hKRoyko;rV4PS7>AnMo!)LWQTnqE<-SEM-7Nqqp6E|4uGS~5w(+hxe'
    '<8g+1^tqt?*7Dk$Mh`ZLUU^RA&*JxeUs*F7B2%50aeCm9tj>mXiQ0%<f$xF;mcIHjV)vzXPMc-jO^=D9?HtgaXy|t);&&K(3GZn('
    '3a8%Wk>hb+7;#J-E%VKKcL{Q-sEy{s^~+9I{)&UKl6Jz9+?qL`fXg9r|DG4`$Y&`Ho^V~Q4ETgcmFifx_hGmjjA`S#ef7L_>=-Y{'
    'p993(>JGU6`8kf)umu2%XFpqaz}?*XeSNRAPKw90#<%v3VqmOhhViKO0q_@(qoF^gQJn+X@oB-Mc0Jy$Kf<1Y?F!^8I})dDQO8!L'
    '!oz+r-v#Aqmfl~bJcM|bO#Bx8i?7y^cs`d`n6Ebvx87IRJ{y}ZkvuPPj9dm%EcnizX7!k}=bR3>mY7FBK>Jr9E;x9iZ}~lDc?Z;?'
    '%)Zeaam~dXC1r2nu{>$!saW5Ic>%x}dM34snlav)tCv!}nvec4VA6Nb$CxPa7;3xYo2^5FH6ny%Vt<<GGx*`6Gyd*AX%6*KUZ3xq'
    'COO~l8@6f+Q4YJTMh9_QN1OKTd}5Q@#eVp3J@75e$=KgNhkb8v>Lxuy;QM#7U}9bT?Q@V9f-h3TI+Dt7dD*kMF?%g!;0qbUV@-GK'
    'Sla&iI$|C?z;+EM;s&PS`@Q!5Tlv42Njm1YiF&`|p5P}2OuoT3e&-X4xqTt`f3k=3Q}o@w?U0}HeGBanb&7I!B>Vl4#c1sk)$oCj'
    'J@b0s>o7gH|6G^<?ecohHU3v*mAE#Sq4AH`dSeEIzagv6|CY{||JT>C<ornILH@tJKhv?3!09Lc#UHKTpUvwTu6$<$@)(lUyZ*6U'
    'usO@KOz*zZgKumcyRS1&^L@3dc*Zw8>h^xsM?OWhy;zHC46nVkhT!C6XBoy%_)Xfr26K4nnTRL8x42IDrmjt|^k~Vw-1mBqyb<?V'
    'd^ZuVV#WAoZd~H;m9IFdX?$Qy5y9zC*k%g(dm3Bsu(~5dD#o@{q}NEjYX>|pR>;-@<F2ifNxs`TwoBva$rxhei4Sm7gEbNHgO+Ds'
    '(sgnAtQ{hM<;&wesP+hB)Y5tT7~9F!xZTufk)LsU?U(gjcx^=cmewgvT-vL7IEX~ePmkMQtRK7CyC?G&TpwdOb6Br0_9xwsd7vDv'
    'Iz5x(mDH*%FFOI|ADvj(zPs!4>z80Y1Y_a6_UOdE>x#BRtR}Q^Qm~GkYKXB04r3=@*!x`V7Ocnc2s{((MOe$1O_8-zySslsD1smF'
    '#J4%WJVwChZU3;;i#IiRMyX5j&v)I#HdG*kIDWj>-T3QoH*$gTkT2FaZD)+J>wKNwyN)evP7%{rss~!L`n*%R=h(_Kx3*udQQ963'
    '*9HCXM$xlCE^|7>;%bDY`Fo1L^Y#<sxgpa_!uXu5iNF6imMF%@Y9qy13YNrj7QHq*r|~}NHo#XTza+2Qus1x1<g(UNn}RpSc=FS@'
    '#uCploM3(N4B4f3X9u3~vP@5CkA*Cud>?>IM47%({kKJ2S}P!CFgudkhb@eW)tWNCO>KvWGxVPL&^*??PIE`Rh40fbwp$lGrvdwB'
    'Vg6lQi`)~>Hr?dIw6FYV*5;s3XFrr8wc7N+7}dL2r^v?xIM3?-uZT79*&+X#h4@={yd~9*h%wCLFZpiU#QHSGlQWx%>vF{yJM3>{'
    'mN1@NO(<u^^3~sR2)-5xwz|SRL$B`cVSn)KQZ6TW;(KuWH{rjVoevr81=TY216KcnH4(qdK|PEG_d@vaTrYZGJo7s_{#qu}+NVV1'
    '5_>$?*$?95LN7;rJuoMVHW4stiS+={z09$*u-(KIG4v4e4s6gwPFtn3&u?S(`7<??^VAeN)BKoA#8zL_qRXRN{Wi-3aJ!H7`xh4D'
    '2N`M|mih0pvvX&04j0?JDET@x{X%Vbu%3L2=OWS;mqq2o&Tq7?Pwj1R_gWeM;T)}N2Zg(Q49Tp=&l^zNofT^#cA?zr#4T7@XWLTJ'
    'c|MbWmNUR-wbphZhy6fC{s-8HIWs&j2i&Lr^;$nWlT7jC8$Q9>e%_ol=4+CEZ^Cja&*W^?!u&}U{~ZPz#mRGWA{VhffMR@fHgSgM'
    'vJ;HEt^^;`_Lae%9Pr#r+9v4ko^+NG?Hk@_P%ncYTxGfa4vVcnjpG8Juu6EY;wJyI%jJrgt<w(qXT?|tg*6)Xh4PemJ>YRUT7exk'
    '9{Fy%pTJj6REJl0B8;uic^xjsHnXv8pUj)(+H6=mCTFu~CCxp)m#<<^S<Q{B7)7N_=l+rFdtLVY&f!+}I>j}}y;x7IC3Vx5DL=xi'
    'TA&8(^{gw2{clKA3s_!j$~v15*0hRqZy(BC?w4wx{|<h9bsqmNcPLtAx;eRFt$8)&Vg+_$@%Cvw>JLy&hG?H|G2+R&`)9I$|E!@k'
    '0vp$#wkXES#;Y-%4Y4K`{k8(gYx#uF98Ah5AxF2lb@_VtoOGWa?)!iRW5j|l?pfVYKLo6MxxuMNS-b!4yDn<KTdDl!_9GqNyPnF|'
    'jZ7o=q4r@$%+4WU-2m=i{kC2y#r{A(t&kgF{)qqWR*rc6szh~7QCioD^_PHD(_-A3dc2*pC-OkfqkYUUa4qcOyMbfV_LS#%@;T+i'
    'pVe*VYX3y73(C@Cjoru1y}s1_;%{mRvl>^dl>m%_pMlT7{}tfB4|P)ycKwMzV^Zv(>$08*Sc|S;?Ht8uz)oST9nTaNdH)bagP%>z'
    '%jRPWn1^Gricj%cmXv2c>gPU(@l;!kE#m>#m1%%&pr7S@SQ~hXPjEh&J2%PB08G%o^n={}=!`wPC(loG_MRDFyI;gB@-2BRBmEAw'
    'fwwzbK2KkH+$+(m<mB)(nXFE)#KwsAaC2;f<`>dj587T`O7o@%eqJ8WF;jjP&n#M!II~G{4bk>K)ieECt$>|<W_!qQV0Hmxe7AZ_'
    'IWMgJAwQC8u<rNc%lwyUN&QZ(md)cr0-O+hUbH_)zI=-v7OlBfNaxY}Dn`d^PBNS6^79;Gp8$gc+K=d&ZRhbiI@=0ZMrT664~_7g'
    'ttB1&%-6wlHyF$KSX14<I9to>f_aPmjlguimQL?dJ&)KKmooB0<SS2NU1^-^E_No)Xg`Uai80^$p?Ky4&o)0hJO5;lJk{%t?ZB5<'
    '%lotkLhih+n(iTQQM_FkLu?yNtw&j}kRoq;h-bNPS{%at)h97A@ReK2n)DC;?{)CCVDo*}miQ|l3}1P14qz|n%r3Vld()E-{q(ar'
    ')}uyDZ;%^kC-$=|YW?#*X75k@tw*^bxx&5mZT52{&g1rj0`3{rY4q`RR0jLGm(Ed^zLZC{9*H>D`OezBv$3<kefvG?o06@~O|J#G'
    '7q2y9|JR??+fsbsvG+>E?sszXoRs>ofGjR0I?D_4xksIKsfU1uTn=OWAJ_MpjCJw9t?jsrU9&w6u=fPMzK6v+Mxr(#tAqI_SI^eu'
    'rj2tzb+*@D9kBVv28ov0=>PE^TfmQdjplWPy|Wrsic8$|+@jCt;CEKf!|5#U)A@CC!@pOeo?DHr+%xiV5stUWgX?#%lK}pZ_4;~R'
    '4^7`?XM!KUOMmZxul8k3glfsxxw8x<<lt0CZeaW|JM%Fw)rwSiz|J^OJ6ePH{{dWJ@df@FjDcEH8YMa-8GVJ<%vUDgl;Xm)28|-+'
    '-TM61R__LJbb<Xv`&#g9;KJ;jhnl`7%)S<1*A#1cat^#RP*$a%)*L>Zsa9CcJd1B(-ThBvGq<n9__*);B<f`w_pgq+ebspN_3rgL'
    'qJ=NU25zu9caHNyJyAkx2@U*p`=xFPo=ST`etl;5*#3O^U3W>kaZu`C*n1WS6}?|(5!KcPKGrdE&hnf1TF@%#)E`KkN$alDepy*9'
    'UCs{P#v*e*IpqidGo@jD`&~Yf#Z22R&m``~Vz`7IFiAD6dfC`z)|bN=pq@u+P{@CF;4w=nAG2I~+xQ2$-CW!@joHz8iHG>)H2Rs%'
    'qFTZO^21=kc!*~d-{_12pX=@4cw8CQ_a0k&U)W-@6RcO0;G-weD`wBnDaRCB$oB=|X9hqAcy8x>*Y9lnyZQyp3*zfX*m-mKUd~VG'
    'q_(b^_8$Am`eP5XYyYk<5v+ySTk*O0J%8PIV<n&AA3Xn&Ge6p8u&FVN*?ceOY0tG@=T5(b&o;^8>R;jaZ{q6t@&A#`KGl0E<B~s-'
    '({JW3Ui*;WQ}!CDQ}q3LhfY_{#gWNIzUy;uC1Ks+hcXHeWV6<^cCCvwEef5xv0rJsYRr*)f5tnX>W`jVo08~Dm%YMIVCK6n_V&-7'
    '$>mI}n_}V_A#fZSx7_akDF2529>6!C+-6aE=q-1X>kNlyI~+$~qYnIc%tcE*FS>~Q*3x^FHHMiQa5~I`ZR6k6pRluYna{{xg*4fI'
    'UwasCe^Ot<xNE>_AyPl`Nnf%IPq6lx#YX=$2b9MUdsDpOf{%UvC>{yEn}2#YZeo{T^!w{Bzr_K8akO?>9FY9Qj&=o%=YB1=Qdjr+'
    'wK1rl+#r>!Ty1dtch-QtW`KHJq1+xsEFI5&Ek!Q+c5kqr2FDP8k9A+yPP6lBEZ6%3jQ?((fVVA?S8plqNM~(S#q_$bEI015S_5y3'
    '=eJnCx2P!C6NX*eRlekVkLUQl<wDe(t9_P#Fdxhx7v{v}Z#kG+FQhp1dws!I!40X0vmuFoB^e)O=UAKZ@9WhVR_D$Mx+b1O_nEGN'
    'uW*a|cjsk^$FvkSr)iPT?e}XcUWsGU8KXScQrPpoAKFyzhoFpM{FjXpV^=9gv2z%Fp1mK8?YlF+`CMOyhv|9Wy-BZwQseKry2ulA'
    '|2!Z2Ieq2ZgARPp?}E8_EjQrjSTY+^#(k(BkNM1^-WL39Q8&)<^>?{@92?nlI$MUV^<Ck6;y;(?=_28a{(uKP%hBHERk8Q62J+Bu'
    '9Ul84qdz{weAEwY3;Bjwj478h)Ok(~<HUd)l&@ZiJlo{^eavLo@zOP7uK}Q+zg+_n&uS?mN04!>>~GP}?#0hiiMTxFTk%yibWW7T'
    '3U1CQ^4Gu9nXMn}*Tel&e~$WCWOb5-^jYazr!mKGIRZapmF5Bxi_RwG&U9q*md5m~$)DYG>HYqmOYhI_`Ny%wd!It|+0O3i^&g+}'
    'n=>n|E5_~fy+1{~39&H8!$q%F<$iytk0bUVq_bZCFur>uH#3FHS}b~;{#&1U_bOqYGf(?uy&Gv9`AIL)@sHLyeZ8_@w0_&0l*L{i'
    'd$iQQuj|akyPu77|D{ge&4=+dE(^s2$-D8r-eh&*`uI!z{%TK=A5i^H`wUzJdx-uZhLqLaJ>(jGz^8=m7q4~l42?K^u*6!7kop|>'
    'Baiwj<Z8mH|2n>g4g4}UH|MlgFqc;mcsCTEeeWkdyu;y?`<uu=2`r)>r-aiv`}AGj_S<LQy&oc#lYGAP_LXApJ=Q$rF<JeLsHORK'
    'Kk-aPBI>-d-0pe(uqK=0!`XOtCY;Gru7@r7xJ&FAr#!CVA7DmqEO%?9JgnK{wdok{e*YVIk=>i;2fZiqD9%_vkstB5T2*cTv*)KW'
    '!Oxhp+$6r*eh}TwbD!ooi$9!uNh>_o++(i~>Z7q{{i?Cv&Gb1=ekWIH|KYS(0@fqkuZe%aSpO2wGS0t^PZeXcmEUjrUCc{hURF=>'
    'fVB^Kci@pQH*uD|^zgTb@qf>^Fkg_X57Nn(!S`mQ>nHB>t{2JYdzeoLZJ>tlAW7xi(*5m?Ou_G%b1`+`*FvYj-&^Qu&+F^=Jf3o5'
    'xUVd)1Y84f_(?D9r!r2@$?5(B9*Fg${rnzxp4)(D^W%Kz_Uz8h{y&lRp@s51^1sJ@@Eecl7qWL5(R?5B-1m0#H@q8r#)O7M@0&_('
    'BFxiRP53<Ud~mb+$hV7oIx}i~cmLMg{`MIk-`WWqYfJdMh5nI^66<v1uV76O@P+{U*l5%PyO;9SJDH$f8(9wv*xQ(5{a@e#>v_>C'
    'FN}dQ_@4W$k$a1IGQE-ine8m%7+6n<)Q0B%_P7>*U|+x3yLaRH-*a=zy~`-I$Ktb$)BQm_F_V3^PdPmKay@^BEwXP){OpxPb>T3#'
    'Gun%69e&TNf83}2$@!u5JlBnW=j=s)l3`amx5@Sg@z~nWdcj|dU!QNuWI%lP+i?j@#qoW={wW5+{*nE;p!{oT&!uzUq`31b;(d(R'
    '>);J~M*{h`7z@c=-+*xj3*C<LaR}_KBl@&6-(vd{e*147(|v3NV_WDqeIGll9r1Oc5B-tZ*~N#o>_76rNX34#^bVrz{bb+oQU1LK'
    'tlp2;=;nH+eqdiSJg-IXP!P`-*Rxl%cMFDe@K=D3yvFn=w)Wv(Sw586Cf?^3^=Zq_&!q3L5WS;mjNjY9-^D$j%SAsBI6R|sen#oO'
    'hvn=ER_{;7Kdfy_&u@T@HyZ^HYdFA<K4j-Qs1BzHKIzfk6iz?Pq3D#eow1zBALdV<>{r)kHjMQMBc4v@)A;$j@!#{gbF$BL0rq6s'
    'rgw^b@^gWl2eKL_;4D{I|1Ixz9RKEA{?+_}96a@T!ffxkEC4_Lh_ZE{b5U8GhF%js^vy=G&3cdjIrq%3#S^*Dzk}&!O@5H~5o7x&'
    '`c3CGvv<Iq)4r}uXaBDL^WOEspS-W({9=s1@rC@`bKqasj(&e1e4nYj#n-@7KK=5q;OF=Eln;U<KK5BkV@U_Bb)>#3->);u3XBcr'
    ')>0Vn`%(P*gzq1LvHT_nMKwSlFecE`e}%7-zPlFg)y(o)W2!gvecMaxh=13AiN9Zn)$u)*qX&Qd_c2CMS5Ccj**ia?zjfyDC;6r}'
    't4SdLOq`9RnzBF5ZDG$ro}c<XCa<ZdY5JZeZJpJ>P#l+XqrDq_%GI5<=ec*0YOlGoZYhVneK*t(^5(3@?Ou-eVtx8_#w}fUf0aAm'
    '_Pci;{lG@?`Q~+W{3p-8vU&mVpLFHG-}Cx|d^*<ypWavHXL0c_b(g<GwVc)0|9)=V?-cdjOdsy{JFS7c)2V+@3wNudX?=OB`wunq'
    'cjJ6Ie|}Ad8HA6yo-sdIkNZ5r!##h`lXCTR(wDlx?#tgVo3Af3E_eBbhdoL23P0*YcV92a&JsOc=gLoOwI6xPA;|ZVOLbrx-Pa7>'
    '#D=r|&($pyMLz}V_n6{Deh)-Xz8~vuI^Q4R)c5Zq{&DSKEnm|m-l?nP@_aWkK<~@-m6=guvW@+j&FTJzTczVE(7WD$BG2hu*g2u!'
    '=iAdg`BA?8H+>qv#IWD@ZTv%hx}B$Xn?rrnDbaV4pG*5GF5K0q-}Yv??Wgg$j<@ohTi^Yk_EP!opXk|<=~iKX%YCU%zW1+so{Dw&'
    ';oQsHALNd=bN!}A$ZxTVt@Tgk<jZ^llO0-<44>jxwx?&TBc^ArC(q*gYzzW-ZuULv|MItdO4Cc<eV)qmi0b&N&wX4y#cp1sM*V#9'
    '@5K~#Bfqx`6t@T2@W0Dh-SWKqd{sVA)%zK@%<%Q=c=#P|{Y#!p9PpcGKH-;tH-F9k;rkAj-{u4FIpsfl9%5v!{_>T{7Vooa9I}2A'
    'rQDuoxmoNjfpV0^`Tw{M_-ihly;D}?&+z<qY9G>^*&k!!*LIxkx8U5x+j-_?;a@pVt%c|Ai<FDLnQJG@pRE6tSP?wDD>t3z^ZJxq'
    '-Q&LA&vGd|cZBcg{&_7@&WCFhd99}CX_4;#jlE9muj%YnP5d7H>uqZ7xr|WVWY+8LyIc<I1)A349PaQm{<<&R!&q|f*&U|uioWSz'
    'IQ=evlgqi*3$!lTxVG_+Z9eOPpUH6PrpE4WUGDm=J;t#F-~7sFyR}>Cx$wWYX18^VH}4yMkfqzW)xUk5_i`3ndMl)Nn;FB{>`=cx'
    ')|ait`x<%=_9%UBzy3un-P3sCH+yp1yY+9&>OwD44wQO1>eMgtpRV`wTHvql@i>p4#8(7Iyp7j+H#Pr=bw8?&`r-^Ui{bw!2E}li'
    'a0TOI7R6nQk9Oq#9ohyzk45K~nZNbroc>vkyl8#*PVk5E`yao>RE+JD-`Jsk7Z__v;|h0Y!9C+|<W2H^Gmnw-xG~5MU@3oh-B<aV'
    'uj}Vo|IGAWY5&G=*Ec(lt%hm6K0E6}=d#ki8-F}ces0EF(s_|D@?!egw><aZYzv!9^*pGH-k;|^U^u?VEjts$&N1@$*){3@_#N)2'
    'U2o(rOwWnOKa#hQpU>pARJ1nKUrJ@~b*Aw!U!A?fjB1)wxzC@|e&kDqn=^^xJqY|A&-jeqzwNvk&2N^gugT7#()*&>8Pvad&g@To'
    '_nUXvDrg^IZWPDr2h@++1v&Ir?ZG#_c}%JcusYx8D}L51jCeDy%|V>s?Hl6!uAJDN$m`dupFPSu{azPxz7F-!$i4er`MPHYaI~*_'
    'aQulM(8=DZihVksJ^P_2$Ma|7dt854=k~=pvTxTj?W6W>PYIp}!1r3GbriQf$|fJ$P@A^WcZ}}S9u~LnKT1q}iS|a~?=5;=KlasR'
    '{r#yg%+2}N9jmvYdaNhC!@x$ASpQo#7pDLGXFB)A-)nBM^<eLAWbcM&xWG6B;SAs-t=00eFIZ;(vNI0Ui>CKgZ4>M(_DxJMW<fF;'
    'Ed6EO`H~L+w|NEs4{Z<n6D(%hsK#oed{^WA)E0wX#eSa;y|AC#R)#}7SE-b~j3L~|+-~<K+gFWx$pNM))Ej4g`|d0*6S;chXKT<>'
    'LSBoOmzV!f-P<)esxxb%|K+`&nBl|JYEQ&mG&W#Uh1>`vfo^v2;Z+!fO_g0XX5#$!lZoxBa<A@H>zzF(;_Qo#?yj<hP<}m6Dy7`t'
    'pF<t{u^zId`+R<M?A!LM9;;t+n=i(GKleK5r);4H?17ly&Y~t?<s?4e2jl;lZpX8nfYtEb*z|I@>95Y%UTP=qW&Ux`Ht?>$Uk_OS'
    'FXr_T)4j_xN8O)0SKYY&>>}@9&F{`9-LS;i2i6<!bN_@V#y-zCY_NI%?B*ZY>F<5t<*xZE_wYXS4=jLvL&rL%%YD&T9C`cQ_?*wW'
    'b%z7Kc-E)+-L3f*Ujg1TF6a2a7-zi8^V5Bj<63=SuKPQqKJGiGe}3Evbl+R<eO_N+ruVh~TfFm^{=uh9KdReU*E7Ah9%=t4nCKV&'
    ';L~~gHWg}*SPpaPw|o4T+k>{oJG5{0V-fa_z4ntcwTI>6aQW<3+k6$PKVzLA335z`&wz!pvvutU4zh&z_|S>poW1|Wd%*XQ&(z2f'
    'ehBP6k8+!idFruGyNi3ASc8r=)MM;_!+H#PJEI8y#yiuV####Ze6jZu_53Se^MNT0aw_>Ro&){_dtn0a8hgM0<vIAhul%K_E0D7e'
    '`ulUA*#y=OVm0P7Z+D*P<6WiicY>WidZ=FhZH-vv<BrlxuR*lu+qwK(KftT)jJATD3GbJ>-5Fa9d+ZBPgN@@|*ti!r*1nB*aE+J('
    'Fbmd<eQ>Sk)b!PrL%x08TX*bbF=XQ!x!Mmg*6fUHi1+oD=W6`-dc2F&f@cNY6MQ~5t~h%3Q%}#oyX#i@F4K9yXCD~t<}3d3811!('
    ';>Vo<zsbj9{RYvB?M0Ti`_+~W?F!ucnBD3-z-PS6^m<oDVjr`yUd09-1G_lexF3e~m*~^6cP^e?$9pS}CDu5PXJWxWir%`N6}{Yr'
    '_Sdz?TyN%08;H5T?4SPAy=|X3s0+IOb-en&efI*)_mH-DmpI_TpYE@}#GkSE`K`zLXloxhdfe~EI()SIU-k0AJGE}Tm4{2eY_|KG'
    '`x&qIz>UxRy4U*k?1B{f276Ec<xY#sICz#@%VyT?Ua8A?gMN)=u8H@nz2CPie$ks?oY!A^qW^QdXwgTh_R=Heqd)y$ble;Ji4Q+u'
    'p1A=3Jf0cC7zLOBe~x*8#0UKu?=JXshx3iYU>v@Sui#hJTRE%lYhmAg|LG!AcM85w4YxXDto;IiG-Pv~fqlK#pMKoS@hLWhyT=*4'
    '58k_asfU^VdF`L|C%!A_Bi1QgxzDwiXJp6g(cW|y<MpG5pPP(a{a^p>U-|j4-v8@=8V}kZ5C837`zkZ6hkyOgf32rkS$z9r{jHo#'
    'jBjhRET=`GJxr}X)(_wQG#?5p*NRg6!!p*>2mOx+)6l2I!{m?kME|B4=K5d%4-B?@do9-g(PrDtpX>eMzt{WS_Fw<=fB!4b_UnfU'
    'K4d%=i6u!ROu{Xk3QTN=X}5CG;1*kZDR~}Ef0G*OPb{5=@MVmx9+J`gQ57t_s#9LuL5;89Uc`$(7uVyL>yKlYn{*3QHNkDX?<V;i'
    '%Gxo_xXHcg2EV(kS-%pbNd?`caWM(vz$7snQX?ILVQG=LI0bdn2XUzgK!w2bH^Gp8h8CMk`!NW2vt=L5zZ+y8-v9oZW*jLRxU2D6'
    '>e<o=yi}9(U_$22B&e5t+OkP7f5v0s4H3*t#S-SWoTNk9rbYnf!X|faayyzNzT@Vjjrw$luq)-$@!IJin*Mn`G6t$+oz~Iv6MXQI'
    'E~;@Iws^hK*n<51`m+0HkzE=ub+Q@fKCC=|N`t!z3{pWzuVoxg(l$K98uo$5&N60af=6xU>>SL)$!cD;1mV^2JRx;irLkWV!-elU'
    'leA`5YB;Cm)#d$plh<cT-CkM&;ar0_JcCR=zsI-@mf|&4<NWYAsB;SDq=GqC0bZ{b(`F_7dIi)e6%yua*D#No%mK{K8<@9$f8|>{'
    'wm==%Hi*BUNF8eTzrP-bQJ1o!ED6WYlG<*G7Y?g=XszbUGd_DY|2_#Ibjmpg9fCEB)n?@drfdn!hpN@=P9~#^zsQ8t;BrpoA~@dK'
    '(T`Vk&Yk16HPG<1wXJ(O0e!yC8?R#>(@gxmwCqkV-><62XTe+o40CbXgPcz?E<w-BTDFdcati<~2J>_h42=%6I!Vtt2QgX+jA6JS'
    '*Ao7AEcmV|J-=PW%>XjkTwT@l_T1mu=<0866xM(4oYFR(q#^`YmzrQFFi%$ng7swJ@E&C==SwRcRJEEjD=_{`*k~<BSo8mhjcNq#'
    'a{zxeryKNfpf?~Ne2+#824^DY;L}=P1z-ta2Lmw}$Tc{lj)J}$Y0aB-@LSwYA}wixHtheYjl%j)$ocPNTGgxg`x*UdI?xRnR13Og'
    'g5S`I0qZPa&Ew}GjlYAAxr)@O{$IrJ-eiicNr7rL_cqr~_m?^QXN0~;7e20ryp#K_9mK^44M2Hf@TWCswjmpsla?A`PrMX}7v0GD'
    'ca6l36`=jqu=a!9z$Y=y3wA9x#0bu^R$!N^lC576T;ChrU)-)>w*UC_{3}$1xy~Jf#Np}ldt9~}{e5mM$N5Rm1%ICQfw9yA{5!Tc'
    'Dd-if-;mZ)fsY5j5m?}pH!B#6)Qz6rzwf18=%^d$yHkza`^DSQrfZpy(k`D(PqL;>Fg$Ck_!;7YyOHtpX*DNGdZ7+}tV(Opd(byx'
    '$Qt|=__*hLnT(Kjl*s^euqzgHc*0{8Kp8-H)JUPsvCTZpVZ46k|BlbCoyp1r|22OGIfMUdLx>ZB2{BS5AhR^4wVXenaQ%XIsRywO'
    'v5Qt<H`;0*!25<K{Lw(>7JT=#!XwXh^G|(lAJosF6@O!+ZD0|24#=@0p4+B%(98N6Vnc8aj8KQ)Ss-1Ab+QUtS&?D1mH!epn(^s)'
    'UHAVzS*lIYV#>+^JtrW`^c2LPYc*A1qwwwx$P_HM_0ijczJ50`wu0}g!0+~mMZo`o{ytCO9XABVNr!(NKOqJde}jj>CWjF92>fgX'
    'cm(7MJ{9CK1g!)5)_}bLW~;xS$<Xu?ag*V<|9{3q#X=!Z7|SG|wiI;d^gBPR@~!OfT7djgX8*ZN=Wpa`!`usNC72F))|7KwK|BKd'
    '6B<Db7}7vY%Q1F>-dC_*p_$gt7Wm!)e6)$SLXcO~fsTI%bKa)I_kWCs{+6?}sYMWL)g|ar1^N%NM7#~L66OT4q5-?)5EH<U)+zXj'
    '3Sz7CUnzE;vBhbITUEEKgBO+dJ3E!aGT^hvywxw)FW(&<`#nBN>#z?5crchRU|EQx$OS{N0l*qHui@W-H+|3vS*<+8P9^x{CD_SQ'
    'gWrKpgjOINussG;9O4i@?}m?%=DXLpdXe8TZO7}kMtt-x_u3!hGazZOLBP?VB?My^*cjNvfbjt0*a?1bK`aL!?4XZ8?)*7cU)rV_'
    'K5pe1<PysWcU&`WI~q7@PK1(TVeiwX+~=)-SS2cB%%2CXPGxJQgr!C?FQ0PV4!~AI$-?7mVP~nLZmH>xi0xIVxw;TKFuyKYFO)1b'
    'myl+8T-WX-Sd`~7CTY|-rqtXfX#6Zw-4Eh*zyAK*&xF%Gq`a_7=7w_1XSvu<AmYtRcG#}?(hLS^6<)Q=fsdDL`qTS#n?U({Sgl#^'
    '`HMBo6=Vk3NarD=6>FX+@VBCx0^B-%ATe>m!3NzeS5L<2l`JYk9p@Z3luE5X#9NtBT|T5*DGI}1Mr~(P=b(j&f8b67n3%r7XqzII'
    'Ud|!*E@;M*(uVKb_<o@%gPd80Xi7mG*QNUNxiEQ6x9Kr#<R;LYBOho(UD=n-l+guWQG6dpZG1j!`v$+CwpNsRZbC#~!#Y-c>-Obf'
    '2PAf58ci+AZIZ{fN5#}5&2&d~O2_9Xr5_IbE#~elSEUSGZb5uwu_@Kc^ZQcgF98ouPnu-0UNV}Lgu2ZsZirp--8rAzQn*XdGku>4'
    'n!<eQQX?CtE3MQkJ#VI)vQ{=V8t{9PMXlRV&rjK+yL*1hs|avh5;5l(&C4)$$wY`AR<(P`lchmxKc-vh#Eu)YMxWsO2aV-0Tt7ii'
    '()p~PbhB1Ut{cg7o$m9be4&i~fWMc8QU<J3otpRhm8#NP3+K$XvH^V<K)>|B>63U%D()y<^3p3k-wwIdBBx)#pBnr(UnPX(O?My+'
    '%L^wxZ@HB<9OWYe$C`%;-{g%Cm|G_ycLkdrcEqG@sP!^nau#X(VcpP)XhL&cS8ZwD>DODhRoS?{ycBEUCUOCOTI=>9lRx4)S+3kN'
    'p`zS^-yDje1ltSF;rT%5P`WEeXRyAjOgX2B1$t?a1F!9dVmYH>J!Vb+2JgG!W@&RrzR<RK6>~}Q_Hd-SV`aSD0TS+0on|BfzwM0j'
    'BDh}CvsPKVJcGRL*y)UTu=OX?X5qGarN+)&x%|ur`BFGN4^8qAbJTb1g~c|=n*p{bk3~ztUiyq1y)I&Z67X)pncGCH3qm3HV(uPu'
    'SH4BON;$l5WEOfc_yauav-~L+)Z<<sai>27;$X9dyO)jbq>9X<=-`G;H32-)z+6`GP#SDe7@y}uSqIUYPbljTQCq2;%OPaTSJ9F%'
    'sMRB9>{W`rk%AARhJT`o{lK|=;q3GJ@>K{vZ|#82Il3+#@K2~OntX{Cc2qQc&JFeoXkElQwihmrk*bc;^!+=1X=qI0U0H35n1lZ|'
    '`G)JR9WQ*5nN<=R2a77cq+9!#^JZ8j{zL9f2EhHp8s!uFE9$yi?(jWzeNH%yz+W%IEw4-P+q^x@LB>m|Sy`b~;E{UC+Uiu^`D=g0'
    '=XS*5XFTCD2Olp~X@-fT2WDeDX%nyw)dh>-6*$l-5(hV$6T8rw*C_d<zdGeB#syC*FZT4u%;N{XB|)B42FM%MSjx30>u4(<a%1vJ'
    '>S`M|#UwRo6*c|jNrQM|-i`OV;ymWe@<K+ov{hNaixYKpjn?kN%2jObO?vpZ5whYOXrJXHAE|OVYpjS3Toa8uOO-r?L)opP=~Gy%'
    'j-h>V_Xo^*R@8*&Tl?jczngJb&sa&G89nDZ*pu7YVPXT8IXHlm&iTMJ@S!^yO^+cDUbCUZ+=&jd_>gZ~ZSt5K(k*m|b4eijO|JYF'
    '{a2}d*dyRmCynKs5ZnPhe-vzTA~DsT2H!|GQyR~G@?nquF4d~px^Wk&PL6TxC)@)M?{>R@G2ot^#TLYjX46;JPCw#@t_~14GkjjA'
    '^FE$~4%hN^g=;2ypJ+abohpQw@RY^U|Ma|<wDzOi<MROGDK!o@e10hyvp{>>wRafSp01N<3cUWLF@4wP=V|@R?<Wf41xNvKUu=f3'
    'Cfto33r1;l;L+_``I8K|P<e+3{8!M&Y~6sp0yhbn&!ne7KWsm5yIE$cQ{Z)BHn?5J${)cTR+E3kJF5Gje}shMU@$>`NY_7!x&f?k'
    'c%TmHXnP1Urg*uT?y|uqm-RxtKo7Zh$oRltgmP!3wfs`IkKAzj$m^Ct1Nz-`tsEL{EtD@AePO6S@coEEeD}zLZ&k$ycaQNJ<YmJe'
    'saWq$rKpajTbemLfOZ}#Hn@)grvW_klf1e#o7;$gbiu(Mc?X<tx{qg54`RV<6#I|GHZ%ZVIS}KuoKgKQp6K0S?EzO&Tu+<A%39Y9'
    'W6(QQEx=b;sYZW@rV@aEbmpjlCAPP6+38+?^$peJSt!td;iiB!ytHN-bGiUxyDuP)gYS)ECf(A}L(&|QCu92AUst)351{W^0r(62'
    '{V{XPw-g{kwD5oAiz-=p-yl|%v2a{Y;--(c<>&9$@cfrF_PtznF-hDSe6$|29(?V=XU62ro8Dv2@<@3w#HLTFQ>B!-heypC^$*r_'
    '3wX^7+~%Blh*yHMnA@k==tAMz4@9fZoM~3Ebx)uRtq_$TYj^(91o_QMzz6Gvl);vK;DbS)!DkLnW;IV6>orLHSF$Bpt}|ohfM1H~'
    'BmKOd+j7JQv0F7|OAh6t8{ZGtmvEH?39%_e9VUv?dhR~LQ@X%7ykrfmqv##cQZLf|%_lrrbB)_^JEdR?dhF20H7^hO)=$8foG9RL'
    'q8(akmfKJEI00#Sh2bV*Ys;WXPgi`s$k=pA&r_GUWC`!=g1shd&pJq_nuo$qWpl?DAf5yM8h9s#4*HqC#>_uQ9@X-uS^yrXGnX55'
    'pl|C|)er-GSkHI+TJtWA+g^fxzog8ab5@zuO?8nt1AHbdYugd7yL>d8GrU(th3<UVR|R;4fIoxzx1}vwKZ_c<%)I@Oi7LY5F4;iZ'
    'LUcx??Cs+~KKr8w@CT2DN0w~c*^yS5xu;C9RUPygw@BlFaZ7Tk(&&(ZuC$-m8~DUIWQR5t<q2%}ReJtI&>R-bm9KzI`m|PL4YrT^'
    'd(%JA{~bIJ@Vi8LTd<z5p*X>sDapJk*iRS1TzuhJMgV{}W0qgI&qMray#jA}2K<S5yDjRf4#e|>8*U>Uasc}{2TZTxxim`eFb|E-'
    '{&RW7U%>$JNCrv*=hmzebZHf%f0>-b9Q>|FflqW5@EhwAzv-OBc1<B(JQ~#t%%cfBWfhM5Qi{eBZ8<9dYslIDm<j#$GakV`7Qoj7'
    '*s|oB1=x-}mhEzY_ivCtNhh@mU8Q`>L4FnB(?(yn?)&o~{>n_Z55SivfyPe2moNvem*>L+@C-$Oi~qRK3y<Yqm;4W2ugd<CL-{|='
    '0sjLI-9%2e7mC<xt{%W=0*0~<VDsCx+a*z}leKamAck?2N#=EA-B>R%#KcU~7jdiq;5y*nR`+2IU!s`K!AI<XLx@sP;1m_Cq3mK_'
    '!so3A_&wO5)}xOPG>ZxRy^GJM@cromFpT70F$jS+Y8@zIZg1a*hVBJ|F0uvKCG(>ceHc?7Z91PWMxP7cw;04zj6vWNtH)Axujn%)'
    '*WWQ#iM8s|XxjydX~y{h2hL2M1?}mS!tXOSa^wx4(=A}`nlS4n9bB~4hd5C-#0ZC@4JI~Vf@KeOngaF(9aLM+%YEkgU8ww+Y0d;O'
    '`x-DeAV88Su=&BAt;O;z8sJFI@+3H)1tK_u-PY?EVjSpr4tBSm^BYIp1zdGw4xs-28Zqhy+LVFquejR`ancdsTnx!4yzdjN55y=w'
    '2l)U-s)p25ucT4Sk&`(Va;Pi^p9el`1M<)j!)1+H#9IX%&3cI466Li7d|OA}0d3xcm<KWRfHC|eJy?HuUxA$2m_D(137ml}fum(i'
    '1J1`vF7*a%T-CryUZfNBS?e$8wyW0+F;E3Qi=xk~1jrjOMuzJVcqMSW3jPm%uch#L;?tqQ@x+>qoECg6=nX6S%!3%25FhpRI=@4{'
    ';2Df>!uqXX{6#+ZVLtu?a^%8*`ESYie(-!EjSzDH6~+9oLuQ$y7MKG7o7OR>Q36NFj1txx**p9n<N@y^0dsCs1sFufoKOdN%crP6'
    'qdwK+^G=A7a(9RF3}F2YQTuy{F@Op?^jRj(7sfwx0s1}gSA5@G@8S^jE$4vo0V4!pZxZwyIPDhyzedd99On7Q`*!g88e-`ia{g?T'
    '4}^20AEaBM{#bxT8pM3CejesLfJ4E0fjthmKK>y!N{JW*d^q?te~If!k<;S)!}}3|n30`OKI8h%QNI2w*jtuE%mWU*0spWE{W1Zg'
    'Em_TB{rDEwBWT@(*D#)D8OYgl&{MXx$MqCAUrj9m)8lxD_xZ;(5bl`cqS6S?V1FnNT%QbnzW@v?;rA!7Hx2Fm`u#m%w@1VPu-<-z'
    '-&fTPG0CVudU}TW0%rFQpzou;jQZgDZ?X8x`UG;&?vE2~sa0I_uJ8MBKko_8mXmRh3Um_pgoqdD;B)IBW+yVIE$%@C<K8mE=0IoJ'
    'y5OJv>Mk!j8}}43C%nN@Pf}m@6Ylta<A<C95665=)3IPqG5<rum;(o^K;PA4pj9j|2?1^w=7XYfTr$zf6~E)R{FOI;L}M5Dt=4Cn'
    'yI6Z1IIo<`mU6zOC%~kxXrB#kc5gCqc_jE}yyUHf1U|q|82@C`zlAlofzQms^Rz2nYNVQ4WOJ&3(;oB9G|ro@r|tfD_dePVIH(>K'
    'I^y9{F-F>Oupi4oJr<5UaRYe5K;ANk9HaJ|Rj_geKJYW1eSug*fT1km9bTfw-Ij3`2Zr^K&kjN?NVR5iOB#QOJU!#C`i#d>_q9|5'
    'yvRY<V>=D>rH=W~_51tik{G;?ly8>{zAK#RF>fKT7!Kgf>J_lY>;3znuIrHmUjTSC8+}Ra^XvR}rQjWL?GEtM1a$pGJxdZ^%_D>V'
    'AWgaBG5vXdmS|E7@nwj<&pW{U0B=RpC>^K{I1uJXBerm7bO2u?4h?19g2eJMz2{F0KE|d_Lt86APr()?#2OO<t|J$XPQ~+yY)h6R'
    '=XFcI61@rsz<x35Rtt5PPsk8&w>pkD^1;GY>BY8ri?;vSH^iPbBY?-5P7}bd$87Gu5D(V8oeIjoYq3Wp85EJ*>a%_=@&&EIRt<<X'
    'qI9qFX<&W9H(b|K#tWBZEd_b>JRi8l+{%kQ{|PXM0eogl^*ebZe>D*=2A}d5u%3Voc0<%w8^HgU^>Ey{bPgsn=t?fiH>SD_Y@i{S'
    'w`r&sDEo6hc?P}&<O8u&AAJkPPH&ZTO$0bva?D=>iFeABIsIdiG!vLv{ix}WE9P2cUiHC(zS6cNcYGD|w=f>W_&vr>;AR+$ZSdJf'
    '4m^!2psdEB&0Pil*?KB<K9|km2hsUmJ`LtGA%MTH^F#cJv2@h$*a3V#uXcdDz^3{Qpk_POI|bA=iCeWK{Q2Hq2h>O4-5lsd%~Qag'
    'WB$L;0pEkXLEm4-d{FCmS9`8t&XO@}8w>8!TGnJ?^VQsbEHr<$_WG?%x_f@wl-?R*f9`c4?`{YFVYtd$6^>Phf&fD&j@V2m)U<c8'
    'X+P%XQY(_G%G>EZ-yR??xh3)e&?mXcF8V$zz3DP)riyuo^hvWi(RBMbc9*3qxe%otiRqobm&S4k0b^6`$}jozc@-0g)yOYK{q|#L'
    'x)(`0h{aAX=Ajmyr!*MKA28-Q(!ZO*`S26p>?PNI17bD!i)O%lGBr-8>v&I5VrMW$L_IeyFdd{q4G^?h*2THh=&sPn&*Rm?m8TKQ'
    'UhD<1Bs)n~(J(rsh45SM?IuNA@!au`;MWh_EiB4N7PZ|2{Tv@I`SvmPU-<MzUm_0JY)f{alNFm2w;X5+eruI$>Om}glk(~=Uw*}A'
    'Xb<E1LwrK4tOvj!k^f!&&pgsByEL0gzVPL`?Xry9!J4TD33vnS@)&FSojlMVvUapz!~(i(eV8w8Xx;Sb@a}Ktf%n`$4e7Di5;r&f'
    'jJSRsH|lNesK<5fK4i&#ekSMXNvHzm=O(KJ^jn*pKz|}~eg9DFqF_-vE2r<CG(E@+I?ERd@FsWZw)8T<N%!w>jaXxRe-F4uv(!WO'
    '47iihP^ShLjUhGe0G4@`ZTBOe%L?p{q<8t>Y6aLOp<9moA1@GdR$yQ01uG(UzxtQi;R$T)HR3dj4F6ENsg~;U#FTo7hUIIfOLP4>'
    'U%$ou#NA2G0bBA;tVD-c{T27KAbug%yUw@oz}7_>7q}KX;!@5GD_O-V30rG`wK_cgG+*FaZ>&bF4*m<~3*#pcA3#1z1MD5)eo(x<'
    'tp^DTPo8=0ci<fyriEIlyGOY>oW&x2Eu1P|vwu9k1>?_<j{}z*{iRI&q^wDtHZWFncu93z6^*P)^=uUov+{Yx@BHPkw19IhrB~s4'
    'w3uJX-43u7#2<+7h^;e-@A1_ibBA^-uTO~^^s%P{rUw}*|Hq@rRoMD*z^4A+jh_n5LM)2;1hALgB|ZZtzRo}Pn8|dvlLq)J!S@-{'
    'L6+fZ-4Y;oWG2}3^>4>VEPn9^5dV~Zi^r)+=Mig+m0LYU3#k*<?YLXMtrk>p2ELl9JO6_F#kpDzh_!QwC*W@||Dj*~{eG3uOkggS'
    'm#Z6oiZtKJJa^8T{Y1FsW7_h^Aes);sUGNNDx$eR`^jDm0eB(+`N8-p?ic>#KP>4M+70h9uY6d|zP*NAE+V0uRGaQX(ftU9pih%3'
    'N!eZe$9ya1|C$W^4{t~A^a|YU<}a$uvpV1>aUm+N*e-i!0*i?08#nyZT5zwp$7jDAPso<M@h!jUcUZW75NJ%3oG<Xm(OUGwYVlo{'
    'TEzkL2hrc^H;L9<CBSVFZ@*pT=dGe|X58pc@w}R32A2?jU)QxgDRg2#8p|Uw@AI4S=+9lyXW;6{?J<9*yB9pk%Y)=pWwZUc5K=4K'
    'ZnAFJiL0)PH2n=Y>&qQ~FaSSd?x0rp@%kr!3E!=Q1njd>?V5E@Pi6tSIpr|Uk<WR^yehhv{{;PSFIyPDcC*Oqu{uPQ#>l;!@Pf}~'
    'vG8MJ23okS!Z<F>)f_mBQ+6R&i(*hi(OCEK0_F#t2JrnIH~i~-O}dP=DMZ@RmU_hlV=9H<kA=(5fl<xUwlII1Z!d(kDs=^T>96{l'
    '-SBlwe*nj^;y5^mT0a4vSrtk5D6w87Iy|jh`SW~}XnV`21O9L6627Bu_>{Bqn2W<PjqObw?Rzdx$7oJB>qL1{UmhdRaz2lT_8%lA'
    '?!WKS<{B?Nck-lxZ;7TZOZdaO(SHPW+Vi%1h1KHW)=uvBcQ5*bxs^xY;=unf7lr>{>N)zat3O;T_XN1iEe*Y82Cq4@tkPA99BdEx'
    '(E=&ZU4Hd0w^FsKUWp6W2LWi-?jBFNlVW!0%lY#p->P%0buI9OIh&VB79DCnud>Mbyx*||eX3T0`+WX6x08FwUm5(qY{0&*{DofZ'
    'A+Z&6fD0>0*K>CZ`mcanT7{Cwa=UybT-iLnJ8rwVTvamWP_Z?b`fHBB$8#B*Rh*vF!O_PWw&A-D*g>u0<}3j-rh`%>=3|XIsj&vn'
    'ZU5~Y0hd2`BOit0?uvCRcYOwN3F5`_OdR(W@S7JjRg`LU`*@yi*G}a~4g8h49Kb(GK$xF>T*PC}A*Ssa4^O!RoUPF>IR^pyG`BY}'
    'U!JN|=Wg`_;$FirH$7*kM_pC<9S8MaSDY};0AphwNe_GA_zZmd491UuW4{7|`xu{1PQ1~jbe~UBRRXxb&a_HjB`M(V(l4Fm`O0yJ'
    'SixIE%m80kallBJFU(rtRu>L3i(MaZue;$+{}M6Yq(*oKyw75-cfw?O2K+nf4CZ&41~|km_h7FV9asKdGI%E1_|}))pf^tI6W86Z'
    'T;dlE=;yY3$T{y<oNna8rj#8lA+8vG+wp*@Mchs^(CKsR7Crd*CEt>a4Q>Z9^#nFF4-&G0bw9)SfT>+KZ)sn~)%i*5j^HDXWn(=R'
    '&2*ME);>48Fm35C#|KRGSQz+TvJTplG46SS&4+^@;y&!k(Sf{oZ#nL1v5HB}IXxLYUR!p!!-(y;hw_rfj+N_O3O+!B&xaTcHsu9p'
    '@D;$(fa7}l9`tL7wwPnkFE+#uFR%`}n14TI_49;ngCnc$b7;^7_)@$SX~jP630-S)6ks@00EQ?O_zbVNso`=OebX~HJOlSlsb20m'
    ';FTQghZ$4KT)V&O{{sg>Q}FTNlSPgkcC2wrwd;C5a*gV7^L%<V4!|?G4e>fHhT<IS<wNPHVXfp{4nkmlHFkG5j2#Y@x8AZI{7nGy'
    'E{qf4;%a%0TW1h;`6#^dbmucc9+&)n(4$Wq^SJ`|7m5>bv;|`BTMi~?;J1Z(i}9H2cGm}9-%+z-adX1`y9sy6!|2mJz?q87Zt?*A'
    'c}ZLAngeqttmPE&a#z&uKIHBuG)@qAd@fiy$(^cY^DBnYEC#3^<%{`fw{)8UINv3QVKhDH9&iqog^bcPu^;2Qd0oZjG1L8dWE}Q6'
    'xA(=u=YYK)%EcXrKOzPXToni6fcpG!wHG@OeV+|PXED=7Tu!3KI!LhHC~=Of=zuf1TmRdBP3)G4u`V?m1Mou3Z#&nRE%cq7^I52I'
    '!dudFz3k$~rNBvcnWK9to0@m}VN`q2&nR<x)UT1l<KBPafqz_3%o$wr_a51XNjS-c^^zJrOBuYgB0~gtaUIJQpO+nT+~&F`UI)yI'
    'Kg&A@4i*UgiUF$`_;L<@#aerf$y&FKhfpVm-p9>h7H-LqT{+ZRu|8tuF2_CHwhF+XX@FS(!z;i9qrU)-1G03{-}RU;$N%$C_)pX+'
    'w-iE1$#(;DN(b;X3tGVcYG<&vQ`u*KY`B1l%7$tjbAo+o_=u54&i`pWGF)%q)O(oE+l}+!m5hMv4+LU15qzG{`Bn;u6kGd8?)AV='
    'DtU?VxIe|W=#NXVd(fy$4i01Rg_C^b^GA+be%OQQZ=dwCNn81{7V4F4xn0yeh?$}huR6KCVy3^^1IllO>$P4G+<(FSDqgy~GsPUJ'
    'M|X%JQ?@?`oLJ%c;4ofVIiOyM2OGxS0FR_o?^-kZPsjJd^JNdedQEG;4jDhNxLgDdU=F97OGdTOw6QU(xfb6}oDn}vej|?t_ai#6'
    '9~B74M+~%u`47BBPItxZj5s0KB-oDzw&Q1R*R4IhAzJ09TDe(!Jid;9iI2Y<AM^)vP`P%oC)!TVVZH1L=vWlHk9lKd>xJLMTl)#V'
    '?E~)g@9@Sads=(dW&f%P`t_J&t;QUUNSYq~I}ti!P;K1*QMa5w*5j*s?Wh1^oz9I;2AgRe7`;tA8I_C;*?oNe@Gl9${j)vz2as=b'
    'UW0!Pbg<`Jyi4R{?S-dMFJDvMfkmj}icL49<t!Ma9;%LC<K18E_tT#KD~!Lw{pMASHQY*r_yU}uTVQ;O6<|+gYv7NvR9ADXF^cr^'
    'P}Xt<XeTM!p#S}PjWr`Wa(;|gy!LT_5pyINjz2yhYo1WvF`XA~`kD*pRcyHj{K;BxtCw<6QNX(g%BD|uc<5f<`vBHENC3|?@`f)0'
    'z_@?~iIPrZl6ER&U3SH0>aDRh&}_^+R=@GbclZVM{hjjz6Pp(hn`2hF(ZWtk-B+dAO>p0mIqETY+39!dLByef@g9I<h&AqyCZj(d'
    'FsE?iXw)bdE2huDzuS3?HGaXFaz}qUAIvE6)#G3fzZ-uA3wzm*zOD!QAE$eRA5-){XkT~wGtgHF_>|TpmO48HdILCyI|Ot&ii^JR'
    'x?9ckU-Sp?Vj2SH$YOVo_$V9qQ@iZS;bwUZT+{KJ!nM;NX(pU0H*#&Pm+rxLKO*P;jsHP^@8KQ{*31Xm4R5)|qb@z+RY!>PfNhr+'
    '_+>DVDg-PZkyblJzw-xU{ljvIF^4t)zC-;Vb5eZ<_Ikn^pKFdp2zVceqXxV~18bVbF`yHT4W$V`H)xX&&nLteV6S)hXD#S82jzmj'
    'g1;H}pgKF$s1a~?UN{p=vb`1=bhmC?FIc2~H2Y?NO~=29-)UTr@dL+O;hsde?QlQ;6tZa&i^d4IoKaSSUkQ%X@O5qmMq!+E7}vVb'
    'v3|r`98bjluEZQ=TWvzbS51K&9CK2)cy5H8PjX(EY@1HNR(r|6>vB%hi~+Yu>|@CO@%SjuRqnYc-&_2f#mtYmyEL<AYUNntqL)cD'
    'JG`u1e;Yf%p&a!aJm_GKE&~3uV1R#NyoZ#zPC4gp<^VTmbW2>~J!(~7h{|MMq2(g9vMv8y^Ld*u?z!O^nhD6n&our5&(pXgt(Zy5'
    'l&ye+H*2?;0RQd_)BUBtz#MG>930;_=RWR1VSU5Z|N9X$<U}-<nd`wxh;L_^*pt<~uxKl_b-TlJEx*E-n6s{ck6=9so{2fI%bp{0'
    '{u>@1z=zBW@Eu^MFM;QusHh0{WEKoW3%G5{`yAm74|`HI=Nvu<_Oyrib=|{*_X73;%zRkS4mMe+kSj-r_uUojWTZnl{2KqKShEWA'
    'omN<*hB=gvoRhx<JhcUTTLz0pE5-Cl4y5Kua1<Wki`n$}OMiyzxy76`?x9<N*U*1S37keB>ml5a9Cf}3&xM#Sb0y={P%Li!L#aw&'
    'QEm$OVIH3k@-Byb!)q{J&|(e__Z-Ok9wcckM{0*3%u~y-2F=o_7XfD$4cXI1Ig#gY|86|#b=#|aOwcDi-@1Eh0_JOVFPm4UT(IMM'
    'Tb}6P`ccDwEuYp!f0BXE`M~c2_@2@4M7`9@_Oi$Q?jO1A%67U6k_zNzpE4KtXxlBzxh?XRtbhSU{Fiu4wwIdS-5KIF@?C2@v%^&a'
    '{s(i2V-7IK8pBJzf#q9rDBKcaAU&)^KaplxMOv?f*9Cw#j=BCDeNITmbsyu=qiloGUZ{SJ|GfK=JMe_9yNnkF@J`vpb248il?Paj'
    '=i9Oi7QdPQrQT(~N=o3f4d%R7*FCPQKa*DBg5TFTm7b$9qXTYjVI1G^x=f1bFd@J8m$(N!)+1#Q@6f+p##4RJ^b=ke+KSUIU{fP%'
    '4ur7k0I^joVBKi*+wlyn<u3GbPYV6}4*hR_tH}_g3bex_Vse9ZmVn_GWy?c4w|R-wNvZgE_7WsAi(ENiPBk--x62KzF4$)o;T|!)'
    '>NlHLZlL=-)e4Q6WgQLfGIttd<q$`1!%4tP@=Jb$;|=N+_nfbLBpK-Y1J+l);}^4h2@+qjtvVH4?zp!+(FN$BUcH38s#D#6`X}?p'
    'd<);I&o!{io4rRZv2&C6@cl)^i({c|S~}DHqt472uqlZt{f&Lz%^z!6fG^$n`y*x~3$4RCskarj7OCk9V)&VR6`lbXLdcJr|IhlT'
    ';hs_FQ0DY91`#F_{F8+Dw^y<8tQF1kB=TrmI=UUk_HXQ+9AG@G-#g(MrM2MVl7nU^eE-5Aw|t+m!n<SY(qx)+#a4ODvC?2JkE@u!'
    '1q=Hj+IGLOKNt`3Up(&N9C&M8{Iy~2F&_MdUzkfX)!a6(t69vev*dIZh~gY+{t&9t0{>Xu)y#j22Z6^CA7->xFQ9)D(DzF{>S#ZE'
    '@TiALCj2@}IE!NPL&p9ln)?s%&dIt~KltzL$Dmk)1TozQzCtcFGYab^AwIs3Uv3MBoMUI|$aZOlI$(K^{{Y+i!F0JO=jrR3{r&iB'
    'hzGQN$FuWXJ8)8$0_5e0XbRXu`XV8HR96`vnm$K)e&CCJDR2)7{F_<YU<b3(B^me!kXZFX2m2`kKa^`+q+&WR4RW_<kP1rx9-9N7'
    'LH!tRdm7<T25IY`*A8_H;0VO%-k8DJlfk`As3vTR^Zgly3x5QB;^Ch6Ds~Z{?B4e@QNOhAmhTNp265GKCREd7+0q7l`l?XX4{6$I'
    'YPv5^+TEGm#f1;c7Ui7_v{#;et|3`3Y<b%wN=^H*bc&v8Js{)a6}Sz=6Zf3eN+Y@gVrbvtJ@Czle*>;{J1KNgXqPje!tqVS@1W0s'
    'S1sI=eYo;HTQ+VSF$OrLWQ8IQH>@5o@*rF5P0p7+_>TMeFKp0vSG%2IE=`Ji$^-I`^*w)zkpIQ))DD#lL$gc5_}R=&<rS^}S~5P*'
    'w)TT)rjM}(@$2IZ!iH;>d97(U-14nytFLm$eJU1w{si$bHM(Qo`n5D@N)lg}yqh!Kwc_aT$=?9}*;0_#PRH@aGtwUVcd5nPwKJzY'
    'W`Z6v$JfZBv&h{35p52uVheUBbld}T?rVPdrKW3ZV+|I?J-t;z@ywRPSYHJ&r&zC+Qgf|hUcE+~8=<gXr86DM?Ond&%GXAGhWzT~'
    's!w5D%Sw83NgE9?q5p%Kz7F`ME&#6ujtenVzpwGB-3{<b9oBmnAik?_H5yBkYtu7n_#<Esi#n&*60mx)DEmT}RMvKK^B0%=V)YmZ'
    '!~>u7AJ+d?k1giJ3pnPt>@3H6hWC6RuknmZDqxL7rLp$#62@*qz2Y333iHsrctMV$ogVMvqhSfqcihtjyxt7snQ8s`%xjAK6^Jhd'
    '@WTVvOM{;P?quoASWcwVXA=0V#Fq0WvBB0R(%>cmQ_tAl`;7TGiTJGMW~%P@Yf|%q-$M}?X`{4Igh$5xFx#qmUZ=;^g1kyY{>Zle'
    'l7G(UZoB4k#wF-)`xC&|_7eA(uKFH{q7Rrp=Z##Yf(*pdCu?5CsbG^-1O1Ds_{?9UYkhNxH3O)xI`Y?X&$uJt&p?((-0zLFiOJ(?'
    'AVc*g7IdH2D#`J#jm=>aHNW2D{MfHRe?!2ZNj&q{A|F7!C&oR0{}#_Z4r?V?f6i;)DK>}wn)BCkOWuffm{7BFq`IrgT;d)oe7_Z~'
    '2JzQVXno}$1BoEsq_;ibl}KN?UOj{ftRL|C)q*aGUJRg9QL(jOgXWv|^B(XT&+v#(d}*wo=MBZ@#r`e-Q0LD6SjH}30NQ5E2bxX6'
    '7WgA~rMLE;^<29<WB-0e=hOZb;K_14vv#TfcSrrhJ?b$(p}p@{Jm$(dN~1R;z-6Ud)w!xT@aX_JI8C?qw%ppkT%XT;hnv;gcxK7N'
    '^D6Y`_<Y0P4_R%W9<}~~2)fOU&MY_kV`_53>T(YrI;HnDR+s!qEARL!#rR_MuV}A`-vDExeLrB0^BQYXV?6)Rokgop054wg65##T'
    'KjtwzujhQZZdF$}?vd;2#07nodUFcz@Y09A{es`uxu6F8|8jl=&jVcdQ{HQ;m2{s5{|M1X()REG?{Hw+;dRCBC8_BvZ*}Xg#^Pcx'
    '5%9ftJPG;$cntHSCF=Jp*6d|1NBky%pAFZ1>ZQgt0c^n3SqQgci|R+FcRj>;jm-haHI|>ZmGKXsm%{tL*G#WB2Ps7dG5b)*c+Oy9'
    'dw4B6A1W8tYZA2b;inpmbmWWePyAh_8uGF6ecCDmyMy)8Z#79#Ar8Q2UBc(e$p_*y&t-7~OVsK~?#Usq?XUFxB}M$<@x{1bTjO~b'
    'z`NqcS3^AlnU~<VgkvGL2kQWAwN;dOWfSRqR)~Kl|7^qyKA!iu+3RE_PCEFQLE@QPrX86}tH(29I>+Rjy%7)9Kbn6D@rPjzt`2+x'
    '<O}wde&AWU6Q2JnHd7XCzrS*g1X3?7@Igw70-jwRqULM+f%QbZhG%?52JtC}co(^V*UVe~hrSjuKV@1uaJPCRfGJrlmrthJWbD~k'
    'vD5kInwjgF#LxLO`2P~)Q%Y+$gZD%GKzY3Lx1hD=j~da+*#Tk*uu?YFGwtwDYF$Fb0pguczVx4%Z%W2HLH4O}vaseB{6jsSZ$tbk'
    '-ucoo;I6@R#kl93LXB1tpxg31J#wZ`iiP62qW?tx1NcGkFaF0F$#?lwjntHk95<4BMM`&fDvWAVZv72i$Vc#&TB-db`P8Vt;6GR3'
    '-_Dma?O3B+z1MJ2r+bMSUoRZ}v7Eb$$ARvHrfOCYV;}W$i00|!AK80LU*xq0v(W8bs(g199imjX`zJ#?Mll7IE*s+dKk~snek~6l'
    '?R%3edBeMJG3YbkQ|ld{=zP9TcoMY}tAIGn0M$JivSy9$l^S`%JJRmX2>e>VMtlzb7x*QtpMm*@kuP8Kt?s}9>*p=USa)7GON}Y8'
    'MMr9>0UW`RQT7k~eW`Y5lHi>zr!(dwN)PXNQMdhE9p#1oGT2hAnZ2FapwVJ?mRry{@0&&i;KTU4zK+Wl{2VP??gOv<+8@C9SkHv`'
    '6!{dqZ#3r1#`9v=d>Naj>%@M08thsCu3ar`J!m*BO#i89^artk^|;HIVU1viHN>Cu%OCj#9p4}KUqN45eP8nK7C+B`;}g&|FKlU@'
    'CY17|0}kYFi@^mS#Ao;Q5x-o|s8r4HzW+Y=fgd9t=C}Qri+*gTKfsr|OjB=RbDFFie};GW053TMUVY?4pnd6oR0sZ9>oadWqk?CQ'
    '%#VBqX(2WfyqhkVt6j+59fA1B5<4v#OA*XVe5HSCJkzy$uc2=Nf7hUI-iQaT{y@`Z(^!lhoOR;&(p1Z!abF2=p0yx+?f5EXU-^R_'
    ';GJ^RcRcSI0N%ajrvq>5u+8*=7`+v<-H~b5AzzdbMCGb9d631v{gu65&h(J%cIU<I3`ss$Z`T@mz>7ZcZCKA%>p#~(#);Yjcb&-d'
    'Aq9J{L%=3QLcxDqr)c2kfJ^f~@%-@&&sbwRw{JC}cDN0VxH&i}JGf8A6ns9F#b&B_<LZ2|d*$AJP3*7m2%fnD{Bb+Ov_L+HHRBMk'
    'Kwrp5eo^?fQ2t{yr+p~;#acZdrQ_l~O-CR*Z)J3-{}b=`vHuJ5=2){k?r+fLt)_p)`dwy%*Eael-Eups6`{&8r1xzoRLSH*%76C!'
    'pU-SzejMa$fWN)g7g68>k?THY%mrQ~w-Dd7e9?ua(VWsj9cTl5{)>2Wsjopk=D)x1M~(CKOdnTak*H0ip3hO!RRr&R64QjW-vHZo'
    '8wuFr?vA2g`K!dndW*dnYjoe&^8o%4@C?kg?W!w&wbwW^792%0od>S$R-jjDGu=~W?L!_6MN_e_^rcu_YiNI6qi)lAddiGWkqCUd'
    '!4u#(Z$UKmBCQ$lUWP}Vf5o5h&K7;l*MB;5h4=!`SA!gy$l2Y_G&pj>eQbps<NbV1V~PdXo<U9l-<_nZ!nHU3cb<p*seyQQd>>z_'
    'C*Yh}3LYqJyJKnEZmg3{(ON-ZXs?Cl|MT(n54?08|3|qw%=32AQ%+w>Za>O~choC4(wRO+Ev1p7|9Jf0?LR~u??qf%fhof@CdSk7'
    '9c-ajkD5G4uxB3o&X@Y!pgxV~+wn}yn7_W&<HZKd!KEQ!0WUlstYY@<%pA*KEz~07bhF~!`OERY+^?!cSQoFU0T@-Ap2*<tvSB%J'
    'uxZe>iZkWMU*Y{0>&@`|kGh-*bvxY8yZSpnyWHtA9r?gJKGP-x^{Ort@{NlnV%A->eKv$gS=y2v(@w+stN8oN{j$a=HU~e`%R{EA'
    '2cjyS*Ux<_)H2ujDsFl7CI5%_S&0KYy&BI%jr&=6-$6@m^&y8f^ApLRUo)p8xlr*M_*bM=N0E>hseLnoukcVpH-TFAD1YRufRBE+'
    '|2K*1O0GrGgAb}Ar)rp9zEWp83tBag+F~f#zw<szJsa<^vOeksFL)9(#-EiMeam8|bHxu~vl~b=?bo%kc;bu9E5E{%8s6y@2*l@d'
    'Jae21U1aUM|J3kIO2)_i8N}1(Eq|85JPMCItrnGxSh*}6@HU>ll%DU0+;@pyeQB>>?iXrgUN8z6$KJ<^3b4~{B&;KC4@P9NbL5in'
    'YkMlJ%%I7*fBkWW4de;&uWsJ?ZP<2AHdkq(rIVsA&bjDVu`L<!=$S}hU28(Kul4(5{}%IqfX}gB9QRis{(!%}?#ByjTO|Aki~*q6'
    'F#??(nL)Ra$9FkbGdTdi|1#e3Q6KP(IF8S8KTYd)ct_t=KX};4A@ELkN8=;+<V)T(8riZwR)t<@R=mEy6W~|+VF+y9b-BNyxtt07'
    'e1_^hpZbF@$~Nc3$xS;dcmeUsZon>fPrCicAl?;q`ISE4nICi9|NqS$0z~Y!C)3{-o{URR?}MQ+@`bHnjg57p4EnXco8uXMfoE*2'
    '3iPEN_tzE1Q=Z-ML1c6<!t=M>&;g%!FJTkBK5FE3J^O~Yx_Y3G&KLM#xSnywd=}uZ0C-A=_-A*yGXU?cx!^gm@JVR!t#JHDf_LJ~'
    'NkHQ&kjCLH@WM&qbo47chi5>+CIHW+rx71`bgYlQp23?-uuLA?Su6;N@QiTGUJJ+1a<^-xL%huS${+pH{b$OaOghBpX_&T3#HP=l'
    'bk}C4JH$q}%A4wtwqNnVasCT_Ir9tr;%1-al6jg%wB5kwZu)3AlRS}Grihyf)vlQ9e#y_Ye{?2$20krGb(->pf_W<^+7>6Nd>c6E'
    'z}%9=Tc7;{`TulAlxM<wM)`>Kd;KqwGAZ=Z(Ua13UcuI0ibnFt=-sd-Kk~(QYyD;Z>F4!2{d{I_j(20PVJ)J0Y7&#2%BD0{!m_hP'
    'W39d7l{@t1%lE0>%l^kDAN(tS^ANdqf_02B?m4sa^klOBN&kKf+VE94hem##uLb_&X93oeZ&fztJHTEu!+qahdD5i6ie0x9)leqV'
    'jYPN4;$lc!m*iXCruuU7rM<Mvv#9L`>zT%SlKV6DxA^*&wvNuX&yy@EMXvdl)T<MNIWoYcxo(3E@qhPy@Qije^5yqCLo9K-V<0y4'
    'ECh_e9NLz=a#NFoE)X3!-<*nRUCzVfm+|heXQ1~ZUcIj0qcPF*xYXF34B1@nGeNpoS6MLoHi=rx=5DC{yX$w!uL7RL`n&BlUp!Z@'
    'aZ)wwt<z_&atgMzR$h51Kp(<{SdrU(ozJ_A*HY%q<^Hap?zC{$+<nRb*RR3n@qsSaO-Tz+pT}I%FsXXrsbB3!48WUk{PFzNFV1-1'
    '&R`}Wi&t)xhj?3^RxX9HErZNm3-e03p?KzeX|Jn*tG7>g>H)r|346~E^$z#?Ih#!#&Vh9g)Tig^YpN+%cxpnoX-~ey!*rQ1O01_t'
    'd&T>|7T5dL#`Owt->?OpcGwZ(_(Qa{=aF+z5^J)waz#w{%lL-(pMks&SfBohZ;yN;7cSzh_vfuVcl%`cjJWayKEO;h%?Oz;ikL*S'
    '1*qTZU&?1ZKbFt~#_K@G{UgMWW4*-3{u(O`=9D<bBnBPJg@l+YTiF(U>5wSI{pK(1=jS^QZ~T`hfMbR#i5msJ!M6ZG^=sF6)~pL6'
    'vuiWae}!)vyweDH=f|1pw%5n|-Gqz$;q#qAo*c>(GyGLymPX`QSw1hc-0WE9Qc{|D6OQ}uKM(5<5RZsp+^@QxDTkGrR+-T^g#l4d'
    '(>*@et4E`>$d+gMVrdE{f2|K={p|_wkh<P+JGtHALQ0q0>(<(&f*aAoeT+GId(uiCZn@44*9ene?;j(c#XB+t-m%kIcz<G3Dy$c}'
    '+}V0LqfCFSgbTXvtC%w#&z=Gzi~?m>k?tGBwT;#M)18}_`PRUd26%oGoeyT5ltYlD24Qp#xSPkiYyg|l=zhPimtLdec~Xe^SieZ('
    'LCpaV8o}VaGR7w|_Lp3Dwa6p8SaT2e`i18S^?iQ9OJltd-c5NO?`rSUH?H9xx3vMB_CrR~Ay}|JH0?vF`!Ada#!vfq8Td!wgSz7P'
    '`Fh-M9}qv^>>+mO3~X{o^^#@_c)vzEkr7Nl3L1&|rcgZj?R*pea%ZtBCsL`D*H|wA`h@#U{P`S+ss=uC81MfB`?))h!EKEjw0;_x'
    '#hq%&1~;R|ZUBy;V!^C9R;jo<k1^K2R9qkHmnK-RhxObX$FGS1{d&*G-s;gLuxeJ9z(J@d8+lB(oeQ$+3wX0w<7m^L&j&AW{z~%k'
    '&Qd%-g7wT}eJ1)##JBJJC$W4=8Fj%1+R~L#YDhm8*l^poh$1h{vCN<LPd?2b_c!sp3)UZ~3t#fcW&T=s8qXtnxBaN4mFaT!s7-C&'
    '1jo`OM;=Qp*rt<|=`rwXCY3Y&x9>=8LtTmxd~J&TON>>_0Pi^y2@;a=v$?wT?>dp8&}F;S(&76FFv`E%XT*z@EqK#8Oa*!YJ_RtY'
    '9lKH|U@=Tr4-qHnx=nlL^cDD#N#t3(I3Dj5{iyM+ReQPj1u=%a)r2h4!3P{>ZMjDUb8WH)d4bPx#T>Yc)(^p*O^j!<z=ywMc&89k'
    'I|eC%-s{}$j3_Rjp0ufhJ92Uk*p2nS#_+d$y*@b26BYeR@Tv-0wPhaQxrNQCsopa7Y!$=vkm>(iM)>#jUIf5P{45RrMekD!ThCgF'
    'iEZr1UN+~aI(Q?u=iPcSwb=TYbcq2zNf5n+@e%|3I4Outy!q?6pT7ssfVlt`tgu!2rT-Nl{`UJ@`<xqNkDEVl?Y$FYY@PhuKCQRU'
    '$z=I|)K4$>)Z2K^#N3(u+~24a*S?AEwU?V|!@7t4Q+sJCUYzgyEP^#30kbIiyIyd&?;E%8kG&fIu7_SX_Ke$7Rc!tf{pH#oWHR2l'
    '+28lcgn2CZt<Tj@eP6AypI*KQe(H<Gha5N|yvJ94V{hLd*ZlALR{a|?#5=h0vsFI(OP@>N9o8tXpmu)l3#i|EJ>B}Cf-Yif@wXIj'
    '5WVjUr3zyT`23=uzv`iS{q7OJJFfMwdN#q&OFTQMrobufi!S55+w$6@a54?flRmihD#Pb`(*f)i<gNZJu}|xzzt%Y&>^5yli#<!F'
    '@bR|p0qp-2%&R)UETTah;7cty6a~Jw59;NuXBMs{)-zY1_4w)1s=Y23V3Xo>C=J!fu~m6-xb+2nO5Sa8Y;9lGxBg%L&6cr`;v3BK'
    '2=@J{XPf;7cC-Kav$9ot337!0zm2`X=FivnzV@yh^=5jMYP!dk?6BUWyr`kHr8l+#SH;;@g-NRv^tmvepU3BWIGzpb8a`k8Fn+Wk'
    '&pdTnF8CYPyDk@WCnI}oJ1%GTtsmd>?GD<fnf;cVA-2^9S&<HX-8!;yod#^pjqTTggY1_M@t2<4z;}kiP{(|8dcOEv_MDr`=Tw0F'
    '7UP;dfA+yoo8`~%3%(%z&-b{y8&CfEsc)UThL{X%bL)EvHe-X`S`FwTuEE$BuNd~vc{_zQcAn)H^m=C3pyzc4dN6)>V^^?txbFC!'
    'c@){5^v1r1+B%y2MJHh0w6XX0M=v@JdjpcNo6es9*Z=y|Qr!IG5A#z?@dqQ%bAA1%o}1;mm`n`Qgg<{4*0*odiK+czYMEs|thGO;'
    '=7VN_E39n#r}d|9WPj+ImTO~6aXjX>d;K5#;&sy<_Wz?=cZcjhinUVv|M4IHvDt18|M4IHy*uAE8DDOe8=6!nP?&CP7UzMGJ^u(m'
    '0gNJi4vovAfP$ZL!@>q}!|Du*l+dnh844T}pA4CpzAYEnaL(=WZSX9U3KqZzg*(0BGwxshkLjm3pZo#uY~<P`pB81QPqXPa172DG'
    'R{pVm$k&EhO#U$cSZifr{E_7klZV`bfByOBpX-OBG)n!8H!uDye)-ZKZ$U%%AmusmI@J6cGzqlGs=-ps47(;`!+Sxrr32BNgQs)+'
    'kh|e%4Zm0<wO)XQwhAoJ0`EO}oHe{J1z6>Eab(Lc<HtMDI&wmf4%%2}GmOsU;#o(}4i@(@zcG@4g#z;<uW37d18v`@iBiQjm<F@c'
    '<NHn0^VA~Pv9|UbVubx_jvYtAIz(uYA<#(6TlhJ4s+^<)Xr+M9&5P$p$34N=;2|_XLf^ZmXJEx1gZES@z-O?YQ<>m<^9sEttWSsD'
    'DEHh`0am(P5QW}IE`mRn9(pV_fR_Md^9>Ya0-nKd&;pBX^VhM$ZuDMw3oX3s2FAWb3{RoO-K?z!tJ<SS%FnijbECS?K?dL%`55`0'
    'Hnt1vKW5*`+4o)Ax>{;H?*Z9#OY}&BJ*J7oQyat88-DI&`3&QLtS<j9AyO46%S{QNCHQl-ZW%Bl{|E|SrwJLoGO)C>oK2nu$Tk18'
    '9<#B_G<(jH;Obr6H&_#lGTMkp7Zf6oh0$*Glo_lMM9Xnaiv-ri1J7FTFW%U5E!3S1^%H--8Q1<;f-%bP-3HeL*8|q81(a%~*zI~z'
    'o>N#uKooCFm+o*Lm$`88><~#d*YBA2sGBHb&>uj#A?Oi5fV@E0NgJLqDlDI4m(HJ_caIT7Nti<g&w5C&b1xHuk!c){xxPzhTEFxx'
    '@VYvB+#xkw@W`jjI^3d=X@h=@9lJY_Yqy5=1Nk}Fu`)Ho$M?>$5qfDKqG9t4Q5vJ$QU1Toec5*6%ChYToiXl3G`4v(*z`~Z7}30('
    'L63}RRsp8@`WrJMGnEn&cCCHR824fCS_UDdvWa%ajLm32O#8UEK0Eq;H%M`sfBc5#uy=s=BTI&?@X;RU6mvUa>$@d$>}Bh&%)8Nu'
    'vvlc(`Nn=Gsehf(`NwaE;940}A=qe)ZVK}<A&Z56E82I1{o|7rOu~<?sO54-)+p^a^DGgBdu7$qp5MAhvJOd8(%Nia>&4B8td7(&'
    '(yjiayVcV>9?43&(m83dbxE3;wD6X`-;Z8*ByVzWy;5t@Ta%CH)=K1sl?JKS?~fiGmf~w39Y}wDxc=}~y^h{y>*mMu*6a_Vxz=Ro'
    '-CE$NLs!(z5ZyD;#nT(TwdqawzuHdWW8l#GuH9~@mwW5D`F7jwRI6_(cvPQLvIt={(3xY)P%QJaSiiJ)XkV_TnI_4~(c1^V&v~c*'
    '-TzV+B<810^Nl^(=#w|G>Fjy#V2zdv^xXEb*)5PoS0b4+qwkhDH-42Y0`jDsNrl!aefh!}Z1hL82UGmKYFWl2^DobWe65!9<Z0#5'
    'U35{e;F=*Rzav?K?F07bwBnKnM*E!h?@*0P|4sWPWq&`$`6gMV|E4jJ{8~Q+mN=eC>vzREtVl@~9C|Lv#S}fOBxl>#f0Ol5vA<uD'
    '9HjM@@AvjS$Nk}QoF*@>_`3StMOOh>^kTV8w(FfR39iz0k=bnJ(L0k&A{|y4E`Jwa>Aa3`eH!mfb4mNN8LWx<Ux8$nf1@+mr!(t}'
    'dhV61t!o`#+IEC<wN^6Y58Z#w_s6|Rrn05DZF=>#bx)b^6YCAK(6Enae#l~5*2B+zmG^sd_`a4mrpIN^WnT14XMwqnxppNMeU88X'
    '-4D;ZJ+J(~@H*rpYkogYdk=g#yD>V7_j5^OL3jD}Z<3!RUqa80n<rUg-dBf_NAtkHzib+t_k+3SYQEoLKI`|-{K*`~%)?*JQ_T0F'
    '{rliuYo`&;M>%(HY~d|-z9wDRSfdqrRq!C``xVby+#HbyM0?b^;oaw%R6Tt5=)9L5vN>w|d2z*_5Y6G0%<Wr)4cyDE{;|7TQ#GHg'
    'QznDfWU?t8M{a8Qo9qYj7*7-B8P(rj4>Io7g=G7#>Ail@Ip_OViwAgG<iW4^4YEz>++?P-R{FD|eb(eGZb`rTd>)HSZv^iXY@Kwn'
    '@$ansuKulhabu?Oq{t2>1GF}%dar+~<(cTikW9np;dOZ=XX56$f311J{oNVno%GlV`h1dU?!q#0ZH=>Vr1vAwaJj4cvmJTs5&4OG'
    'MrC61*rIDx-PGv5yhf*KG517{$k+6`3Z2K${xSPv>A9IT&21rkcFFD_nPTM1qrHbYnRjb<a}kyup}A1!n8*7(PP;io5zM$9L<Ek0'
    'y+Sg!;`$`VH?Tc$9gQo^vbc*#rn=9zu$s~yonB$9k$rJp?iVrRoq2T5D#t&g!TL$|?VfDm{B4lF?8oWe4z|mz-`lJGi0eqs$QXEE'
    'M&7%z@e!T6)r)>UW^HaXmNV<Vw^wy83pBsO<sd`$)qu_fUw2;4A>%TznR;OzRC&exgx~ROuVE*}=e~4!qO);qevlgw(UW3})4Og+'
    'k8Rlg^y~DydN)V<>r4hN^ycesM0Nz}#WR0SIy6=;Y)bnn*^4gElUtgSZ!q=lb(f05v5)z{pE}Oir>N1~j>!I?xum^Idg?Ul<81lq'
    '5x+azM7QdlZhj4&hq<R@=myur)^*{q`}N`~3%x<MWoqOeJhGX{=c>)>ux|!r2j5bc@VOXX^gia!fyLER^_||mbnx6XeMe`kel47_'
    '=OLp8;eEYn>Tzs4B+Hk(xmS3tRtgh3^Yk5^5t56z*Kjku(!E0OKr#;N9XyZrg#A3oz(HtVcRXJI;2Ei*{fsSr@2BkXiHxP+7#q5{'
    'N)5ZO|L|U--;sO`%bAUvnhk2S_x0Q%(zLu(i)6c`X->QAW!<Cq?i!gZe{V^C(cID8uQ{6bNjkecyf)MrXwK_u5BnppaF}FTbPh|W'
    'Q7ONreYT#m&ZB)_EMWbV4U>i4cpx7nGwOF1B=c{g|LI(mFa97i^T+)e*?-Oa2Vw@a#&vK1hy0uCC=<2s$TD8HzDR!3b8_&ze|@~4'
    'VOx{za<}An`S7F2*CZd9{5`Vw#HZoC{7Eta{{5EyrVQ*tj!N>oO|Mzf5mkHM50mr^5zgQ|Z%D>$XLP39JDh)QYeO${T;jv&kxxka'
    '`t_gs=9r;zZb@&3?@4op`JKSeQL>4Akl>w4`MY@?Bj6QdZ_=D@NjBhqBo{8^YrE?~+F4E02iRJqV+x4o(!BfIaiw!hwr9SRS>&f9'
    '9)W$EKKgUSg^bQ<Ey$++1KV9>{947G=sH?UC7(HVK)NDc*2A~WAfmp;{@ak>g#GKo_R#va-VM#yYM5U6A-gG4Ta79$oTnU}pMxH='
    't>^T;8h(4(<~2b4ihRF}d#smB+3^5zs?d6^$Lx=;=vs4LasQKB#2I?s(HS}#o$u}bX?mgG%einMhn6IF&cQeX-EX~bt_L|XDlcjL'
    'ogLX|&ZN6q&CCAn_eWTEj>_Z{bx8-1Z%OY0Su+@ujHGwl_iwvH^=)Tt?2!BsJ(+mMMQ7Id9Kk=W2Wu1OYpul&?rf^X-Lg*iVHxxJ'
    'zQ^ApYe-IoWzXF{MwX4_w(PI-ZW*haHYCT9iKO=q=AC61Kdb)szHD?M(|8T;ZF|im|B37sjoX9#)Ur?CZ+NYHyK6nhXVTf-A)@x>'
    '&X(V=(oTF1Y+ioO_5NO=y|3oc=)#D7GxuWVi_aJ7{61`DWba7lh)>M_ZQE4$YZg5(Qx7^s`wR6Obd%nPSeN(sxv<Wc*wz@23q6+C'
    '<9M`xBk%r)&H-XaG{5?sg~oMqUt{(j&spb*_q&n}qvGpRSl`lKCfjA=8QCjm^1QPG{n_lxvlZ&kq^9HCe35yYE@rcNb~<yii|428'
    'WR}Y2oV=5MUeNWaS!R)$&!?%y<awH2<QMt;crh90rZ3rVLj8Z{|D3!(^UZvFJp7;I<roh7Ukf@V^lR34+N8|VoF?PoynEvy-*znl'
    'CA?g@wCBLnd#mks3kc*N5J()RC7|C}?oV`|^ZX-~Z+h8V<Fi+{G8{QO!!gM^&NMTgyf{zKPxPj<H2ss#P4lyt@noES8o!M5<7fJ>'
    '^dg<j&z@)5yfb#5bLsISwU~aF+d0lR``w?hAD8C%$jnZoLG?J?<Q)lXx##hq1rWk#^?lZLyLp(V_<J=<ODK2<6-gpp)VH`BD#d{$'
    'zfUUlb6h0v(x+LH@Nc`fcHbKx?+9Je_HTZ*`(*N&G)gEeix4WAFl`CVsgw#Q!RcrrM6N>1k<hgYAGi0_w$u7mCAEyu@_4XUrU=Ga'
    'J7WAKR-I90trC*ixO*=r>EW_>Ykz(8OEfp{^sL!#!l847=E*f6bEde_bLAopK)<b}bl6dcc(v-2?>qjlYk@>Y3!#fWnrpy}9}Pwb'
    'xs!<xx5h;nH$`)X`S2&(_NfR1X}PP@J-=wq7$hX&Ql48AE*=hAWU{o7thKIb)-`}YC5ma6R;|zcuj0mpjsKa_8e4yVP0#xciNzy{'
    '1{xdxc4>ZF!e`6iUMh_e{Jq~#;jWZ>b?csTD!OFuT*-}nHSd)Kun3;_F2IoDQjMvY18BwizO`wm^fkM>>lQxTQmxePIg55G-}>nJ'
    'Jq|~IHgl~He>Lnk)4$%Tx#34M)#|&O*5@=e{G8^RZ>7)Srn7E+R&ULZ;jQ`Ru7AC)z2bWH)=T9Uy;AMB`<{RMNS$E{cx2*{>)w27'
    'T-hw#&H7b@EsqVSa~=0D2S@{Q*_=sl#3@0w#}r`V{Wz`E_GGTnUT{9g-MmNUrPsJ26*qKR05W{Iw1;{baw)uKxp`^b+UH+yB{E-z'
    '=U*RW#(dI_|9HL7HD7eEF90RTB)m1!(KFzrn_ga>gA39J2+4m=(&y87ORgZ9;oX$m{aCxr9?Xl%K{u1xPPYmmVx1L|h|hLteWJ{%'
    'h?&pLV-%1`t8EEGGw8x+cSLf_Bu&dfN|eru3GI=ZLkeNZsSZvTy)1{D(&so$duP+5abT~vjq41V05_fF3cX)$ZGn+ImSs-<HchAE'
    '->K5tvkBj2SD4nLx3uM7I2Ei?SEXjEk#a~C*H!^wrnVbqS|<U@Kpwbc;<t98^Z#)O$v&ifkZZ@fAuUL*mX=#bEw`dM_36Of<ILc>'
    'Wa7|SV>fXjYiisBm1=;D?l{v8$vyr)x5jxS7gAjZ7m?0sDgS3QAoIaRimS(Jo<lhdz-i{|#p(fJIeIsb!vnO>Cz;uT%!bqN9>PE^'
    'c3bsWX#TdO8&c$6(Y`3<=y|K@wzisEsRZLb2Xg8}|E`*!y>uv4UCOhZiV0s&63oI~!sjY|;O6c_-ga11!di_@he3u65b}~tRUU_$'
    '%iL{TE}ci+hu7}teC+6acy!<0@T2Oq%$ns=lXNWyolq~X_l?cUpO<Ohq>&0=?vut`Zzq_ZN$w%my9}2@uT5aa-ruVb3Y*otIe)T&'
    '4(#ppwe%Uu@)hZ#nNMeO$NOL%(n&kWd~#z?YJcsEo7REm;YK>$0QK4`^`rNPow^|te^0ux9+Q4}f=ND8a}x@ylKYI*mO2Na5U#o('
    '<oTtg_ajntZ}J=Hji$P%q?>lIBd(I(oLy(#YB+4^<N=hT=W-ZvF;F3zaHz1bAL+2{hSQ46-ygW&>T{aTdOuFFm4{yUz4h_oVJ|gB'
    'HnNQ9q%8Q!isTLH8}|y(F<<ZJ$u7(HK9B;gq{8X9vcCzZmUL<`yR0jH(1^&=hL-DIIIXGNffdOtzgm*B)FJsv_Sdeub?N@OuUR^5'
    'hhf~j2az&HNHk5Z#Kt9=6A2TjbWUB5)lTo3(0L?PpstOkXtmp(oCcsdi3tY{`?*}b!j0Q^GjDCdI{cFYiSgW#tNTLkR=WCj&R5^w'
    '&&^K-6{-w*UM2l|?{>mYjT>9_ExUwl44udSJQVE#gg9bdd?c4R$2OROFLZg%$u4anO-ghBerkNmy9_z4t3xtm+xI)EagpAcWm>iV'
    'P)_lFlR4BW0Z!w^rKQWXUy841o=2T#;B@-yOZBb#PyKV4`it~5Kc`xT2S)F}n6>P32KY^%d?VV2t<N_30KTke+1&z&YeKT`1pqUF'
    'k4w$l7IdIuWO>}V4|H(3L^|TKA9~Og@7LDHa5qTrZ)6|tv^}r(_C6$QyXzC#k6Eo(Nx;@gC45fkel%Y_tU1}7r%{S*GMuAIN3HuR'
    '{QhQK<YV~CtKGuRB3mT`I2!gSeO3l!Lf;E8iu`THaIO|Ypn#fbh}IvP&vO8wYWV;wH<S-!g|Qb=+1LO$m2|+6^afI|`nQp}1N@8p'
    'CDMPs1<xouq-$DaqxIraf975s&L{hA)c4ObKw@I_PFKkq8+P)M&iS<WGW7YimZ9^Ic90S>a_N`&YY4?K49Et$+R&e2x3B?793k^*'
    '*}pM#PtQw9d_;ySz3)FhQrY7)O?G})AVjbUCm^To^ElQGukc3p(v9px@)=w3EmHV*g76RT>AXkpe}!)WTXA|*_PqHVd%g8JVla8Z'
    '=jccIlG89OU^MA|&XnxLsh3^$05@U?hVfa+mnV6?(GahaeZ6`oz8AyuFfX*H&SdZJc`g_Ltl)bC2GEAn2ehYHrdU3A1HKg5z}%RU'
    '^a=K$(!019&NuA+8|j)9>~r!n1+YtNHY&epxSfM2&Scx+Xw67L<TSWjpf5=MkKpektWR=*WMY4`pB1ygdHH@nGccb%UkijFw;A`R'
    ';m{!D9?LV5bM$+pHZh-dh9q5Rf48Bp$ljEA1&{yjefb+{H-zVd>-I{oTz|d&SO<6vDJ>zjWv3Y5@thNi2>`8=*buMJ4QcSnW_oWc'
    '#J>aiW~2S+dS1FlmtWpu=OHYkd$6;Ojj+-8vBnr<Cq`@orTatkcn2v8-k;$X{COzc&$a`=?&J?!@dbHjJ+7QUn%+`*(w~S)cvTdz'
    '(0nTh+x@tFRRDrCM|p&l9YX!Py0@qOM*EWNW<8#IIBgo(jOHFWOZL=Ic;K)t>%CqEC^Rd*oSSd2e_@lg5Fa=+`bz&7BeHGFMMo)y'
    'KSS@rR-n08=kQfx5F}qJYx{hdbl4#CGu;TgjD4L_Ui*sLHdqMc@oeA)-|Ay+%arm)&&s{RwyN<#8L9;TrL&-SC%@Of#rT`g38D2r'
    'WMiijz7u!`or#%e!7`$2IcPHcfd1Vj`Ev~IyN2xY!5Dry*>LLL0g8a|H~kv}*Rj*xuLfq+X4yyjY1_%!K8?g~TMOfpE4w5N!!Tk0'
    '7@z;%=A5SwPeFQ7&X!4qI>$c)4QD}|(|a{=AWq}qU!(=)Z~8Y3E&1L?ljn>O$M$vc&Eq|pu>XAcRY)g82Y)w@0;_fy*8I&`(EFaD'
    'Klkg$5cU1Mh%}I-hm~I+pSm*Fb2{{EHh5M0X6a4b7q4+An{r3Qc4%Lv2iNN1ew~JK@qr}x(H4z7?Nqe=KH;>q+Aq$*Lt)Ld()0#h'
    '4OuDO<UFqLWr19a)EviYe)k#5bDF&kQ}y;w_h=B83PFJbIQl}tj|?P<>?hKDGzJ%XBrHz?SdmZu1Yk}jlo0H~zu}z3Rp3P-U-2;N'
    'XCv3HS@$<Ts@cErag41ATO{P`2#g52G)1;j;QPVmfd6n!gt*-MkJ}b(t>e%xnC#}*25M}r0?dKfxwL;S)wnoXptF(6z0>3Oa<!&x'
    'tC^8ah`Fl$q3tdcON@z|d9$=jx@MJ{Iz~SP&)#aNOd$K>?h#%mq^nJSC~@3kzjI;dIqse&e}u;DEGvg(FXs<q@%dCt53rM=isgmR'
    '#8{VPkltfhSC{-I3yK$dW+in8y~8?LXG7by>Rylc{s?trsyrfq^4y=J$UUOAj_9{Ri~Ld=569eB!SmT4S?d@Hd}SVUy$iTIJ#*0B'
    'S>yP3u=Pr?cXb|*{?&W^4sOr!pcpu}!0MpWcx+q_HbmiIDXQnJ?_>`CX#1LV;6}$-Sht%!6qdz5kHIBDDb)JV+;WciVC-F#!VDC|'
    'tYTnfyar}1y9MMZ0OS1}zj3J&)*|qQ>1^LW_ipW3j_Wn;UxRlYbRWdoiYz+~jFEFu>HL*pKgCx-O`PWK=ROjhA?UIFoqy^T;^#ie'
    '9}3<>#qqKNO-k6q;p^7R>PKohzt%QfUbapB+@6OH<Wi&dT|S!ahC!tC!o=|G9H6zwZvsQ3afq($uF?!^LMh3I18DMQQqHef?{@F)'
    'UA-=5EPg89)(zRGydM~Dd;i`;mhDs8tC*wu+xwlb*Vu&N;Xxdcq13ca8di%^7zOuDux-?P=(RbC&BZyIkUjmcWK9r1RWh!ia!9<t'
    '#h!|;S76WRF@@y#BweGkS4%@~M&-Bu&Yb7s?hw^mK};uN+vxRUh^*)xkr{5_GpT*nu;N{?L6Ty>`mDysef2m*w#S`s#&qbv-?Dj$'
    '2lsA(!8Ly#8}}mf5|mno#sTQwYh*2!x~zcwc+s2nNE|NltlZ7XGQ6+v_H?KO?a`jjnmzp=%z;&ci=6vXL*#YYNVPKZIga6lb>eKm'
    'xj)3`^LIYP#>66b^V0DbY|(*LE|(xz`CTA`XrFGx#^Kz{32_T!7b%-4cz#ZwAH>g-<>&k8Fkuu|Zrdy8>1=j_Ioa^s%X=GJAXKiK'
    'bT(sR1-pNgj{U|qG<s%PzrJ4nC+tLPP6B9fC{JC;hx{M*9VITM{T@AblYjL9A^*l7`X7@S`kD8Bp#=~B**P=!()oHWmE1-Bhe(O%'
    'qw}UA_+)FB4wK^YZ*;*YV%|~~+%r&j+h?0_F2a<7q+#3M+aQ;(Q5rb1m@~K4YuQ;a_R7`1fi8i{S|z9YO!|{%DHUs*N6(>#$Nxm;'
    'bT*eSmM@!GdqTF-?A^@6N#>pJxt!|U1FutpPio$o)+|%VaZb$AgG|n&h?Yz_ul5(haTh%gf#2e*IdZL7q~8C5y%zSfBPA=3eP=5c'
    'wQUBz=i?Y}oZJXsCuhnc93j2gPm!$5oz!O`S(y}HZEVG+WK2jLo@J9iqa+_q$)>)VBRB8O86#RnjL(^L6LQWZt0o)4x#;pnDQ#Tc'
    '#iL?kRB3HvD!XiJk2S`}h@CS=`by3y74>@u3WLKj1(Yn@k5`pOYuhcPXX2iBV~m$j8?1xp1<&E!j>b6|pEi{Ljk~Xp{NyO(FUH8('
    'sC%jMp13{d5BtXj_MQFg@2;Pr^wwV6_Z;kjLnNMO$Np2CkM{GnY}?)EX)WC`Xa+K9+l(z`g09he45ewbHxAR!)VcBbdTw(0>}5ZF'
    'OF8s+J=P}%%?s!CM-FniwAabLap+wxIm-sVMKQhV+&^2oeZ{mJXoMqqO#3}gq4Hgo51n9drIAx?AIYxt=&UV2)|V#jqb*8?IX}ud'
    '82#RDvi}TLW)HmMa08OG?6T7@eU6KT!l+z2#@Suiqg<wx;rz33^^{%c4kNEXl`<>0b`2}HOV3~qAF<C63)Fr?)|QpMF;i;@)|CDQ'
    '{+n~P)%Q}n+bygoAgI&v3*aglKhhQ?{W~zV*(Kw_-DyB1#S|N$Ca|CN8Z8ye@Ep;6Pb)phYQ)uj(r^BBGg30LBUpi=`R+PNw}2H`'
    '2!+TpDx(D(P>lC|e;(tsa@I+4&Mlv7htCkn1e#mM;l*F;o)IG+^>J2PUlWjkA;ws8(Ui2?>6KammB;@dF;(aek*D|ZQ|n$adBJmn'
    'esoW>QeJQseIMn|arcY;K5l$W&!Wi_omAW$NZbc|p5%^^HCV5=*SPDgXA4>1kn0?(v9j9O3QGP99(sftik;Fcx~$SZvmVFP6sen?'
    'OR84fv(yw+|G(A^ns|`*@(p-##(tObH#)CpMb1Y4R|^zAVOyBKpDQek6=&Q4=ZJImi!m%MG_wO9#b8btE7C;{P~)sQb|<tvMz&QC'
    'iTNn<@8&T!Y;vqueIJflBSuC(b^ef)&o%gtNUmrGzlvj=Aliey+!iW{P2i{2W6Jv!)+ag6^<W$`4>8o&^P?QL*jul=Nrhv><ZH&2'
    'n#K6pkNlrUIBeP%v}djp(M4C$ZH$q(%5`bo2d{RlBJd%EK$3MDaP~u#T3)LOILQ0?v`deLrYFIkjrgNso5s#f%KEiF+lg52NSsyE'
    ')7+Bdt>^mpc<`WXS(oqI&xn*X->+!`4pyBN!ND3?8Hv-sezW%#wkh~M@54*;t(r>MN05`*#s+dC#c{Ic`Df3V7nQ&79?k=l%bIwb'
    'J86Q#g|7Ma_MU4llkdm(AfJb^xF|z5wr0#ZwD0fBSfl#X#xFm3-(Vl0W&p&;#dnlTbG~?9T*t(}Lm24&qkHT1|M|T`^gchkx2mP!'
    'd-HjzeNEDr#e?5+tU=Y8Aa2FE07FZW7_*Pc)(E{vWocqG-#t4T=Llqhi96n(y%@dm(_9UYIRjhV@kpm_kv~IS8S15^PSWT=WfR0<'
    'd|*er`)Q?p(q}43#!7C^1r-bVq{@~UH1ok(OsHeAY<`gV(%AA!PeC^%$~G>AF8jb?E|@0C%|mvZ-?IN!Oe!f??_A0oJ8F7!%pOhn'
    '4eY5C+o6ot(LP=;Z^?qo;Ab+_V2b-!Mci)eSD`(K!>=Wb>$z&zk|Ks%1g6ROzp&XY*$=x?p9A0wjBlKOoKscx3Re9t#%W<Q8{lLG'
    '^`4eX7JgOx3<~r3usmMl(KMEgYeOc2MN7xlhiGghYGBFUdT0lP>Ss-?>hP$>i_6&`*I_*)uQ~Hf?C>sT4$LFXS!(J<<5FjJ|8<bZ'
    '9Hf%Q6QfUK-$&z_>=>kuc?n(8IX*u*5DWow5?iwKK=jXb#fh?rWHP81e|N)iiy%ic0>+-7N%ArwE(4qNa{b-ETp8<J_RqijNj9O5'
    '$%bpmt@k6}y+nR?FJZjlJkY~+PtFlN+6x=e7g$q;xiGX@yoZmBIouAtBz<F1eyG^s47C-hS*5y*f9GHiCFGNTU{n7vw*Jt@R=%;F'
    '=L*-W+wtX__!m~}*Q-95*TlVG%TlI`K&*N|Ivq5-<frX~N_Cy2OO=l6OsXo6&T+U>-t2v$e0f|4ny?o&HQDh#j{<74!tKZB{BLwI'
    'VvH5{_PbjPeE)uDVUKZ;=2{3ZNxz1!jfuhh?uX>g&*CsqdF95(V<PwdX-r1jAtp}~xeqsyU_$pqT^h5NF_<$|kDY1^?E2}%^LF?K'
    'tAx0NkGiPNV8!(`lCvw(`H(Xgm;W=hQCl6i5nS7hY_95Nv>Nv>(C-I*kKg^FH_wQFH4=M~YoLUxCBImFAonZRE@JWC+U5*mlWndM'
    'b<RdMaIMM8mwfm7VC`8@{W1NpdUlA)jS2M2m)y_ZGs$<H;T{W9vww3E<GH|d%uo+iOxUB9AkI6?6dc;qnu0tpao-#;;h(5C8)TTb'
    'VpnG>qSkr#o&6WY{cU||&s8Yz2+FKs`gmp;Tr?OQZZHsFaqe>y?F`+I<u77xq=)*BqxlFv{K8o0CA9rheJ`zt<O9>+ieg@Lwu+Gm'
    'w%0uGj&|*TF3(vm<q(e;CB@K<4OxAP#!3=uA5T^-%sw{OtZ?Fr8Z*G&B*^Ue9Hzv>)%)Jx>n<O+PL3Ih?nlgVGaf9N7LDfrtSDRW'
    '_ZQj9@fdq;cf`q{hq(Q?XC&hI!*d#kjVY|=eX=L|mhP$?_4|Q#QK&)<1!w{-sG0{GgB->!VD6dPaX-1{iX2By`M<-q5U&gEnUO#D'
    'xw#6)aTD4!{{4ZmHD(`%eoOmoiu<$A*4U6;rm0iI*9kX~aNO*qdCK~PdX9;=^yZ+}6%HHJ#QAjYV&)7OdUrJ;-8z++E1tc7aNUN+'
    'aT~|QBFO$BJN!29=RWJ!_0SQM&C4!QBlfVqnD$d9j-x@<%18}y8Z|AeuhFZG0jl{-Nw-0Bn~+TVoS^Q4If9lNLzpEW`%_{G#-50+'
    'w~P2CB$sMk)MTI$3uGVHdzyYB+~z^IeUL_3Wyw$cx(2nLW9AT;Npl&+U7#Dzko~cr7VqTW!}XqSezM-R)lBd<dVP?uTi4%)DbUt6'
    'KVGk`;_E-U_8(ZTpYRJX7J%=)MonKjbPq2fHp+H+43CQ3Ct5qsvB&@?-!V4YzvLG1!uz8jF;a}F)T*|5FIf2SNZd-ba(E(}f%kXA'
    '-|wgI%p<iM_g_wJ#;vq!A6Gd~YF(IHXG}67#s=Y<N#I`CKUe35_T_%gI7ZAB<WY+KeC97>N?kO4LhjsWz7?_${;L|lmVcMyDAv?I'
    'Eqn>K6=$WS>uzLBup?=2(|aks9jP<Wd>CBAdbx$_h0Ad<8qKu^eamt@b}kL2sgpmG{{2I9p6^H#y1m%5EMM>6S8(L<b!zhbkgj-?'
    'S7NN!#?NYc^J(ct;zzFhJM&+>#~e2YUPnDgF}0OHp@wAsBg<yB>X11Gp!`Cq!QeQV&f|LPzss3`|H@k_eT02ZzQ5Fna6A*Wbcwz%'
    '=M`E$$>6x(^E*6<YqLEg`=N7Fwm;towH7KTf!c$;#OX^nsa05+TK4}q-*<NwWFIk(Tj_^ckh4vc8Q;$__HAiWRrVih4no-K;-mcO'
    '{clH-=epy@scw9yy8JHx^vby<yl?&f-l*f}TvF?^`9GXbu(1M6tL`P$IQ-}gCdLzO+mA6Z2SahI>#&P47(-(dK8|l`?ka7=^)rz='
    'SU2@3wnw_)aU3X)^DD?xnVfC?n;4qp(PgZmy(YXy7ml&2&wq5U`23Zo{ePVQ3ZMJeompSuEP!7iTpLBrJq9kFSLDV{^KKju*w5pU'
    '|DyKn9^W3+V1?y{UBfMHZEOtAQu&qM_s_XM|GNH-_Sr)@8It{Ue#181-F|1B8rQYmf46_6o0IPQ06!m4`G+w1wOK+u<B!V!7+*i!'
    'm(O|1Wm6V$t@H9Scd{?(-1A~Fd&x|nr!U#;VlvK7XD_MA(>y)NInH!E8|PEmmrORFea>gIPCCDsrSh}cBA-lL>;3oqGLLP{*W0=$'
    '6%m1Tty)epB2HLxm@!5%8F>XJlGlu~(k|0#v?h@ee~zYf6^+INb8WyZ3pOa-)Jroil4iP&if7Xrk}Mk_Q%JkzZG_4_C$Lv20C|Ke'
    'LPl?IYtCfDtwj$(6E{~iN74~Mj-Zj(Wt!k=gr>()Aw<Ns?D64RwuJdqkabJ<g|xXbYmGD)6Xw)XelglI8r>f_F9Cxp%?I8|Dt>Y|'
    'yBQgi>Z3A0-Lsi!ebtD~Tqjv$j;I}k5!QV|1;GQBS;K&6eFiPRv;IbeL#m6m7Nad$%cC?&zSm%!vw^!GS$|J5O+8+YxZycgqqKJ9'
    'IcPX&eml*$9@tC}iJqSA&&jF^e!~$|ZsBVEmggm4z}$`p^v8yqD?DjNpT<X)EC25pFe@!*XppLC!^_^(LNnIYOLU^Kmw^o9d$wjk'
    'xWY@;jEc-sx$)168B7>F`W<FHnpM^u?fmT(ILfA<kF3tHZz3=}<|-P56dm@MIP2v(Xa0A+Dz$rU@``geFglTk<PFNXDOV-Gz3=<C'
    '!i>g%MvW<Ef3>PR6DlD*)2I@J^YngoZW}#3s(r_nNB7+=bc#__K@A?a|LyNexo2)2JV<$w2$?~vGHS7O<ff7R+w@6SW($KYXI7zY'
    'Rti-J&r%vpZiNAQn&GJI&LCFl-gP&U4c>J2U<JW=hnxJ@q_~o~4iLfQRaB1+MiaxcgDlgZ0l`pP(SD%wF6%PAIVZ&u>jhCsuHdQ*'
    'dxfsDLo}u%tTqx&CvDO3=aqJ7Pm(r3#%Tf#+u-J3ote#s){}XKY`M~U2`eti<%w994rDRyJ#HjHpQTw7GjhcTtFB>rL!(NPV>rWK'
    'oPm*6x;Mj!_O6gcMXm;=y;=e~{szV{@|x4UpM|k&6KP@0EtjDS!qFeYHfC79Nxo|q(JNT~$ePfITmC)R-oRQ4rb)<evcPD*Fiw^a'
    'v|sspVWlIv&Ik^=MzsW{y@A%<EwE!_o==*E*hHV?b8Z+0#@JcEx|@2n>HMwa4NAvJvzW^La#H^YdIAl;<eclXMDv>!8IQ<Q&1VmA'
    '(_w3n?(;G0(|ZhRxxPbZ(@*{L+qtaC1LrYKZ!f%VzsMp~-~XxOIWi{YVM(QzMBrLsW<|Z$+cj6c>TCMf)Fs>ufc2580IlJyD3<uu'
    'wd$>=qvBy7T*DD+ecyeAjf<HGxq1+lII)fD+NL?xy@xmos;K2GW6qJiS~Du3QuXR3%+GpRe|ve-&s&HdTT3Im3v~P+ut`+83R3TZ'
    'aP@b5g&Ido&tM!J^*cZr?xoUKzk9(4b8?lN#VP%--f_xNS$TJR9yBYhL_Qp@;?T`R)LuY^XE^Im?<sqR8T-NBjYdWP_tz%>XYoEN'
    'bbFUlr|3@`v@ZtbHtmUm8gu)ZJOo)UJ-)Yt*^}y>BaBdH?f-C8pVkLV;iS{}{bSdcn_2K&iML-mTut*RSwj^C2(RIoy?|vX5?=Ld'
    't4Z)4X5YhG*Lxm%YkJ*JC!a67kJRy{vo6&>-re_lm*&JPOzXwfWZ+*;gYIrWD6aRvuk<<ny(r2apt;OyWNW07Ff{@D1GBt^-sci+'
    'hBfY!4Jl|J$$Z^sxi}JJ>GgxUr)Kz0+V3&V*`jiyy6dOkk8`guqrIP3X8`M}$9o${^D{4!CBI)kG%S-yAV*wd#<V9}Zaux`fM}F='
    ';$~_AbChXp7~D_ThS_VZ-2{E(o@|C0I)|TZr=g<byD^$Q#(UU7_K0n6G|XXik({Icjgfrtkjw3!-|UdRqnZ7h_Xq&4JQyiPKXYF+'
    '7>k!xdd*KjmemzAce7|Wa?<Fd)}JvNHuu|V9)kC_=P1GeV~<atUv4x*=P%0*DJz{X?&x0R=s!2=f?SI-#cSC^`(ZQelMe5<jZLY2'
    'BQzbKq-R_DPOW*MLw~_Wf?gmmdFpFh2#vm`Pb%Z0?W2FRU57D}&UH*R$t_^wZdsX+AR2$x`V_Jn4H+#Y!A@6B00neweKOk;Pz3*l'
    'CbZ-mJ_UNYR#cht6^-q8FXazy|57oh9V{P{Gm6?aZxl_#=hd{R{LeBNZ@^sHBG3M^4(uEEcgG8uE{v~n4Jv+ACj{LM1oORD_K^Ih'
    'j4HYC^=NiJO}BtFU#q#kja0_~`W>xn$w4!1X*|yM1Np2aX<oMJc$3Uhu{oEn+-NY<);17y6q>BV_e4hS2;>KR)`n#t26jU@(kA}0'
    'nag@48m*!t4jLC7$!^hA%X?|wtttq&cfUIV1x~(kP^rXBsIT$&kJ}%l?{$TOG+#y*MIwFSsEetlVgEE7iHp7O-58iXoA!!@ND)T2'
    'c>VFyDjDTFaXdpcBh`%D9iMzU_ED<k8h0R>+Dxhy8W%EdgORSL(P&98u5leR+L2ExXhmr%EtNG(FTw<w5RsNKFf)B>eHU9%Xe@5l'
    '-h0n~bls(OE*!-oSlEGG-^h7opAE>TVLRAnCZ)Mm8LWB)VZd@lBTtNPO8T07Gi9rC90Lv3=?rwfCL90LWC}F;rkqCw#2J~I>UIVF'
    '$PL?dwPwT?(muV?k2QlrYWM}Prp9%(2z;4XRxy&{gLXa?tGMRcUAIt5xSsr!YV`UK_r3Gmbz>?)RcE6?I_J-vypbciGe}}{L(v(C'
    'j|A_CEC+08OMY=hVHg48lkB<zF$R0!cQ@|$7V;tVTaqoPFxG4{@6w4RlwGdW;!tW|GzUPRFNV+)X>?<l?%>M}Gc_Pf>Fl2MK8itb'
    '$X;O7JhO4sZjH6>jMMoru`3|gkVRz#j?2u#NsZ!ydsR<#9=6O*FsR;*Df~>g-|6Lg0|#A?+DT|zAAT>*YZ+aFMhTJqS$c(xyU4}j'
    '$`@Z5vDF|hMdzL?XDs>5Y$1u6A&c3Kk$oFf+vijCoBi-As6Olb{g<xjj>yX&WE&##pu~Ii+bqj)3uMRP(byT$!EDe;nZ~3wRR8@0'
    '^tG~o{L@db<^R3Co|<pH!w)km#>P^1V2tj1J<_`WV4c?c#t+B&eRe7dAs&nV$DaIl4My1G-NIz>ID_@we#NtXxbKkFBfog?x@#7*'
    '=Vtf&N`t}mY^pYRe?2@u8sWThCYuA!F=Uq@jl#0?P<<OZt&e8<2U$VG=A-WW^s{|rWC=Im{o!wdSiYBYCUoXTY5&GCitzaNKfIp@'
    'TYG%|_8n=CoE2;v<V9%A_jY4Zv+A>r@Poa0WYjk*XU1UXa1Kv2mZL^j55AvwjV3$INTvgsPX6zC_HaMy=B<c7ODqx<5<mSNy3HX5'
    '^TWCQ12lVM(}C<=kGe~bWW=WNvGkao3uv!xGtX#xFp{Ku+zo6*dg6DNW0itvd~<%dKfWJ7+n>_;U`KZ3A4X+Wz#^bJp4`4aJF<3R'
    '8_})QoKgE{a_k3sf@KD(0!D}lyzTxo-4nHI9_pU&<f8IV1KaOBNegS9snizMhHvkox^4!#_F>gt$slDkx(#uJ@AtvO>H<q{>B?Al'
    'on%wR+kR1$E!lqM%XxHNS$1bZSh~>&9_%iDtJX;!Yaj3DL>o(2g!J@0r!HTU^wF8VCsl;JMq;M-=pSp%G9+VCai}Hh8togL$ag0n'
    'uNTK?YUIyob8)8WW!yE;FPmw`KMk)d>w3h2a$o37r~G{#V+vx|?2A3fJ&BwJ^6?W0y?U|c%*w;#FRSWhdP{kVee-kFt?s|eA?nXX'
    'UV(YcvR6ajh4X)$uLZjl*_z19*?&iJjmp37paDC&tSzkljH-d)+=r`Ez&NwLWBF3LCh`o#(n9PuaY$~_0e5KLNUqVIe-(=_<s}Zz'
    '%xpS79~rA=jiouzF;lgEJa*F+N{!p<JV~~8R>uH!EFu!;`z|(U#{r>BIS!~|_f|)~e;xBfR{+gWX6#8bCP7t7rPbZ@ud&S2N46_q'
    'OXxWQitp_Qv7BOUb%$RmL;mJ`G;Wu;j04?vob^)*&rwj_Dv)FDg;=$N^O64&-$xMbNqO-`*P;EC&ot246Y^8K?Cl#|A(uaZnKcyq'
    ';rG^g+1!5W<bh}TB0bOS@~R?Kf6o<rlgbFy6{y5r04p<O78Z9gE5GbyoY5{U@u>1x98RSfVy2}%a6?{L<%3lvVNX|KK^~epGBI0|'
    'tIr+B>CS%YtyH|V6LdhOGdAW<5&1u+Yo(0&v-%EO0`e26@xmwUQH59q>NzdA0%nQ(nv^*<e3P!Wn5z<EOFQJqfpP=$k@~GSqP;iL'
    'cI~xr<Cw>`g9-?m*TP}g$GHW2TJ1VRce4uPiGU3vS%eA(Ac#w8<YQ_XgEiU)EN`z{9ow&6v*Eawo*NU}5}QvL2w`WXj4k-6G6IZh'
    'lT3|mtob>nax2~1!7d+w>4LioX2F~l%W|tbba6!qWIO9?TDOgVMMrSXqZDf&ACB8?r`$y^wJHc^C6<N48*WOsk;@$)Ah)6CXnsd~'
    '+LI@)3@R?Y_PX@Zaq}PD_jf)obT;DHtXMYa$_bY3q;F{5)8j!6%(9&8s`{N$&*_vprEl*?Yn$^E@3UT&dZkWbkZRQisY~Hw-FtMe'
    'K&}CAV&cScEMBv(DR&~BEp*O;)-ET^mz`@}WXWlmnXPf2xl%WMN#oqdR@4FC=Id@4v1?W7x}B=qt1WuI`)iQ$-xJ<}&RcFV)YYm#'
    'zF(>5zPqhnsqMvA{O!Mn-uL(FuJgr&aT(UW0m*9Civj)(Sh`Hz!oW4QZfbaCIrycR4)67Ka9>mcGmD&HYwlUfqU$?ILq@TECALpI'
    'GpA+ma<%1YRB?~f;!5KT4?zV}Y&YmIwn4?Y8(Xfnf(<vlW9Ze_Y(|IKptXxs+WpkN3>Xr@5G7T-#|aoQ%X!k#0ltiLWTiaYlx!y`'
    'Tl>!bF9QWlI)u9m1-Q`2_|&{~Ce@9;UKn168yDTV{cwJnv74OZHt6}V+&bLJi#SFU#)WX6-XVWP;T=}js(&~)KKxaqKbp;N?el{1'
    'I!YIoj*?R@r6eXR>;HEZ8Remkwtl8{@F(R?KGIzeei!Md5pY`*gJ;tW{AymLio_usx$UX0C&659JA#ptj%?oG@2kt8%jvx3eVt1X'
    'T**?HMawPdzLUa~NhcM-f2HOzU0bxC0s{rhUNA<W8}n8%4s@LzVr+EAW0?T0--p*$Gkpc$Yjy+u{ohv17@KASpE}I2s<CDv+eh?Z'
    '7_Tr<`%CuC!IOI#yn~1CnvK5WPe~6ZzjN<2+Pa5{!b<=@)xW(SfA!ywBj0&$y%q9|kqX|O?<?n^Hd9?5IA@TU2l>7$i*?V0svv#N'
    '-Ghbmq<2MCN9kyv@6|L|mxDb&;WJ#D4gR_kN6lsVvO@QSu~gITM;o$x*!Gn7Xk_$$D;OIzmYL!T?6P1246e5f%q1%L^0F^1Tme`Q'
    'XY^h(u;vc9!|!#J<}R{by#HiC_Ig|;%2m3fhFGI2kmo&f&hZ}8OhGdU16SlDmnr8BY|43HP=UWB*+@Ef+dSRx`Q}nOd0xOwFL<1a'
    'dm0WnmarObE<PBxr_w1Cd+Hz9Cl+JzCp!F%`=cCk$0M-1m4TBz+&?Q+oh<L7@y<!zkYv7kN5&6#H5ONN9@u{A9$q7?D}KC}e!|+t'
    'Y@>l(6}+>OEq3KDkMA${=EJybWZ%mB1EWSeml=SB6@+E3yyFpm1M>T9Uw89?yplQe{*Ez6%^74!+Ckg}I^#&s-jeNZ<{{isOFj?j'
    'W#obWM#o6q2k`5kV|1=kYu4zK?osS~@_vqtrCSia0liyEVwGXc6X$GHT;#;n&ZRu#mg|Av%zpzrR`s$T{^h!cV$LByf88pAwQ%Kg'
    '#app@LR=~G9BUt5zD7=7@cS}P7=z$9LbjlrrQbL~R}KBQyTJWN%&uVK6bJ6MfUZs)C(DEV@y2pwLq7B1TP%#WH3K$@(DVPpcd_-_'
    'UHnFDx4X~J@xM3zQYp`MLSWw>m3yiqr8Q>%5Q#m8&-JiB;_kV>yS5#2&pxj7<Z8rBH_FbG-$w9;W-Rf{R(~<JKu<pYjdWDHXE>D{'
    '>+7ZYxm-4I4k25mhG>G^5LcIN)Vw8Q6jjc|{;i$IugzlO|IvA%F|_aPoXC6W*v24zL8V{{ev`=s#o1$J+pm&!5B_Fc>?I;=;;T%f'
    '<9HNf_3x`#rNdqj1EYPSJJLbsX<Ye&V}#N*^(BZMI{Nc(yOagzO>9oZp5|F`#-+L!*%Yq92nO%dR+v%tS?~8t#6JuD4ZZ*Ne%JX;'
    '&I9`p%J1ksJ<=D7rAp4JWiwkfP$I)s7Zma-NUniVv#_Q;&pF~yyz$$;7ycXfZYIbi&F*IARb%@-eFm)ig3(yl1r%!<f2%Q;CePGO'
    'ySd>ezoK=kNljqQq0gTZ<co<fsQK9kzk#pxP}W?UHzflkhl*|qyAP+ObmuvuOV7(F*38DeDH~*;$d>kC-VByo=FR976~Eye3da$;'
    'xWC}GA&*R*Wx{hpdne3@rfU%P$OBF)>!kT*3?<oqIF~EPF5c&V9~(;0gNUIQZsKEV{VLChjf-@dy^wKy;hbyeo|a5g<F(FZ=&W4}'
    '1-kc<?!7d*In~tzco1z1(z+jzADPkn!B3k5&&60VuoC30I;`Ab9_}h4Y$d`TAS^IzFw44Y!&W<}<vP5!F}d*V6t?(!JgDaHWBlm2'
    '>2fapcTezvNpbBEw((o`AKas(u_atrYB4p5eRrQ*Rh8u(XEJ!*>HX6P^0Hjx!S=#i3e2iE)V&VU%#x93%tAM|a{b$w-2W2uREm7F'
    'M{{!ua=9yQ14rsJd|`Qtv(?$Bgigsh6Y>)$n*;K5qGz1^*Z3wllW=u=;VMiUR;;tq49#`SoHG6!vC44FGpLCOoefiG34Bpj*VY1O'
    '^AzO9p&Qx$qkTA&zq`2t{kJ0>FwpItWVyFmlU)2njSt%ipUz^C?tBfM{KDk+IDh9}8=KM^^2OYvxI{ir&nwquakl|iF>_gdN#wos'
    '_-O7sh-F_#8JAfE>+o~?CjWTUwuQNO-`8hqGaS%)e@mTzI8KA@Yzz#x)4H$V?;FgbI9efJ_WPrmZoa+#V9Zv|!((P$)LrMT8un9f'
    '?Y7!I|5xYT?dtLJ_srm>*CHp+aCz(jBd?XORqJ_UW^DefGiiS8XR5Oxo_h*>h{F?i79gG8ztX%y&MLhm&(4`~t9QIRPXX?s=1jbM'
    '*{ANK_rM{BZQA&7_ut*wig|UvyZm+xwmc52tA8K&T`YEdq!?7I#nta#O6&pJ1EClw%f}FQ-maI|c8K8cl`ap@p~Aq8yxLp0Yv=tr'
    'hDv&)b>?_GutZ+rS=F6!ER*et59da*0u0@2d>7BA@p^?^K-^~Fh<^{R1&%3$wYAS3(H17QYGO039OBiJ9`rHSO73Z$fqSu;IMOdq'
    '8H<S{KS@s(<8kgOvsf%r&dY3(oo5$LDxb|Ro)(koQ)ZS)Juk-DX?FZPcb=Z7nS46^@-m-Ia^u|8No3;K|C!I6|NGzn?QOl|fB$zZ'
    'AxEiJ>J(EK7A|R*Y1q)Rl!U>J3&VrfjYy7r>>Tw+s;$~eg7^p~ae-9H!DpaLoGXgb;H95))*EMDrt_&Y$xO%d>2#ibnatATXD2mJ'
    '&vWVL`Fxg3r?M|EFN+*q_VV)dJRYZ~^ndg5%Osbdj#J;f@n$!h`-j-~O*<%>JV@KPOHSIq`e^00{Mfq39yu0h%{J~sAt;)bif*&0'
    '+rQ;Vk>(F<yp{^xPOp7zb_-`xs$U@M00D^v*-G092ri0+k6tPzgd|-E#LFJ-YY;dAJt8SU2EVb9*RLIf90hHPYg{0&i{N{owOS)Z'
    '<L}p2jpe>N7MjJqv~DxB?mT{auC!sSET1D3;HDLUP|b1RnOiC;;e!80`%W%88V;&;I!G%4(7k9!iw&h=m~!5b1(1*v%1ji}z$p-b'
    'FoSK3!&}sQX?QAPr|@CZL?(v%(E5xG0PFAkt+<ikCDT1JxGEqr>EW|i`<`TU3<^1MRB~s;;JUrsdrw*cd2EEFnO2agwYX3-Q*#)A'
    'umSz_Y(c{5sQz|9N6p4MDf=OlYXn3c3^eQ`alXo$Vv2yK2lS`@yz;th^o7oElrEvIZgyH+qW$5aT6D57%!2#nH!~F0h3>c0t*ZH6'
    '^CFyt<%x>|$|Vv$&3xnI{eV480(lJr1Z_0jgYb6C#<lR&*rLtn3I%+(-(7CW_-E7yg&ytCz&NWHH?0GL71ej4ptZ>*+TFrV?Mt*_'
    'l;9KgMET+%xuII?9$ATyV+!Y-3t{P*!%U4^ql`Cb+uT0lGcu(2!>w}S%N)Et2^o$>ZCc7Nxaf`kHLYRG07A46y1lh(`@4*^0bT~d'
    'B>7vnIM#np5m<`0K?WI1ggUO9B4eZ^)OTF`@gF^Rz5HE#z5Kft^s*-E{UzwcLEfAyAdMvV!!3*+6tEZmph*9BU*<I?02#dR2N@z;'
    '(^4qr+E6>Ad}MB70%z7-eK-cdiT8>zWK{d#9Do12uiCo$31g`M?AgxCI-iqCAY`6+4uW<n?Vz1f_iU~SzF#H;cYiR4G4t?O^Az)a'
    'WN$wpydd47T8m9LNF3&mC?Ze=aSME3mwAhuBTduEbfTt}Y%!ozM{tDn1Ia0FHv`88?M;RHw9<?VYRY_SI&J4D1{nu<YH%nufzGZ8'
    'VlRw4Q@WC)a;+9$mUX#5s7q;|Uv41TAp@0+!r6`6oycePkR!_uA<3RWbEn$RXga_=3WH+lbVKjonh3RjO3UfZ3?wDx@P0H@g~{#C'
    'qrp_(gN9@w&{1(Z=_!F!VrwWJ=^k??C#qfLKG_G<kj@J7cuv1@uV`m4_Ysnz;JjDE@0bL#2Poz`9xQiNzsE^30A@!qGB_d|6UHWM'
    'RozrW_aYs5YRbHARm&s<OrNTrA!|8B$sq7~%pSDHJIi9O>~?RBh}?+@7I|b3k`r3<=EZvei|CWrJO@V0{%Yi)y=lse)dA94Pf=Q4'
    '(5CVXFln9MrNtx^+1#(<_wyFruT?G-D&<si4*L)ZI#7<YE!Vid?wTBotVv6v?mB*N${epjpeOAa$d@1+6`-~lr#0A9nbyCVS9@J<'
    'Bkbkq8T)QOn!Qtt1#1j9{%U%KjmXr>G?vzC4iJH&V;)_XmtS3y3Ec=~bH9@sa}h=8`5?d8HN79rmr2fr3#F|&OEa)nKkH9Kw?2G#'
    '{a(Y((o4L5hKXcCYtS%-0iF9bQTkBR!U8ljR{?3rWzg47G9*(&x@vvj%3{NN@EL?Ms+9xU&wNdtJoyDji#jzRo}qEs<WOOqaRn)Y'
    'dqi9LMa+0-NSarU(gp$Ry4{oSm%ky&I7S;+MM{-S$`gKXyG25bj?`_5I3cToMXyM*z+akG)^_`KyJeFqzG<r#Z%M%=w&T@Ys1}#^'
    '<XO@AvD@B<TA&D_guj}URC|%GX@jEM`0+D-f4oP?qZF+wz~k52W(aT_K+)DdsH@iHiq75GQ{&<~yiN>wQ{UOLvf^S~9H0Ve$^@-H'
    'mT|-hLZ!-Q_<Fw|AB`hnjupjf$PZC%)|3x|c5AxbNSGMp+z?9jG}&{G1T7=`$EJVXptXHC>CXT@%O?HT_JH`2<QvS6leE9CSC-2*'
    'jg8LjU=9ES2$0~rZhSiPP5qr~z5~c&yYmKd`i0LFNIspfalcJIYT>n7DNIOCb5fe@2Wt-Wcdq#kvI8KB7@2?4>xVYWWAclu@2@--'
    'H=RY|?+@%dkPBI3-<xat>KZ(6Lu={B>4eb=B!RHsMdzXTD0DxJ@d=+z?)MwbcWcLB0~%X+t<TFjlBx)7dq1)}lHWD6wBI8e{~o2o'
    'w7gm|>0S_*z}zZ5CP2=SX)7;&BL_M|aSzL0iXp?|v&~?a%XwUWCmk2s-+!2#t7yL8|C@Q6paqHgedJ6^K~6-@@VTj^qBct0d)}Xw'
    '&p5Ez>MLd*Z)l-NdQ96+F^RgKwx`fed}p7rsa`|1-^}Ofp}n@Z`1`6PZ7D3*c$~$ZqQG`RPk)$Xrs`bCI^dc*w@vQFwHQVFM&A4C'
    'zYl7Bb{i>vZvjWL54W3K<J;Ki^=at!)jo~rHxm;KVmG?zQ4udcYO~evq@_iB0bqG1?wSN~Mk&VnJXj=-Ig&mF-5yKYl?bWLafbG#'
    'oS;l>vlYItr)}_{1(pWUsN{HJ%kZcykBPTLo|Qwq?8u<!w`wf7DDv!3J8Y|6^*X-YOl+I^$QWYVZ|?shP8GSIMPyah&n!%a8!iMm'
    '*nYqu0uHxH^h}G@m{x&Oq#NE(F@DPpg<0x1(k?^Vas;5%q5>TCbGiC!l6`UfGw7;T#8NPkHf^|--3S|1S}6n|W~+6=znxdLUkmEl'
    '$*ndl`$gJ_Nxb`h-)g%B?bXBQbs_lxV*{#Z2Qkj5tuyYspNdp+Vr0^W<%u_N{|DuB*+&aMvb{@Z1{)MtcXnUc&l&kl*bKrlrDGA7'
    '2I2dNiSc?neNWgr{j~P2;8#hEJxmaz{iJMI-rLW4kMX<x*-qI!kvP|ZeX~Jgdoc0u6YiNyyytdJ_dGA{aRokJb|127E67EGWRcDx'
    'h}hjbAK;tyXHv#CKnr8e5hCB=qo9`kwrCE?lE<qN{Hu*7!bee14S-Oe+d;+4XPsZr^B=VT(|$3Mz)~EZ$9k(G^K|PD%o-QB)%UQ^'
    '_^Zg6Krf2@LHas~1HbS8Lgwmsh;42ES8cr1dXPWwz_u82yDZffxO7x)=Px=R7%OM*<VBiuFhN^MGbjF}3Cx@2HzH>`1F$2I6|m{_'
    '`yEuyIb{L4NM^PE4D>nsbcE!rd)79IX=fGoGp)APUOd4HpY1_Q^nRCZ%lLR}TwFc;+hF_&x;@g4@%w#+yd3~mvY&3TdxfsC^*QoG'
    '-(KhcMDIV^)62v?{1^K$fh4A8>DEHFpBDeSAtYQ8-Ct1T3bLQgwV_y-GmB~6bZ2Mj_u`n_+oRSzOLPAI=B)mO&IUL#HD>@i=i4=L'
    'r;dN#Vv06F$lxo|ihDhY0{qSFFmhGv*ccr-XJX9N<d?^>@ux=d^=S}|vy>f@o5zKo@0fRr%Gq#i&g`jhTu<u>fJi}}IPV5=kC+$}'
    'w@;gcpspApfD>CPrO2=u_+1a5k9}ec2+!v>g2A)34Kyzuo&aEjZq&A5e4#~ag(B9ZqQ~I<f)?oV%xE#u3<SdmmDdjJSU=Cjs#Yr?'
    'v(KXYS;@t?_N7W*%UEIG)Pn*%{mcZSd!?h#A-nIab@(6yuvTpqigQ`|weIczu-wl?a(Mv;;x<W-QjAql<Fs@|SVt6h|BN#;0q_NJ'
    '$yZq){}XXhvKQ92-T~O1fq(rR0NmV?evsxOpe@NLdIw-pR@VHZ*f5`A!k~WXHohX4TVhO3(0aX@XR^~cA2gk3z~KZ1WAC}<hbGu6'
    '=TVdh(&-h+F)jv$JRNfpE6Fn{g#4sA=b}~%Z*&TXn04;=LhmtCq)cI-(|lLTv;MSnn>R`44|i=!&HJ`Pt<7Y-om=3u7`Z2HB~ft7'
    'EyWZ@<m3Hc$vwmXP>=|mlCe$r9i~eV{*a93SO|diC^(hYf*@9Lw~Q+Z%N2SLe><*p*oKes%^;t?Xl-tFY1OFLJ*F+1_#eYQlW{NT'
    'efOjE3bv{#bdD(sVgP8wMu@pbV0S8;bDvDU8{Y~sxL1s>Hg@&;5K984h}JMp@(s1F*#-BE_3ce;p<XfP0Jg`OTh?vYyGPFo{l-iB'
    '&H5?1)qQe1M14N1!80NR`psp}kQMc;xf9Z*SwBZ|vve8>F@9z&&23QRyq`+DSuUDZgh^@AZ?F+FjgUOE-mh!z!{Up*R&*vK#B4wN'
    '9XDWzzS9Svf5|z*CxyJ4URMCUnloDOzJ9R|&ol$s06ppzP`raCIiDQoI*0E~Ix7Xtry`HnGJ@rTfT|T%aNERZH^%n~o^mN9;xgCx'
    '4vielyhh#u1x4HhDbq2&-53}#jdSBBJRrTJe+6?Xu?&gLoksoHO5srhd0q(@rK3&sNE3mZv+;Ti{#(`sB%;$>BGxSwM>je`$w?EJ'
    'C;du$%9`u5^?b6k*gv4Lhvimi%?4>RMv?E^*^c%c*)_R9_OkBqHykr6z8?83_j8-@IO#r_{YsAwV+Ft-@iLHtjVdmRH)5Vk>#pV^'
    '=6>Ec_e*$}gnNSUvn=FjgEa3`RSZ0P8hUDt=p91M2e7AjZWOV<b%xqSja8Vfkn08>5*QsR=)cHbaalJ;F$<A#o3U8=u)DE_<B(;v'
    'gp{?woYdp?Nl|p`d{bh(o9zfR4=U~i_ZZgSxBhK+5b_r{obxM}ZpfFD>@#N*@_(^0fA6FEIXu?O<o+I=88=f&@R{YELf4!3>ce($'
    '^5Hq`n)UPIzHca!@wj|p-HTg~R?L{&vGWt&w;kAy`9RjT?75GPr^y~eG0Zs>$KcPMJTTM?w&hTO#6I<z{HY-B)v)X&9((#AO*ugR'
    '>gJ7{|J@T}r;u%XA2WNKq`3e`u<7ed^Osj}CYvMa*4e3nxhOj3c_b%sA0OudF-(n{B^k-S85g3d!bE8@!kFvuIoI;%JDXhjKZab-'
    'evgRkm@=-fbCA3l$02}WF!nNJ1+DQy2(V^kGj{e|1axo5{jI&8jBhO7=i5W)<ocgtL0&nAFaefgkP63#6*ijW_ihBDL23RI;B>sT'
    '?FZ_7nKh>~9os$de{X6UuchO+Cl`5knsfL8lcLxWN)DeRXJjXSA+3+eDI+$V>v3*S<qCD2x$f=4#WFIMoi&!78p{R*hG<YqdbWpq'
    'k5Iry&kJG9KO)VYBJp_ojmd|Oi?vz9Z-=p@oPX;C&vFhN&oD8CQfThi(`$Te(0(q<UW5Ihd%aa5msG4}HTxSJiuMienq))>k{Q3m'
    '@c~65KNv|f!s5#8m$-P_9R}oYaCgez0Vb-U^7o;9yOZbqE`8=ekB-YPOn!mu6YjO1F}VWt-ELWbdk2{Wez&*&cJB6&y$;SHg0ZV5'
    '>L$Cf8c0Ozsx7u)Gg=GD_W-xi+t<61Gr)Oo<g0@{&iU|!aV3sdHGG?1)&0)N@5R_g<YR6rS!?9gy6S9H63DvceBDN#ng_|j>+|g-'
    'tizUZGgtkaj`Qfu#hoX{&sKU7EJCgqPjY9U1=a9uGrP`&C@*d=?vvtX^9t|<y#M!;4Eqm=$Dv@5F)%!DNo!H&SR~%zA7GjoW68Ei'
    '_MiG^HSwM2=AG#`bdN^Y#+<Bi_Mfc%`;@#F5EJV-L&gk|-1Q8e3HYLu`<nE-s_dak?F+W_tcdXkbHF$b&)TP668<^BbxYChCB-!f'
    'q4*MG#2%g{;J;aKFh(gnmRJ%_`?uR2|CaGh7VheCgOQ~-Wz25p8pivqlbWIIACti2%uE9exGQH4&0E#E@h4;}JtEEG^V$vY?ZD0a'
    'wrldXe|N8;cXuzfJ`Z$rXm1aLy{-1aoa_X;XJp^-b7=m}-h1M`$GG6m)#&&^HQ_w7zDm*+Srm#}>q={uJ=plNAD_<{ESNf9r|<NG'
    '#=OzJXgu1s$R^8A!Nu_&pzBWD%u(m=lNwee>G+4Z{OEH7EIpq6gJwWGtaDh8HDyk^>*%;4m&o2M?1tU@`Fyk=f3(NcnkMB2#HOD{'
    'a=m^^=TYwQ&Oh*z%9ktYrc?9nRcdm|{`vPu@6;?lip7U=4fVKqqVeg(Z?mvMcYen$#^;FmJwNh0LjF*)e~PBrrq1Fv9n?~F!EN*3'
    'kP9<!_fOMP4Mi(Mt}|5caS|WI1!ib}AK#D7RdODr-c61LPv9SRAH-wdCH8{mIK47zG&=@sFu{6gY(Y5>@{8kmu-7;*$w%JjGY_O='
    'Ug&I{CD+h8j0dmMQ1L;`x}UyW^&S~?P2Bn~;>Z^?4&)|3Qp?g)F;98EMM!UQvZ{Gn&}{MkUAP8K<&{s(x48Ux=nP3bR}-LI(WDDx'
    'o08i`Y*mdzH%MU_Kw~P5%B3UfJeiE6LiT$Yb1(QPMUqEymCw+Sd{^>&IW9aeu6V5ED_ut2)P?rg{y~kxACN}flO#*STi%b-$eClY'
    'cAZ5`PKd8z-;RF=oh9Q<%3n@g_~HIc8b)MuY!Au!j(w26K)+vK&y7#U9P|B??ltqn_xkm*4t%@qXo4CN#>n#ey<Rvz$K#}P7*h{s'
    '#Wc)VOpO%X<5ze0Pk1ix^^Me>M8=1jMb?LSuXXMx_le@a)VmxJS7ke{EMp65BUkA<ziY{Fd@T15WPM1^le|k?*sn7aB}MRl!+{Su'
    'k=QhVYri-CR@Z{)JmwgUD7+l`3=X}cdIpGDHlzLM8c${(Ph1Z@RJcX&ADP1k#Oh*8OS4j4_vzl0{Y-W)_yMBzGpH#gImm?GYVUUC'
    'vzZrsHlwo^b1uxBHMYn>F#h3LH7myc_6AaKDKRM%Yf6eg$$y7xo}#sBAm~!fMVLRKxF(rU@Fyh8=jE#REnybN#agS`#(hG*eKKHd'
    '3K|IQ41pD$?>f!Tynp$MVh#S62&^n@<bA^(=7cD&WY2b`>7H)r13k*5tRQtxL+&mO4zgVqzJoZd0dQlZBARbE;k#l!BbW!(kVA4O'
    'xR#%9Y#=9p9`{>+CKk3$I4ZcYP+YyF)c2#-0(Hx<HRRmz{+Tife^r_bxrgAa`Kf(9CgwirBi3>T8IC^{`$))j)bG{jvGqNSr;7f*'
    '_<H^i$iP9`^Eu8GRL<Yn5&ksRhOqPz<5WlcdGdKZg6wNjH1+BG2K&1y`@16=;MI$@G!sv$cZ)x>_qveJTKTdP3|H2S!@_qzY|N<Q'
    '%4~<z9$ED>`khd>QCn0!_;IXfzH43=)cyrnbZ)*eVcDWTe}D^6G45o1$Lqh~ra-fp)}JZcj!ZI&*gKlOU8~;1Mw_ZO(df0jshcPL'
    'Fs(!|1p&@T*7emiw>oNKs6jeZ7pogyX?}-DJ$tmKRuMhx?{)5lNnA~>Cj1yfy!HD7F%I1vJ(X{MRI|mP9uN7RUnGyN(f~ko3P=t?'
    'jLyxX-VW?PA)W@FgqbuYlKP1X{Hn`A8iJ#lV_q6<R0{aL+S?XZ+M1uSY4&B#=xLO;8fSs4q)&b)|2OP~NV7BS#}DT~>q!3b`*QrY'
    'qjA>ae5sa<WA*Rm82N*@*S*%aJU4z`=H}kFJ|?Y6m=sdm4r`02%E_kFd5fxQI!(=I^CxGVPR*Yundj+ZoXt(=nde;U=_QlTJw2yp'
    '<FxbiG<_Lo#`Ebj{eOO(ex6Mh`Fv(Pj-jgBU-y4@pY!SQ{~UK4Kg3bhXKdXbxY${7!~7UbmMT0t%cE|vI=xowvkh}ADa>;f+(BgP'
    'SL=r8chEdeD~zY-_-XYsn{QsT7hFR+<UHa=?zzu#U-B*eD;o8THorepu&15I=Msd^^*)-Xr%4VDMl>dAmNhE(j+2d>5mLlguXTmY'
    '@^97Uo*M|viw<lD#%xK$<=SRU^FJ#(>U*0T%z1vcW;``{dd}zPIhyZTYMy&}$z-3L+;lp7dCASwnep?>cshHYyyO?z%pyZ;LSN1%'
    'nH>FpDz}&_a<D(%;`-m?KSysdo*v`5z&5C3(SBD6WScwI@%`qPG+l5{s<sUHpFQbOO?vvwbz~bfMDUr=RAF+_Ja5^hxkZzD(I1yv'
    '<Bs17@d_a+EN;y2xq(FMvt8#p3yu-C_7gtu=9+i?S%dST$TN}d-vaZ{{t<tcx;NV(B$GYs-b{LGjRz!ob?fgF?DDzTg{LWGs^9wU'
    'y0y2Co9}jdL)izPg-xs6zWsV@=YG9aug!kV|Mm8oZKmDz=*{(8>5|v{@V#H<W@fZ$ef}aD{EPO2=DHHXycN!FTII=&?$LylZ2MSb'
    'kZt<!857uc+KN=tZnTc|$`73Un&xXU(7sbZ5(&)6VrcHsCYzv?VqIRjBjNlR;pRZeU^K#1m_M;SbzMKltDxu2ebl=xgm6*b|E?LJ'
    'CZsftv_cK~^m|<=bY4kbu#FhD4VS86-|H8hM-VWkCa~R$IVQ3t9Snlkl{A=KrL5*nAXudR54#xS5HeP_XDiJe_;p}IkbfC8#{e#D'
    '<8PqP8XLaeGd6dI_iJFgo5l&u=VR`rIU+Pp!LIX-zL&X{eCMiPEA<?=>3;uShf%+?Rm84}%on~&hio-NaLZ$XER*KbvjuqnMof(Q'
    '-Fqo}2k}RcU7K9L*a1Vx#nN%c_;%8>^Gr(b4_cQq>SORP?-R3DsJAEmIw2X1<_@!R{xE`mqdAva++h77&n^5D{r=)ZzoXG}q^3{o'
    '?(2$ql^S+4Sn@CEETuqPPCjmgZz7+OJiY%pE6Q(w_cf=JYE1g3FvzA+={kB(+kaE`KlXTm^%HY9UE^YHZGJwzqaJH)6Dn)o@9r7$'
    '<7j_OJ@fvE`8vb?`C!*+M&cZ?*O)rOaJ>+&Lmfk;Ce6C{Jx2R;224RQWW!rEGwSo0ca{cQ2g6&X{7S?i7}q_$Ig<%$6pChS8V8Os'
    'azj^pY#I+<cjIf&*_I4piB#hOJr}SC&HErHoABP14v3x6(DWd<O+E*Rdt9;4nKJ->w6RAyR=yf;fpZnx82(%EOzSz}IDu&%&-+*K'
    '*gJjix*C7vH_-k5D6Q&Ngu9IVUd$Kij8Eh~UoWa&HpHdFXWcypzZXt0#-FNpSxLjnmGunfaXQyS_IJ!#3C?U>ZIbLeQ^zDtyd&4y'
    'HO@Mgt{d5&<+qwZAF=vEYRq+eD>Orm&+QsN$6462N|E{IgZIH&xoE(%A3A8zLVKi?2g&tnqUDB+fzQhz4ZD`s*zBdVT?ZZ?3k2`h'
    'pp!u!K>z-CzXp5O?3u<!>i9TzAF9h%pUb?NvqF2(n==O&xNhm+&y?4`R`++m-;x}b1{FJym6M*ySJzF_7wd41t=Ma-*@1}<+3WHY'
    '#z~=Zv=CjRp{LSqYE0o6nwAAsoZ*kE)1rOKye()58vH)4sV`&!o%<Hsi4FaGZ^f|*(s?_Yd-Ba@{xk!fha72W%&~Df9(!2#086@H'
    'tgYefl&0DVwL_6Hz3(JPn^R2ydOMD5m%#(aF;k9*+0D9X?044=-d+VW5Z{zr>k4(|?52=4pE<|EdN*hixS{n`%?LpvKJJe|z&$aI'
    '3Ee#DXy*FB`~}T#*KXO^f3S(tL(QjX#hvop*xtg91$G)5VWiRcBkys;436O?<Yr`EaDVNCoQ9vnlxgf<=J*wI+H_rM!Hu&%hAFW('
    'B(?*&71v<Y?7z(n{H$NY4Sd`7lf<&D@w*3)YnGT)UAT;bW^F+u%DSorRqqB47Jer*RpYbDSVUQ8Ighv|v=?DZeU1F%*BIDm#y_g}'
    '+p?|Bwee~n*o5&Izm8q#@o3u&_Y19^)&cwuZXWzcxK{tp=#8Pr%^ePitMqS$S^w61qIH7rC;L;A+naL?`&c!KV-C9T*c1lP%$Jf~'
    ')^j_k<G691eR1W{J97iQs;6W=HwSe2Jj(n9c0AjY1Id8`lc<{S1+ihtNAP+G$3^J39J2>5En)BRxgJ0-fp;PBQ_z5WjfO6;?e$)f'
    'oJ9?`vtEB4=a2Fw+@IMrn#)wx9@J~kvXIx_mK8DwdjCtV0OwisqwHyLThVv8C*z+)KJt0iV`CXNgq;!Pv*P^;Ssu*$eXf<8hyaTq'
    'jpc+t1pc_s+>Bjw23U6h^JDB1?*;niDT#wtH-ohHF`tVVY!GA0#eV?~s`VxOUdKGyJ?DG7aJJ({Z^5-MRjI$@=6;DBqZQ$@1on?{'
    '>u8F@dp)P(Mzm)=j^_i{c0=<a_~^JN*VxcJ)s;NAuSvi(A!cwz{HxD<*`1&fCK^rEudkP1g8QB|7|VmkI?KH@T#|R_r`5ZC?r&2x'
    'MR8LnBQxRW$eK==WA4ha)2HCStCs=m(B-b4$Z2ZNGsg0Qab24+9GG|}co~(P3EnHsjdx<!Q+(5)A+4*MPqH42o-=M{Xxk2IPr^R6'
    'F;Yq{CD|Za=N(6g7Y}e|{qrxu$3^!rIC|~(lCv1dd;U)3y*{6O9=!?KXPob{b){9uqxDPMt-W>M{eH*Iw>mwi*l}wg+NTHqyJ<d@'
    'M&oLK1A8$xu5p+D7F@lNVb-(n_y|y6sO&H_r9pF!*gR3NUY3r}122g>=aibmz~2x2zI|*H5j5x9x-reKF_$UMUq$kYVwY}_59TIy'
    'S>#CT%uh&mE1HodVANIKHM+ig@GT6|CCKH&j2j&Z$5PeHp3oGG>=|jqbSI<N94{lA=5L!XTe+xUO-WDrlYR}k5*b@uj#1m(akjc?'
    'P6d3;y*@E#iG1wlXD=Pk(-*9-IvWepvrqawPOVy2-~kfPjL6tH9i;q&K>r{XO!DaTZ9I)6--oj=eR$u-(>B7VA#n$h9fAq3hvJRg'
    '^gM_eA|6vlGp6%N#!;2rtR*jk_+#X^595sw@yZJCES&4pYxQ8oA-|-l9{qQvd7^*GR*2+)<9)Ubz2g&|N8$eNO5QfK?#A!4Ir-U_'
    'v;BuPH{1cA2l{mAW|G_lYPKI$M81UX;T*gP`^n%U)U`xxABFBk_Xbz6Z(pP1V2FF64mR%I!b#FrwsH77!!sndH?aOE&P#2<DXr%;'
    'c+PA<wn@LmdGb4+rpP=5*K%$UHo%_wxa3(@6RW^hm)xl4NkB75`HXBjX9`S+;s!^K6Sm$c)7ky*o7ldw7e^JB8wg9zhwIi(Qn$=`'
    '0sB1+j{^L>x>}>geH=ydm8KqE@!Bw_FY_)qldj^XQTGV!f4+v~Zi)08&)c)Avv>mjw|OIb<E?#eG7hQ6y=MlQ)@>r+r<>RFviZ?-'
    'ps%Z&)@FE>-?eV<_+9Q-*UyJz63%K`%HI&n2>fy#+m(1=gSp73@tjP8LzVm`bGX%V@tm3pYgRhSK2Z5*!{t&+?Xl;`j-ffspAbt4'
    'eRmf(W%;LKrfX@y`SI|%);hWzi|06CI*0g<;??$N_j;SpH`_em;Ev<JK!1TGUb*OA6z*<`b<v*LB7VnlqI<jA<_^G|p?3$z4JYgi'
    'EO*Ur_6)hL_f<b_J<Clg-g22s@^RyMFt{fI%Yonw`1eh6l|Ldr=U^UJXQq2QR4jb7^m$;Mi*<(J1D~3#L)95}?$#!>N5<E6OtWB{'
    'H;~VVK7%S=Yx}=T)OqZa)~;c3i!>7E1To*n=PUZ>sI%Rg*x$3fd_0FCzkRf6{)@d7+Ba*Q@sZSgSbOZ>?Ir6h@O{78TmN=1B{X->'
    'XOKIyIaHt*0@)sZ=jd3Io@br?P!Eu>oM|oSw}0r~W)CQyWXL?l%OBbwQJxvqSA=9oRIXMEsO{9TBptt3m@U+7l`@(WFXCG$9~f9z'
    't}#`4gu;USR)2U+x~I+|$-VD#O$JMq<NgHS%1m{AKP^5W;#PxhfaS*D@f?Escg%;89bA|HV7%l5@1wuBIS>T%jrRq&mow3|AHV!C'
    '-yqp>+>`BIUy&|luEHF0a==__{SfKv#A7*xG4!P~>CyA3-&Aqtv$1cDy_He<v2cBdJj?KTNDX=Yehhat5#T+$ySM0?xSmif6G!Ft'
    'iE~)$cMZK)N~kl%8S>HmJT%AQ@g~%Mg?sa8IRPHl-6&Jz_^bUKnZp%0*mU#TEb1(NcWe7`ToYS4$LkTj1Lu%AM>LJ;&lCR+Kinq?'
    '_;$4xVV*NQPc>+6->tcfA!hBv=jF3n>g>?(kH)f@G1g6Lx~tqkneoyN=ZnkI!;a({a!GrUyM-fg4r9@M;N0=STLiu47Q;0~)obB~'
    'd>Ode!aA1cUSqsc=rb5Jcb?I+j^yu>PAMa9+4>Xo{D2Qv!}C|uYxX~pJ!&my3!PgI)n%dCY}to=_Enz%v!<3EcXtn|uX)$<S89rp'
    'b9I@!PjQRbd!#h$rxf4D+kO`5@kIK<;W>xjiWn$*G{voZc)Z`7{UBGBc)!Gb#N18Lzi7}6{hq&u^~a3n!v)U_`%BP?+@llyw8FZA'
    ')~5DHVOtO<+KdNFsU>h;ym<L6eYN^&o_qcKJ)NIu%|S%JaI8jist4Q`qA%sztu!#7W*85Ty!UmScCX;a2-Ok7_d<i)QhtRxr?~fI'
    '9(m+*$(9>MFeyWNPujnX;Q;@V?5!}4dXUC_@>kBE+<jNtFdjL~jlx`Yg8+}62L}r9TI7#yL$Ogc#xUOqtuxjf+{4U4u~M}qD?Mk7'
    '36e9Z>ix{$5<k)J#n1Bdiz(tDW&Iv{?2KjiXpCP|6(<@vdB(Eqap~U&oP@}!MR_{iGuK@L)BpBvY67H=#wVLE^4yH7w-L_c$hB%d'
    '^|)i}2~<5w`SOMH%zn0tFG?+h!8kr8#4_>S3GX=Mo;uU}d<2~-{*Kmi(yy(DUA1>VcFT_5bHyCuH^)I*aZDMmDcx%*CN5}kJ951f'
    '$J={P@GD_6%!|5yb7|EC^uRm4nw3&&t+kzE)$o+32^=y?esZlQ%T3^5ve12V6@LrWKa>Mbop6sIxppqKd;0S|ozu&d)-Qn@QECP7'
    '?8F{%CXUJHSJecoTwC-US$hmT#r)ri{1g&fESG41pASKeQxIR|eO|Qcu*xYFM;zi@q+|17ceNZbYY|gV^@Dnd6Y%^rE`#GG*|J70'
    'Rs3AwELB6_*>Xkcjql=_2Ad{wr8OD$M=9t4E%*6eGKb;Mq*tMN@1#0$tt%eHumA13bIvVh-znY@oLvXlV1t3KqZWbnMspX$kT1vs'
    'nLR&9qt4n{&^^wOPw-s@<HhyY2ayX)QwJOK{7_6=*XZCZ14s4UehBbMoy9bSSL!UF6YRga7SzIn_MOxtu8*%txdV<n{CiaYrW?A('
    'miO&`PdY~XfE(nXP?Mr_g5WGCp8;#GdsT{DDxO1fO<$jwv(<h+*+)}_f&8|<Hzdp44CyZ6AE32FZ7y^4@Y<~S{RF4OYlYeb=8WK)'
    'X86*NxD|lYhYsYJw)=@5iN8M9(fg;v_kTS%yIdO_ywi`L=j?`p3ptGjGg@Qh62f~HTn%O{{G6RW5BtaUVXKwkuhl!DPWT<UX<vGu'
    '(!Cni9MXGYp0EZui<hJ`ZOzl!%o8w}mDgab;kf((vTcHVyOZaBlybIqbhdbmc<1yO`%UYUV19AdvWYow70WX?vQqwR_45#(e)1DB'
    'x6|VK;e3V9TEN9^@Sd{o_K)W!!1E0<!vI69Z3DFy$vJ#JtA}B~=11^~EJNzxzhPU>e$K01n`qBPs6H_)JJ#Ru;&3nbo$!)izg!k1'
    'BUclZUlg5iS%mDw&)uEAP<cnO>A&YRSti+mcY4lzrexD2taO*_9>ibLu`7*H?%redX6Zcp8qi71^LDKsLcO!VC0-F+kMQVgth$a@'
    'gw}w44~{{W4#uxjeZqA;D94~#M}+i};rAx{SM-Yfj%~0I#-BgOb-LCw(68eAz<(tDHYR-v90m46|GMJu=zK~{nR8_9rvPv0Ge*9v'
    '$B56B9#eG{^gH!#wb>ww=QQuVj*jO%uJ|{^=qIZG;eh<dQF-PIuaj_Yt2zsn+X~5&&{?<c^~JS2egBDb;o5JAoK?ZBu?@_ampNlr'
    'R=H`~|5SaT{Anq#_?Cbz<nt)kir*R@+uJbWJLujM=-td1s2uX`_wOuRP<jtFHBJ$B_twY!tG&lP+7RnknAjZlnOYOMzu4`14%c^i'
    '$>D(O&{40JqdonJy8Wv3#yix_zScdmnY&!|QL$|q&DGZ0lU;h2dN;OFomm;UW<NC->?QEo+mTCh7d2y<+J079Gd_mohpZ8Dqt=+J'
    'UQ{kyb9gsCj%%LnxPr##NGuUDyMy&wOw+Bs-t$8zp90rCpJl-otY?hRDV@h|UUPfjq!(sBL$dw~`<vz}B{_HgU1ln}Mau@p^9~tD'
    'M*qt+`8}DJx&l5Qm+VOQFyXxDWzU@BCa<D>Sm_Cj9yuWlg~1u*=wIeZdtCotVQz(W0#@>w*YIN}d>s9b={0WoFmkr}`}RpNI<36k'
    'OFEY{8u)&_yxemfwH(Uj)Wdp1_ojDN)3^N_>mS7t(7rOx;8W{Ssij$Zx`zv5=)czQ1{+D|ry#Pa32rhw-^cMg?nz=WrF1^hntwUm'
    '$8D;3TCq=ldBL2J-F!a}AvtW{lj8?h&QbYJUUO=go~mJ4^@q;F39(09tL9SIhC+UY`ubY>U&lsoqrSV2_J2c<4se}^@$QIi!PXO9'
    'V(DJSvnzcQsZVM7-(h)1p2+ydK;~`Hb)H4nqyp?s6yp`j6GZh8ur`8?AeoEzKMgZ$@%#84xOdY{a^<jzSE;(fm__ksae7F4AsFnK'
    'rPnmhD$r|;y)d{|{(N7LjWflc(MNM57@)K6!?Bo_{m(J!Ig_VTd?`cPQ==H}Cv69XVnphUYyav_2CDDLPuow*?k(K6+F;J|aWUbl'
    '#-x=vRv41UDvy%zJLJmTh1HMe?)L$nGo}{*O>9QQMPb7-ZyopMAw3?BIidEIxfE?KGwvtXPwnQ#P~YmT%m?T3!rW)FujJV!^e-Ua'
    '#Fh1n#2D@Pk+QudW+Zm@D|mY1umFkvzvAaHu};<%+}kCWio{y>-*bSNcoElSjX7QfSsTpfe{PcpaiO?%{(((?6#pkCpP~3dl6)zx'
    '6U_Y3deJ`O-c6(bwRbdU0K6tYeMc29N%H5EJ`C=iq4ht48+@`kSaR<_kLMZR>00AwG~N6{;(4`&;)7CtrHaE}gE<;lYm$6+dHiC('
    'CalL@JfE?qHMYm>xWB5CKwqVY^KZrf#ZC_M=-r<IWtXY-r}I4pSBS_f!6oYbdxvXm*n7e14I77(Wc%ms&IStSECahnKT~tkhxJ`B'
    'SJr#Tc{4pBq=#tSdzhT3b!~VJNoO&>JY>_f$ZqF8HD-^1N1XE#ekyK`Kgl)&$Hn!#Ifnf<6+6W|!}K2g!FvSPIundt<!VFNt_XHQ'
    '*__UPq&dHI-_eiI-n7;?bgkyXXS{0cdZY~wBe>Q*(wwxPWPGpxW{ltMha){pajH50axcgnMllV+xt?8FMq`co>^ISP{Ds}`D7?-('
    'J`ns)_2^xgoTKt-*^Wb<UZ%#eG}8I1ziwXTT5Gd7-KMxT<vAP8i9l!WYWZJeUytMrr^Y4JMDA4`DPI@V_-oAUCjT`lns|rh$JKnU'
    'cVymC^tNBe_3u`Ffza2s9n<I4*-tavOL5_5`~_?}x<7ni)X^dScT+qt`TN>&#<O_L;SuOs@-K2*>7ClK*B$ZNZ)BA2%faswQ*SMG'
    'QiC+v>Xq8c;<ci&(maw(#@U|U91}YQeurz%gW7zv_h@au@ZS2&+RtZ>;m2o5@BiQ|0bd$phbgR;vilY0H!RO|jf%#8lU(L~c^hPS'
    '?~!gvL65}sK4hN)eJHH^_;ZC<TXd^&*tQM&EisSAo8+V>Ca-SZ5BVz}It?5evAO8JBYaG13@QiD^_TFI0=!4TA^#uP`9IaausOB;'
    '^aFd+>UAjGF|x+T8`ozl+lPGtH(%_PIz7ApN+d5>|1LHz`X~W^XXT*pF^S*WS!SLP>tgPkK{ejavgZ8X*o)-D9w(?{xWh<v?rbZY'
    'ci<a)o-shfP3dzS-ar2<?-1I@|1<CLFa4&t+=DtF{=b?B%huI)wd}7)IiT;>_;2iKBl}SEPj=IYxxvD?p&#VfzuPZHR;aT{vikLZ'
    'XRm~0oLL*Oqcb7j{>Oe`knb_FFfu>+b96ppa_)LAHp~YDdw}dPy06ilmJJh*jY&V7@7^)cQ=xSY$!u$nx{0>972{hmo}kj&3E!IL'
    '9u>PExNAIrTIM(*t*;}tInEJ{b#~P?Z|eFq<|a=vS@V2LEZQwr_lbFUyN6eTyjS~1#weeevDmsksb9*tKMLu|2lkJi<B*LLS`Ygi'
    'x%Qf@lj8_!@TJu_=FNV$;6lJ@ZrOIZ?P$P0D>#Ue&)+v9WB)ErLH}+wCkn~VjWtg60r{G4{$Fd?(wsIDg#XK4_kwuX%wZ3S6TldV'
    '@k0pT5E#rNu(wQN<0}96%-7xX5)#;zJtY;0kVZ2-J>B19_|Y{<^WtEPg68nr#=~bXR}OO^oKq!-(fJj0l6EtRRXV1T{@m2$V5FPr'
    'y{oJ=?x2_YME+Hb?@p89<0tV^rWW}@d{l?$xTkkpJU@1J{LGr<a|UpPtuQ7X8ed?eXQP4S{CZ5=uloElDB@s9?314IM{||^aV)|K'
    '=yk!``$n@$;=B9?bg@dgA$rbTMPu@IT|HeK%bC`LXTm|(28|T@x*ceBbfICeE337+aW{KwYnL9WPqBYDw4gHbc_Iz;KbyP2$ZTkh'
    'nXx>}>1E`&<>nkgwWMzc@kvE_%$DQtczGDxbY%V?slWR*z>Dk8U<ga=P9|nUFLGP57ut36=lPRA#}4c(G-q-c>-c}ED?gJ@$6I9P'
    '4e>6qr{;Uj!8;1$D!p^Je+(VIw&2|t?E{$a$JUX#?_kfkezCO^|9ZkF{+051S@O(P(Y?5Pkoy--vd*(`*1DQGOrOO{mG5_gU8gm-'
    '&IHS{HJAumCyZNI@tBF;CG#>Y27>#IQX9fJgj`%7&m_3dw$&NtdiELj;OXz|^|u&R$4kb4XFq47_;iv)I#1Z@xg4qUrPL0@Cy}{-'
    'i=DwT<2nUB+W<#`?-0J_P*0QV+H=ut3u<|zs(pT`KkSbeziVYRSPHN-!pC^Xa{8A?uT|t7VYnSe_XQXj8jEcI+-_@n=o1qs-md2y'
    'M??vaAP(yM`?;^+x{hDZ?cE1F1)N@(;9oNCPn5(s^BX=FLIvX>&+9#d@i#a3t-LvH?os;q=s&aepKwXG;qMgUl`T%ktQ+>Y?U&?>'
    '4ioKRg{bdqym8^#i*eEW<9d>~8mRrg@v_R*Yu)vPk7Tb|JoX>t-ryY+aETFTv$dY1D?8TkpZxY+a1b-9-Ese$>O&`nZ}elyT9~%4'
    'd;R6_+!}VC?^J_D+*0U|q6WFIGa1C*?(DOef94cm|BO8EhD_zK9P~Nw|A#Oto(D@_%Pqj6$oK$PgWglpXKcK~M3jty{69CZp)>K2'
    'wqG7O*7=+dgZ<O{w7x#|u=%$N{lwgTI?O2gMT9v7o}ICE+<PZomV!ATm^!Cr9kU*})eT-;gjoNFEFFDU=W9LR^;!XMY`TGdVXWi*'
    '%XY@NNB!QXThgFutDk9SwKexOu8P0)X8cNg5W#j{Ub`NG=aIIC1~K~->zL6&&8$oRhVKP+lun@6sBSANzFiGkNz`p!5x<Ic_Aiq`'
    '17l9wR_t}hy6HC&@_rpli3duUxrDGW7~}1n`Se4@+H<By5_%L_E#uf=Eh6Fydm6`2J^z{BBJcS;9obmv^9T66F?u(w?YikJt3@05'
    'JGggG{Hkh3&vkh-ePQl}&uxh$whz2{GE{qWrqh4UdGrxhQ}puZMzbECm{#YWa$cRUwdlLgxzB<<{!Z_!=#kO-!}r4XNO(y-AHGi4'
    'gGa1A9p6O*?KY?T4-KPu*Bd#GEIe*z>+B)VujTlr=j>8}uLAvec+@c-i1g`N|Dnzb-9+L4>iCfXJN4EReB`8^Z6;?C_OyQ|3FZi4'
    'qOjJ{GmONCka)bnVczLnS+5DhOTe1=H3X(x?|<L~)46NYUx?<v)Gg3c6Ac58<I!7w{gLjN<4gG?_C)3aBR^a9D&1k+8e)&w=`l0D'
    'estgIx=9=k>rDjh)De2c_)a}sN4arBO`m!cZN!ZM_>^yx8ayuXT<E<KF1kv1bq`}|a921x6yQ^p)x2&y%x8dYy@>=9`;zO8m&e%4'
    '5&zk9I^{~%ul2phnUppB8?2SN8J^^|V{)JSx^D}~V}sAJ2k5=63jIOSOshFPxkT@gqQ76_E5`l;cgFj0W4sB(I|iOH;4lckobYgj'
    '57T2tK1PxL-jzPPLCewkB82A&_9ZZ}y|<a+9c4xjKj-Uao(r{7{pZyjo<2HO-Rd}>8QlWJ!ajN2>fEtiUwT@&gh$C;(_%kOO{u(A'
    'WuD*d%f438IqAmO9<}OGZ0J@J`1>V&73+2Av{am~ao^)ddhu9z>R(>Z$p2%!(0MSQ^P(nm4Rk(Co)<V18+|0}TdDUF)MaktI<!35'
    '8-wte|9IXhs#dRg?kV^4W?HG$tF`;-tX`eW(x_T%R!&aRv_7xjt7fHAy`QG4c3P{PHYQQMemYT&roPI2K5v}fr+>Y_zyAiKuSi%Q'
    '-U0v'
)
SOURCE_REF = "60f4d38498221be8083edd5e7ab19b8c7fcc8de8"


def write_json(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def git_oid(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verified_sources(manifest, members):
    objects = {}
    for oid, item in manifest["git_objects"].items():
        data = base64.b64decode(item["data_base64"], validate=True)
        if item["type"] not in ("commit", "tree") or git_oid(item["type"], data) != oid:
            raise ValueError("invalid Git proof object")
        objects[oid] = (item["type"], data)
    kind, commit = objects[SOURCE_REF]
    if kind != "commit" or not commit.startswith(b"tree "):
        raise ValueError("source commit proof missing")
    root_tree = commit.split(b"\n", 1)[0][5:].decode()
    if root_tree != manifest["repository_tree"] or manifest["source_ref"] != SOURCE_REF:
        raise ValueError("source tree/ref differs from proof")
    for item in manifest["files"]:
        data = members["vendor/" + item["path"]]
        if (len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]
                or git_oid("blob", data) != item["git_blob"]):
            raise ValueError("source bytes differ: " + item["path"])
        oid = root_tree
        parts = item["path"].split("/")
        for index, part in enumerate(parts):
            kind, tree = objects[oid]
            if kind != "tree":
                raise ValueError("invalid tree path")
            cursor, entry = 0, None
            while cursor < len(tree):
                space = tree.index(b" ", cursor)
                end = tree.index(b"\0", space)
                if tree[space + 1:end].decode() == part:
                    entry = (tree[cursor:space].decode(), tree[end + 1:end + 21].hex())
                cursor = end + 21
            if entry is None:
                raise ValueError("path missing from source proof")
            if index == len(parts) - 1:
                if entry != (item["mode"], item["git_blob"]):
                    raise ValueError("blob differs from source commit")
            else:
                if entry[0] != "40000":
                    raise ValueError("non-directory source ancestor")
                oid = entry[1]


def normalized_arguments(arguments, source_path):
    """Remove only a leading runner-supplied path to this very source file."""
    arguments = list(arguments)
    removed = None
    if arguments and source_path is not None and not arguments[0].startswith("-"):
        if Path(arguments[0]).resolve() == Path(source_path).resolve():
            removed = arguments.pop(0)
    return arguments, removed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", type=Path, default=Path("structural-widening-attempt"))
    parser.add_argument("--artifact", type=Path, default=Path("structural-widening-results.tar.gz"))
    received_arguments = list(sys.argv[1:] if argv is None else argv)
    effective_arguments, removed_source_argument = normalized_arguments(received_arguments, globals().get("__file__"))
    args = parser.parse_args(effective_arguments)
    attempt, artifact = args.attempt.resolve(), args.artifact.resolve()
    if artifact.exists() or artifact.is_relative_to(attempt):
        parser.error("artifact exists or lies inside the attempt")
    attempt.mkdir(parents=True, exist_ok=False)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    wall, cpu = time.perf_counter(), time.process_time()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(
        schema="hepta.structural-widening-launch.v1", status="running",
        source_control_commit=None, source_ref=SOURCE_REF, source_ref_role="Original vendored files, not a full checkout",
        independent_scientific_tasks=0, ci_approval_authority=False, merge_authority=False,
        adoption_authority=False, package_installation_attempted=False, package_download_attempted=False,
        worker_dispatch_attempted=False,
        launcher_arguments=dict(received=received_arguments, effective=effective_arguments,
                                removed_runner_source_argument=removed_source_argument),
        started_at=datetime.now(timezone.utc).isoformat(), python=sys.version,
        python_executable=sys.executable, payload_sha256=PAYLOAD_SHA256)
    code = 2
    sys.dont_write_bytecode = True
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", BLIS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    try:
        write_json(attempt / "LAUNCH.json", receipt)
        compressed = base64.b85decode(PAYLOAD_B85.encode())
        if hashlib.sha256(compressed).hexdigest() != PAYLOAD_SHA256:
            raise ValueError("embedded payload hash mismatch")
        payload = json.loads(gzip.decompress(compressed))
        members = {}
        for name, item in payload["files"].items():
            path = PurePosixPath(name)
            if path.is_absolute() or path.as_posix() != name or ".." in path.parts or ".git" in path.parts or "\\" in name:
                raise ValueError("unsafe payload path")
            data = base64.b64decode(item["base64"], validate=True)
            if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError("payload member hash mismatch")
            members[name] = data
        manifest = json.loads(members["source_manifest.json"])
        protocol = json.loads(members["protocol.json"])
        verified_sources(manifest, members)
        for name, data in members.items():
            path = attempt / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        if "__file__" in globals() and Path(__file__).is_file():
            launcher = Path(__file__).read_bytes()
            (attempt / "launcher_source.py").write_bytes(launcher)
            receipt["launcher_sha256"] = hashlib.sha256(launcher).hexdigest()
        receipt.update(protocol_sha256=hashlib.sha256(members["protocol.json"]).hexdigest(),
                       runner_sha256=hashlib.sha256(members["run_job.py"]).hexdigest(),
                       source_manifest_sha256=hashlib.sha256(members["source_manifest.json"]).hexdigest(),
                       source_files_verified=len(manifest["files"]), git_objects_verified=len(manifest["git_objects"]),
                       expected_cases=protocol["expected_cases"],
                       expected_physical_optimizer_steps=protocol["expected_physical_optimizer_steps"])
        try:
            import numpy
            receipt.update(numpy=numpy.__version__, numpy_file=numpy.__file__)
        except Exception as error:
            receipt.update(numpy=None, numpy_import_error=f"{type(error).__name__}: {error}")
        compatible = sys.version_info[:2] >= (3, 10) and receipt["numpy"] is not None
        write_json(attempt / "PREFLIGHT.json", dict(
            python=sys.version, python_executable=sys.executable, numpy=receipt["numpy"],
            numpy_file=receipt.get("numpy_file"), compatible=compatible, required_python=">=3.10",
            numpy_policy=protocol["environment"]["numpy_policy"],
            repository_numpy_pin_satisfied=receipt["numpy"] == "2.3.5", package_installation_attempted=False))
        if not compatible:
            receipt["status"] = "rejected_environment"
        else:
            if hasattr(os, "sched_getaffinity"):
                receipt["initial_cpu_affinity"] = sorted(os.sched_getaffinity(0))
                try:
                    os.sched_setaffinity(0, {receipt["initial_cpu_affinity"][0]})
                    receipt["cpu_affinity"] = sorted(os.sched_getaffinity(0))
                except OSError as error:
                    receipt["cpu_affinity_error"] = str(error)
            spec = importlib.util.spec_from_file_location(
                "widening_bounded_executor", attempt / "vendor/scripts/hepta_ci_exec.py")
            executor = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(executor)
            command = [sys.executable, "-B", "-u", str(attempt / "run_job.py")]
            receipt["command"] = command
            receipt["worker_dispatch_attempted"] = True
            write_json(attempt / "LAUNCH.json", receipt)
            execution = executor.execute_logged(
                command, attempt / "worker.stdout.log",
                maximum_bytes=protocol["maximum_stdout_bytes"],
                timeout_seconds=protocol["worker_timeout_seconds"])
            receipt["execution"] = execution
            code = execution["returncode"] if execution["returncode"] >= 0 else 128 - execution["returncode"]
            if execution["timed_out"]:
                code = 124
            elif execution["output_limit_exceeded"]:
                code = code or 1
            result_path = attempt / "output/RESULT.json"
            worker_result = json.loads(result_path.read_text()) if result_path.exists() else {}
            receipt["worker_status"] = worker_result.get("status")
            if code == 0 and worker_result.get("status") != "passed":
                code = 1
            receipt["status"] = "passed" if code == 0 else "failed"
    except BaseException as error:
        code = 130 if isinstance(error, KeyboardInterrupt) else 2
        receipt.update(status="launcher_failed", error=f"{type(error).__name__}: {error}")
        (attempt / "launcher.exception.txt").write_text(traceback.format_exc())
    finally:
        if receipt.get("cpu_affinity") and receipt.get("initial_cpu_affinity"):
            try:
                os.sched_setaffinity(0, set(receipt["initial_cpu_affinity"]))
                receipt["cpu_affinity_restored"] = True
            except OSError as error:
                receipt["cpu_affinity_restore_error"] = str(error)
        if not (attempt / "worker.stdout.log").exists():
            message = ("A worker dispatch was attempted, but no worker log was produced.\n"
                       if receipt["worker_dispatch_attempted"] else "No worker command was dispatched.\n")
            (attempt / "worker.stdout.log").write_text(message)
        if not (attempt / "output/RESULT.json").exists():
            (attempt / "output").mkdir(exist_ok=True)
            write_json(attempt / "output/RESULT.json", dict(
                schema="hepta.structural-widening-result.v1", status=receipt["status"],
                exit_code=code, physical_optimizer_steps=None if receipt["worker_dispatch_attempted"] else 0,
                physical_optimizer_steps_status="unknown after dispatch attempt" if receipt["worker_dispatch_attempted"] else "no dispatch attempted",
                independent_scientific_tasks=0,
                ci_approval_authority=False, adoption_authority=False, error=receipt.get("error")))
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(exit_code=code, launch_wall_seconds=time.perf_counter() - wall,
                       launcher_process_cpu_seconds=time.process_time() - cpu,
                       worker_user_cpu_seconds=child_after.ru_utime - child_before.ru_utime,
                       worker_system_cpu_seconds=child_after.ru_stime - child_before.ru_stime,
                       accounting_scope="Launcher through child reap; worker CPU separately measured; excludes final outer tar creation and remote transport.",
                       finished_at=datetime.now(timezone.utc).isoformat())
        write_json(attempt / "LAUNCH.json", receipt)
    members = []
    for path in sorted(attempt.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            members.append(dict(path=path.relative_to(attempt).as_posix(), bytes=len(data),
                                sha256=hashlib.sha256(data).hexdigest()))
    write_json(attempt / "ARCHIVE_MEMBERS.json", dict(files=members, excludes=["ARCHIVE_MEMBERS.json"]))
    with artifact.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as tar:
                tar.add(attempt, arcname="structural-widening-attempt")
    data = artifact.read_bytes()
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          independent_scientific_tasks=0), sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
