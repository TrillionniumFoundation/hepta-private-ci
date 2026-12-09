"""Self-contained Hepta recurrent-symmetry numerical research; no CI or adoption authority."""

import argparse
import base64
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import tempfile
import time
import traceback


PAYLOAD_SHA256 = "8ef97b1cdc58b6f99a50d7f133319a8d2158a5a8d435f327bdc1cb52ddca06ff"
PAYLOAD_B85 = (
    'ABzY8000000t3{&$(HI$lO_Bv-<13-Kp+w1j2?k#f=<n(mIOjbsH2f+YSp{{X6Eif#5p&=Ts6zVy>Wt|5iWPLZD!lH{hxmw{LsDr'
    '>p%a`zk2<px^1u3`Rsqaj{jeG_P?S%KJ3_6S84p~KmVmZd#9|?3{!2LdP<Pw=^{MZMjADp`0QNLu(=LT<5B93wJ^7|*uOZDr;fs-'
    'nWs_WobpKz|8~mMdU#S_QF8tYv$HwrX71#c*=^6Qd`EtAmYe5XPLxEpE8nu_&*jVcN7k}HR=OQ{OqQMVrrCTta{4^WNwk*D=b+Jm'
    'zp>wAWip%=zdM;CE14#z_Fb0Gec7~|ax+`Yw&E)Gc`BRILYXKTJij~f6AxZ<h3Ago^CbA}nXFYZIbFd^rITz%Gqs-%7VEYr+pDT#'
    '&J*!Ia6MCcesZ4BXNl`KZA(u4AKBC;e6D=aHTwKi*|FC|2lhGAPO)uWHho97=XW{v=XgzBFA3CV`=R-;_G&Y_*z3?Y>v1w(!<svB'
    'l&r&}vxu+FE3Bh^OXvDHSal}Lb@i^!^(@Y!b1=8Z*SS79&t3aCx6MmMKi%e0kNxgfP8EHWW%k~yL?d{u;lh0g=F!N{>`k7nlw&5I'
    'uMhl6WFIqnA0OUFNi%&F%=Lwr*<1LGJagUnI;YpSPnq62757%WcGV1A*U9GkPcWaiz0CiLT=?9%>xFYSy=D3$%~lO>ZtoM<HiOJP'
    'Ug-0pb)Nb4O9l2wrti+(PGaeUlZxM=+dfa?S=BU_VI#3u_HcW&x;?Q!!`RxLC-9yZSDz&C9nw{&Piue4j*4c#)M2N$>{ah3UH7V)'
    'x~s3)b+?ggkKsCYzN@RTtH*vtuLbyeS9~Y@?9SDZ_UV4K$aD2Y`#Nko$>kh}L8Ff60r!1$I@eP?3%=Il`~U9kqHVA@#!pL^tLn$v'
    'uD)Tt?EvpbWz`5=zE)l`q5UcLmZKQ3U+%Df#_-=6_Z94A1-_dN`v&$*$NQ=Nw5CJYubLmq=PsP5%3hgNI`F!^Y`Yqqmo~iTSax(c'
    '3wkIw&XSzK*}=0S_PFV`<W#@oYvttG!F>sPxySZxHc+gIisw?XGWOcU*YQ0SEBaAKou?y>!_U30>=jMd;aYES%{_JaIGWM+O8Y%f'
    'Grn)FqifG%*sE7})$pGkSf^QS7mq_H{_)^iHN`p)={nDo9Be`)J1(46KZpDIXe8a|q`y4a*+e~^=x6&1hHg9T1)e(Yt8-k}RU^wH'
    '2lkwN%jkEw?|$yVf2k|hUOWf(oz&^CLV2@TcRZEO5$;p>kyWC7OwU=h;H+f0N6vHGNaps|r!z+9Vvtto9=_l#hnHp?Woa)?$Ucse'
    '%O$|G40{9i$K(<Q@*xV&hk)$o<q*e8O#con18jg1#R=HpNssnipnRP&#Yj?R5yfdQxim&mq&B=|ZM;Q0Xbr=oCABhBzuz{s*$mcq'
    '6?8j2>ooOn{nXJoH0#?Z?8j{1?fAAnc)j-{oV7Wf$7|y1^Z40;_Z!?)JinRPn|N+;4cT-3ig>;_=eRaxXW;DE2CS2kR@_Zo?CsyS'
    'qHGuNevlpDwu>IeW3tOKUB&wn(7nXJ**e%DKL#5D&&%Q3)ic<(+(p~uHg9wMIY(P`0~;eJaMrU5*aX+!+%nezd#8qU|LpCp+X*cF'
    'afR=x9y34iGI9Rk9GGy9&?i~oTWrOKJ*}w2wlp1@RjW5`%zCHBG*BOAv}sIx-pkULr<uN~o4Wddw`-WMePl}0hBe$Y(B?$&zS^qe'
    'IIslpnJ+Ew$j0iJ>_^M{?v>;k+Lz(6X8LmANY#8h8mG?ikvfu`*~a#^j9N7(S|0bqFn9b`Vi}#PxvJfFQ7EBJ)bv@ZNn@~6YCa1('
    '(QNqhn)iO>c~5;#^>H}wwHs4ud$M}la3&4>DY%&Va9X#bSuh_i!+E#$GV9}XH(I_l=@`P#qfy86`18=DT5b)u*WFXTyQ?_Q$Ejz)'
    'b4+~+XT-f;dj03z^^deihF~k}vzH+aGHcL^chTUqlfX79&nvDM`faom=Fm#_gVt+5+}_P@FTPCf&)MscB<2gwfJ$p+N>=bcVx6Q}'
    '2-g6=&myzDM)g@0KA*3VS$%)^N4~4i4yG=j3~B#_b$szPsIzsXeRxv`x2mPr?oNGtbh_}q+iGHumet*8s%XzvY#YmDudA6UwQgE%'
    '`Ltm#+j=W=qOj&{tb7me58oNqrjdicyzhto+YZ)i9}TM3sutL*mhTK(zV<TjR<JxxUtV>-_MX#V;9G0&KJU#!Yxq;M*88Iw0IUj*'
    '!3^$+`8uB9@A*!eJ#ARu-IK5LwngU&e*e5~wjOY=@pC&V?4=CuPt{%ZqNLFSFlT@tO*{+i{!a34@LuUof^)L!1h_`Fj`wrpDVhsD'
    'K<Nt~MLsQs!$uhD0{(U#g~{QR0alI2U*RPM`zVD~b;$1brh4p5gN>wBqHQj4O}Eq8)WFx!8JA}C-nL}Q)-wSgvtHM>tDoxj@KbHA'
    'HmB`+({Ig}{q6jxy2<Q#mOByp8ZEk>M^UWCVDn#yN5IBklDyfA&XZ9XCpp^nI2?aP{<sG?`74Swu>TD$3LSj?D7mVOIGlK%6}6sw'
    'Y4EhVt?p*9+-TLo$<(VJ`ddY-{NNr!><Rzg0p`sSQ-W=>OE~fgz9-HAr)Ot}{K?IvYYI=vEA+?pFm2@Fv02B@KIL*f3e-N}O7v%h'
    '7X_9B%x8arjjv{vRVxQuexBpr)PGLoH_?8RulVrUyE?m9u%0dQ*JL*X^kI>2!}?qh7d5;U+QbUIo?*P<5%$G0bkJ|YbKu%fnU;7C'
    ';Z%EkcJ(YrKjL?09Gkd+JqB{>#$=}<Zcv=e1iS(7)wwP7qeplIvDEo_gvS%aO)Nf84kFf2du#ugstxe<F5u5LV8=xWn95n#lEr%I'
    'p>H+&aPxaru;cWdr|6Ra<2F+8H%B<zu#XnE3d0H+VQKPJ6Q4aN4%oHBezWU0dJg(S@}CjB-`CCMen-nrT`%3~_q1mW!^{|6?^<uL'
    'J8b2qJ$O`Yy%z4C9rdt!>~;p=-*!6r{XAz|Ja2aRNq5E%yzjZP04!+8$?#5RM)TW<CDq;t@5?D0ucJ%j3vF+5Y%ap<81P8*5(gK='
    'vAyUr8Q~s>^K?07=4sLmA5J$^TR+vAyY2F8>2{Wj4O~z7b2UbT#~$u!_tbCw)Z~pi7`yJX`Y5iu+v&n{;kBKm5npdpqng2c?%}(y'
    'aJ@HR7oy2mm;#3OH3vT*_bOs1z(othRY@vqX`~r&{SUyu{nl#RO6dORoykv78yiv$?_Kxj*@Jz5_f|f=r-(}-UI5#p9z;w_F&6(k'
    '#9{2c$2mSf@tXB8o&-@mxd?kD&KJf35YEE7B(KC%jW}wq0n_2nAikI}`7(&vU@w&RI>j>`!|wJ%Uxn9?+wXH@NrpPuAeNu2!$H9O'
    'SP$bHZ<{e3VGOR5?G}7q__%?6Ps~X5HsQw}xv{k#)J*+nvJL-yuDLBgw*l{2MH^7MM%btPv-Ux42ev!2yT{jdbvthTn?HHKzh?k8'
    'aC$Xq`@98Oo9{V{g*6|1*v^xk?gKHqIH&4hFVh)5cSjI+3?T-Y!TywFt2-yGIz(*ogKMDh^RP8u?Rc>nY*+sKbGQDkwLK-pep82P'
    'ywJxJZSZ*TeP)bbweI%$evSFuwajPneOavN;#piZ&YAAO*~}uJVn@69?CKBy>|4L|-hDcI!y4STqi_11l@Z@mV+8(I-@ep-tyOw1'
    '#h#kS*9P+&TGo`4)#7(d2Da;kam~V*^#Bu~%?5v#M@RJw_Z012ZyZCMdGbtsRz-iW4(S|&|KVpdp7kbucD)n4U#H|^o|4vNG}}(3'
    'fj*Jcbmj9kh*}w7fyAk!59Id&_MT#PF`v<sn=5c3%cB!{a6ir`Igxy_s~A&iS;*H&qBSzC^4jkZ3y8;m!rjGu)#x#?4&cKq+84MU'
    '{}iKso&!3km$XT~D}z`Feny_9;aLlF^^4gvwVuXmFG-WWw|m0honDwabv*x3ER#JGd4nXk1Mt%^##c#>0b8;bIW4kzx2A^c`a6z4'
    'flY_F#5Q67+#!}n|H$JYeGW0n;+oMJ=a{F5J~z%90r|9Db%C}ejFcYcdMLgF`y%i_gf=8Z+iT{S2g1J>_x_T+;5q9sNSrWeYP25A'
    'r(Zq5a)=2bu3O0vcR`$MPd)BiaIF=42=RNQ!oTknqnpoxoMczA7Zpo#f3N>%OwaNPYCi;I0ygTRXL4gA!~Gj7RyLF!X(cz$5$zqs'
    'QgYUSGd(SG375%{?lI=R6c=KwN|$1-G^<iR4bQ)p&E&>PD)JHd9*Q)^_gHqBKMEDJxyi44VmlD~L2PKx&vVRm6?q)=yZg98F{JEQ'
    'FsA*uH>o$igqaqQZ#X9PC{sqs?K1Vu(ZcsMwY96xyf?mrcpCSsz#lv>Q;x4qY2)$S3Oi4!k2bImXJxbrH|+K3lks)KJ=uM8c<_Do'
    '*mV8JQya=HIQysE`65hc4)zDDGHG9fnqf#g??*z+IPkXHR!p{H)2Dx{{Tah6!?Ae2|9<}1+hKkrn@l2ueXq$#^Zhh@O*S*He5Tdm'
    '49@!!@EEKQ?jL>6ebWT-R9kLlsybr1I2ABs4)zmpSr7J|lFsc}!sF;aa}pd!c01m-9?&&x>t6AFz+KW~X8e8(VuipoVtSnY`^5jI'
    '2|OwCBm&c>nH(gS^Ey2?>UfR>?q+#Z8+`f%a3$F8UA=R}d$o($8O<9;nmBoqoO2#OG{I){!mGN5vq!c8_TElBAI|Al6xbS`W#RV`'
    'PsgDZ<L4IF71;s5rk~=oGRMLFMmQ%(zr?kZ{mGO=<U3ysJDg?_U>L+0+-AXE8QdD$Xtu|g5x-N=T!24tXg#i$K{m$h-&?f)&m&-='
    'pX<*mWcL{M9?PBisw<ffZD>9<u<!7nf6y_9D1FKD3S%F`sE=sf*IoQ~|9zjr7UkZ+*B*AOPLJbaj%mq{&f`jv3)-D4x*9$^r+rt%'
    '8zVYvfgBKi+eu;U=&jW19;>E{IXryst!lD-o=17S-}{SlN5aO5ypgS(=C0?tQ8SwRSt{~hsV&QjuNC=w%pdk28(P<~6CUwi$foB+'
    'vpf0=jM>1Ku=V$+f!dp9YLUMx=WTVs@2ghmVmzQvLyqCqsZu5URICZlH_b(^Q_r)N$SJe@oXBrt%|lVM5YD2knC=4n?E&n_Lw4LJ'
    '#Jpp`Om$Yjkb3a<8QEOK^X5~>@AtZZAIImSZMV7?u-Bn@F4<v-eFVPRq0K@JVOTt0(&P0SioH0N=(i?=2j;A*<_h*f_>&sL)(P-J'
    'GF{aqBT&;fu6g4)T5EarfPK`3*R(ben`rAnYZbA4W}Y4ZYq!N`07e+_SfDofzz1h35cME|9~nmMoa|mTv4(f=2ll7Ck~fo8g4dMT'
    '`Vy|Uah|}nvAtRB3%GA+|NSg+-3<05*cU4VJ5~d`{aWbDMD4e|t>k6fA-hgEr+D_j4_Ccam*s7b<|4jLdYJR4^Z4P1`s1JNU`^P8'
    '`*#s@1CHn+1`zmya>2Q_#(V(Ss;~E&hY#PWA46+&+d0F*&5V{uhNA{sBV2Z1Jukb}z7Ib$5#!;WQHK{ipJzOqEO%W#leUpQ-*|+@'
    'KReG}^;k}NvgY57>UelAJ1XV0btR<yHpa3T|0B+EZ$695x5pnABN)SR?hdynxAwT2dd&ylad4|YS39o8+V<CD{=Nmc{4stW`-YU<'
    'mV;IkADe9DjTToqHmCEA*X<qYtcm=)J!W}e%-`D{#NE3KU7x#yvz5jEKhzLP^#eKwS~fr|0{aNA;o|!?`{`+8W^Y{m6jP4F*U}ZM'
    'HNcv7u5&%iUHg_)&=#!}uuFX&&pn;`&NIQ^?MLI|uD)hiv{8?b5X18PP;yZWamK=%(&X_Wd>*Uo!TrMAIjrrdQ*(w7AI|3m?t>Gv'
    '*zDK+JBareb`^Y4v4@H^Uv~FBJcGOK*4_38@E^wQx5v1;WdH8f9$Q>{e(nHgMS%?aJI%@Gp^rj*D&p~*3HH$@>=|8U1M6Sl?_#Qh'
    'W$K03ILh^3N8s{P4p{4`)G_W3le8K7=N|gMD6k;j*Z7%GMv-Tu{nZj*F$8voy&2G1WEl9z+e;zl2r0*G>sZ$SUynFC{r0xZHv+zY'
    '#kt*#{6-u`aszDq05Dps4r{tU&2ev0U1JD)YMfRmzlH0ZnQ)%*emeCI#>uH0ZQ=f7{R8%*OE{Bbe>w+A;_9wnp}OZba<N8&K2TqT'
    '6@fpC8pR{4eAGT7&$S<5qpV97wITMbgZ+ZD+`5BJzQL&tcM$)J`cZnx!8i4AAH|q|h^;TgA4x99<=QdEExblVxW)Izuj2kib`vmf'
    ';{E6l*R7~liSg4ZOPYj5E;iVIyC-5Jcx_$al{l6W>oniK@!3mbtBL%8Q*Jtdj{u*W0mDkPCos1NXUG+M+ioVVFJ14<Zcy#A`;O0-'
    '{S@{i#L7h;!M8-MZ#j@RZ$D8@=(*jHp3myKXs`ZVJ(u#D>^Uoudz|H%->@XwL#YQ?4DsT*k&_(<e1Q2L7IPxD>K;|VPb<57O4jZ~'
    'Jw?@&YCKi6H<cVQG{#a?E7klB%TxPv_^(pLJYa_y9+8HG$v*3I0sK7K2E3n$nH=dMTl1O7b>n%Ans64<#N)N_C~x$ln}#{79PRhZ'
    'k*unt4=}gMaR=-<vETfT2Uy`@NY~bs>ZKaQ(?6a$RlLO}_WiN?n4(RPZiE|`>^x!oO!%435UiUMFQ29{tExk|R*dDXZiH)~sPh(J'
    'm@h?>S`=TJ=VJ-uK#W<@Wz&Ai+Ih}%2)oVj<ZWy62Jpq*GRA;OT2DByH_N!e`5wfFmG{sL%bogRffcO5+ioG&A<U%t3a&l-9N!Z0'
    'EyOIj6)$h5;d!EVz_1#RVO$@6!Wo3Kd88Voy-!x1z>(xC*q9gM*X(?tc%rataQ5IVqW><=0oY{BKfrwe43hCW_o_F)b(1sarwkze'
    '&BY!ee`GxqQBNlh3G5N9tHb`p+=s;LIG7V79Lw@?SYv+ieR;v$C}9@1FD_y~V2+a6<Yo@`wy@Q4s>Fy%!gPFL`+8VQ9shXKhB@8;'
    'iQdES7v1b;>|IVC|I9RXM!c55@+NRz!2aYcSBzXCvySi0a>mWLsCPp=1%EU6I+@-Mv3|z#`}{nDFV(+8*RS0wA2GVXN$4|httn3p'
    '*PTGX7Q=>vYrlb=?DSYn^y97OcrM{SH?t~XYQ&NS_7C9ujT4pOB3@4xbz<BD`Xs7|oV?#wRR5|DaX-!ymDTz=7e?@7#JO^tK?V1Y'
    'od*@<wtVD*K5)q@8o<69r=||~)QKd@bC_q3VRUI*;C$^_1^lug-UGKStTrXChw9m<C_~#C84zRKz}8hS6*tCu#D(hfw&c%64IRH9'
    't4;7&?cq_~N8l^OTK)(gpMVdW9npWWng!=;6yKfaTRyofm>-#SX`fP!f$V^ScAzqn<>vwSHp9q2EXUpF^({CT%ES%iRQZAb`ij~0'
    'z|Ns9OJiF@3<Cb{OXU10?qzw<xXhC%VrtCW`8L&)xi9KbZY{8zg-wqX@{MRq(f7rfjK1!LHZHuHnmFSh{*7aJk*g#8#dCA$C&5QI'
    '5pU4BDEVKkr@&(ij`si;6zj=jRmO3uBDZM{=Q=hIVSwi*Dg5>u+nuJZRZw$Q+wZE;?Tn4ra$m~3b`~48WsH^)*sNf>9)CO!V+K}h'
    'xx_x=Mr*<AB6LRSdJ~&nGv}uuH>Ic>24knZ&LTIRT+Ve^mj%2>)!PjR6boSvUE~v}=Em=<Y(>eRoRk)?JBYkN!8gMiE%8+>gX|mK'
    '2gHGd^XexSKO?^Y_uzU2*LuMFfHv(;J^=rg>1tRJHBLW+0KAcr4@_Fq)i-f8g5g+3-!Ywk*rc0QH}hS68Sc8||L=H4xjmUfe4&1D'
    '29@px_PfOFe8rFxB~~<LEt{^Q4z1K3VXTSyL6#epo5QATDH?Gd!9Fp+d7e<d6mz6-Js8gm9u=(R0eogGH!x2xt?6@8*P}c^GmGKB'
    'n`}#wtVKL$dBJ^M++XkoSnonRjToV^SmU{QeAL-RU4i}WRpgg>jjF}gN1uf*;%E1kXZpZ%{VbbD4%oXNf6ms{eRWzqH-wmav<VH2'
    'Psx{qPdz%_+Imy1QeIK*Q=Tj3wKj%l!Dql{6Tg(@3wq?Quzvi$7R*nwe8xvEBdFqi>WG{;e3w#8{v%=}me*KU6K$>L)93x6y{1>#'
    '53k9)RtXp>i5J_)#WXs1bM-APf)4-N@w`~~ug36ka_Y;M*7H)ttpdw#UbWq>zP-Wgz1_BT9%KC@9v{v6wP6fz$K9xNJQ!E$u;!1y'
    '`qCTAC>4&20Oo93SZ8uEPS(@bp?mCXH%V&LZ>b&EzRNY2U3ARhnl9@>Yg;_tPHT(p^`Z6p@ZI1$cB>!%8Hn>Z-bPH0@i?z*Jssl)'
    '*Sk#j(YA%xiSMtDHV@-<1nezpNS)q(EikyfJ+6?GxIFOt5h9n4)c`6oo<$XK9>csMhb(w#oSWIjb2&cP>l)|yVJ#~>*l?X3=c`eX'
    'cX%8feS9*vur{mv1+USJw#Y?EC$-1Z9)5e9cm418^Ka$nYg_SrQ6F?SSC?XZ?=V%Kh7^7`lIVnMs}5#@U%;@vGR)w+A@;4qxwH_6'
    'mTHLb8Lft;FPnc{@AeTx47*+g?ROn>P|BA`r>kbvb`G3NZ9Dy*cI6hg-wSUA@vb&P--G8{*l1DPiehttIdHP&923IhFU)NU9E)ck'
    'Fc;4~WFnu+>!6fp)ibYRKNA;YDnHLE#E;1L#uD&L4ep)2hv2yFLrk2x$PGbW2gZB$4zLyc&9$<MpIr-{GP}os8NQCl@vC60jPL6<'
    'PZisZk=tB+zQ_UTgA3ropi+w6+{if3?O5P6z#ReNIp5{^=Q1xPnuQ#<q0PFXZwcsHSKrCpUR_`>9lAa8C$_YOm}7fYM|Y3g_%mX3'
    'X2bPRs}PqIVoS~qp6l(r+xdn)ykT5X;w54n!SU3e*iXbk_!)@j2`inSNAd@N`^ulk{3JgoqdQz@^`;s3o3?^;zpCE&@9=nsYD@6b'
    'bA$TAdj@X|uRfk&6Y?pZuVDk?ZMfcHCpM&UrVW!8K*D)eYn@H@xWenbi5bZUJ8Wf^u}kr9-T3bPQPY9%VB&kSd@0pOUYEW{xoY(J'
    'mh?k)ex4g<&)*-+*t^<6HJM`kd{xlKrmxHGU`K8G4wK#pu3wv9!ER0rem(K=kL&r7tR8#MWfkoVo=Gd{x2!;Aeu~xC(8oWE&yKL}'
    'k+iH@%ZKN|b=2wmYp=0K&ndpY3D=b#U_aE^I=;|<V627t(l~8YJu?cAyC;i{dEJ)d!Mk^8^SZ0)PDRdrD|sLJ{x{yxorL+#2yjq!'
    'Z;Zp;tLAV&cNIR_06U9VVT;FF<m#=jH`cK-k8!U4(I<9Uz5p;)mvLjv`1Em2<+v32#b}>z5Ff$0kD0yx=nZfZxL*!(uw&TghLt+?'
    '?Tg#|4%Qg<Q3&>8%6zrq!T#$d9@;E+%}!}gd7{Smxkk|ezZdMyJ77f#)}gkmV0_mQymwl|sEQauT;u2US%HQzUo=HORl;$!UT5i~'
    'Ooj=@<q%h;rZM%%o>Ls|=d6Yzu<I(P^D1iAf8f|&iPu-u@5r{8Z@w$m3K3spY?0i?-<~yEGme~zyoL?@j(IW0gE~4U<`L#`h43)i'
    'n~P<PGfThY;~aYxeI9_Fi~1PGd&l$KJ!KT%+Wi3Sm){AU;o!cLwkMVNDjQER0e52lCK;}<-VTpH0TaG#$~!a}=C{5W?r%~Y2JyE8'
    'agyq7hvCiI@LUk=H&!>``S>C(#d{BX8vLKT;`<KQOlm#ZeiC_7o^yw|^+LISksn<(FyEhpuS%Z3uis#`niOId#le^_%$gU>-_cow'
    '$A8C&n6o(LlS`5`49ed?eD|)eN)T(nHDV5x<rkcScY%48uxY|`wpV9f_C1vE9o`D=JodEU_jjA@J`gtqd@T44s+B2#9rWt&Gbi$e'
    'lm|*(p2NbL-TvxG$fxZD&M>?q$0K^zTL)K`U%e%`M_|93uiDMl8wudOnkE5u>>e|xKE7$aL5R7_=~_*}rcoW8_b9}d$&2T3Hr%e&'
    '0(cGjuBrvLg!08MaqH2)dd^5~y)HZ0r;Yox$GHbnrM6hJ&zR%cB(4+71r+@#bY96X@;(GyBYh<JW@aciC-rIz@L0GX4mf7M1y;S*'
    'JPc>?p?llyBZx7L&db&xu<rza@WS#<NweVJUa+n<`Nb6xXB@7L{Kd1VfhGARhIK%0&4Kn#(5N%N21W_~PFzG`=YKt~s8<{v2Xk@J'
    'MP8o(jiJv7FBZ!kzb^QGM~sEw_f(<JFYF)LM6AuPUYEha#u^*OMU+p1`yAnQFX%biOM~}`d3+{#Uk@K+0<C*%8S(XUSk?INHTFB;'
    '1Y@`lr{U+i8bi4Tc(&zAvz-%f0RR56zLlxK`q_V{_XGVI+8xS2;eD=xEunlHJHv>>{JU2Xeh)BN_isGnt>7}fb4(f5{SYgH&CB%Z'
    '(Y3Y9yr}Oo%msMnMm7d{&jHw|Hk{W-x+`*E(avLe@QLq>^Xh*g9t8WMp1SzG_nEexjh3u_T)Sj0gai0}5WC{*i~gkm*5Z&7K8~yt'
    '+GmPMXII<ki9JBIuT0IO?5xpsozy19wKtxFBL3N#cq^yeiZRDo=AW{<m*Blkj407wqHcqDJ~=87E1!c9^Et>TU2V35<%;+gn1|wd'
    'C(KhKKE?hwW|xY4xoV#$kp=f0bBbk*OXs~*M=ss#RdVLGThvytUR=KvxkcN|GsNxqIqsI-Kk^ONOShBq`m*Rj0=&PH{U2ciTFr_7'
    'NGUc3{AUa;^es)Z_Q>`StG)N@_FzN&1hJlEqJJ69Qi%Dp!@BY2TWbCZ@U&c<d($7ne;3LJ+p8FB5bCgp_`o-wDXagozNb4}JH>xy'
    '_<b(oTYim);n8(#j90shYE8h2jr|DD8b5=Y{$KsQ);bIz_WQxua2wmY+$6ta%v#-GtQZ1=igj3>uH*1gwTxrct?pM_ql)n&#I#Gc'
    '2J4yv@&2wGsK|lXnfl{yL;Ps3Lc!eyTW~#V!>~13-6MGa&>bzCzwvy*(H^jMhPdHo3<uZU@OU&J7BvR<3D^%h&y(T!;64-B=T-PV'
    '7JLqVzgy2b&4~Mou`Jpacpc$yydPkHPjKIk;JaUfyI?*E=kOXP@-zEXH({KaU%7Vd9Tqu7&gK8pH`;kPUse2y=vgDX;2%ZaFCcCw'
    'ejc2&7q3@S{X%dvqS!X@ObJ_G@V|IJN5L)2ZORS5`=FD$h`&Y7jn#zE1~fl%r&KGA?GZj6T`$P>3q&3@&g2Ewc17)`;CsHgsbj`%'
    '(y|%E7b9E`!l{&J<^5~tZUbV-jxtdif-|$HTB*Q?-0!mfU&Ly-&b;T2;mPwH`|DOMs#RC?Rzl|)WBei~z_>IOj1h#L<T#c3@I?GC'
    '@&O`lr@969@l9Bd9`UH~8fyNt12MoX6tzz9=>-oLdt)4ylVv?I95-Q%Y#A&Dz1VBvn?(+uIKgnwagAB6lXI#?pODB|b1p}|BU~9O'
    'mZ5rZHWR?xDV`%!!W`xZ?%jd<0{k==+zaZp!F`e`^gI0wHMoC`3+6RNT`=~Q7h==oa=GC3kw3uN*g1KXIA@zor98*#3)Z=FAr1`P'
    'lPbgk^YkuoC*k=%tP`*6UqrnixjBc}!&+Zb@P|bWMD+a>eFxwlb0^xsI&7bgv8@*MM#|Z__jf;VHj}ldEqd_ZH65(u)CFfs)CJ-D'
    '$H?<TKLr@dEAuaSf2Q9$gYV5KZ$xosE1qMo5%KxFY>qjjNjsi%egxy}XSs{KA742a`%v_<3x5KyaajxmzWR`5u9AP`iUd~Red3xl'
    '<T3M2ti_wl^W!O#$pvCX7rwhEUu;!Qlrhz(6rM|tcP;(J^Q*o7Ra=+;8|+KD*gn|*odYqxJsRI!Nk*PeIk)QV-~9=h$8uiq{p_vZ'
    '#rmk|#p2j&TIrAu0<R|&aRle?%gt<0_Ymy?)+-#zM{YOgLT*IPiTdLQ@O|~iwaC}fnsn--ANrFcjC?7)_Ph7T-!Ui3vA#Oo-oU?|'
    'Ag({X^SyuO#LW6Q1Yd-)BiIDimz@Qim%y+*?~8`mI10hfY@gPO)p{v^QRE819`ZF{d{@TPF6xZ9f00Yb_phkCP@HdeZK_k6I)p>p'
    '%$DSQk7oe$SBg|&_6BSX^>0pLPbjI#11OsN!q@(dpCQ(@e4ofhCsL+W$~X)A$s<2@^;4K(ET^l{>Z|A%#9pCrg1o3ffEdSG)n2Y%'
    'y8%9W+WPbtS4m(ptV6GwH^S|N%Q*(Lr?97Z4VU_|l`Goyi06&?8IUiPwtQJNsYX-g$%y^OdVV=ShkZ}vnz4M~<1_CmawejGlXLU%'
    'K2c7p$X^t-Ws#5O{T3`o%s5wm8)FB`6Q7m`z(5d>Q(hS{<uA?;VL8mp#@=Ucg!i3;-SIn_Bh^x{PgixcPc5*CZ+=vh@;8O;;(JNa'
    'qy+A{Ebb}iwVc5ZSFt8Q`QzrWsg63~F2=gwxZv4xJ|Ot{(?4iL2zyqXea;D5m$+A*E}W;p?o!S%x+Nakj3Iolwpa13lUwA&xn99v'
    ';<Z(a>N}3qgqY$G#S`>FgR7~-JsV9ubAY{t?dvqGc|3<MUn~0l`0UKr{TJ2LPU;%567_IXJrl78@oJD4&CfDmXsoM&ZOo_77v`p)'
    '+KbmvIQOAcd)*%0BKN-t(ce9h<BRtqXJ<YdR87fa91_2j&nt5$kS~F@h~B?4`<16Fa}zl?WmCK_yib*02ezKx*NI-TC5<44kl(pQ'
    '_Pr)pN8@!vSgX`5Y8;{lP>OTsXw&g;LR$jAW5HeJu_$pkP!9!P-v<9R4KwcdEAM_DIhBqjUJ8$iiTBH~+^R|Wpm(or-~fIC?44QQ'
    '=hmmkl<9D|^XuG&INH7Vgz+c_228ypT!g*an0ww)FXc<rm3YrtoJLkJzFwLv7p>-$ZwpkyY~k^eBbE&>fI}eG75$SDSaked;NkFc'
    'Uc_m$M|Li<gHvt-4n7|cJC`t#nZ5gbiawsxE()XloHS!d6T)--Dfmrz9>#Hq6(II(6PJ+XpMGhb6m@q8{3h1VvF6Te=%Oc4PNPgQ'
    'hcnELf)A-P|LBAL0)L8Up6jDveRDSVCmz#y5t<sqTSZ*Ah)FO;@hcv2w2{Y*-vweDd!>^eOEa^uCtV%3e7Ijv?AfPYzoNg4dLsT>'
    'x1aczB6q;^my{Fr&q0C50@(XWvY;L_9^0g$Qpd*y@AI8AAf77mzbjx{_eb2nqPL;jL3|9@I6OL(-yT#gmSYz&66)f>=Qc6ViaBG{'
    'l@jqxsSobQW3>iWQ;VpkNcV4)QJ*#P3a|$Q`@4jOi?}A1AM^0stUBId^hk{Q^7}BKsBtzKr@etE?icDlseOo_Id(wazhzL*L?$=q'
    'O|~zv=dk^>1}z19Ff%P+z4FwLg<K)$%}+4v$dzXONG9%SgZBj(BF4bJ;W#v3oU0ik7Q%gOymd{mUg+Zfn1k<o@?Lwie+r!2MkX{('
    'JjQV>Y7x|5yH7srF@&3_uKV`05EBCaLtDG8$CStCF$?j1J?%w2Kb9*+T^iCVz<q*zA8v1pIv1ShI%(S!eTuNpZi$iPjl=v#`FpXq'
    '%eYnG{emkE_m<)BKmW!!*%7<H?c?grdk33Ac~rPJRpQ|Q9$Oapp8Wsmh`ju)zzhNh)c{9;Z4>^5e15?%%&cRd`5(duS&rPGbm<$?'
    'QRKBZX4sNh?TE#sS-Rx>Vam%2d-m?b4Ike|e+hncc~nQ%VLyQ1YY)H}R@L1;uGaQ(gR`@9U+UEWI|h4pci?@y#^`aFu5P=-;L+#3'
    'H+U`Zdus=;iT0y#cUaw7obc<js2>~F2j2sGl&yFv8^cHVZ?5P2C)~sPe?KO*((^FKvn@SuRd7DO57SBgfY*tAV^}-F-ayQ!6)}fz'
    'Aa2Bc2m7@Pwp68<(dsUVrwewqk@&8nK6`lXO1!G`2UiOB`4B#@KQ`#|*644?3_FlshoT~%n4ZJ$(_w@dqv`wh&+~QJv*!vet>(m#'
    'Wj#ckFFV6F;(1F7!Qbms6>RWyh4l=qxuM@A8#E+-!n1S793!jYS2l_U@o?%&RBtU_H-*;~7!%Gf<~{X_Pcdsr#|Zfe5DPgmkF!ZX'
    '?tD-zH<8b-^U-(9*7gkkJ}fltu*a*J!5T(Qh(o9jsaU>>=e*pj`nIWHI~lIvzL4@}=r?lMPxrm?lYiDoYDb8DQ-D*b6Ga@26!W%o'
    'Zf7YMj=X8g>ukU;EF$LH7Uzt3b3W=8K+J+R<jpT1ZVygSWA`bNOEy}Y->AQERPfEr;qowjbNexG&0^m+%fF(1UeFoBI@bgC?)KpN'
    'Y!9pOTDSg#eFFKcdwOe9M9af2s6qT4W)q0h;f!pJx*D_dhG+0r#XdFd^^=x4QSez=@mc;OG^ECbUMn^DYmdciClY*ye=2jq@by(Z'
    'g9dS|y{9(7ys($R<IR1Sv@uTbUg_jDhWAO*au1w{CjgVaDEG<vB1Jx1#8nQQ1E;%SJOIEgh-HL+m8lHjj64a;ps%Am4%28WayXy('
    'Sm<EDMk3DbhaN@%cprO{d0&9w9+h<>MQ#(ZU6`qhG<3ihj#=I_S2e(Uc{!H(lNX448qZi0YzmxBh^yyU?B5vd8|*x+z{XU}f?H;F'
    '`>Yom<2Qr%NbS$O4}h>=p<hQ>;5p{}EOzgPX$$WW?2A&)J9YQnknb1uTDHgTpmjdL-U7QSayw+ho#A%(`Mh6te?6v}#>YK2UFuC$'
    'tY=%9*d4`+PAt#T7WF{FFw`6BbcbXMc>ldJal52B3AXKZ8KK?*)d-o*doBRW{?Pr#cnEnpn14WCyV+f#&LHxx;qxa&f2>(q63^6h'
    'u^)I#?*aE>+WjWJ2FnA2Z4$jH$<RlB59P?jHQD-u`o%Thr~Xyyhv%4@=W5D!ig-MKvs2hlI~q}MycP7XRxoaHj7VA~yw~%_Y}i`t'
    'S-AHHv2R&#!)SZht-<aL_J`f-!C%+Je!p+D7rak&cPZ%rksaf4C~5uhdNuAj(QhmGBkz4Qp!+ZO%YNG`+ak0XyCwMN{jg7c)MXz%'
    'Df@G<Q&z2v5&GB3=yBSQ(9Z4Q{b2tH&7`;*zwrY7&HwXnVac{F8FnbyM8E?4v&g<-ezGya>y}Jro9ee{8dsTpl6LQ&U+PEb&S_tY'
    'S_5gnWV$6Gw)ztBqQHxoU#Np0y%icCs3nQ}4)&!rT8sJ#Vkzo#L+s3Z^97$HNo@Q*F7r7=4}R#438!N%lzQQQ=_!`t$z8^BzRQEa'
    '<%R_QnDxXWmXFVBe#)&E!~Lv|K->}RLx`GR)MJP>hQMw>tR%SnBBr({KIPNaLemPc^N4tuzE;kE7Jo-S$?F5?|Ne4qfVC*^sQD*Z'
    'ac5j-womv$<UH`6h#Dv7qYE1e7%6q)PHjJEfxWG^rq2h@|Hubx7~U3Z_3G5O)!k@YrO#VeU%c))^$Si9ugQ&OiD`5~xSk{8H_mtc'
    '{?*HtAg7LV&TjZ`!X%@=a|t=0kMSJWDRCU<G4dU&%CE=ZIqfRGW`?}QUjH>;;ZO60k4@LR2YVm(oH=_=ojs?2pFZ)Y`T(C#JVN&O'
    '9}k}Yn)P=0Q)bWosp50r&++hYRls@p^D$d*==b^hRPg;|?d%X{lPf7;vRaXgM;nN`W3X1GHJg?&-dmTLX}mGLH+&t~cf`!Z-xGOH'
    '<W`~n>#H_q{R>><7IhZJmoUeiv1av&$6t!GCqDL~Tq55NDSlzvE>FM+?oHrtxE2NZn&=n6&sNIV@U3fNqt9K!`*A&vu)L>{<HvL0'
    'Df=A4%G?j}8ZPyJvV2+VSmYXzOT4P&l_Cd*abnRMiZS`oKGJ(?`s@mOHzfbx(Bq=_ko=fE6Iy;0gK*zUK9JW1Sl(Iavx(kbtP^8h'
    '^E2lrH?k}0On<&c<SO7=dz&g?Dh=>eh<Xz;I2qK#k<atCoI>1=^_Q}?FWz(HCfGw+*gtx$Chf@AL#+R^?SOxcQixNwB2T5L?ipf*'
    '1oqVn;)Ppb1F-)iiN08!fnmC$Zv<i}QRDnepGZg1T*Lt@MU9?tzp)=}!ZZgZv?mhdy9u3C;(Tx|XZIWS;v(T|v>k5Yb6QVRe`uVe'
    'h}t(pb=ayq(e_EPG@N-W3S<2DUfQOXbgb_1_4@X18?zj+8`U^qzrCC~@@0g-Zg@NCc-#$*vK?hHJkuj!aR}MXb>xq&@_rP42+xMd'
    'gNZo)tx5TzODk%NtM7A$m;jtkoz<`u?R<fCY0+9Yvn|$sFqecqtJbQ8u^sX%bFkm6mMk^H)EZIGwm%mAORanldw0jy6Z01hpKDyh'
    '`d49}gs8Vgxj@ACymz>y_1Mt-9`O^Bw267CQ`SJ;sDLyjbNGIgFQLb<HbD9RJaZ{OQok~eg?ggirJm3mXE}_?3w&w7`b*jS3oQWR'
    'Xv8*hG~CUVdT-W$(}|CKr$?NmPhTf;Njz8h=KnAam5lXQvOF%<W>61YuV8MJ;n_%{^)OxK&6$*j)B~03s<26<VTOM<yQGc6^7;X<'
    'lLU-YfqNlgJ>HjOA!;(XN3e!o?wK$5zZJPN#1^OVi2D8ncO_H~nD55gzTnJ?_l0}T?I8K)r%v{XX;a?Oe}C9m{v2LU6kHYTcf@_q'
    'a&rArkIk;q*{=ug7CDz-V`zVxl{4XU#Z9L!<;Ss}jC~J`Pgl|><GLTwRSC-6m7;G1b<W|eP>!DK<CL)%?PuyEert%ZzDw8xp7z3h'
    'DDuI{<vgMs8h^gvL!j;h;w;ghOy`8}z0gmIPayj6$={$JV{98?njlYi1n(Q*x+Bg^&vJmz6+O>k!0M-X&0HI9gj`|FM+=UK=uhSx'
    'iAG*%@1VcJIw-|O;ETB*DE69JVS0z?do-m2m^K#o%}34d1i2sw<b&X6;OFr?A!<u~;ogAjJm5N|A*@r926)bL^x>$D!PgKmC-QWe'
    'MtIsHt`pOTt<z)d`nTidW;-af*?7Nr(VGvxPxRR;_N33_M%rtCa%2}wfAEtV^`U`(gLpnTA4(h;ElpDgwL0GGY#Dfui&_xpI)?rv'
    'hwsa66|*12t?|b_v_Hg)f$vZJs6-2pAA@@XHAe`~aD4xvt%Ca{FtH!CiT3~ONE)p*e-7>k!1D&*S90Xk#~6#8v?}!^=Zxb_`6k9i'
    'qWT%u`P%16&}O+k!~#4Q!|_rZV!$FU7d!%n?J|n#i#=nn`m)>|avsya;~8Opz$v?2FcyLJ+efx>q}~wnJ7T{HeFe>*Fisq=Z(*Lt'
    'd3LD}BidH+zG8idzt$iOswf8S1Ne!(s)XyP-o-Hh#S)bX;sdyLn_)w&;j_=wz-NUS))}b=0sa?!C;IZ!3~?vriMUQlVMB!;G1ojR'
    'IB{HahS}0I7j~55wSWD`zntd{XPDGl^;+XU{&hXtlC1peKmVmPtKZFi)veprMzvOz?3P`Ff9#vP*1@US-v_xRwGORj(^kG6`QX5>'
    'HQBB=_J{gGuDAC8`oI72FLl=IFZ%Gm+4_G^+v`yu{-<`^+W%hmw`yPir%@>kZvSro;N}m^9m0$z9%EtR=qQuCirOqj1AsY9BXvV`'
    'pTv#KBT*RqM}j8%v>a?sq5iX7j@Q*j=0@J_2Yx#GnuW(;-U8W)eG}zr?;c8AYiqSOV<mCViZ%e<ejcVYtwD$)&-I@N*6lIjW<{zr'
    'ea-w?ZwtZj@no*e#;oVv@i~?buM1A~>CmiCU+tRJ^Xk^RT{8o-KEv`1gi=~>*O;!5+I~oUIG;$Vq$9{AxRLJ0<n5F%Fzro*T&#R_'
    '{u0old^AyZPnZZ+Vqugxah!Py*`N~h6^}*IEY_93A74x3vqhar7}JsepxI^qF$MSm>&@34T_n=a{PwYs3e)e$qP?O_ix#vRgsqG='
    't)Wy;^z9XC4N9{@7$ECYMxS9)9@gqD8D;A7MbnYW)59`4x>`(aFu88l)>&RFlwBfv_jG-_PG5bbSlq%2mYd-^wlno-RejFZCTjuf'
    '!M(%#*6V~*sehmK+K*{(4Ct!=z<*o4Jy<!*pX&XF6>Q{b5JvO$u8#Y_47QO;kM(QjdRn!H<_n(lnxiZ)xxh$8n88N$xG{WQ6QJ4i'
    'Q$Bqea@l=KFHq~2F~fhqG-({7)VZ~7MMN2@cS10I>^b_ju5JEt-*eYr+-sy6q~5rP=^$|)s67wQ1nfn6F2E0fEaVDM-T-O#Z`cgb'
    '47P7U;U&nd=9qTkDW4qQ2lnPpP=drg!TXaOn`<GXjT9J3QO{jUH^Uy_axS(g*FZQ=WhY9<i1aC%Q+wjdXa9&&00p&@(qeox5ik2-'
    'dFT!Qd)!1OlP=PtF(r-=rJ>yEe(+QSnR}EeB|0$DW589J!-d?GvZ8c=pM}&t(>LJ0J#F102}3`_@)d96m<y_Jw253lzo41-u?2u6'
    'SMz*M(jptAmT^f&Y?HVL6~Bv=6o8-0+>QK*sGWSo&s>cE(Sz$;i~w0F5K`7tqD>SsP7oSUD?;fk7E%$b;N99=8ehUGZ@d+<+)_(n'
    'gAzdq;X;@d-B~z|X$dh}fUk=g%~<N1N%GL|1o@bY<)xM>r8eO4fA9sc*Xks7273@`$z|C;CTZb(#l900MSz#u#oog`R%%Z(ihcSn'
    't*M+UTBfwwjkD|aE)cp#L?6<v^W1Hw6?;rHSeLg0mP?xdwUk7sXiIBOD%7$jWPZh(yhjIhialLGlgd#}hPfCUM4_61DNS5!zE8oH'
    'Q2NF^JM@0CZn1O*lf6*;G-_kL8$ME`aQS1?+k`Wc2Nt1_+85u2(<DSVgwj8w@ezWY8>WoNc3GLjQb(ncNFo(eZa)<%I($Atpdtj&'
    'Ew)DR{me?8!+r{%!RH|S5jN>f2gQ*TMavT23qMXOwtEtzC@@WgXBE@61F-2VwZT&nc+Q9-$*B@VvERfM2;+-Z38Ipsq?~^3cHR)T'
    'PAw(*PuSUPyDdRAQ^U;vI+3)apyB&p@!Y*&n-G&kqS6SLNfMtc<nm}Q@jZs;FFL0v*;3HS-1tPJc!X3V(T5OD-+zrhd*dNW$^2lt'
    'g1^VA8Tg$M%Avuziomb^zl<yKlu4yYvSVVDmMDADcn}sQfFHom$5JIv#}DXp8LsLxsgi;4vy3_zn+KHog6Fiho6~GyRA-A#I38?j'
    'oy8jP+ZrCzqVz>&ev-3(Mn$Sz>;p_S58nR!&`y81_y0G?^I!}AESL_r@SV+vxmNG69{%*T53HzPoq?I0zIL@~&umOzr`jyo-K}B&'
    'IbE9)tkZES4Z!W~;U}!$TCH2dF<^qz%hdaHP3j0<5ry~tXv#;*3=WhUgx|%u9!kHzI)S;~hE^~I{Ar!6;iif>bOv~G7A$?M*RIai'
    'eR+zX5&Se}ug(dc`LgsaT)XAZr0LTlJQ5zQXndUM)5eUq{QvjI&QPkqF&}OK?|87T`v}ZeV=7JSChVOVe2%$Z27qnvW?+TWNUcrR'
    'gTMqIKVP@2^WGHp*H0b(tHO24@LIse%aawbRKH#+#sz>qLAuN|+l|8gWC$VJsPmfp-$X01M_XTuX1TL!ZD8%L4pM+4Io<2Ep;O;x'
    'D6@@WnYgc-(Rs3#{mspkPPrL9a?}6*e;Pfd)&IO-*phGc`gwU2)dbJ@HZN?{|KQO}cxD|zdr(JkUknJdqrvrm)c2`>UiU<dh;h0n'
    'N;Q#x08FBthZLe?oM9_6_^7pfaqI9O8=Ke6hKNV`xWL<+`uH9jV8%&HTaQZe1I7p5z*HlX6!C7;Ra}a#zLC=XL_fL<kdlQl;2>jC'
    'OEkjkuapjzQ!AKs3`)(}Mp_Z&6gF<r*5%g@;w6Zcp19V8vj9J1Okqj`q+oOTRf^F#)errYpi}zUnMyg7PR4d2QPu|>B+5K*zsbf?'
    'Qi-2Fk9?C~6|@9S%|zL@zsQ=i@+btSZZoEm5w^aeU&Yc@xh)u<Cu9M*Yy*AX?kzjR;zDZEV{~?1BCHDdlCUbKzu8E}fFvvaF4w@<'
    'pUF;GQCMZ8$T&@pOAn}j8AHZWL!1`Zzdym3U>h@~q9Dd9WTT5T8Q7Ga1U5}-w5IyzHfL0GPMyH^O=<(?t(zT^AYjtyB;{-{IcL9q'
    'McKsXXF7}|*NRbS@AI%K)(UV(#@Bt-VWkwmg>s#dt?%-pwDfF+yJ7f38_lJirw~vM0=FbFN$qDu|KPEVz+3j>G+$NVJN@```xUyp'
    'OyhTs7L(`&+W@$&AD3taG~QCgEnN1uXk}UW*lvQf{tRip`XRn2lOM!!n}o}ruyIZ5ur!(lTeaYEj0<T@2gELd{zxM^1~`ssalDyC'
    'ub@#(4M%UQR7#23B(2q-bru`4k2E5wpiPNUG==Qwl#P1eZ7uKdE1e^LCa1c*ex4*lc3E~$7jtV(CenDaSd~TuZ4%MO2K#}x+^<;9'
    'j3hb#I${Q}uaFArC!Zr{v`9m$iP}%Qi_OUsv?E4kWE9R_<=x(M&WiS)JX=A04Evg>^}j}(O#F+G`z_iL0JqbaDb|iV{nc`|M*A4?'
    'R5h0gW-{K?Zu5r(xfpZ8#(<RC&*vq3e9Ei<Q`<ZxUY5yYpNZ#>OV1~X1OIM((b&8<b;{Oqv{S3E@^kV1PT6^lqbka>^pp!h`7m(w'
    '>Cvp0X?&$re?W1mKgs#1if?aCxZ&;<aWoqfGnO5s|GKQ)fO57)enZ64VjZ}w38U;y3waQ$tIC)8w%o$3qO5BqhYrf>u$BR&<Iw2o'
    '>_Vl4Fi&^h4#%B@t?I&<9roQ$kM=f}#qm8cE$%!Q9~5BTrdZH51U-@@9lI9n&GGNCLn3|6WEk4zaXTNQb{a`{SNbmWzVO&yb}9qK'
    '9yW^{LovdRw`*g$*Q^BGZ&x`*u86yf{6$GF@hu+&`wUxCQt620dPdXZtt1z{Lv#du-$YSy9E4WkvOL`uFSDy2T{GSfvl5Y=(N+ie'
    'FW_?de~btcZF29H2C}WYbJ2>V509?!$(XZo4`(+rZ!T*$Ota_+&rt#<^-E<d@aw#VT(kuX`45!hLke=yrrv?~xIsLO@)Eoq1gV3o'
    'RzNMk{^(Ycq@6xdlJ+g7%cQ9wZW)e`rgUX?hvz7eX2Zrw^89NdP5<-0=bw_{T-s$_lFQ8BBVBmw^-=u_PtGEa%^sGU0cX8X9wf<='
    'g($5T(qZsktSo)03VCnVuJXsoj!xiET)$_whL5}EHu`~M7K+gueu?t;F&<#|9t|MI0u*vD#i+u+jE^|5GPGzFCCb14fb(=w`+YtF'
    'iH+_MqfcS44|rZ&L0YG$smXHCI%^v-zB%STOvCalE2&@NG`3YX=DLeH&luMB-;6mZuAgMQZ%Ku4ml)lMatESCG|fn!igKNTR{FW7'
    'Oy*Uh^Gvxve<-L}a5gXRQDuC8@%&LiS0E~qw56Pp7|kulKmA=g>@Dra#wf6IC#OL2QZo9BqHXbW1PPdPsfAS4Ok9Jac6-V=T8ehT'
    ';{4BrJT#tD98<f-T8{8>Zz)Meog`T!s;Ov~w_Jy9@R|j+MhV(Cmp@w)4k2k=P5NT@eB9^QgydhCB=0}U^)Gz?kNcq%vgwYClAEuO'
    'd@lMWq)5rDhsZ6m7LB8->0UbNS8ooBW4N3j_)vkrENMh%2=niXn-(o8&0({Un&|(Cc9(J4W-z+?>VRcb(FXpf6uar|q*k;?IoEEF'
    'Xdx(z0QU<eRbtixOg2mj{Pu(Ubv|wc>s3^mCOJMn)|$(1y78H{G)vez3s{<{yw2)z(boO6kU*#FW<El0p1+W)P~Z}hQFhZ0N}{Mq'
    '2<*h;kaz1dwMHtGvxWFmoQqN}w)JWZYEySu^SV?H4)d|`?<gh(h3GF-lT+4chLN08o{;CjDaVQu+Y!pp7nG7~Nmc-*Bcjf!@=K;%'
    ')I&tBSjhfy$?~#Pxop~^^_ycoHx5>X6kmadez$BAy^bE|c!KH}A2OoNXw`w31+iYIXraW{aoQ}G;2j8AW@^#q<D;0YVkV@RKO~r&'
    '(-Fkn0&mIPp`6TL1<nT_W`ggBJr}}f%-8)pmyQH1{cOMZIH}g8TYbLUo3VYHN&7Q-@Ew!j=9Dacz7Hg+>3`GbZeI0y!bge0dr16j'
    'EWCB~F+pj%(F5WL%!LX+&gIVhPSvTm-~NTQl{Xtn6mEzvIL`N@W$xgJ28xxKk9=KnZ2P)x*oa~#tC<yY-Xv9ENJ)j!PK88>z$}P2'
    'FlG`lKj4m42jd)1*z6BF@29**D4*e{(_N6H)U<*llqz8bC3ZyX*Qx^Fu@+KHB&5R%89&ilFTPJ{L{QNpPGh0pqnT&~8P&OPH0+_<'
    'DQK4{X&bWow~(+GEw5#{fnV}UBxMWsMbEtFKg2QE9*u1w+z$U$mKJlx6x(1vdW?R^cCQe!!hU$?l1>$pq8(AZ^Op8}_E=6`Bk3gY'
    'eYXr-U_PWo|0_A#I6$d<CM_GWT+?KyH1TgPk3HY-wLsag4E+<kW|9!aYmTNg`Vf9*RI5aKqI!Pz=Gl`;$;wGan7zQ|@3A9JS#Fem'
    'm*`ACw3kY`V-_PYDN%|IkgAtFNB=A(Iu@;_2_J{&lN>^$PBIc=T;Y2x$&JPfM@k!F*X@yFS0TZ=-OD&qD*3~%v^{W=-1f7W?JZ~G'
    ';Ye(W+a8iJW&a+9M~5V+0S8Q(%wAW>-husnmPfX>i~2cWI%=(8qiSAA5#v%>X1Uc^$mC(Jk+;Q+-N~zZGlpAitqQE?ck)+BNdF`x'
    'AvsQA`AQl!=-1ZED%OK5OTcX33`ab>B;8%q{LV4e9L3{&Jy^}KJLMxhH$?Zw79d;t0o#PFNu}{<boSLNNrT$@vBG^hNz}GI!41LB'
    'f6H1qg7(Emq=+1tu@7y1pFnI2vG)umRFNLZ@!|cK^otm0Lv5SCav@mD=dI-SWREc-)xA+p4Q$qj9JOcxz?M|9b?5voan5-yu;<yB'
    'hhlWOZ#<KhxIau<a+*(u{~#^tpUTpb%^)jDl=vljYEln9>ms;3AJ{Y`S+#pHI?vMgsT1Fh&JgZ(v^}BB9G9jeiEKEF_ruECS<>d|'
    'aw$7(bDsE*ozX6yOZgXUk=>1|5y@uy-b33yV7qq`vyj#6;P)k2JRzw^`Iz$SK0c!u9f0dWvUn40sfPI38hu_fwpX#-4z{0>KlFDI'
    'QUksJLU#I9&f~MumTa_N5nGDUL0nD<9t$v!#qn6e{yyie&o0Wz;CLA!H%n5HJl9`HGtu}V&TS(J)zJLlc8O6e>^k9^IUW`<a&$E{'
    'q_~Q4={yG@+Ngx&Cdz@459E1dky{sXn?!v+)84$CeU{7SJQvJo79+Od-VhcoBsYa@8S&1z+ymJ*$}^oEk}GDmi%Zr5c0#|%TBjNe'
    '`>7b`A-_Z?EF{JPK)jb@%u8+VR#xRw6y;GLj9VgFH3jwGR)S&#2*VykGcCq1BM$@dDz5?H>q|BDn&$TkdM@X}(RdqvPsErvq+KH?'
    '1^$L-P)IV6k0~U+7_F3~bw~>9qdgyECK{#4aN~R27#pebmdp8&!{PG(7<>Bd@Smh`n5-ZAzt3wCbbpFpq!8mhwJ%~#qLgC$QDH{`'
    'PrWENOz|eRth*@L$}uz6YB0~QziSaZP7rcHBCg~75Y8Xql54{Mi@Ywb5#s1VI*Fu#3wfkpxg+N15|aKUiKNL3FgD7Y2WmcjRqtil'
    'wW2+XkCssf=*vl7wJgoV$5qlj{OjleA#Ftd>>s6#+KGl^1H@RAZY)Mx3Op$|pA@$p?E|)EiqR5<wBm<vddoE87$5RqC>Qj{IB(I~'
    'j;&IPjcZ12UR+u{7IG*;a*VeG;}|TGCJ5egfLz)PaXr@hkWV7o&4diF@Xs_N2(UW67yq2HJe%-MC7E@%-~jYlYZJvPw_QEFIr_G`'
    'i^AYzlw<Z=<_&qKD7i^{kV(Gbxxn{Ee&jI3QIzs8NiwuuqJ=5)(*S-iBud}o8yg42SacRR1}erpQvUIuWX-THgE4Vwe7lenM(%BX'
    'ZerVlu#G6?#KzaMdr3TAAAJt^1d-o>dwaETgp*r}zx{@{9F0?pxM!GCu1ty+Juy<nw3#g>`@=YuB7XsRgO7|t$>H*dTFMvm+_1>~'
    'A%>4eM<%U<V?KXQBx#EG!cA`#l#HS{h|BVbTs5_3;eE$3xF~aaJI#ydqC_Qf98YNlYrhne;T~EsspCT424XCCkp3EJ2j_@n0y!OC'
    '<UBsc0PJetcTq2+_5$=H*e;0clK6-@H@kNoPK;n=wFi_}VfbC(CLHC3`8xP)z)jkT;Rrkr%#QFn29wJ}IghALvM?yq(e>7%#t$1$'
    '>kAx#ZT2Bx5HZr(<MJuI-PJz{4k6g+uBg+gb1uupr9FHfFh$V5PdTPx`zA<^4UP6G<AqO4GOgnEVnofViP9t)8yA4`Dn8@ZY)=}*'
    'l>1Sq#%(ROs=)pa1V(|g!E#Ht3+Chv-VW68ezi=%I;Mml*<Qrf%T)&P18e04doM=)yrmzGPd+N!v%BGkbPta6c}suXPDWk5783T!'
    '0^4Q?6G8k3c6C>(vCw`Ld##<%%Q?UHgUMNDbIQY$94O|Uz_J+26dpPVxmP+<W@SljvFKB9RCkFRa%={1*1-5HNWHO!eCP5=R2s#I'
    '_68+DObL7$T;E&T6Yk{(;=s`?u(74m7xM3TE>QlrEa}B#q;5yZp->(`8!itJ8(gN*^58PbCVq~Y{lFIHta-t{06Ig|CY9{G`*|lJ'
    'H-yQKW4;vg`grz*Bo*2S!D0L*WyWHT6i_kT^TE}q3%OF_i=ZzN<J{41W6qjOu?Ze@5$B0KI+rbuMZFj?WjB4%$d=@CX?RwzU21>E'
    'oRB_@R-F^d-mr1QBo{P4Ws#MV3@(oaia1H1-3ohzc4(yp!AOkzB>6EWOZKkQVZMRKv2((d$$S9zq*h>3fj=)3YSBhMINaA)hM&<J'
    'QO%j|3$Kg5@iJid2>01OM;T3RJ6o?=POgx&aO*e{oW@yw%9Mw4b@G;<D9cYZ3@QDd@OX%|)pK6LVBgRr!6hOo`zA?>W#|utR2=#8'
    'Q8Fia=@qv({63NG$M$8ws%+n4o{3#kpUK3ZD>QPqsIhn7F&M97&AE&c``zkZRFdg<b#Guhw;wVckMBk@=}g$;{_n?`OpQIGx&_)z'
    'st<8q1YS$J%HiBL<Yv|<8_#RmD%BE>Cz3}Qnh;N30XH0q_S1{Kz@7&__R{pMcuOs0>ToN;cdZpt&!Prij2Z1-3T}v5nNqu>kgr7>'
    '$o&lL4>n>IB|wBM7Jq&zH}<ZHVOzOqOE0ACq%W$m*-B5yQoZ>*J^CIT@9-LHT(lSRG2%iR1p7cr(uF9&MKV<=i^+Qj#Q7!pbL>kf'
    'Bo%oL@Y|cabMWolW_-wY9gCQc%MZy7C710<Pe?^lOFld%;yzLHE5&AY&F=|rKljTylYA%121m4Fb6-epqP#VfBwm|Y=4Y1-$GAoY'
    '>~%ky6UPikC^RtFjJe>2-xDpZ1+Q~60^2rhWd*NdUW{`owUbu)XjT?yq6`JL2Y$4XBEN(3gs=wXUJ1di5!`-?)p)&0w4!1QDsMd%'
    '@)Ex!L-<%2Him(Xs3=R;mRtT&2AJV2R%hWY;XFR1S{>lZl1wVEcM`rIq?K~4Q29nK7VTr+(?LBqSg++V-+SG#2X0#M_F#|p!e<-e'
    'mci43xaBVI00*Jm>f@x2ws%X&7dEv5X9#Id96!X{epxQmS@5yUi8t|+$JD2h2ps!U8@y9+X0)@0>yCUC#&?~C7WGIKV*$COBdgVv'
    '@YC#CVUlVw<KsnP=C@!^aruA0cAVp=7AEHiIQg2m!msMLcP^;&0-W_UCBQTF@eyzUN-YFp6v9<qkQC1!JVetTU_BA;|BUv|Wr$p~'
    'Z!xkPu;L5w?viBn0*qUq$G4O>)#ON?FA#B*-^tB*7Vcufiy$0vvbiLxTI3s$>q+OoeVSvOg*{D7BKIxDN#hDIRxJ7tc&(N9FwmNy'
    'l<(=tWTMcv@H6?*tD#2pIQ34<0FU6A#W;`mPT=?&!RtM5WJg-b=V3rRKfuawS++KE$0e;Uav>uzj!NYFF()58!<LUD)EtN#;rVo)'
    'Sq_X#pYbuY^cdPI%7syzH@-eX`3k#RQ!Hbgzoptq{_v+5J3yl!5X1e`=*FU-i*qg9pJPU{#IVLR!hps}2k#u8b*A1g!ts18BgX9Z'
    'F)8H#@%cqwsMv3c*6mT=8s&6E+{kk<D5;=mtEeQOKz*ngoi)sv2gP`f*lHq%0pEDQamb=x5eJuEVUJNthmCL6SnS-WQ@k6=&G=%i'
    'sSnVf+{Ji`kDe;9pB-6on}W;5dY^df_TPG-L~oJkox;%`W_R;X{ZZ6YMXlLcpbp0C6>+Yx*UN2QT&zDtUE~koedE4Dj6Z^XNpb89'
    '?icpZaUL{{`QgvyV|m=)<HKqE0@w>K&rNYQj$9#}3^<f{)jTev-a)KC%mjWfwR6{+a<kOVU8~ED#!hK{+xDT+JlOkhx7PY@9Gdd?'
    'e(%()ZUX}0{b5&io4dNB?36=8YBcR?t12~HlJbr1+_TNJzoh={VSC+Q{hRjfxtLah+nQQ{6$lM*D|0IFywvVX%LH)Iucok7&lNVY'
    '=tH>)T%%$`phqPXLG9x$o#-N)r2JuVwekgQRYpgXwxLB6tou*qYH&)9!POqVM5<hv)FiP3q0WF4uNlo#tqYanBGt|(*06F(^FkBT'
    'eI+hbPl(pZCVh+TE>yaab|hM?i?&&=63<dTTy?$F#>FRN*2T0c;o1a!i7RoKM4^C?LeQ;YOX)L@)C0i%6iVnk?3lYdpQZ1>oY=i<'
    'p>QtLv~~6Dx|?&i<4wDb$6}4sL)AN+YNp=XYiHA5yYx7=!c$uL$2FD-!MV#BU{1I5rsuL&=7J*X_zgkxf!{G~cBnkY%ZL<8(|wmh'
    '5jw!%%;MgQvYJrl!1n_9T%JPtR<xB&uKLBEOXUG+jml6(+Fz6nIK89zY@uQ;=%w$}#LAGWEip-}G~sy&uH(4xnbpI}gSF|W2ctBh'
    'q-tFqX;7U7%NA3{{HNEQ(g~YN#VLm4!#)rbum9=&*nOE8wST%EEV&gEw3gTkW&B99Q8j`4EYH{UnZ@+KyjhP!q^n{3rESEQ6!+>^'
    ';)AK?>LQeO&SiL>6$_<_0w#kSz<te9Af<NiXo3)Y{VqeFtb_SH#*;NKMQ<PAJ_mtY8y}F40wGMxtvy~lV_e0@_7L)Fqeo!X?-!$J'
    'nUGt*6+qSDlu~%4(DoZL@%t%MJ9ru@5wr}}s?qjDS(;Sf)fY|#O7h0;4gE)*rz2S@rl7<GE#ZdXIyN-r#_?l5$%3^^La148SubE4'
    'wzg{#K;tJVV#-!TN^1r68&j5?hWv5e?=t&|s6%k}u%xu-6H@83xEm}WIJ`Hy!g;R;_ps_Mhugr`Ye<hL8W^g{pmI~zys#9XMJi9l'
    '1V{#<+Mbw5T+lOlt1W9Ikn>$s&Be69sKO^+)AUue|5U<9e{o}KahMV&w+JwjXhyu{$Q^?{`Z;ntR<e;#vXM!S$~9ttrb)7ffA6SO'
    'A_V_Kv?R2Hfmvk}W;d;AHtA%QN$0kkP@B%{vhcn1)N<lY&ZZ@gvpu!HX(R<wYFQBB#EU`(J{<$!W6sLTB8@%^U47tT>1(~9lJV8S'
    'RDMq9hN*sy#Dp?2(TueeaGE2hGxP6rfctSkUxaj=3DR{0lwp&vdFaB`XSiA;Dm{9|Po(4wv2;*FrR?J_J|R^S73Q$j38(xr3Kdg+'
    'tnOD#ojq<|;>4thK{!dG?8lHQ7$x?CCaa+u5kNsqvtpVVLoxKLNq#}Oh_ABRJ<@ICRQY16L=A+LJ-UBbzV_`nOeZ^by>mfn{g{gR'
    'rdRcMExLD!0soEQKb+Win@_;jO}-U{ej+VyKCC5I1wLx{ZHyj<jlXA;M?QFbPY{kx6$PhyW6M=A*h4s;4On^?)o;bMVCbgrPjf7F'
    'mZ#I=-i6QvuV>Ka*Q4=kGU0mi`R#cFyL;RnMxBEhZLy6!G)DK7-6u?6#9|Npro8igfC`zt`L#0X9<h7?|M@Qb`#Lwkk6hmEAiq`P'
    'yWf+_AJb{XeL$K(<Y_sU<WmT<@mhuIFWcvnL-Aa|MfAKzGDH>7NjKO$rWq=k7Lz$9$=u$1pOaBa<ziOeiGl#5b)wHPN@h!xad5&K'
    '?hB&r5C&syJS6cW&K;F(sP$2#At?2YlL>vW7262g&t7V6M%RX+I8Cx(6MH3U!6Q0H`Z0~6Je{|of#BZ6@)5PNb6S<4ThX}$zX#{x'
    'TAlVzq+DMpgj0&+tPzIAX*`0;&*d{1?%`_tJk2N0E~CQpG>_9&m~H1%8WC5CG#|g`1;toA$8n#eVr^Fr6f%j_nb;d#)t*T?NLk@u'
    '&JZOh@H@(@AO)eH4oK3#@6>I589K0%e7Y~3?JtsnL0^%fGBkvBx5+NY^b>ri)?2xiDJ&MPwj`Y*g{WGKDN&+Bk$NZWU8I#@=*5*@'
    '6>DCh@1`hiqD#;{Z{zuf{dG@`VCi8>L$n1HN}gEe#*&QYhY;2#g>QF;ZJIcjPHs%yOP})TE|fNcJ&BZRYKh`0MEI`D`z~tvmW!dY'
    'y+JA`o61_IT~J8P(;Lwxn!8U3+fdC^gx-4Qx`|(e;J8<@bXt^O1a`vs0rwRuzJ*D%he~?oGMiAZ`|TUb5>3p$Qn}*W`#C*2MBUxU'
    'HD}v_E%Hdsh!pPP9I4*&2qy%QIv`g7EVU}H*%U;xUfgd~OFXI6j&Pp%)V2~H8>Yworza@xls>>Tl#n?goFWB?`wLa`cPiAORwzNC'
    'f8!@pzSv_@1Qcmu#OV#?pD_)!$new;VSdCyt-EEQR0+0*&yJ>a3^lO7yZZKuv{28wkisFKx`Zl~c-~q1kfk}o)5Ia4%%w<@3)lu!'
    'zQgr~zeSlc!c^q%`#~y;*cNylj}Qxs_ZBLNQ7reu%vpp%lf{>4Yj85Br9VPPM-|n<(_IyDDpGkx38I9<HH<|u#e(S<F-3|~z(ypK'
    'gDIKZrirJd5O_-raji@lQt6?c#q%7emmKW>BJ$uo!#S)nS`eqb3!7oD9*VXKi-~_&K1t4uitC)$sM<&O8mB0j?hs=v*0#suF4!Mn'
    '#4}yI58W%I)XS@fkbTM0cMA`X8CV;WViYY2NCgHT@<eF{h-<3Y>P&W|$REsAxDK4kc*K3e@&saX6_?uKZS+nTaFLEJ4$IK$)|j$)'
    'w<lt6F&(;?W?M*!jq_r1*V|sKn(t}WV!E}U;8Dtx=Sc*`RbK_zsy+(u)(Y_0aDYF1nvS%U?Gx!lY=U=Ds$>-Eiamk%U-|_lUcVo4'
    '!m=@bLI`%SXky00Qwg(R%rDyd@G}8}SAMtkAssyfI~l2h)>P27gkmy3+d{GkO9b!soWwJ+#M8%^u1r_%G4)%g_klgwxtWTI>%(!a'
    '6-<V^^uQGKLsa(PgsmIIa``*fYls+C&@qKH6s8@C!p-TMggL=pMP74Jo=``V<;A4E!oC95c(;nN30qukwKSD!=Ph{&E1Xj*7bO>1'
    '`gJAnAj&B4Nr_Yj^S`cdi3OVIU1}}*5ovm!SNJx=R%-ay8&0dXSNoRX-@b8@hT3D3F4O^!i~GCsnp~z~TdWJ<&9C{*b@>FV>3!P0'
    '->1EvXwyPEAJN2$34Q!t!~L{aUPdS;0}dD=#lb(pnYy8}IpK-q%+9_^d6^MS&_LR~{M1UV4KtEQK;KJJJ<_;5iHGf_3el6WWaR)B'
    'WH~ya+MlDm;QvqEn>8oSbXlYS<-M&h`jG_KMMw07nMYwJfpqf)AO?XLssJ;bIRE|ZwKG#nG1#u^w<AthM1^ezDV4(>*It{u`jU>K'
    'J+qnv_BOr<m|6o}s+rx>S&4Kq*#fF8Cv!Y9bWr)mGR6}_-{iUDQudL}u^`DT&SOk>E$+mibc-rik!ghJx?Dai(|o!w3|k9n0i+_}'
    'rzvJrWq(Mh`Yj|`r0Q_CLH!o(ulbhk4{=t#4e2gxeh_mJL7-UAteAFbCOgnA8EUJbMZbSlly1V_m-I|41%KwQ;fvRI*w{(PNz~;F'
    'HjCWPQCg8ZG6B|%PQnVlhqXK)HO6qemg;yNrN`VuYxK7Jp~?~wD^{h=OhbYAr6^&%<WPD+XB^DY48dUPH$|n=q35DAygmN<h?tNS'
    '6jwnfAC&3P865naACu*4r0cG%>l7Rxb_X+GOC6}r2I7$~qgRF(3E8G}0m^9+BjJv2QkJj`jHv27Fi-y^dnvUzjA}hm(gi3O%1l05'
    'C^a~){H_BCMe|3Y-U4*Bh|<X%m*)WX#_@?pYd?h#%WH!)m?-mFamkH@RUl^5Rxq=;D`%y)9bcnzF=qyrYqpWePXW}8&nKO83Bi`s'
    'DOHA7Yw=WcSjPPH3MPEppU&{Q-K81!4O@zAl+0>60QJJVphu`L%82WUvOThe(QSDfbbEs41bYbanty2BkAd1Vm)v|3{`~dcUB1sz'
    'g0zDFi4H#SvD@%h-{;*!v))Uq&Q|CEIXoN#<Ri&Bk-FFE|L(NdKLzc`Xi=$s_}uL=vk{$j#M&|q%uDx0bO#b;zU-IL^GD3SbgpH0'
    '+JThW8<c6(OXs8SWOt1oVkhBcc-i$D{Rv{Y=vp=R3+B=@fBr)EYSAeMB@A!b2Qg0rG2=<9bnz>P?l9$L{rq7Pm3eH8Lq9IbUNb%2'
    '+Mh9-@_?>M=Lm4@4^gUj*b04xc|ELK3fier$s8kF;&n@UY5${M+YRLPrt~}ZAYcE<b=I8rR9)g(_ks=nSVPwrbdBp@Tv|iXVer>G'
    '%SE!&K^3C>Y?LO++=^m0M`<dcUUYT}h=)XJaOt1uDS3QO#!t{`PT5^i*>mc5L}!HbvP$Pg-64;^r_<N@4+ULeXp-t`q|uSUe-ji)'
    'vLh^@;!bRfLD$w^B+O`wXJ)FYUR9LO?O)F6@gS%VZ{M#mq_55;Er=%^3f}5HvTa0Z374Q>U))w!E1zmcFf+-1&u3IY(Z-i|*42%*'
    'i_#d`bza21;dkRZ+x0S{_qvG<sxu+Wwp~TJ@zNNTSm%2`UbxJOb)EIj=Yy|f(;n?y$VZ<u^+nu~FxOie9B*~8#|o^E*mvO)`9_a?'
    'jv49t-|&4=4x?bD^j?Gfo(7<{@PoMYLb2iR>NCKwu?NsS0RFr5UuLQVMwF|vo?)1=%s;XY8Z9_asr&7SQ^Ri`lzz7cKbMz(;EM>`'
    'HQoM*x`C*a`RlR6F(1#WaOzxREcdPK1+W$o4@Mk-V{w&ZfV8%KMSP6cura!FNdn+b+}RPGNkz$6B36U4>9X<RFGWc+m$WHJvt9-x'
    'OUsmf6?HuUUCZxamr1t{h?THDQz>uGcimBy=G8Nx>j~&gl>A5cBl1nqsh0F=X+N~QkIC9J$tIh5Dz{V;`*vuZ0YSUCqHLY%IY=J_'
    'DAT6BX4w%PZj_T0bN?eMA1Lj9DB3TM_4%6>=*z-`JGe&vG?(!;J_NgcW2~r$H9Dz2;49<xkDxMVco(3IqVr-9`Dv=VF#M&_<oDaQ'
    '&bAhpNlV&kE@wpvji9U)dE$lW^eye|#W;%PD%uko+YX(eaR&0D%Q`(@v8R=QlsJzLimFcW_u}9RNb8#6l_Mu$yGc^L-B3B`v<(T`'
    '0oB<?TT{|o0r`dWT|4wzit<f^?y6XO?;Y_DbikEe%<VCJiAJI3%hIb_)FJ%kvTq)z=c6TI>GvJ(>s&s*jQkK#CrSUzPIQ-vY$wrS'
    'gef}^C)v0@nggk_npe=%9D^nD(21_$0vabfPH=a|;01IuO<Be+)*tJxVtB!6{zKTeB9_f%O|PKC`OO_UX`PZewH#COicaey7wx{x'
    'q7qYvJq-YpMOPT-fHQj(UGeVArD(p_$d#o;mk*kkRhs2k6w^al;kI#AC1^KYyk&mu7(c`E_*t$^#v#!W5Pr?Cd^+l8M7EG`g)46g'
    '-$T*-sX3wXZ*mKU6}GyspzsTpJ(Lv)N+;L&h;5_6xrI{MjeT@sx0JJnq<1bxow($@HGcpjLStN${Mh(({T_6ng#DnL>try53-KD1'
    'tUzx)xQ++v8rIqEgM#KWJ!d&w`VsU_oO`*(0)ofgDtf~IAH9pX-!8iz4Lfo@LA}Hfb=asvM)dhR3UV5CAXzcZG+w)bfJHPG!y9{I'
    '^hSH{xb2Pc9nkGv{YuSrQ=JbkZ|e2W{A}y&1#l>VX{j1`jj4wf#)Ur<8gU1c;@O_kGY(O**4eqK9>3N+(rW{KEJe%4YfhH)me|+L'
    'UNMF14I_wLF~!#!+?GBdFO$C5n9D(e{$f8)*(~E!r=a6&FWh@Ww&i$^8rxKhzbCp&NgNEx@!smAQ4nJ#_l4$!&zq7lq|b^d6X9_J'
    '`d{BMg@cxd%_q9XDcpwa1O|PVkc|o+_A>3TeAKQ(G7_=8HQC&u$luG(pjww;onB2qb$={fD~t0JwVjYu6;h7C27nJDsG>vCMVlk^'
    'nkc;yvcg^n8dfI_daOn&w<TMFsmkPhs`xX?#>Ac_`6%{mk8I>2y28h?EbpI)I$Q2>l;^6l7*P`BF1h>5y1}_x^<CADLQ(Sr<J0m7'
    'W_vnSXJXW&XCuF!%ZADBvyI7yeC=}fqF|}Os!Y~lx?zbfIKi(Cmr<;?XPof`O8d~RfacAF9wU8W(3)Rl*SRjuYe|*YN9Q1)<#mrc'
    'sM0#pdbG`)!;pVT%gMN+m!Kg!1Wqj#cUG}%5htemY=6=Gmg^*6UOTJvd%yB7&gsS{xqJ|%hNLgaXIvuQEW5xgCS_+udX9XB^Gd{>'
    '$rgS+RuQ*X_vCoNxSZE0*z*(kpKFq{!^V2KYwXswpC5t>Yha5O0~e;)kKm<blXXiSyVn|}_s7v}C19VR0H5p`HVb)=7!ja>Di<}X'
    '|N60>>_rD{i|iWmi)Ghmlx@T`xw|3lHE+QAu6EC~YXiniAZLZrqEULm`i1N+lxYu99?;wDUk`{6?Y+3XeYtOOnddv%*z!B;xA~9t'
    '+p%JYlawv#RDr2Dr^cz;Z+d=)eg@F*h#z}}?MLPV`BnD!cC|6><;B$_TN%(}wpCxP4$a4eWI+mXXmM8m>%U?c<SYHtP>_~oT1M*S'
    '=V&^9_0z8@%b5Q3)6>~xGW%&{jF;Ef>^PfxwT#ScW|~?5B|VuMS>K$z7%$d%$|%TA@vYD-{<nMAaFR{d@9Xsl3M?2dxpxgOY;!RM'
    'S1KuqDYpc|0;rxg?d6fVbgF{0yJm9h^Fe>k*!Askr+6r;MLLw_QqV9C3(xZRUbnD4xIH*D09{}lB7u}f;%i2Z6DgwKL*|y6d%sox'
    '8O6IFakvW}?E=~isn@}`|Dh5tjUR&(89_@D68>8Bc#%#y8?%ZJR&L;^hD`GDa~~LG4B*;)*l`#HS1x#0YUU)>Q$bA_{-{0N{CfF^'
    'TOS>N^<pEbrSP|G7&Xb!A0J@+M2_#<U-5yvq6RXm&6ZrA9|-D--{HKTEB$bI!$AuE<`f(I-U|G%`64+$mAUB2(OyIb*Pwie6nca9'
    'i6>g#A^0W~a1;#Lc(YB|DCL|!w_~LF$cZ}E7IW1W1;0##oi7PUebz!sYd^-V(Rl8o_GaAjJjw4Oh2evCXXk_wBn8<<jvc~Aax<A5'
    'SJts3*}6>c`11|HQSd=ZkDQOp(i<p8$zuaUwJDX#TJrDo=baYgsb7AjxIe{NfI=@@2>b}hH5CD@Ik(4F4qrF@+wr$Cpe}gfdP0fc'
    'PjAUf7VS#?kR4O-#03>{R#)o{-)rl1SHGJGniYm3F<8H<`lF~NqDpFrx`TF_@#>OKLnKA&zZG6xfCjnFAg}7-!MURM(I6qrtum+6'
    'dU+*VUh2Gs;NX+|d$|Y)59cLwtgF^%N;yS%coMX#7f4ihruhHlxoJkVTv4!9V&3tm#Kn`*sI@-^Uq{YKp~n87-Ml(RQgyf8r6A}P'
    '*P-Gn0xzR5bkbwhs!#>mMT=ZcmTv&)juPaw=ay_Nar^gQ?;J>x3Y47SBkf~X1w-V%L9k8M)kN(9IXSX$k?2Pdy~DiXUZpLa@j>aZ'
    'NpOV2prXB*xoLeG$vNRjl^~;GFvRU!QS;@~KAlu@WMt5uB}eFkjYG+4&b;c~m)(yb^@|+60DD{RM+T0*9y=Q6k;eJm;P!uXj=5Fh'
    'rcOrq?|)Qs1i(8aM@UZk1@wF9r*eB3j~jP}&#F4~)sYOfo$8CjvJ|zRa45N!r7Y@I<ha{g@YK)QxG94>{B#^`NdK%0touYO$X5m+'
    'kkhEZ_z?)7WI4$seqDhR7$CT7RJMouFu{e1`}9J`?l`qt+bA`MhM#kaPOm}RsnNGvjkURQWdTA209~;xCBx-Iani^{sjA0O^%l%2'
    '=<a_Y*n;O&2`iPz;#!>b@rQJRk9t5+>KDbeUd~;}XgsokyUwnr-OOn^c$+sag>~S)lfEBHu8B4hGv+wV{u*0V^uCxg7nE{fB%ode'
    '<7Dy`yqsIiH_5fVHw`v(ZnHS`;8aS!{?;bqO^<3XHAh4PC5Z7_Xq)J5!WkLo#%SO{u5w=sIiE1}q@KpU9P~tgDrJPKfP(@%wInyY'
    'G)fHy%!?i!Mijs!{c{zLN4>(qI|=yE+FABLbbXU~z4Q=>R2=(oG=yys0W`a`?lK?}7`vmaHB-+x$gIYx>W9mYi>iZiX5_3K>6yt`'
    'ZEJgXn?`$LcJ@Zo2KO8ieQuzuXrG%0vWY%?1RJ{969D!q@EQSRv|a&ptsX!!03x~8;lm&HBCd4NlP*{2PPLjrG3LEHbdLDWB$T~b'
    'IPv@0ezNJ>wWatBpFt!`#b@dt05mH5j`hE)$s(N}^@15W*>GBRmWsa`+$$b9AViQ$a}uVn0eA&a)Kl*4*dEB6!a>L*2vItzJ`irH'
    'R_YjG&neaD%!cp1AoFVi-oaMX$4s+%qx!xYoai|Dr0R|pxb+{|^QZ`W*Bq~HdWJ^0N-x7>^}0UNGt=`zCv#!XG5t#RVvlRixK?;a'
    'd+zlg$?GoUOFMLGy<%t9Upa-ISu2XZLm57oFP`NI{*)K8hmJ3*g*6hQ%~mvK*@umtd(_Fx0v)}llM2cy+a91*=8Qy3Y4QCKeXIEU'
    '^TQABr3l|Z&V{Ubl#XXqQ#?k1(sGehpuN-W^!-}j>~vKRK(V*qRDY}t_qPLh0<B7sBv2ex5=e!fO$-ilr{&0=`em)Sj{pL5bl+%B'
    'B<DNteUe*|{eW6^B%TD<?~xqjAmVY?3cbi_pJZN+ABjRQ)aEtVkw@{4qxJ1m{*(ai$R3_zO;6zZZ2kT*2<F^JBXWLeZn<Yg_IH@e'
    '_~pgN_((QeuX${u&1!llgB<KQM}b_C9FRIV{}1=bq;s=9fH!~Ji}zObWBV~q!6zXbZ?oN|hd6W0^+7g*xOT64Y+ll41Z->^OPpMm'
    '!6XIXO(gk7trIxRRDwy#kr%I<;{=qtRs^=ZytfTizn}0U>5N6bq}1U`uQPZ_?O(;w!O1J7_l0jF>f+sU4j`f{X}*&x{%Z8A;AJ)^'
    'YdeJA$gk-$<Zr!<k1nm>in$=SL0fTl%4Cwxtrc@VZB~bf@2G1oe9?o*Xjo$Je)D_iDQb?<8wknGAhVgS*&kBv$<-QiJNqEh07y*-'
    'aVlOEVV|P^r8mTPw}%Y3)>ifB2#~4328tqfYma<O@)K5&0YlsH%8;E32w$>CeeUy<?-ffu2Ee`q4dzM(uT{}+JA$k4JQp%V7E3aZ'
    'Kb?Po-MMGu`}W6ZNI(AxfAD>T+@DH5f*-QCst96}?V|LdD8M9J^E}7A9ND&2NiewwR1!T(Tnq(|%3$#efWiWEmhXQ3>VeY+t;M4r'
    'ifghJj|d8u&!L;@ao;}h8VSFrLpE%K?Plo@tv>1n()D()TLh5lRV2~eWgNWRZorGa-Mx^W+X}AJ#a0z*&XM@nbVU>#JI$5O$Zvnq'
    'p4g0N9VU{eRV5K*54kz*=Yaf&ZGI!=LhyEI2hVMyYTlrImi_SaZy)ZUM*87wf^UO-uRXaKq%WNnz{YW0$h=Mm=D{0wE>rBw0nH8h'
    'D~&-3LC?da(w;Z?b$>^G@<s89G^|oUXKL@GSC-{n#;IL64ziEsI*qw8tc4Tu32(<men$%Lxq}Y<e$Mdc7zizNusW+g`6u+8JM3e5'
    '9@HLR2fxUEaDTIWdvGqo#crcM6W4g7n6~y?%1lSvTPzpF`FR=B{y<;h+|xGV>mTf+lg$aANKa^~guO~4%fzjyx2OHD5@gZ-0AS<i'
    'TqK1ib78yOa5d1mtEk|w2JlaL=)=1n4V+8FYa!*arjwNa!ohXvzbHF{3n*w0ll<6nPly1?Z<)k_jTyzbWTHp;0CB?SK~m@_xf_;6'
    '6YnJwU-H^xt9GS*Y<Z$@k_g}zT#J)E78j;`+$4WgFW}93`~hDai8%{JGPFkEAY7>;oG1ybC0ZCP;0A*0<Tla5T%M#0RAL982Pm6t'
    '7|Fp-@&-Kf;E&{Fi40&P5zEEg*i(?fyLmN4ufvt>&C5J0oz@_;;2vnLH_5>U@E2k|vZtr?gNAetBEJZY=D-c5^D_)ev^ONkTJk1D'
    'a+rOq@mASj;Qt+$A<LcK%C0I~1@;u#?YnWAfryKV0%qY^igw%SW>YTt;G+Mtu;a7@fhsl!_?`Q82>bm2`H9#>>=y(FwzH7{Rrf<e'
    'q>=I$<1%6<H6*kw6!T1u%!B1_F8=^vgy0$U5I9!$Sl>oU#5Y)m2woe+oWX%`4yV%<jbA1r1lK__0igg<u$`c5BKudJKkt{|`k*<+'
    'nd4qzNXXLp)_scG#DelM?ve_KvqpLsiNxctk7tPm$eYcFSE0GQqEIFbepPNbj+D+6d|?5K+J2}aGoFk0)pU@ai=sC2r3de8I&YJq'
    '1HXq8LNtfJ^<KM>w;Y?XUPZx$Boqi=3Y*Y9FJ1EI$VA?7KZDgx%wBQ`{$|^i^{>?ZI3sFKRqTlQ7W@0DZtqQBH-h))EtrlPzoxK%'
    ')pIeQ1Z3XJDvl4-1JMuY$AV)~a<Ba8{`|!~-PuOKTFYLyy#KWXO!}vh(GoB}v)05P8RM*#vR+?*`eyodG8>Q0%<I@3Po}0ZWykvU'
    'b?j$HBi|TVlhn@?eZZgkBg^oSfZ6@t9=4Nh_#eytc9TfIOi$Z+HILRqHZYwAFr6g6mg7_|tS;%jjh&fXG9>ysQ9hTkDfHRNB}eXU'
    'iConjyNsf3NINoL@i|b1lIZ+}V==j$=5+n#xZ*H&v|7%DzzC3wyTlQmT=(<w`saL1rp1U({-iAM^=Ju2TLUipQef=bbFSehl@Ar~'
    'TBUupELzVtg52Pdh^@-Ja21%EeD358t7Jwj7Gw_Z$phf+56UF8dGyfUZ^PrF=LTk@WOyh+406K#=;n6g4O+@`n~Wr0Th>c4PIuEp'
    'ElG%4ZknS5nN9)+#CcCpH>)&FTed=$^KePe+hk6_gz@=V;1W1IPoR?Y3&y#MkY^CL{1^?JpxZIf7I(z8Pf)Y;+H#LMCs9b_Tz7cx'
    'CYHSubduiA<$BZ1dNiyZl({rs8mC53-RFb1d39Y{3EJH3acGrHn02JWjcK>~LgQbINsKh!#2%WgYdgO}KgraK@g$v@3Rz)44S2u3'
    '%^SV9V{_RT_sGAU8q0pYn$P)PT}xt9NbBdu@pp?CyL+nRx@1z)-&Ipw=M5Yj(eHfEUe(0+hT`*NuGS8dOBEE!;`<f(6aUxeh0By$'
    '+WX@FN#2{JzOj#f&)1G5isZT3(f;@usC(mHld^L``oxvyv;H}8ja*iJetL?(2XTh>xcdC@|H4}|reXB_7&q<90p^IFPqn`ZwD&i('
    'cQ&BRmisiI=YtFoDWLzcu`p&YU)AReX9X01f!urg=j3{*`OUp*-;;Q{roIp4dY=;Oq|HB#vHJCVMd`Bk*K4<yc*brtR(%i07{OBZ'
    'N-oXG>+(GJM;z+RLFFNxnes?=jVfqgmOatgCApAYSIbTsYd5Z}=5*#lI@cJZtl`N;ZA8hnk*xvKb26ZI^gCn{r}(P$89{|Uzt+1a'
    'l9_ZrZr739kW5>#oXF>Plgll=_KM_b&7}88#@@8_s&vryZOihzLUM#tvXEPtGsxHQ$f<miNp!Z*))?*@$(i(AaHh~YlXn2BR&LiV'
    'TTbIU6DwT#gA$!L$Xv#seUJ{=AYJ2OEL?ZslPpI|hio{Z`y&O~y5x>DC&6ggNsZtR4*5*YJ?ICLeX%S9R-<$h<{>b*pUN|mwYHJa'
    'g`sq5f*f?=61a-0W`auHqI6<J4+i}-R<gU&e5EysurT8LxfAI`=mV2<REFn|<Td2I3;`GVr9OQxYXaK?j6972uYLI9+D~<sSdY$@'
    '_FHVe22qPAv^Ne(ueJHTA<V%H)@NU>luU2vV1LmXWtZ}N?iruXAqoB)Vf)2+W24o%(a0mr&ez9YS;6h+wWi-O4qA^Bzs~yzd!&7!'
    '`|W8ziV(p%RQC~j6DBI@WKPMV%>lv&`P|VXc{X8sT>81G;hEPo{zJ7Atq*A4!+71HtGQJ+o^Lj>77Nln7O&~jO*ISilvl`wO{;ja'
    '3vcIUp|)rZif8=p6?|CSL32<{d&_>N$*tfgDYxgQ-KDd3`L&|y_L_!QcCYlAYb%l+wbh926`og?nUO42wLFl$g-9j>(|z)X@M_<#'
    'k^ET$=S_Ro6gWd%$ByJ&4Ycf+amt@X)Xd5EKYX&??yk83jk_}w91<AAJQ@RISe>k_;b57Z#(OiVGrbCIF|}5i*@$a_XsvWTS$I>|'
    'J4d=$>7YV0*8A!`C6D8|xaxY^8+f#5ZPHQUjP}|L>Gh!ndn!EOc|EjOvZOtMP|-TP(Ad~6OU}E0@}2AjwY_BXg#7G@bI<c_l3kdQ'
    'GJX%Y(<3=7-Acw%k$!mPHfj~faNfWCdLxx1oys)x;KW!Z^oYFfFhzSeOz4D~7sS^f`A75Vt;t5E^G4qpAe?05J~z~oISxZX{>d}3'
    'Bzd|UD;w4dVFzbO#?-1@M|IZESUj#xj_iN9OU}&W^g79Dj;!R?^qs30>B<_pS@v&t;D<vignbH|I<_Hh=P?Qc;u)(y-Z@3^rrnpr'
    'Y=8lLz|JGRf0$Il*#t6+&!!0T$F@riIsoA}K1<E^HntDez~I?tG?vJYBRP&bi;Z(i%JSTM-w0j!ApS*@=VhPHl5=Y0g$$wJjfSOY'
    '+s!@NNBDW9_3Ti%q-oHN(iwZ3k5EgT&ymh=qa7IYp)>{p-za1{eTF>W*gx`ipr<AsPkYIs{lMV|*!ovmyIcQ3tSulAmCgt0XUIf^'
    '=&=`-?qPi$)y;@nq6J#m;~FGSO?Ly%Ex7*8kLW(MZ?MOu9ii=4HK*B&uvIx!!Zj1nGcNg96Ql+1u#nB;gwBgQjD5i&+8+k7oFo4&'
    'O>=3E9n=JLAfsmPCN#VuY&yu`cG~VuEKObs*&b#|uh>iI5z;H9pVjk7`4h{XK+OZ-GZQ|SNNbAgKe%qR-n36bI-5t2?aMc-`KIqP'
    'kLL4C&*acP&C-6bg`5a$Ce34r(C?IWEzK?Sf_XcvDf|qyQHMR?W4_3~VY`mzc7!%jv=6GqQoGxQZ(2JrcA51$uOI7C@>iEgEejcO'
    'VhUYp@5wr5vG;^6k_nmL0k(fsQ+B?>haF$|x-`zyonI~dOtRhLb!H!##$%E%k9`ImqfrT?MmoC}93kxUi#P!6P2sn4NQ`Z~a%nB>'
    '7lg)rekRN}c(iC;j@6=?Tf_{wRZa?iy1UMrcrLmYW1hu6J<Vwkkj+vf8OURY&H6F64!^yDa}x0d+PA22Cp*Z8z8dgz0XA^un)v~p'
    'C!Db^<XpH16?tqkL~Vs22bJ#;IHZ4&p700ead@p_f86+=wc*qOeCJGZJ98agbF*fb_vJD6O=<z#o0?BaeyZ-P&^6y;KMCKJ@5O#g'
    'jrCsQdmHBG6Jv^AbLAM}pDCZNM*jYSsn-)Sag~J*O2Hncy~Mgj+K!SwTGp@R{j0FwaBkUe;rU>@{labG_K;g%Vb85AXl{>U561ZR'
    '8=7t2x55@t+#xv~-;T4O>}pvPVtz2kOQk97%ZlJ86#h|q-Xr_pwa&Dk40^vN#@Wq5UV<i@K99JI5z$b`>ki6yC+Xj=gfCW&AR##c'
    '<E4E&9)uk3^#=V90qe~jI9>r=UJg%EF2g>3AzNxL?Yj>R=JgTlgT-P3*>K&@aX<J%)soVoVvc&GBm1yLV*BD1kWsYGnf6?!{U+N#'
    'L+bz=pZu@>QPZCVUPrBEmaxs)hfuXM^g7*_*SZAX4R*zW{1HA=bX{euLpJOXQ<{{yy~)upbBs*Dxix(>UT2TeZxt<)ik*5RL<{ZQ'
    '8X@y>Y9eJJAWi3m2m^OAE^2RRKlzY9WdBH;hsN?ovLay@MXfSu4w3r%Kn<>Hk=~H)Gq68dH$SL#ircB1B3@YW;k)j}f%Jjli_$q!'
    'Fj@TVV*WPH3N;rkel{}{ZI&F=s6%FE<UD-AP1B!Cu9=<BdNb+!jKzAhk40nF*E5GUWQcWoWRIcsXuOvg8qD=SuxT)to`~5lycEYD'
    '$XD)c<@pwnVF@?Am6=GDjfc)2ZLr8Up!tY=%4lE5l<VziPG~O-N2E*8mRH+ni8f$yYX#J=I9$`qElTNLG*^}yTjCk`e9%6sB<vAQ'
    'UQ`u_&sETe)BRyvbWH^@#dGQN*dOs4EZDE%vrXrGgxC(oqdyzV8h&;?hJx4`)(^fcbgKz!em)=M`ymFd^QQ`%j@SLb+;AHa!>0Kv'
    'A+|!-zxacG!cJ7RlN={OT8ZQybFox%+bQ|&A_gwv@_2s4*=f(P|I@<0r+w1wRRy0Q*?p1zLkmMIBj;E<v+<tdu_KN|Hly07S2+iC'
    'R>{648$;EtH8dNqdlPr2`P_{1CTydnh&7~@{gDwdugITLwaqkM*n~B_CisDnQxLwO+Ru?ZLOw#-Uk%In@Zk?xs&yG+2>g6<t?0R|'
    'GsEK(T&sDZJMQugdh0mWUpd5Tz;%Tf>u-I3a@?)LdpU7dBiTWAypVCCwOqWvAb%DMe1`5v=iT0M9VS}EZsggM>*H-|A2gQZ?OCNY'
    'y<puM+H=CkBHzWFl!dGloHc0un!CpO=>g?Fw+?O6{b5JiYnoTSH*DjmtvK74qCOq=7kEKnn?~nkXg_#A$Nm$}mWXYV4NvwtpL=j#'
    'a{SjsUcw;x!s|2Q>%gz4_ec)w`)t6v<#exS#Iwb5*nBR!=H#Mm>-58Re?ne)fIe+iJW=Ti)dpOb**9_#+*==UYgz31EcwoCTVUPE'
    'mi9xR_L@V_KN`w&DfLsbO(Fb~z3vC9npm_j{5>MQe6!DB-;3DT+F^e~*+0oRuHua9i`>zG?E0>XqwzCDIu-f{J|trGSf38bHJ|j;'
    'xa{sRM`O!SwwtgS%XAK+`#Z4RJ`i){YnRckEj&)Uk$rLi+`_d)T;;~@pfSX{RA2LcEE|z~l>UXya!%Aj()Tyby~vZ9OW_mATwuk<'
    '+^W4F$wsm>MC&k|Yg!+~F~=!ivk8<f4EV4E8yPa<$o3@33VC1nHHZ!28IkitUTsO|mVFFbV_{Fw=SNnF{3Ola4wZd<WBXc>t^2_>'
    ')p-#g7cpe!2*CXfwfATbz23)LW9W^1Zkh6@y*G5OXmvAA!5*M%L(Z?^JDH)-ui<sv&53nD&d?Gud(u~B@WMjIw2c+UNV13Q;3!>>'
    'IIaV(?+e>Pn$IQUb;s&_8|Tp0$uX1Po{ZaaTXrW!dUWgds-`XCO6TUaZ`kFg)#@!4?!Yx{%UgJbMcC}E(stQR*}Vn%tkr9?+&A2%'
    '6L@8BNx!Gus~y<ursXZ$7rWpunuXP=xtwI0OE)dgQ;^J^c4mp(shPdWog%heI!tK)Bw`V3*{Ua*uL?-+>#;2^aieFWxsLa_OQTE9'
    'k%@8_>@m()wXbIV-8t0ke6D8GXR5_ww!Jh9WM6+YgY>+gkZmT*b04x)>=lx4?2AJ-qNU)6*2bPo@id=@^Hnmh{VKmN;?YuH#P%cL'
    '{m_Y|2aCnI)6LN{?n!Q(=20$KeWv8jyX4Ee>v@)Zr#i`s;k0MwtECCfYvz4`xBy~Ti1Uy>OSR{1Csz}>tq60V<X<56pfgMCySw<X'
    '<~x+Kfj{VMJdTgYe!dGBnUh_(fCSPrc}`Zeam;hPcH<7rgWH{7?4G-;2jIyD6tQ*`_zB3F{%^#%hJYTLS;VhDM9he6da@}H2dV4p'
    'EbjM#Jfqr6%8q6~f7!RRxSYl{6wYFZqBHX$Q)S#r%K?b-Iw-63q+C}yOrPY8xu}=ZyZ1r*m*4$~c6i77roYqnW^C)0zMK=2WT~7J'
    'A#Z6<lf3QA*ACdfi+XnpE@E(>$(+8-MU=9f%fK_y_sns3rNtv-8*6B3IEzqU!#CVti!(Y4!M)65M4pS|aw2cb_5j2BFy}t|!#2m*'
    'IG@?g$?L){BcGXdx6pSUmvUreyk1|oG+%>reUQOYr*k~9EaqLrrpO0FTV2HL$j&9-1Mv_gSIHl7G7^t+MB7eYSF#5tu=9(OkJzX+'
    '+fMU?Y~)~!^GP-#=f27g_Syk{65BT-PPinSXfe_JS@^HuKS%tg?xYRG@0mLzKu%cP*Ohrg;g?B!ncH*bG@FL~a=8~c5B;UxulZL8'
    'wxi_S#r}YeTs6rp571i~AE5iQpQG$2j<Z6?!uAhf<9Ow4sKzexHGO^tF8ASfR3`Ir-|%%EJjAwTJ3Xuw@|q-T5-~~GNh+Sjwkz9w'
    'S;VTO9_IBHHnKdslZzftk7Ke!=5w%TC`YB=*)Enjk6*A$>mj)8cFM1u3EyP*#W{>~;*ht^V7GwJG}PeF>R#j%au1fMk4awiTWLf+'
    'QNRyqM*UCFAEnh@=`ulZ^?ofQncrPI?>n+L4#SjY=Y_aN^Y<j>9HhKd*A}tB%ER|m`$H*L%*B+>q(3lciZf$q@wg6SzP>%fHF%%j'
    'Kf_bGYZu-!cKmsB%znI>!?ES9SvGgm=VtHi(gauRvTc#9K9gQBy{>V#=X&lyYrmb$Q3Y6Y6(?@RF<$X{AYbpTGVxyG9xE*Gv{-Qv'
    '`yBXADQxuK((!j<4w~_OOghnS_AZXBeb*1}zANLZwExYl$k)r*bTiKNLKfq^tW+*(Jjkw8euQKe%}r^>(Cb2x-vgecv68sHwH5=3'
    '*MtAYp5PMEp^S+q@`9pVnD$PDV@ud(kFZejx<r^L*jnK1tme1#0c82GxwZ4F*Tz8o9{P9>F`3C_p00N@eQlibI;8*CrQ?Y2U({?o'
    'f%Su2@x|FGpk3s9_wCe*ec6@LA2QBVtQNONC;yhEXG!Lm%cpOTS9@=tcrQrc2jKIBm_rx3F~Vxy<%ch$@=v~Zv-|d&+rhG&YHr)z'
    'oI~T?HS)rL@&%?x_c!TmVXfImSqYp;J8lzM^0#qZLfMx|9V&h3ornXK_T;Y^iTu07+F^VgCrCB7t^A4Bs;cKkPNNEZQML^exYz`a'
    'V1@FE&Md-^I@#!+@g8exHk*uXm9iYi5@#$Y^4PuV-Chv5&l<mP>plX?Pg0$k(w{hwj2$gyC3cke)+N5LEGI2Rax*FsA^9jUv20&X'
    'Vi^J%XGv^sNl;iMKC6va+HA<pu-`MZ^j5wC^I~6PYzdu3oLRcJZp$egEIk+SM#6r*X!dJVVtoIsRYS{v315ZtZ>on%XU6-&{PH_7'
    'XW6s4)IR%Y4((oirlY(!mxd&s%hJ{}dajYe?v-Re7e^n%#C$LYg#`(ptxcSJS3G94U&%%kIrrOp6d&D#<!kc##Z)rinET=k6fZ4Z'
    '9&ZFLMcP2I-LvvwcQUq6#o#zjO1|NEBW$l}fbyp59Q{ukz!eQ-%k46MSEGoL@y9}ud|>e%(ocxNFlCI(bR+hb?Cd7_40FlB%sxk5'
    '`m6OWW3UhKXW=K4-eOzry&sq0*TDsSSsgl?nzBW<J;qLQeC48eJKu-&IWxO)hi{-CIgAHI$lG7Ay&<FP#%cGyd?Oq8XY4!V#kg69'
    'i|aXc12H`0!a2rttd^SDX7{H>&(XtkknY`+?-Wj!#+K&nU@tpny}OIXQ4gC3E!Ldy8)c4tU#+yWD)%_#em`%&qU(xy!r32$khuoN'
    'EaIfKnatH^HQUu_To&ASu3oB<&9M6A=MRy6TJM@qZBx4L9z6a2GHHKuf4**3d#!j#+OMk&Y*gSGU5s&{`V+w>@{dve59_!zF7<UZ'
    'ZWRODB0q|_*3)=+K6mhkw!!#Z#!9?h>YME^!4tm-qPgy#$o_`SYc9r>+}7=`9)1REOm=$2VJyc3J$WFRV5)c_sCU>0OY}BT{%Kpq'
    'V`R>NeOtL^$}hVex0ct8F}7dC+;b{VMxQCp;YV@Kam_ep$ixGD%*G({A!HtI#phSVmNJN8BCjh-DD#n@S@Z_9HwK)0CLcSyj^e$H'
    'S*pSQh%u8f&QPx-IFQYGvD;d_Ec&i<qUS+9iWY;@u;a<=$T|WY*TEPKacv!kp<y^weL)h(ar<|_o~#>4j^XBh=fs%A7}fW6thv(d'
    'I;QY_EaDjgM^HiEN+)a#981K5BYKNSm(|Onzt6kF`Ny4<t14bCV~7IdEaWuP=E&F<;=UeokK{8eU*UB7J<{>!^?@yGA`hXJy+77h'
    'z@(`0AQx{bThTeVYe(XeWGqtUQpFer-Wk|xRR<J5f22nhK8x?!RXH)48xL|hnOivEnXs2QCl|+3uUz{<=L@ktiR&X-gBVA89??ui'
    'edN-wjLAb!jTCZICY_lq_s#^SHM#c@_eAVj*%UJFDX?tPN2`%shHVwqa}>wO^U6Ac1kNmu>9TD{=Z)mA%qJ_mTjf_|e~u_OqUDW}'
    'c{AA?gmt$aVJ+P5O>VKA38$5IoJ$jXhCdgTE`xV<$ZNtFv9`fjk;p$K|2e{d`CO{W@gZPvv>c!*Yan9mTeS?_Wah&!sJa};CVz$)'
    '`!L1yQi$)9JQV((!!f4>&V=j-+eY2RI3MHmXigSBa4IqGWhd$?q-<l{kI3_Lu25j+cdBl~0cHg`QRJ%Dp};Hym%3IMPKldB&R^8R'
    'abAMH(`PChP_-3hjv=4z1II{XARUu|{1;~j_&OOQr)S*K_ZA}lE3li5%{R*IhscL@xIDkHanIWIqB(1e*x853jpvwhP3ElVxp?31'
    'CYCYh+86fqB(7&EYX9!3xJWk-!i}OFXmHFgyYgd9;fmguI96a0F@Nm?>AoYrtL6&+o5WM{I&iEp<t&k(M82Bl=sKb`@YbB)S~52B'
    't2#Ma3*gZ2&n)M*F&~D+wFiu=Bp+;y9&)J_&sC4li;64X;^RbqT*@M)t3&kb5%J^F-m@I^D#6$yJfFCZr=Iau;(kMkD`vb#L+stP'
    '$lY<A`^syail2*omS3<J#sc3$@|k0sH1{ENLWFf<%z=*KjP^tV_lrE;U(rNH*Mq#M2wWb^#FTyVWNq6}Q96Wio`vkC%Ou7Ac@$Sy'
    '*TVS|m|Fi~ZK95;#P50?g8p6deP}OdSDudL{2NSX!d@Z2c*yG$<wf*8EMr&oSz9j|HqG?QPpxKn>St0}(|8$Mv&qa#WwNu^tnre`'
    'PSd0G)JjjL(=oj@ni^BXdKphMKSx%|pN!JhIFs_HuPM|F|2}U1?{Yi-kKHB7*BVp<r{ag>iYI{^@j@u&p_By)D7A4C1;Skp_7y)V'
    '6i(A!s`WexL&3v=;wf<9h~x_g=vmRyVFE~ii=W!s>tuAVOQayHb$NhzJS-f#@#h)9JY?=y7)Ve6FHmCYK3?S50YD#(C2qts-$mCN'
    'L4aU9`fCV`Ykzam^4m@Zy#PpG>_-EDwOEK7)e;wv)T6&ETu{XaRhx_JblB8B!{gWghJzZqG{(_sOLItueUKBNUMI^uC3U{{oSqp4'
    '8%|j7ZDj!?Cv8~izISuX#n#v`5E8-jHJlLn-J|*&iH2&B;iNqareJk@t)rhpA)qtkwaG7d42^XM#W2^p97BT(=4!^!I)wCmS*KDn'
    '0U{qsFu;2c#V}lqmKwszC+AQEA6N7G<t-SN(*Z!jw9gPkJbG6nAg6NO=*@$=G};AF75g!R0+~JLNj}dmkLF-yXN{ocXpr8<b3*$k'
    'g<vc>l{6pqQg+6CflhW-@8UX0GI(J<zd9;oR~q)J@Cx6BLt|9)KM|0Y#U!$5w5<Nl97ZTq2o~WK#$qY^F}g<2D8~Zhmga~#DNg(7'
    'Z_7UU-M6gV3r8d~yf7=1kmP70D52g%;txvC6a^3To_bC)Vn~>mIr(wHT>5JUoxmYu67`{_3jbjUmrl$DONJvo-|LLlYG4}VxF3A_'
    'F8@7E8S2`SCx^yZhGE~{DkJ2*TN8YFm`k0D>W+V^ee{<_tT7ujWUywd8zf}7I3h?C`X>JK=Px4YSTf!REL25-;F^rV%YuKOt^t_M'
    'n0~prYXI;f8nP_>{2b0WJ1*}IKN|`+m!niOi|5sgj}!lI05|~J$A$U!j1$5rQj@_ldS3+5=((Et6FcT!g#))ykWhhLCs*V2$@2=s'
    'FU&5yGAEqisPHu-uGBCJ0MeWz@q=^fU*CIg0Fgc~lI^Mem?*MN{C@<%c<;-?Fq+3`Of)_poM(^?l~uMQ0UG46thq>SU}uI__A)eU'
    'y)FW}D1PeQoQHDeBoYebm=uh8kJs=tZ_dTsAebWxggkZ<XrDrM9yu|qct5*z_QiRPoSC6)8h~qZ(GwG>`$+l*d3kLiD+E_bz03vV'
    '0yNLg+-Y79b}IoeJYOSOBGyOosg0{^@%_oA<~P<f=a5hN1&S#RdClw?NzyJm(g5zR-UldhIc?S72qGo!MROycCn@tIIrH{Gj!(Da'
    '*iNq`c{<5(jnAl(2W0#w#|^{V7$d35=NNpB=_7)1UZuIMOF7vfS$xM~8&r4fU<^7^2h4X$CX021z7E$O0#r2T;yW1xk;uuJZxu(F'
    '9x%V-8vW`X(eq^#5Oy1n^BffgzYn+w1A6(WUaRL9vHad>P7rfirUTXkgA&OX(P)-rD#;MY@y?F++LdL<)AK6+$Ig8`7ZK2HX<|Qa'
    '0rY5W6!`7W=S3FSZE24jNrsVu9d2+R=!d6rOv+GoeUi)Tcg+zTTxyB;s-dyduO)zlbl-u&V3c@#*#9_}WYmYo%iaBXjfzNu>d&dT'
    'X9KLo2+o|d4?q+%%Gdk{>u@KhM3D~m@69@Q7eRH6#A21~nYZ82t)z=d2c@^L6I}$B8PE!Yf4+m=;|8@!GhZe9gYC-&-Jf(B&aaR8'
    '-zN5-n8zL2V)`}b)t(VOhbn*^b{R1HV9ghg@6&xFJ(`1!b-;Rz%0&Rv)O7+nqcmT|tXKz==G{j!UA+Ei?xma}r<P=GZh(ZI*GF(5'
    'OSXhs11`LeNDlM>2a>oRz)IJxm`iov4cl5YE`42Mdt4L%qX4E!zrX39VYw~VIfJ5#kUqa<J(=oUblC%&g>(!zwI=y@0vN8Iyq^Rj'
    '%c50Ij<wH?wE!9*fvm<OdlEeVt_2YE`Px|9YghYT+{55h*XLH*=uBiI&->&8yX}y@KQkuuKkQ5<mEqvUfQzjy_F;lIGVW`NYZySN'
    'RkKTSoMgdWVXk^cGb<8}WWzH5V(`_ufBgUczL^6D#b~Y@A|OP1KZl~8o6lv{=TIO_>+;-=_~idq1+CQllVgvdi(2mw1twvF5&C;*'
    'W;u8`G=KhE?<>~*$(*atSololH0@S*NjpHwBNd=0z1Qdcz2LnL0E|C4hZFOFIWtL4&e#@kj3Ye{6LHb=ux#f9+PeQp-f&RSWs)u0'
    'X9+##!9OGUP^ELD?=A9U)(#SbR%{z3>{_i*hviOukHYrxydr1<d#WUSy$%yrRB1jVpO$1<TM$@rF{3ODDJ!ndNX{UT1bLgBlkUBo'
    'e|XmJ=Mpxdu(yOCm}PkqJ>P0C0^Sm|my(}ZqZp2XL4S3Al5_K!j$f!Eo+Fb`kj$QPT!n0#I~}lkVq?lVhX0e&zz*13WOuT?^=Ph6'
    'k8D=*!DMWQ=1UZ&E=}IA0-P#>u#*Y{Baea%00aUh(lvdW+mOyo;x$2VG0bJ&2V~2K*;#ZQ`u!`LNfAb{9p5vLlYC}2WLw{v4Y@!b'
    'dm4V6k=1@bYQJymstBGFr`gNYL4$PjL_betuVn8@D4wn3b21C~c67F`Tr^vd;{+F~Acmo_zGcbI37SFr+F163ubw+u_})=Ti)?k3'
    'NLC~Q?ux%u2CrrEN%*)(Y;+$Kcto+B*mhZS@;$%6Ga#w99$&=oQBuB3zGtNgU3`&tN$fY2_8|8<pkNPx7_!qOkhkWO-Et4Ed}NzE'
    'lO>yEL8`k((O)ftB(wxgkiX}05PdA{nkYe|3fwrEc>l~F<8o&f`-}1S*x!60(-D+Mg3Mtsj8hW8>^b}*Bw*9vQ07=!T-+UzD^8YM'
    '?8miCEPjZ6bzU%W#31u~3_xSRg{4RqNa8^O$V>WE^L@2Q|H~joDANBuY-xk^bDI8N>Hno6Np{qC+OS37Q?H$j*IjJu&i<v5Pp;o{'
    '@}HVN)bC$}?Vdv+3hxE|K7E7V!@l99Abh-T9(E$eIfr~F8+Y|uE!nxjbyuZvzKlvNt8=YOuGe-BRkWuV6?QDY$W}ah!!WFuiwS+z'
    'E8gG7!+pfO;67WvPw|ZVtZ*Ms+y~zYr-MFyUcPU&F&C>=D8`}RXIgku-yxqu6yVn@2_FfZ**gi4jmX<*f73WR#&nnqS^ljf-~>8d'
    'fN$E@@8kCV=sqgZO!oF^?o~P&$OxXR2s9Ipc@I0rt)CAtL0Zi%=_L?QEvDT?VlRjy0!K@P)DRyN#qL5L$8y0rv=CcQ?2(EBXB5AB'
    'u3OOepFWdDD7pITUSE<={{6kfncG!otaO#&7(EU_`nq%>*@bn4E+Sb4E@}p1{_V4)|5B{Ci_L7CbYr_`=4h>Y^t0Ed>(N=s(*M24'
    'AB3`yX`ZFMoqSD!aF*uchHUXhPRq5WYp8uPm2pk{t`ct?OAvbi@qPW-MU1j%>TCCjy>&Cs>iUDkH5W-4$p9B70^vfLn{^n&7k@0@'
    'Q`jeCQP{j9J3Qccz_14YTabW;=8bIHYiFHfc)J0T-Q@R2q?+^{{rN;pKe0Ep#OpaOR0!c)J4Xhv#=0&@oVBtj^x`p<O9yw|SyapE'
    '7y3W12RRcyLA_9%H|T5t815(SNfb0AHoTb78ZvO1u5)v4^rU?-bPm7ixqUgu^!tkExc;bE0REdSXlNvh7;a;D2l&B$z@YbIvx}I}'
    '{9Mf&NVaAebjL*pMd+L@y?;=J6UlW?6#vZsz(z@s{U*SRDV~4CvUooAb%Z}fzMO$Q6BYDG`($XH5x2Q;V_*St;A=#FNvSp)_sq+f'
    'o~<8dt#`8Fl5-N<^e6~c#KZLcG4=+{FXC7dw1Oge_LpRgfn&^KUG8npK=Ye<UG6~2BHkcC(|P_q22){8LrGZ3{`oUdSM|Y}u0>!V'
    'd7Vdq?gj1hnMTgRW4wD$#w0WXj-Z~Dk5T+GE&|J3={#qvrGp0efp5XUHuf#F7|&5&m+UQj-8NLg3J5do833{p?0!w2N8~A`A1ZTb'
    'S`iw2e9mjo+`s5W?(mTWcm`_+KSu(bwE{MsWRCoy=)04Yk%&ie4x<v~N4Cg!a~`8CK!Or5Bgsrw4`Q@p|Gala4u<ox1BZM(oR`I#'
    '3%t6SHS&gDx&I`VAon26fym!*%u?hYB{)>d4N=6;d#M&8_XzpWnm_iHP^d@e;&^{gSwvV6`F-R>y)cV{67naS58}mwgq)s{?UzrU'
    ';fT2CB!ztWd|S^~)xO~U*N7Ulx8>jW`-6Osr_ZB}gX70c$~quDwYiO_Dj)F--$m%6f{~>&742h1`uQa88wkPz*eU0594y4#z}{2#'
    '59utA>=($yM=__dwyy6zV_sE7T;Dv$e>?{?m!3sB{_=1<7Z6NoaURa?y+^rb(wUqKz`l>q%KIRbI1BHC=uC+DDZ$s@L6>up^P_o?'
    '`ST+KdT5;yr}i%oauTw6H}nv2BwWBE$bvz%V&I&*L*%X&cR5OtYhT@dPQ{F6E>VD9MSfQ_MpwVP+zZda-@7OI3V9Yqj6#qZKixZG'
    '+_YCz!OO7w_M5(U{_68l5y?<}N9{w%1C4O~W^ILhN<W!X#J|MzvR=L#qB!s-x8*W{5%xRTH%yF1GK}<?54(F^LfmT`fg?*<u|@*l'
    'u=}n&s0JCOCwHnqL??>+DyATH{esqFbvrg$h{JL4fobftTr%UP8o&Sz1%`_Dppczw<c|MJZb)*U_&S1&fyrrDMn09vRtW{)H+yw1'
    'ipW?`=f)(<;`0L1=gJB=3i6rx_pOrabe-KF$sSGq{@dq2x_0N$8ff>)h&9Ns9_$-uKN`5wJ`-mxvM)$~k}Y(lIe{O@z-F>NkMz4n'
    'LiX=pmxwIv?wRIW6dFvsz_vIi@w@(<D1s7tmTX?qA3l>(47>63f3bGAXXoyjCzt<$bF|ip@~Vtws&_MtnHjI!Up@05t*LI0e!eau'
    'PYzwnHVcRxNWKFT_$~`=>hWCj>&U^g9LmeT5ibmKLXTsfD**N*zVsLQi!%FZSs8QC><}A2L+#!mG~SbaFY^BUIgqvjza#eJS8?v='
    '@;*KX?|pubIp$fD4Z1xkp0_OL>PG%0;-8{eAe>e@07iol`|`kEX1y!%IS=eLCe%}NeW$PQ<Jp3Qhx8zbvL0fP9_b$5Q}<^Gy&IqD'
    '<_yV+y>~a~adFI3yX)@$A}*oEo!7rtX1wVUK7NFYit=eECRqf=mr1KDosTj5z5t;=@-H5K?>>H~=j(1_Yufj|$Yo|EIp<AIQ@#F7'
    'mfT{%iZRwr`TD?@aI6lv&b*e>6R+<YdY-l<NkV((9(jT~*=Q5h3lVw2VJ>{6w^a^`_xAkZ8Z()ooV(q`5=1~=HyRJ*JK1(~C0B1h'
    'r_ITV3%4HOYdn#U!F}{x(ZL<gw;W4Gk!_qmK2){mtAk*K*F@bjA*&wPcp!7$Zxu$)6C@Ri=ur~ly#1uH7-Q=kf_%YcJ3l51(TiZ^'
    '*t7EIC)mzJ(W;0K6-@QK`n|BWQOpkcP{bwaC+FG}mQTdknXq&wNCi(@g$qdR4dBY2<36JXD7V*-uC*5NN4D$qeWhMc5@f3V$##@>'
    'j@0Xaj-j}@zF$`PY~V{fC|nNO(CfG3+jKq@c8y7oht+I##kii`1KAUik|I6{!Yjm`1)<34k-SC`*qDh&6rLS17TD^-f4Pg-%WECw'
    'XKr#h;gRzl_p+JeG$Ph}im>;LHxgJL5Sz@SYYU<<ZroD`*|+xIxJz=5>@y#@P1X2p<37ZfXmM`k6EZ=Az!1sbhfO{=V_*ZHUE`Cv'
    '5*RPhEGzjM$Aj2z5ySxfqp+LikJb$_dfHo@lcv4C_>J6RG~QwJ;o3=Dg213Zn{z22<QUi<5x*l=#n?1p1)u57TYpH9w<|np>A>&t'
    'K2fy{YvHTh?}4X2)^L=6a?O&Rs}|p)vA6TN!jo~{`#z!1<abg0*^1Yr-OatJ@qT)}=$Vk`HTb&C-s5Y2e~bsl`0yA7hU)RN7teq5'
    '?A(}Svgup}VeUL|y477Ph%qr5_UHT8Cq4A!8tOc~Rg2B~vp8h*d~XR{4V`CKk+E&nxkB;3@VOt^M2B#y>@SvWbk6eCqr66NZ(p(x'
    'HJ352EgCC6mlG<E2AOx~H*X*2@w!|KvK*0pBWiZ;ZGxzGuCU#fAQ3{b;=~j=qWdu`!uEUFJFo<nv{?d<)muzbZQxw_oU;rQaxKb3'
    'cp`2oWV!PoUW2+9^8kF}dNiDiTB4X_Ocl=xJ)p*Qx|1`RM*eN<p^1v9i4it$S&^5fcbs>N<^ew4LNu}o@hryU9Aipf<JwHrG9XtP'
    '$2&znPZHffl{-&#oXX$F<Cgl)3*DiJgZ<%rNun!>9};=2#B2BanROF462QKymws}d5w=}jtYs+kag5nd%%O^Vk<a<ecM*B6ZKQ9x'
    'AsR?6*d{~%X@Odk?L+_Lc0DXNn5s3YnA&=X@lGwS`AN^5?CWS_JhUC8tl4R6btexJn1er&4T`9Q_Qdp3Tf3;IAo)-ChHZF3zA?IQ'
    'm-U*wR%R<~uDSBh6L<;8#Rs}oHV}~h@Qpmu?^z9=>Q)sS!ah-BVXW|o?PSzpnhJNZl|OHB0*mkN_s3X{_*@UvoP|bgr+jb!>o^T9'
    '-o-f-c~+y?*WFo1KC!NyIq5q_XQtjw#-@{U;byLZ1^64;V#OpHH1E+^<QZO*KQCnV>Cfj{HX)Uy4MJumUYkGAiHLnUSsl+5=?&ek'
    '$2xk}!#GT=1M;8GpQ`uZ#%A|>Ni;Ud>kS`py=)*z@SPRyoA^D}GyBv1b>6lh*hXQuAgVhdp0xMNMfiyNIY{WPC<gmvEhPb)`aap;'
    'i+HUrr{p{btGnx~*!$x#KlWKzhLQmv=iRFNc%KX3L_Qm0`XF*dt&4bF(>3&-Hr79_MVJT4XRF@n+y-Ozxp4*VbrUn<*LU@&a{m)w'
    'NA8tJ{?9jM{<r-UEid}DkM>YD32c%)CrVyz)a&<l>~lHw4PE-g?xMZr?9an5=GqHtuWG(Yht8%cG0*s2*qF|r=+(PiBiHR-7K!<3'
    '1zb-6J8$E4SsuK|d(HIxhd8r{;paY3n=lDQ{P~gYkvYkEbk5^7yvJWeWX6kw!sy66_am7W5$LkrHz=j+Dy}W&BbZzkavfJkem}ob'
    'L{7TjAL&|dG{E?M;SWE|O;x!0DEWKFZCsDZJ#S+cBoBwE#{+g3`8+1xEtk?G)HZA5y0-<9e_<a%k_Ruoi_6l9ksp)!A}^8OGRBS8'
    'TjrKm^E#RVGSS!DFM%aP)3R(zl8-;A*Xb<Ay#FL|`giepYY-`!GZ3jMG8_FF>e~HL%gbj|HA(C~#0>1evj-A$pa1JU!TA*x!{K^y'
    'k<Yq3*#F8GQ1RD4pR0(p?J>#wu*>VVeWEYU$+?4UzMG#2<6Q4%u&;pw$G*7R+p(W3=MuR~ZLOF*y}SKozde@&GG`a>(Spgpi+cFd'
    ';eEg)TYH6>jWMyJ=CYxk`}cv0T^oC4w<?lR-nW7z8_$%D_wm>DZdyZ55FA}bAjDLS4z+9Y^Co>3QJa~lsb56(3=i<O9M=<#sT2F*'
    'x5v4=^OJgDNlq{DnmQ2|{1|af5ldTo>t=x5D{3(AYd9sgRy0$R`79A@R9q%#wgY{eB;&0H&-Jcq+`_)I8s~Nde-ODV$aHX-kS-X>'
    '*hz#lmSj<nFkBHyzCOM%JG&tXo<$^kK}@*!=v=Dj(&hBD3pq_Xy|BHoUe$<+zW-fe(<kxMaRW`@#cmsC4!<|PK-^>Z<@Mdo>d`gh'
    'T!4%@s(6LG7wkgy`|eS07U%G<zN?WEsyM;ljo~(ahdm|y7H-rHd(FzI=8dT5d>RW8pZ|J~cK-+VsJJ(HCeV1i|L{5K^=R!Ih%XE}'
    'VPkEm?;IKTonL&JCrIcvG!g`UG&-Y^e%r_AHgnL{fbO$;K0aa7N`54{U&U+Ro*UU<J>dL4lNe%d?&sFw*hF$(lD5@zTV0dq4&z1?'
    'UPI+zOR$wmm)!DXNZmCm|3tkQ*+y?%ZyPmkF#8YU35$=R1#(=(>|=uD##+R0)V-PP7?}J|KBJHO@wl=x)#Ofpu6PV9)G$QNC+Z2i'
    '4utso`4{()WWmbEAlq||`b~$M2-bydfZD8Uy$o)kw*%%>5dSZ>oRhqlBgrNM0-rDOs7y-Fbv%lczFy?oy&ZCY(#H*%MEXL{Qn7a)'
    'op+YIMNuQhjR&GJ%(u-h&hTpYXZRY?XyB{+h-QTLSaI#N!bcd$r};+MbMW^AMG*gu{2Tj*vD~Z8h6XVB?6=+J-k!wk66cTiL1;Xv'
    '17kw($MG^NA-j|N@Y%IY*iy9($)5*vq;Mngbz2E?bcGd=jc{-830)tbyC0;t75-1Z@BCeF;_+Z^6|woy61BrF>X(;h^m=2hy{_N0'
    '1iOm%#ekb@-h7AbvUL^&)(g~Be|CQ+r-qI+Q4`i#jc)w5_kr{s3T@qgWBGI=mmbNnh!E1<<P5gYDzJwaiYrAD;MepzrDS~Lj{7Xb'
    '-$f1nx8qeJ=NV4nYk-TaVsq?VuKn)jyzuqKy;bftIwSKKPnZFJLzLruR!{J)eYfH~1Cxt-L%v34XrRFb+a`B&h{hye;2TuUh9Ldr'
    '`mT~}y2W)uqN&OAynw`y>0`8Kox)bctW-R**hFsPPNobj6^lE~6LPg2%T?5gJ$Qx(_wCHMA!#XFcTnSWC(G@zYPvEMIpCv{zqv2h'
    '8-IFV6`P9X)N;pjG_=AiolUxrXkLQ#7{dn>zU&b-xp&Whk@HJ(3H(CM$9UUE_tYCt&LoDO<6n37Q{pr2{f(W%4er#LsdKC#YOZ%z'
    'XU2^XmwdLbEt(^{@W!|oG%s-n{*3nZLA>vxZvAZcfUA<t5ykgXP5$00Qy-c_SCpP%^L6ZjfAN9kD1&G}<|cI4X;D|pjc6C!2FDbB'
    'D%o>jUd*+Vo{(Jueg7QGtlum7ENFJE;dz6p;Dw0wM`{1$o(mPDumoOC*t$|y-PpL;n`o+DLSD#!g7?3Az5DTa%i`@EfV_Uk@?cqg'
    '_}-tywQ)aP_dn9p^qKGL`M<2?y{ThM++W1?WsNRBL(P9$hcd89Mz&+S?uNgQ_hi9Tz6!>fP1XxX@f>q<HG&BmWQoRwd)Db!=+~dS'
    '=XEfO??pbVhFb?wJ8*N)@JKR#E9&^}>P4RTYcd|4j2Y5?3;iu(c&*jK=Niff@=`wcjoeBDpYddUNTyf|@a;&fr^;EX22e2$?%6YH'
    'HC9|ZCdaTRUnmrHO3yI0bCp;67zffP0OwNK!5K`0gDjGPah!F3^SQ;7&pmry=DC%48Mc3`YxP=W`+}1cx(EC0lev>IX5q7{7^;fd'
    'M@{3O&70agh{Z(BFonGv{rzNbe1b)n*Ou6Zzg^SkaTal&rLC?SR0JA!;xmk+j$IcvfY$sjYUJR=dH#m<Q64^r6XR?YPDh;e2Y!i+'
    '-D!9l4NGu}n@XCBd!zq+-~QRNL^!AKK8qwL|C49YuvBa(#f>~Gb`<lkKJq7ZS+#Z+lR(rrN}DBaT$sQxXt`-IzW6(cPpuu)n1|1?'
    '8>dHppN#o*W{>a1{3p@5h<Ho7kLpsN$N1v8uO9Wf*w3-Ka(?b|j-9K>6G`mweSQ3Psx@YAa6@##Yw`J*xrS<%Ak$Zz&|Ou3%C=oR'
    '{!h<wqK-oDRaplB9uzc@9n|(hE-=pes__0Qm#;N+=Qx+(bmF=PEkCSk9PaX8I)>x(eCQ+n!Z{6GdvRMg5#{1!&4kRO`|y2F0!y*D'
    '&Ar9AZp1$|jQ8VlXHB}Nig!MaL4AIP5IbUD4SQMQB^2&O+Mcw>FLSobqb6p(;zf_IF_(27wNI06^YX|p{%XCIpOXbw?G3j>A~&}e'
    'HA@q+k<ipv%dJ6{tbv0vkf-}0n<jla9~{$K3r+y|XR<CRVfQKQH_b7c$Azea6<9gp8`y>UXL2~n!&m|Cb@d`_1b*HtctA#0yicFT'
    'Bci<^8tCfrh}q|QGODMz&8rM9#<_8&J%@&QBs-cVgX0W0_Nnw^z<Yz*7I3A>`kd1K&<uXEZx&t0G`=?<s1;w&k;8eBSUkiX7vs-j'
    'mz54TpkfX+<b~AwArAT}7D42C5i=qi`~3O-)aIZ3LoxU86XW@A1^RPHz8m1+$>xK-iarYUfa8M5(SS3J>~Y{^Pzxov59^=nZ-HyJ'
    'oXkxeH6g3MSG)1_?4wu4emdkBqn4u<v6ke$^*X%H81LQMCHk5D!Zv|!x-gbq`rUlidZvnl#XSEsXFTT>oFB;l$Q}_5fUl;KpW^R}'
    '#OuVipI)y@`tb|-sCpp8HQaKnpFYo*_U@Oup7h1@nArW^02htIB~^>}jgsq1R^)SOg()RJYp?ki!0lb$2aX|d{O8@IVA4K)`&#FH'
    'SO1G=`f^`td^J1&7O!c=I-((Kp@G#M0SnUpD#xMrna2Arn+d&lYg+xb;J{b4!BP)K`$jay6?TSR+o?CyWL?xVV?H7Jj#iWX7hJKq'
    'WCQrZ-L;ow7o7x;poss<`oXNb&VG<BlGr2fU7^#zkU8PBY=@Idd){7`u3n!TMv9&dh_75^UFGs?S;KYoo0Y~H8^<@u=S<0F@!%n0'
    'oXh(F_<H8G+sYcu9r%s}Mlm~^^|te=#Kg?H)o<)k!4>-1=U_u}6T;qKJWsi_<~XNp=KMZTx>@{<oU+zTS~k-K|8-|^`&n?9iR*{3'
    'Uy}0e@`e9!hjmE!zYA~ELBsj)`P2C?dq?P)?7hdnPBrc$fyQrTG#>qQkEz(Ru7~uwLcTHP6$8e!Qp><@QMm}cJ`?!}Y5U*k0e<hS'
    '>Va7faKC^>hHM7LoymsJ5~D2byh8EQy_Kvx7MRhA#d|cC3$eTqeTn3~rCth|!z=&Ax<0i5b)E{%9+`i+t`Fh?QDbtJ6`KBj5%Evt'
    't&}gE*jN1dq2;T16x%<#t?)S4@vXgZGmm<+aM9aA;&yp%zAaZD!~yvF8Xj8MG#O*8dPtP%9MTylT~Vk4Ki`XMS)bJ}f8&`Mvj$E?'
    '!Fi6@y$uX7$rkcsD<{<N1S7$z2U|V+_1ZqQ@1$RsHAbA1iRV(E!)n}zE9T3k^F10ILe-<I{_Qn=eonwqIKp|fI9|s-44N`dLOGXL'
    '&F=g|evmucAHBpJ<MTT6&tpTUZ|;lTpT{|c?$GMGKfT5cUNIhTkP!`5OIev~{f-S9*NH`OAyrq`U8I{O@IJqtIDabNzvq6Of4<Kj'
    'oi*-Nu$XaP)Ku4z*g+9b)M`4PW1H^$qu{1yVh~{#!uoSN5;>FYFeUP;zz}}FUg7RJ*VT=9R@5q}=lt*2Ea<v`<M)vsxoOh=xgA_4'
    '`__^@3@kM0#kJlp@RtSF9QEAHTe`&W&;2>l|3a_+t`@5JydLXhEHl}nU&Nz*(Ptv!|KxeO8y~Ha!Q)FbJWpcezu12yd+3a6{hmlR'
    'ZbaV(G`tTN@DF7^BzyNBd`Rsz)r>R7rD$VL$)?kPD6iB$iLOod0_+}cP(RQy>%i%0nDpDTLi<&5q&K><;jhNgIJkoAZ~ihwuKIJ^'
    'U*<89N90D%G#AV#ta3iDv;S_)<ZBxx7!68^nDvc3|JqJR|GKz#9C&}e=HR;94uL-uO{&M>kN<|Qev}X4xnbN?LO+OFheue@`~D=)'
    ';%gC3=DTr#4eU&x{37OL#=NsHp`RPnOWa^55wi?<F5(=F#((ztIo8jasOjgkYN95JZ2xcCDsCu0&v{kEAb>k0Um5(<>}xDU?0I9K'
    '(eG)3__uiPw~#}O_54E_l)!_~{*qj<QVzPnKJpy${9p`Afv@a?Q`!=;CwKj>4fMcn)@zl-^G8?%-rrpRq}KGCd*JCF<v7o<max&e'
    '{x<xxwR-RzJF<UZ51{87=^@5ro8xk67V*)SvV88;v)rE*G5_Cu#)m$m=-a~jM4wlMf7E@LKjSMBvIF@X?R=$yrINXx_<cS1z|ZFF'
    'MZb!r5ub@~#K0bKC9%v$K1<K%2{~wvMgNOawwgDiF@7%JzsSEN@TYSBNO_U)72;<PzL*<b?*6P6-gbW$1IsOtdli`V^S-Xh?PqJ@'
    'GB<rXtL&3Mo)={|a9%>#2pp$kyD*ONOPth!W1qmES~Yprs!_}^mT#E@_Y_7AblF7ggt^BwE{hwT&pPA?Z0%#N%qRRbfA1sec9}f0'
    '_MY+N*F+vbTTj%fVtx+W7RMj&Y`9O?`ro4e%HD3W5j{icnb2FBx%BI7b9^IjTaNYS1Nrt)cFD%_{x`-ZYHSo{2zdEnb32k4UWsRy'
    'oXXxZ%B5lK<WG!-wX0wHT8}B)QSQCSuCK@UKiu>?*r|E}t*^^i=57r-Pur-TwBnMzD10nmafq_MLM^Q^xAV}I$zBSm%WQJZCG`0>'
    ';{NyZu6h&8vy<=-)pORr&d0}n^`e@WJDv}73|v-g4XoM&AC&Ft+_v=vCgof5G^J`a(a*%+iCAeQw{D)9^VYjt9S}cLIvdx1eqX-%'
    'B-iK}xlZ(x+F=L#Jn~I9jF(5v>Gi!=jBAF}zR>(`)LkQg;>!AFvio&R!neogU9_6vLjT+hcwezU*zBgy&1FB{XBGbgGJyMrUA})0'
    ')TjCA8;V?$&=u%$!glhQ?NE7LYl8lWT=PY1db#zFMLl>8SjT_Ud5G|KDf)>%@W>q-v}XHw55;xkoNvB;rnkR}xk{TUGxLUvr8jU^'
    '6H~i)bk8sLZ8UGprF%i2n=kNtsMGz1tj~n*u$qV^KJ?Fp56zhMPyFP4^@%KiZP9obr}(DdypcIB$<0+o{TTDwbMCtS44c6@wtTK6'
    'a&MxK2jU<y5B3E&mDn?ljdSvNtP3r7?x8Pu_&=3rOXh|Wami477TT8!<bg?^_~;2w@(?`B?Je@h^z4Xd{bsH?k}tI9>APRajE8%e'
    '_AB=@;9iy-GsXD$deK;rk4g5Ce`Nb_IKTbE`*_Is>Z><sZ^;%kCKX5YP+beGKFPV`q_Ra{k6(4tr%&ZjMLxU5eZ!O23Tvgl=`@{u'
    'hI4MBzDsZ{*8jM!xib@a&C?e(${eo|80fs<A+2sizml=2)3H9O(RqqZfiLY>(3e@&BXIv8iC3zM8YWpM#5Nz@Q`PIs*LPpn1txP0'
    'T3z%@ggs56U-yE12p_#^_1Ynw`{mm?q_6TmT0Y?k7WU`e82%=|K=(JWf0^ekmFQ)}YZBG%Jg#4hb@GFpx7HWxhNCtY^(6V4hsXv`'
    'ue8g#R_!_|pLggf&<LtK;LV0l@#exdQO|hG(Lb>k=&`+zYIQ`Pk!(|Ngaf;)epmfOfV1EI;U0d(i_2q^F-YzuBKJf6Db7!hQR}0X'
    'wb8foHkZ;fQa1ThvL8UU*(;_R8h;ttUElx_{Wl7RWd~o!GMGmRK58k;J<FBtK-V%EODX$nz4!WOT$}a`*(-J!V_y=rgd7um?^TVj'
    'W8As>UJX~{V&|Ek+lZersaMoFM!y!WdyRV)bB$)ae}U8CT&Xc8{Z4By&mF&}b7gCo+<R=M+FvS`LVB8e<S0M%{{6U*jFtnI=SAem'
    '6FDf2FFV>p?ElMrd%=vx|M@(4A^UOb@I~mf>}6y|{ed9g<#kYdBm1p|V!W!ij~cUmoy!{G&Ij$gJ?vN2gMxcHC42BNcA~j_q{~EH'
    'CYmGk__*uOA^PP_%Ovy5QLkyTwVOBn>lE+rK8P`3ycV-a&WYTEny<%wt~a^ubZAR%s4VbG2lQu}gfWIj_>tg45*)IL?+6UfO!3w|'
    ';FMKZmnZ90LX9Z6#je2FqK`7Km&6K5jy&$CrLH5fCYQL6$saunfA^7G)3E5O&iN@0N$rhhSF9;NuOoYXRpPx9^;}ys?)T~3JY8G;'
    'dfm5xbRxLba4ldV*uRbLt=<a_dA_h-vaT=gr6}yb6xVJkEH-jp=>NT{&To6|p}y};V7s4<i=UJ1lvEPmE#~-daB-q99^=Y;O^GYV'
    'I&d90`U5EYdtWV*3>nnW=V#R=IfvJ2?-+H}1EEm;q91#Vt&8R$IL)J;20`tW`|@@dl9y|R9)qH;(#&RCLGD$2wwArYYbNc~4f%KL'
    '17ezw?E9mis$tL3+2wc~uwvv(!p7epv6hH4F}J}b#t%Hk;63D(y6MGz*Q@(Dx$OZY_ch{7k9xIC@)_>`HRaxPrZ~T-eMw^8M4XJq'
    'Gv4H0xE?y#p|5VzE|bqLuy6~~U!9Xb<o?%zj+2e?#q0-gt;HkR^4axnWu-^Y0Gm&{rs_ZU*VhynWk<i}ZGXDmqdupaA4+>9G-Urr'
    'aEGmc3)As;<5bQV4a^-dArX#p7;`j;UXt@qFne@%I94Wjq$BQx7>D?UZJ)qsYCUXaU(<>`o6z{tzlD4>ksH9-Qhisu0*5WIiqb{~'
    'uBR;I>*R{Mn2`1qYI$Lo``q82>r2SLr#U;Iw=&|z!cRX5Oqk$>Ine#CKCtiudkG)3`jzdcu2ae?`Ir?tkNbc{`oI<b>?1v=)e?)C'
    'CgV@P%AZxFTnM?|kH<>ue)65{6|oUu2;NcW3x0m!p=e)C%q-SEtP9Q_!Hq%Vo>ac-OO-=x4195953%08zXz>>7iOdNxVc9P^5!dB'
    'mTfId@ECC1G};GB2GZU|o%z7uVm(DHAi~6cNIwjp6L{KT^Hs!p$hUx9#(i!|`)Wz~{_=CcU8TUUz<e6$NlAJFb}#KG#07><2s=~S'
    'a_FB#Hb?e?*xVQM#`SRILvcTGzhJWNfPFze8p+JbmVY1a&~JxyOJ`Z{;`3Sf3kT%1k};W2al+k>V>`W4JH`epy{j-?mE2{7+T$|I'
    'm!nrfjYo4Ub8AryOVj!4HPHhd{$5G+$$cNNjM>X`l_eQ_tZRB6xu$RJ;~U(48}Z$^&g745H27I`w)f0|&358}_GdgMrKf3sMd$2W'
    '7@{)s%yW-K5$CX%oPQ?!g5(&-fsv=;oDO(KQ?~94!+#<lx-)~{OV8AwYy`H`Tc6E|HBa_&P&E;Oux0Y|Z5{EO*mn3SdyO!*WH$zu'
    'LD@hOe_t)x8OX<RA3hXwe36`C{r_M8`ak~~Uk=m#zy8z8TItmP`PY6ivNA9K`p<v8W+p#hUtg@3>13Q4y-tkjD3cncC%*qPGs=v|'
    'CT$t>r{Vjf)GR&C{+x|cFaGT3^d;jP+4Rrszy4pk*!K8)GX1~n(I%Kp_lN&j?zfwN{pbJlukmO<eM!?zrc7s!)Oz+LX+{^c?Ge7%'
    '`IS{bX3<)N3VGWEt`*MEo{~hI#bp^o2O&m;^|;jvEh)lS;uxZQ6~~-jA4uBtX-uCU$d*QQk2kpg@wQz1*w%oG2l#Gv**~`i_KMu_'
    '!0k=aWJ;#&UjOP^?zMTXX6)YNL~h!-+4Do&a)M^L7BsJJplzjqp;Vwc$yd+K!kc9m+R69nd6DMla3`r_KhK}Fnq}AU3eB`#Sf!iG'
    '>e*fQ)6K&C3Tk(I&?hlkrLk4h?$uwrRx?dUFr83QWKR3#Ii8Ws3!COCM=m_Msr1uz*j-vRyIHNZcIGrqv;-%U)H;Ve51Sgq=?-nL'
    'm8p`vm%Vj+Rnrc5?AI2Vr|z{BG|8Otpgw!;w7YI!Xb#WKa{uD>`WKq7&@1#W%|bifDlFFa0N<IX?WMnPd$px)mFT<0w7cwQT&s9e'
    'ZpBQkS7ooQn+V-utj%8gLTjQw2TK2EE}#KCJ~AZ+#Z$9jFKCR5CQ8tIomFd4Tee7Ty91BLn_JR2mUe+0lER9{&F#>&`=Okp&vV=C'
    'y`Ai3+ep4o`*PspNW!!|pj--{wU@cIU2b1ng?6S@s9tdIR^ct(1pQONp*=)%)(eAHxta3THjSqfwi2oZ=0j&I*2G?t3OJD|_(A3d'
    'ouLv_NqL3hhk)-PgqO=C*QrKkycjoVPFUrTh!v$x{lvaRtFh*?Z}GioEKQisJ@-uOeDZoe?Q?(Wt&0ZMtw{z&v*4zi*Of`5A``TD'
    'Y4&hR=o(gu*43w<#SDEn<&|seR&RBsHIOZHa#?lXXJ@qa=^3T@FBDJi+D*HIHo2>Aip~j*vlKQ5{j+^_=sEngSEy#(Yq)3?`kAKn'
    'zv7IN`v!`%|B*9l*f^h8l2?UJ02xR7hSmqqu`-(1V%jT^Ok3B&CY=O22Upwb)4Db<*rT-HEqCdx+-q&^tv&jjy=t!8=kK0Tn%}g2'
    '`D{%W%U1900(t6QJAr)-*R;1%BsWakqIn+BocHEexA#VStQ6Wy*Zf~1ch#DLDw)jjRr1WOvwJb-+65t3nCMYBHo5NC5uGu+=L#8g'
    '%`M#?$<rn6Y|C5Gm<-oypY5_s21+OJ3U7wpD`uKFe@mMCYi>oKq-S#ITzi3SH80*Wq;nZAymf71V}4c2w4%x<bsDjnOvBJv3&l$d'
    '^kCX^fRbZqq5W``$LC(Lr#hq$iU!G78gFUcD&$CRRIj81=)KjIBuv^~7cV4JQqAjPb@RMjUMBViWVdVBNx6tHEvL}Q1Ur!1XNb?b'
    'CvVwVHLr7{)ti%EC<R_`ergqLa#7nR$+3mIq<v5O&9=Oyi~IKG$u%hhp2KT$b!pF#n|f`KNl8B!w0Cw0sd$4=*D{Ex7WuQb3F?>c'
    'tSjxai@WwnANH-LMJH|fb|#%bI;3xSG!LyF$vfIf?z&0ux3A3t?a5weX_t$1R*Dv_>$TOZ()y6wQLdV_N0!a*x7XFOd+pO_>*|$D'
    'G;i*?X;qCTe)e*KOY(xw#noMUA?a??2h9xW+JMGNdU9pD|2x(-L`tFo(|MSqF_iY7=~4;RUraXP3@t7^q<uM@L#}@*yW?wYL<#-V'
    'Gu)e}Y0V6>3rNP%T9eEn8M7o?!QeAlwpVm!0(;%R(7c|T1G25kbf!s`Hm~gr$!PlDJ~!zc(|ON$v`<>!U+dK8^0<Aq`QFu3i{u?-'
    'G3i!XuO`_>K4dk?<J!7ep!a(vk}ahr>Er)D%j46Oss4ANn`$Gid>H4S=v9RB;L=%{gK+s!BJ3co{JBgnS1tRx%8<^2y|f~`*KE<a'
    '?Sgx@VG|d~)*X=jYZYluOZ2xNv<l(cF4&~&U|$tY*CLsD?bA;>J7kwOzb%s|=BMX&xk|ZYXWAq)T4g#Pu#?C(fDLC4$bKjL%pTNM'
    'WZPay*JoN~@^}7Mo!c79e0K=($x>ZoT4_I%&*6CE(Py*Av4F6nMO6s+#HThf=~c2j&+e7{h~@lDcCQ5;OLivdT=H)QP5OPYa7m|;'
    'UQ5$_FKnwu-=}jzb4u&IqCHJ^DxJL^`N8BH;C{*`#?PVjeZ~4^gVEYqBK3%rft>50xo)0FJ}gN$q?-eW*0xEq*a_*3rQxO0xggsv'
    'NAHKB2i*&Oz%5U8+YE5668T7_E7|yBtyX5gJ@i|nuz2eBo94&~-AVZzbgc8yT^pIHv+J~1&CA#+t;gZq>@2;LZ5%%O#q(us=E6??'
    'XL?fF1y0dP_4*yJS<DpLL&qEUU272f>8TT@+I_=n2iceAaDMVrHM40h>g}GtX%E_$cDVaBSp76ctH<AOhC8>r*)5!FXttf)+V9s6'
    'qw9jCWX<ealT3d}HtQxljmnFI-LuV}aq~Ru>ZQLv(`?oD?#idJZZG!GTaFzk*D05}-NJ%?I+ZSsWt`fYO`}t2R!HU;>5p-KZ%m73'
    'vE8e+I;GO4S2kOIxT`pu-LhkPS9i6jk5;8(H`U2a)@HxUeov<Clxt_Qv=9AjJMEWt9p5OmI>i#6FXtKOLvQ1aI;Ly1`%Yz0s3G)R'
    '_JeG`v#wqT-R#gVcZ$xYWcAEW(eG!9^gK3wANTK$%N=|_7>Bj3>rBjX*`|3c4JN}<s#!dlO~)=ZQemlIG!M<9R~nOr*s~TDrzGz0'
    '8)3m7WbA&wc67|u$r*-e&*{ATByZhKDdh~d=l=EWqZ4-C9kWyN4YN4t<yvi{WDb_KeUse0{xY{5qs4A%LF2JgZL8KB3_Gbo#X0t@'
    'n$_x;DkIW!cG#)AgHF*67wu`7xc_2Ms(pARzt-+%tG1bI_EQUQT<Msj&F(N+k_QsfoUA&{wqtjD!v#Hm@zPs$I+#DNl3VHfvs13U'
    '44m+#6FMJG`F!xLU8z&d9(-eQ84NwZdY9AW{t6t!BR{Ct_1A6M4>s+u{;5~;TNA6)?+%@i-Z$J;Dd%iD)n3uB_Q+RnmHL^9VII3{'
    '!|VbUwk!?2Vfd?q^(n1Ry_KEw2eo5+(^-!DX0Gpe?YcEj`DL#_>hj!K)f(Na{nDu{MxBEHLNYm(++UeIJrCx0;g~c&$6xs*r@QNO'
    'uCvNEo5notn10E#{H2|;$ycMZcdZrbhFP(Ve!Ayielx%Ny<Dw*byBWn4w~gog=FP&yxRSu>(lerhO{61o%OE#|B?2#U5e^JyYN3c'
    'H!spNet15#3Mfi!0tt{W_u|D7At2M*zVPdxD%5W6>Dj&aIcu-IW_nsfQmMM?x+)0~=Y32n^)1ncQx?dUYsCcouH@EMT>)NS=1WC;'
    'RcU4Xj!VZ+P0RHg@#0R|A+zXsW$&j+nGJa4M5J!PhJ2FgE#c_zbxU0n<~tx8S830}Eas`zM(LCbw^^UUD(7BE9ltt_M16|gaJb{O'
    ';e=MfVZ4jH<DJ_Oc-Gzgs}>igV5#M>z*bI)VtHA3s-dqNrZ~=A;bVWg20lTL0Mjo-7hc|p`~FzI6akM43*u>>*nH0$GV(V2Bvzl#'
    'OV)Dg?`6`7B4uJ4HzO;Xww%{3zqc=C#uzYf06w=1z&^B-=r0qn>nyXJGi87>{$3MOyoC5#rSote+QTNR9{goYEn>k~eb<6M0)B)4'
    'M2uN(CdKQ@$|s2~ZO#fi1MU(Au8}qEE(J6b4H@A4xRqhDFlRJ8nM^X3TMpoLJ_bxtJz!3WLST-I2Bx?3E!G8=^pojGd%)|;V6Nqa'
    '@NYclat|1va6KPo0qa&ld<aT*^uy|yo%hE$8aau=XRcy(zQ1?w{g*?0P%ik&6mH7etq9dHgLqv{1<W@YQ3+U6lX>2>hjg>kmUh0R'
    'T>;T<&4cOs5U8W(p*?$Na9rZ3#K_ZfJK@_C??z@2QQM8SgOJk!#31}#j3{W#hxw^mn{n<3(g{dJ6OTC?UaJ$LNn@ex$IDPsh%d?5'
    'PlGb&?5g}Nv)enoa~P9+2}tmoT0CMMS3<ypY-(*11vFUT97sUlAZFx38;;m{|4KCAJOO9-^PAYt9z3Dq9seE5?3CKh8><E4mwp$I'
    'GFE6oYC{O-fuFY`D4$g_^$spz{X(@|w^Bahu`WvAbe=qx14|haSLWcU+zjjWiTcBH(nv4U^Vve%`>FDgKf+M8iEQzCuRO9`0zORY'
    'odGs$Q?t^&N_Bnf`N-M6B~^9zymsSCXD66@N@`~cF$bS71P!D`Y%xf5GDst)E_Aa?Co~94>#)$=FTcMEiB2bgUYdBxC;T^O+zkNh'
    'lK^X*;)ylIZ({RDK2YxyuC`AYucUTHo}^X6t%jNMEvcN>RrGvJ<mlB6WlNQxM<QeOF5gXA1OBI|qeK@pR)!U8M#&Pmg0Huxr%5|e'
    'POZ<m2K@5XMgIeP!Tj%pt?m-FjY!xgjLo#Pk~*`8Q5;yaq*|XT__tq+W*JZ;VNy~XbAA7P2lIQZ<l!o`A~!r?zJ~cS)rH1i!e*o<'
    '_E3Qs+xt3+e9a162EJ{ccEY@yFIj9|3;7QO6~trM6cY4`yHJGdYJ116+H*b;z^^<l(CMB|`9nSlYjuEHg+smreEJ<n`G{yIEi`kJ'
    'HL`>pnfMmO&XjvTJJHOH2Rs-(_-`6IQ`$HQ_`e$SqVbs6fZuz7+4GnI)wG;C;0~b`R|5X5`D%7Z^*g-QtT*6G6;<0~+~fUl%Qa)e'
    'ENhlk!`;ft1}Wq!p_16+pq&D1nLm7=OaW61w-Rrmbk!_$&&!C90@IrKiVV`y2?JAjz%K#a$V(=Hk6DG~g~}^@f7H)Mn3q(Ek73|!'
    'd%n^+u{#~TfX~Eiy4C%u!-GJcvuI=|nh=R8U+6tPHu)y490mBnAeYrS)8F~QgftG%BloZ}$tI|Gr>x#-nc5zB5Dz@SC1SSby*+cS'
    '=Lc?RQw{R7va0*>fqj`8^6Zo;mMNx!if%M;S*r-G>JqK}P4ShWCQTssEm-Y*@JS8Ojakc7wce73yVPtAuBmUC%!P<X=89LkuZbqt'
    'vX6Ld3Yab6uRKpOt2$HU8_2I&-UdoBT__CxD`3p*wBq?7t<}mm$q0B{?LFuP;J>^LNGN3rzQs3t;x*1pOzE3%=D-KYmPcYrY~v{j'
    'iEt|^?&8Y;|6Zm5eLl>u#|ZbQxyef|vVfSt^)=U|F=Ol3Rp7Y5)vc7#_xSQn;3Jx9yU>53SV=6~IjxFq(vdc?96V<C>T2SYG-A%|'
    '4E}zHM@<WO0RE^H{;IMTw99u%1hE=%LL1y7=bmUJC9iogSKHXN#hty~Gi#g?*t8J(2x50%#m)BYE4jz(y(uDVvt;TZ1~q!;e}MPJ'
    '5&G*3obN_fz#m8H1Y(*?FI64lO9%QQ<DiL8egH<T<T0EO@?o#pF)n8Ys88VA;=Hs0izh_{{5tkDwQ!r+DF^}68=*kXpFH4adEsB6'
    'VaEyBi`Srk0;vfzHV|KeaumBwu@zPZddUKPBQN>ebXC_T(_ArM6C1EH^o~g+k6zfSNgxxUI49s5)%-kc({O*!M=H0Jz^}<NS7j6+'
    'w^LdzE(wgEPJ28kWf$@y%z1TAfS&^XKgI0!JZtHx@|D>t=;d`sgHb~9)rt|<=X$G$Hd8^14<GA4{c)SV?vdmA*dH~q|Lb+R?=^Hy'
    'XTZ@DrdUQ8wc`{xR8Xsg+W7!9>>RYf6N_5NVf~zJlS+L8F1m!A_!_W$nX+NT;rl6*gCJ}jVv;w^@hKOofVf*(GNQF4T!qg!_<NNF'
    'fRofRyFgL_zh@zQpPTS~CAYxlOmswGj6y$b;M^?ftO;o9lQ8pbUX#|7P5~I8`b^k<CCv-w!uKV8UG<vN;l9~wVZBGpoUyu~kSm@b'
    'X6LKww7+O*p@Rl~&H476PDTa%zU?(~?J!VpgxjtP<1AeUu?m`C#ViHJ&mks8z_m7RX(^CX{65ElCvfewjcYk(k_28*AZIs#({aMo'
    '-z>@(E^`dfAc+qe$ty>Kv)L)`9LTZ6Adut0$99l&2ZY@;B4~`T>T3Y*c<)dX_^%2vp%^R-2w7EX6IkH03}TG!Cn;}_f{|?k9BDNL'
    '%^2=9z_?zMfe)9dY<KYU5;$B$8;%_Aw-58T0*waq;(}&VQR9GpXNd+euL#I_5OXT#@KFW!Kf-tu%t5KLrw}8+5sDDTAHaADs`4fb'
    'W(JIB4|=2WI_o#&OdE29fgC6_p?@}Do^8c2-@q|iu*d8uG&+SCa(v5yn9l7CIL|V`_Jq-ES`~4nb!ca80Rss99{u&wzgpepyfrY#'
    'fnAR9{hceJKTW&oa|HB1)B5qj^VLR7oE<!WiuGT>@GXoVYXA__Jb~w_VAofn&Cb1gS0P6#8EAAF<yyXh9P`@OgsKzxpN0O@`_tul'
    'BjiZC5c2tooxuJgaqA=G7~uVob9vL-6WVtmDkN~SJ&yMfO310Tv*!`aYXv!8f@ZD>Xxbcp#`aysSIF*Tyb?Z7_Ni?^&f{AgAH*wY'
    'Qc{6^cd;&YuqSf9qJJLrCjon5JfeNTUZqeg<RBHs2lzkQa|)Uk$FBp&S9{Kg8U#5H*tehGdJmeu-Q#${fA;84t0-^6s_;n&_5+TR'
    '^7srnIdq}Dpb@CqcVJIHvwM3A=<h4|pP#DOo_gy)aEw#j*SJ)xfp~!UgZ65)PYb_?+y?UxoEPGaV!U6!e-bcW<N#oA3Gsc}gr<X>'
    'r1u|Q0zRnD4*I`L&E8+oA7DHN`O`k9<|R-bYN(g3(0$$YeQ(6)eE_p^-LGrJovUN5IPQ3fd5r|m3a)7`ZLF`-k_4j0dTJa3KG)`b'
    'T@-83xW%rBGzVYztC361_+IbZo*Z#d;DmAE`_emtbv9hJMkGAxz*BZhwgqkMb(x}W5_NP~a*Gg^CbTm6gB}g{A>gLvGSIhy^$L7x'
    '03c-0iqyh_8Jv!Qlky~)h-g(CGUMD4?4B>hhN!KGL?g_9HP(9wvqoO!Oct6{_*9hO?_1D6wu@H<sN~IWEIT<5@5eLsOKX#Ir$auR'
    'Yn%cfn7C%EFIjt}%_vHmqH#52>uJMz+Q}1D2I`}pY9ZICpiqie$mMh3C+gC2yR>O{b5+EdW*M~3G_N5uz(f|_*WY^IrzPkK6@A^c'
    ')*UN3)<d6e;|YLs0uP$A$^r#c90P6m76&qj0h2;|AG`JbVLZLBbEk&b06vQKRW4k~ul*}j5mpMb<uTTa5t)w6R90$el7(PDHQ-g8'
    'Oh5NeCSYIWmt(}fMCT>)t%d58WXg_x|18JLm@{3n6Hhd1`BkQpsx2S%Q<aAo{Y5d>j)0whW=Y63ST~^6D&ST!dDe23mY{ieTxCXT'
    '^NFiuCs(TmtMH+o@QQpJ>=|P$0oEOX|6F1_>~rZoHn?duLp}~q$br8Ow{E=!G?rSb3X4ss8><z}w^~Dg@BAy@<&dlWMpV$Aa-E+u'
    '+840lVoxsJ4DzX%f_Ad_fke^^O)-nBJ?IiKA$2}|m~RdAYXsO7ROh?;McH$MlFSnu>nj&~c$_G{o(G^|t6VdDkmE87JuLx#K+X8f'
    'towSha|Asx#@rbqw)D9(Hder;0J|hZO~@^is)ZMr?P(Phb#A-Bm$rr%RmyT|9&>wd3q^g<tKhp4v?pB1&8Ro?5OT3%l|mPLP$V`;'
    ')(AA-E{sM_Q0;ZjNbM^>bsjy`(>7dRE5N@m{cA=^pGz<P?E*jFF6~0BP$Sxo1)8l4Yre!>o3OPSjvwQ-_ebpn`mUH0zCODV*8fEZ'
    '?IV|%Vy=hZYjIs&<Jp=4X49a~iD1$uHF%W81`y+&R~duU&gDZr8*(>b@e}6mM6S<%4caXt*ZASU0YST|v|<WP7J4zw?BXRe+e22;'
    ')5^Bq(ocGO8RgJA=mBUCa%+2;Uq?xmVjgJROVsrtsAU3vOk7qdpoRr#FelX>{9OmWKX$QxaMhRLWM;S;<Z9Fxy?;wL&`u&RNxUlg'
    'kxb}fp_(00h6-<-1)F5uTzS-+pcf+s{*849$c<P}o&xv0wzqcxKcEfAj5z@=(E5BrO)|+f(m6V{i_ZJpo=sxjjLP?Tv4KklBk5b#'
    'Xs#BgxE3rai*sV}omUS5*Hs2%u{^b%CrxYJ<3(R@xBA@QkN4^?PH3OznO1;LTAr(Lomgv)D#pQ&+Bj=+E1W*m%P-ulkB8p=yJd)6'
    'nSp*(Q2$-=hb)51(jhK(nUqh!SzBhF3}~~0K0sU!UxG*cK|J*P`0cp>uOYXG#HKblZuyS4%snO(^FTJkbEfb^CbtT!$<hyvfzR3}'
    'H)`8Y^_e{{M+vT<#5^-{zV1LzR$QIk#y|1p?3gRwAh4@Lz)r8ibaudfHjt3*ToEnsq=)eb7p~EdKdDY{Udcy3@J?b`6UdP~2}DB~'
    'aG7vlC)IFAY762{E${2UzG>`YncI1Y>mQ)uD?>xP>A50sckhZXb7fBia7hk+1NKlLla=5PKIpiGyV<`2?|iz)mlbG<5XJ}G66_fp'
    'NsU~6U-bTnT+h7pH?Sqdx=?Ws7T4Aaw|J1s%vkb#oHp(;4wb{F{({yrd{@PK$O-!k?dOmmV16Q+K>N5Jv|L^7;VGx1Xq?ckC7=Th'
    '=!8yKIIQQo6X%=#(YJ{4@7tHa?H$zPuUEX3nanj;B^$cgpXORyGMk@iZE4{|o--SK(&G1cS%Q|?gZ8Ns8|{JhR^YC{J&_*-7_Vmg'
    '8~l%4+h^3S2C21HSZBE@Xib=-gjGM``FtEp_Y^4dpV}|dKq42#dIH2tammlX&9CjdBFF<4$|eOo72&B3LYT|R=qc7@%M?ch+Ww!~'
    'M=pN6;DHqZ*T3cCGB=6i2k{^@_p`iVDm<HUZ7|3!!6}oL|G@VOTrYlOB|)ye1H1>k!TJZk;{DOcfnTsjf)+P!{AuA;bQ?3``&|)p'
    'rQHa&JuP%%`qS24sAA?;&SShZB1z>8=MV63-Ti?dk*s(}Z+y=a`gX85??=4Koixg)fmV!?>SyP6R<W}3!hgvB?s*xim2X3z0N+Hf'
    'o%YEGKeM)JU7d+VPKhbbS!o5i7OTWIqPQ6uf{D`uKl^KYqK-8q%-Pky)zOhv#|}JOa+aU-P&Lx2JIE%y@hx7(?Bx8Tf2)9Z9L664'
    '-wuuI{Kdwi%a;M$yUS_uD!7FFyMJ=0MaLBLHQxNxv&Z`867k#(!JkXnYx~5iIu>2{B-d2QZN8m%&Iu4n1K#~agHagP)*=W8XIwLU'
    '$Pd6D0e?ftulM=-GhV`X-BVT>Pkty2zuF!0PVQ5co1Q;p1Wc1ypXR^EU#rIUUEa=88~L8ld+i<4$u)lyh$}to=y(OvhjiJ1Se#K!'
    'jzX4q%ZQwzz59HD{R?yC_xIXR{j<NhS-b!*m{0{cv&Fhpl|q0P;lZp+OlKpy{8N7|kyeHd^RxWIU$1<F*1{YD_mafzoJlY(!bG!9'
    'tE#QT>Zdwab_4#ozrdAm^>kiJ=s$jk-}ot~+Hjv}!@{*4GVd&&j)ya1JI0EMhHZwkw7Tb~GmQUJuHpK7vAN}oI9eZQkkf_2X&$vt'
    '0sDC-r4=Ui-pn~4XIB2OzT5jxgtZma;+QXH=l<uCgSIy46|bIHG@53>C(}>_A|yO$qyqM7TvJSgDhCOqKGaw5Ybz_5@6Zyx)=$CT'
    'gSvR+lTmS;>z1;d6mP4@dGTwp103^+nzwU}u%*?`9@aa+pF(qR3@6U#+Rm=muL1a*MvZs<GQGq@W^)g<FqhWA4Kwh6KKCLCe-5>5'
    'vr|K6@t4Q_Wy&fVUH7%qvk2LrHG<j%4mLAL>6C7O=Qdd9PWXm|%vc6a1)Q;5hD?Q@VZ5OKaSvV?|JND;Aj&YL75EKfhA-)kNeX!h'
    '@<lmQyl_9yl=$phPD$<Tb)n@0-=vMF8Btae$+?_7a3a;=gmcJgCki=d7pTGxqD##|XtSeh&s6yRhL@a$<}hJ3^$Elj37%iW&^p{>'
    '2CH`lQ^9v7kFk!#C)SZd|CS7Lrsd38y|=0L(LTgx7;ssIlTi&maiTg8{3$bXz%Q;y#REHD+9ylkBn`~rGJ!dT{EPL%-*I&H8O3o~'
    'Q=H=v_gS<K4QVMR4skhs2~0Z5N@sqpDPVm!@M_30+Nle#J`R{6L4)@(4*WC{_D$1*mJg2urpU8bSK6v+_dGHUZaY<GS(dL$5nnm_'
    'O0pByS5vi(g2r(H<Fv3U!c1)gH<Tirj&^YcSgFm<_<O*VgU9eyqL#Xx&JKS4bAY}FI`14P&TrtAhm{;{g!yIrz=_%}hH;77J*N|q'
    'Ts7##m7}d|Z3kfEHmQvrkA&r0F#o~xA+-%9)6@r!*sr1Bnq?plSc7ma8Db8`n8JEBYBXB!t28`;f022HYcSWG;%jY{O<}Glqu&s('
    'es&)E?$ntGGwTvN(`jYUyEU}So*bJ4hsy<Uh%?x`N=<7Tb8am<zU33A6lyVrxnX(34{-=QRJA-dwJ!eOwA^KK3iBmWDc(@S_Iun)'
    'dbMX80b^PEljm2^q)&ob`_w8r&{Hp5ZxufxPy8Wg<_XqU-LSZE?8(v;PkCT@L^(me8<AWWz=@n?9FT-4Z7lTB17^Z}^!0s)_3Emx'
    '=k9TRfp#M$tTN=>w;Ige+YFr~G+yu(2dmONrna1}EV>LPQu3x?OuyuaxU-hP`)>0A{?l&K>RJN}3LpAu1fe{;;c3J|XOd1J?|`nQ'
    'da?6u;axcluD5WZ;Tjp%qqzc@7(zT_4Wmo~d_7BUuXsCx*eyU~FPHw#AlmSiRb-K9r#-Vz$4v4OZ(8L+!`DN=T*x`xJte(Ax7T<v'
    'PwCWpb#+cjzy;AkgV$;evFl|1Ph+lQPaf=lTd#2eqqnhg*|V_(U5Fg?rb$znAHtjoWoj7fR>U>A^tgEl!eSdRQ3QJa;2*d~2l%%I'
    '|ERD=1sWdL{&7uG$!)9|T<Z6+mXGpDu}|x^Of6dY+UbqyWDd48NM$ghNzV)EWlh`$o-ZHf`w-X4DZO$)-*hUMbFh*eBth=Sp?Dz^'
    'rl*m$^c82E>E!jw0iSqaIaDilxTc$!rzoA$O=tm!=lQ(H3(z<m<`VHP#d>)oaXoGnS9_CcxeX~q4NKxth0X%$ov{`lmcmbJ{`$b-'
    '7;qwuPHBWSK}!e!1dh~e{ttUtE!w+u>l4_+xM?1|j&uvUPhCO42u5}!%%$KY%*^2qc<5_rT{VwlFdpWJ$2xE#@Tk59x51o$sp-Af'
    '^OauXzSjisHAdM1=6xgT)=0v=pEK)B*opWY>kzWe>%YVU&R;b^dkr!L*I!0e%E7-&$Hp3{unXjnh2PCiOqY|nLMhD4fokF<upP?S'
    'sY)Wp6xThY|F(U|Dg7FLV(&L@O-3|SDN(W`ZFuZgM1rL!nFZ{+$&IudaZiz>zs$#`UylIon6Ojq^&BXN{*w?j-Ho$*3LP)~ea)wy'
    'F<0a^tmPmLJ>55DNi}Bx^D(;5kAG_){0D1Lhig39Y3YpJ($v7mAaS;Dfoum^O_!Ou*QhD?i6S3rf_L#Wz&&Cd_o#K&6LQYvQlk;8'
    'zyf@qsVVLOZK$~HA-mT6@mx?y20lAMuHzA|ku5a0OHES|(otzZem~~t4}8h`^|O-;{tx)&4D#CTAf9jeZj?90KuksxuI-BuP|gp3'
    '8i6*`1ot}9@Np>l(_iBEZcTsha%FIWyk+!zxFZUjzdeRkpP!ao&405g-33-#h79*aI1A8I8mR`rcJed$&tL7;?-^-0YJSXDp$q&X'
    '*Re*@x8FaXU+0^c<j6PseeCa(oI%t@@@Zwa`jXF1VbfZHvM>KS-`eqv^Nlqh`pz#-z;WZVr}4@UGOWkffNAH2B8+Tmm8&4%FWF!4'
    '_<_HGzgO>?ACwsBAU6}=<g?5wbXIeH)fBjH>G`bP@nG~9dt_>&QHZa01Demk_0bC+lLG92(`ZuxS|MPwLjd`EX+0lV=U6OYhq<0R'
    'S<PPEDfwIbfFsuaQlq}u!|nI%;6Gc4KM-FJ{xc!=z5;$~yDE4~@Z5!vUvq|MNgaoD)-h?Wdtm?cAK;6{80^(T9!7rj+OMa|_Nw8W'
    'JuwT{tLc$hYg`lHKI1bs9Ti-+0K2zm{#SehyjR5QWzW3Z-T0Ol#jm^)abgd5!0BGRQtk*-WoQ8x=QAx0M$TXS<FfyuB+JaESmT$_'
    '|Gp-bTH6lS`=R~onu`!H9_~g$vXFvJ3j(U4ff&`Z@C4kL9+s04x$H4|u!n(ra<B#k-**9TcBt`JxX*YRpBN*@pp??@=mPNh$z$;`'
    'FRj_46N6lmzvOSMX-Hfzc0<#^HHq=6#`XNsC{S~f1Y(?XYEk8+y653EZg`Y+qDv<n+LaGA*1LR*?FqLoRIE_~eoc^H(GK{cRm{_C'
    'P1K)?5s!*J?{Ysci(}YWl1+F;tfHl$Ei!vJ`q%CE^J(m2=zm|czt%WB=`dF2zXM(F;qN8j%xtc02dvIr)KGr(7yk$d=I`GyzdrC^'
    'Xb<<KQH3zR^`emlx=&$B{OV7wQ!>px(b2t_$lrN*x99WLUtDvmPaEKlFembrhAljgGTKN&u|#Nt46f;bcSQ@jyvx4E3#`$i2FLO4'
    'anEYMhw+C0(g{RUBterOST_=B=g4fj9*|DjkS(8*vKT#R`gi<CeP)Hr5ciYx>-&Dc=GdU-zwu$hbCa9^JATt}d&E8P31}uEx1Fnd'
    'CpOLHV~y~}heZwevlD>#;BSz>E;SP$#sxkU<P90j6;oO9QOE)gy0bV16H$^0`I7(hQvQyizo};79<`0DY~O26Syh}<EkDN9`nU?H'
    'nkxIo)d&Z@6vxVmEwtg6c!u`Ou;zqo=n~f;^H4~+$1@4Izviw+y~`)gDOHL$E=ieix&&KkT*({8i<+C{Wv)KdsBe7D7Lbek8XT@U'
    'D7Q68Q%ft__{z{rSTQCFiKr=Npvw|ZJJ~*?v$)Rxsl6(x^XvTN;7|Mwuw$Ar`j#@WT~0wK`NOANA59_N=kzc0gZPIvDKUNL?<&mK'
    'G_{MwExC4C<F4NEk=Ig7A&;+sS7g)CmVq8kszPxs@fItF!c~WV$;WDO*|S?ZSm!_Eo<|D$2kQa-n!u$7xWhe$y+5n;4RrL8YaH@|'
    'Vx-fe$u(;c*gQ_E(-RGc2mTj-hI|?^%tvNh<NlWf*Ho|l53AwMgC}IHaPv;Q@tV4>LX4FeYrucra;-Z4rT^FcE=L3S^?r#pFJ*99'
    '<GSh-7}GI~WJ9@C#Q_aKD+FnUdECL%->130*1yCvum|Qhn2%Sip(Qtbj9|W|MMyf&;C6KibTRi8JZq#vZl!0}D(t_u7YW?U-Suly'
    '67ju2{C&Ia$%r+x^A*6T+QEI6C#K}U=SHS$aTTPK57gr?@iIFB9?p0}u%`M7IeaN<2doS6sXE(UpIqX_Tbit6l9#mebg<dNWx!u>'
    'AGAX2e6l`qMg2<O*w`N6QPt}+TqCiz=XBauzWE;S(_Gu0GDvl+XmsLr!Qygcf-X3Ob~_4fQnG6QZ~Bk*mT<-I_rSi#`#e^xLmpZ1'
    '{oLW_;TdR|5@^R)9^@}vQ&eJEU&rTT|8WmXET%X8-Ud1Ngx@$}q74Q~XlTSV{8i(yWXd$)Y(i8Yd;ahI5BFH?fPY&azT?Cii5&Pd'
    'Z$>9(8ZXI&p8ZKN6Sh!*(~Ta^NZrS~riOXHe{Y0mlnlWy^*PY1IQ}lyuk}7X9*Ah95j_uR#gi2iULe;;QvWnaI5=k0cK&s}0{3jp'
    'kpGFx8jc#Kb&uC&TA%7K^u;7A^U@2&+tPGMICUg9XD87)3$Gz#(3Bn!OY`e|P#p#GL#wryVJpDi-E}|eC4M?;CVJ7vHEDsvIIc33'
    'Ztcw6W(zTqKP}lX{7d|FVha8c(S2NjUQzo!GaHWeC&-Vt_CZe`J>78w@aMS9C&1-FQ4B}1G7NZ?D`c}bzG?pn@`3%qXUV}=nMPDG'
    '<rNhR-8zX%icGiWOTg%5V7=jde(;NviujE9mMhkYSB}Eet?Ex{1#vKS&HW5;=s>wBQibTT@~~!5q!QPhP|u)$klUKZgea#?+&BZ^'
    '3n$PBdQuw!XuX4AqD?|Nrk(RJA6NYd`~>oStr%_y{N#Pj;fVf)YdTl|KdIoyM=vO*0Vg$Z-9=y;=g=HBpmWMB+#Vj!>|XV7EinJ@'
    'F<x`t-t8fA2AL&qYeZ#cwhHa6X#g3KocH@B<dZCNelH_W4;gUs=>y;EfG;jx^A!1YA%VYl*E657*FbxndF<CvC9cV~SG{M|9w!bB'
    'fTyVR%oG}>jWx#84QXvuF7WN-Q~xv27Yz08<qWf)<C-$!kJ9f)z0*$)>c3^GSYs|nla<Uz%SnEK*gMDdUZsruhPX=trG4>Oad!s6'
    'iGcTA_B7P$t=_sxnX&WO{+KiO0Qs;?>fsy2LL;oTim#vxD-y6slKI`4FyueE4f9oUY_C5f-Q#;h31illYIqHuy7d}QSv8g7n!`DK'
    '|GbiglQK?o_OPc*$M{@@vvUUg5BHp*{?Bb^<bfXtw%I|SUP7~Iyht9G_TJ%<7^U^T3Us2a?&}rJRj(mGt3h9dS3KpTC8@1SRFDe;'
    ';DpsMfUyC8A;)|&J9?NyAJ^dL;GeA<@g%g@$nTc7JsMt_M}a=mC~My`U7EpouLD;<=D^9hv}zYJ+kJfz^3e(X``-V-{<r<uv8%+V'
    'zP@F(`_yhf>Vct)XH<Z!k4Q45exkJ_7Z^5R-pdN>&~@Qv+AvAA;eCEAAzs1Xi4VdrTn3~+GY$S962OK4@&n+l0ds@<rQd=Yv=gZ9'
    'xGbu`YAevQ6}}=fQ>=3cTuMZl%B@lRIG(;9S0O)xc-rvC^_ud^-$!vLHhu(tHy%<ZN55B$yphe%L8k2+Q4N0s7iaf+eg*S|e6QcX'
    'ep#OYJ$RD1zI63>M|37&4GC#w6tV6qX;c`YMG6rVC2$l@EOD=2XV?ABN}tcbUs1pIdj{=F1w0$!`voAEFM=}X%c-j`Z6nU@)7z5g'
    'Z}_f_xn9iwvc~zoUO^FWG{wL(k|Y$M2SEGqJn7f`-|O)r1Y3z<>b$uXJ<qk1!Na|lX#?HYi|NXwb@;F+6Zc#J9@HX%d~0C6*1hNt'
    '7>~1$WpP~tHVv`aN8z*`q5Xut9^~d)=bZ~a<v={`&Ot{%uK_>dp2<7Cw8j0{xaW!C9-R7Ge+bFWKMz$G_Z{1!^(4q_hy~7C#w#&M'
    'Cj9Vl#$J0rqw}$T1^7a>{>)mx|KAOJ|5HMKsZV^YSF~@;A2#VUcYv2E@c&zAaf7hqfJtkU*}%oWw$Gj3!8L6I*UXRod6m!kS-J7='
    '_P0BIehsEuygKQSfMS@Rhh@%GpJ=CuNX$8Rdql4F6H!0tRU7k5YVR>#k-z!4rVjeQ?D-O&k-|Lyjgx?nYGQijO9A!cdblURZwM=%'
    'k`T{D4Wlp`abfQpz{BwaU;6O3FZ4ax!}wybXTQe;&jVc7Q*QOaF|XLct$!+%OFPk97=s%4+Rk9+S|j#8OrwYT@-<$Z`i@V6KL8)Y'
    '`e=Wqb)R588TsG}^d)V`rJj0u9?3ec`jI2z(DGL1@HK2q!;Pp%0GESGz9m!f@17@%ZThii`Uy0%OsZD#HL}bUX=bLtS5rqzlaE);'
    '`Yf9E(;f`0SFO*V^!pi92G)Q2@g!C|T}{DW{JJNJJEuegJqvkY$>_mVq!)vJ2W$#cp6^6M-X8h#SN`4>5KlV+<H7Y>Jn!NoPrd3@'
    'I^lDebHuGU=(#;ahv}YI+*F{w1!vHQe>eZzo-g1Y_*=Y2Ya^X-z!)NdugJh3dfYZ&7s%;?Je+spW%=*=uOR;79$efr$C2+@#Rs3Y'
    'ix_xDvQWKqHr_{`a%zBMMWM~5=!i^gb^b5nXD9kSm3YP%^z6jhA)bLgyyXv*+WQlUMz2&SEVKtIa7s$5^<f2h*`LHlFmXQbnYo-v'
    'tncb+4gB2ar^0r58}{*0;e6cmn|V$v_tn#>0$5)HE8&68UwysReVJQ{ZaLncduTr6XJ2pX-w6_)%5+lUnN1t>H?BV;|9sa=+Rqb<'
    'L=bYy;$SqPw&ei3)fd{31C}0FoWF7N-^@Q*B476I&PcxN8JjjfmoxC^26BoLmZJ{1v6j`230e@)lIs6%eq8k568Ry{&-Hu~@QL?5'
    'T&7>QbFbmYfVGOtvR7gs&%W&qAfjHmPG+Pm{#CpSyKSy|x?^^+VHGpxs#CJ5c}V@CLxB5o%~M!4Jh<WT`}x55ww*Wr&UcL^_%rZR'
    'dGoIcXT->PK2J+|&NL&)BhW52@dGAwPub!7@YwhM)$?-|;$w{V!}`NTFJJ3Z5n;gf-vsWjYMdvpq&^FP{Wi3WnN?Bg{QehsuZ87I'
    '#r1*|ct;<fz`r2h#J4@!{TX$uI_Fc|<9<7{Va-;hQ)k-GW7<(GRt)Y=AgAK_X4TRJlTWe!EgoR|Pk;x=Pf<@L9Ov(LUhG;g3)I5M'
    '?7_jcN#fe(Ae*u?<yM#B9-63)bM8L86AAYS0$%|=eqUeys4w97`}J2m^Aeuau({<=XGvrZz9z=PCPi*pd<7aP3-iv6WCZxBd}~kX'
    'Xt@94y8aIHiLZTEd;W7-kLmqmyikTBFnQpI#yFU)2VUj0X=xhybao1=HgY@qE&hav&w;h=&!|W|W0Zf?Gqm{NR>~mmvLo=M5ewHE'
    '<VOnn_8ineMmlPK+dkH#+2FQ^{tWyZ&&Te1K5(r!1_7`AKvG|!M%Gx(imlIHxKq5yGGdhvyqXu^;z0>~r>}3|nef30@a<NgKBfxw'
    '7y4FDr;_-aVG!WiP=%?yGW49CTDP*ki`V{457uL^@4VQ4oMA97d*pHdLT$x9zQZc8?)N~FRhS?1sA%SD@y2U17F?Y2X$u-)v>?&!'
    '1Y`KWe}2@T;pz97y7p~PDCqc!Sb{wZUtxz-JC(wc=Y_^Y4?J+S*|W6%mXF|>tLe(VongxD>z;AQSJoEh_f}tYK#M1=YG-6>jZ!mz'
    '3dh3=o}<UwP>|42=NkEc7~lK)Z-{#|+4YPW_|NN2Uj#P%y>#`|rkk8u^CeSl7KkeC$eF9O%BB2Q&;NX8tFMoT2ILo^-113UIWxxE'
    ')(ZzZt+UQ+=nmpr2Mt^<L)G@f_Pcy?*<S;C%$4usec$7JJJT2P(Fu6O9Ohx}*QOGf21(W2Pl4MewIhLBIN#w_)}LuRCAdfT!(Uav'
    'N8mHi*QB<t{MCAbo=NXKOajF{^12!z4+*rB71XB@13UT_{mx&G`DG97U-qb5CMid+3E;+DwE$o8->yA4Eflfv1LCG^`^woj`l-fu'
    'ws6cZ?cJHHxIdFoIy*dL=a;uL4KVLa?o$o&YP3H4K^{Xsn8f<?3D3EJeFv%XU!Dj2C8RN{hqw0YknKTpwk3GfCaH&dX7U%NIl$MB'
    'UFz?<Pwy1@r}kg(_|mogp*B~@TUtT_v0IgyZB0XI3eBkkrJW1Qnsf7CxBs{G2Pee$B9>K`%TeL#fcF!5Ol|f`Yqf%S=59s5^XE;^'
    'kMVpvo{_5i`t@x;-V5}><kqNKF)^9z^0??6FQ}@)iscTsXGYjK-?snVdX;a9F*)zcR2xQt{;a!U@#>a@#c~bUV{xC!<#+i5>lgj`'
    'pUat0Ja4~z$2-|x-s#f&Tl>z>f|8htEn86=JT8H=hQ)j}5wWo7Cf14|n2@LM^5d85Wq~-)75U0F_0^BIS~%t5a$*$;D-M(yOTnG#'
    '_v6V7&~6dnH}bP>|NaDRc8;(3;)SZ=$y|ox{noEk5Y6NX^w+|-ha%J3Cg|ehcleUqvonMI4)b64`&Z@P*8ht6611}DEWjXZ2K+zZ'
    '+TIM5**Rfk4w_8;Pva^17T;l&%8&E^mwHgH0SD5lZL}odArIBDU%FbLTTj57cqYYGe8(pvx^d;~g!~-1Hl8^yQZ9af<Rgk_Qrdof'
    'rsvc7t$y|!`f-ev-C$)&hbo0aC$W;UqKYdy0==Mz-^c5>>xG^|PIL+!$388&6+@inPFfG`L>G%ZfZU{xzK^F)zKVXo+5H(d;D6x^'
    '^whh)9Va#2E_u<>vN)5@*(Z{obCpJ+>4+8B)m5!;`Q`okZC^h{>@^KMQwaHo&Ti}RX`P>PHiR~;mIZOg{b3;Nd?vzTA2O#QRzbh@'
    '$BW*;Gve5Oh-Ya1y1;kzUG)YZ)5blf6MRQw%S7G2`GKe9fwklv?*d5%;dk}INC><V=kopvdN~t#e}?M4UN~gACiYCBhs<(Lyn}pY'
    'Q^>pP17NwAvi3~A%|Ez*Fz?s@zkY|nT1`6dkkzN7kVHu%vs(sYm)X1ur@~l8!u;Of^Ztx}f5rx4lOdjW68AUs?@zh%gGExeaa`w7'
    '8Ua7A+p%}vy?WYyu;}ouu43bw-|+)-J>!h^Eb$a~Cg=_1KgH#p0Rg%3$vCUji3s!9tF{`x6US9f*3vvRi8eTjNpbY$w|pJXfZB;R'
    '>p1!&@B`4l%iDe}h@mD{Kml7Vi4}E$_9XuP2)TS0)}rzhvHcd0{^j~JwY)<<B`*tgv`M&l$)tAxdj?rVUXsdq^KEtWZ9NV9k7w5K'
    '%<oiel52blrSKqE>3&H(m#<&rpxEcK{mm5KCSh!NjDM%kx_@^jdj^=6m)t7Y3j59IJnu#|t3ZS5#N&#(%;dkA|IcScVQ!NN^2L7r'
    '@VZ|{%DlsO?twz{_aY73GnIUintU89!(BF!Pv6#`KG`dsd_FTr-eQdpz!o!7W_qTNG^&IDRMvJC$bmTT8MWJQ$K!^5yk6?TU*S#E'
    '&X|?sKE@YZbEf+9ArH(08~;3u@jmu7T7O%wMg1eUN8C@o!unv?V!Xb_{C$1pK&#4d8CR1jQS*vBNquTbM>a82-yn;XtSr8Z7p$Ko'
    'uI=G|rsNVo_h;&F`PJCOkXKieqRmxt@EX~K(~%E-^njBdn7u#J=s%7J&uC+O)yBs=L!`LnyO)%=W8erLwS^j*yv#XY#5ywqlUS)n'
    '6!Q2^im&qBpJ$+P|842q>I1K7$@fI3o~x5B0o%ozd<pp$xN0#6pJ04K|D*jb^;O`Lxc@G>)r%pwla)=MvcTGgjGnx*8VF78*myX~'
    'bU6!~Z|ivv`5JWX+x7ijpWbOf4aWA{4EhC_7ZI~~qN;UF86jL+qt(>1Z~I06!M~R-hxVKP{M8p{ysz~x;NgM2k6;|j)%1D5q3r<B'
    ')r}<9l@1B#Tl#Ih4o+cc+`Ur|aNf%O_xg}YS!xn*p-|3r+7MGt7uvq`8IO~wu=CRVwq6YLzsvjmbOPU>)giyTyk8CN<#pU%p8*AT'
    ')E~~1X*<tM;C>pHye=ZD4D^hBi*NY;vwdo-c;@}Cet~*I?qhu4<okYJZxDysA(o!Pn-O3@UIu{}1zeoKckL9Ye)|3V^ykNN$RD(;'
    'upWu;r@Q1+{=U98qMh)l4s8Gr03X{6$f*=>J?bpQQ=JLK%Xjhf`JIP1{mV164VG5E1n%+*SO5&l8nB8Qesx-`@D96g`L2iWG%8%>'
    '{meA*UEaUn4d0)aJiIeVG(;Z-ab<M5E@lDbYSPieO42RpU_CE|9<%@cyk$U;j~H=>>s91>rrc8(n)M3)-ieY=112KZ9J~s>(jaH;'
    'vN9L6`qCdR`)?=s4ynsKZXtfJ{Z|#vtf#bg3K5A}##+L(!GWrLoJTy0BQg5R`f=6wkLL-#V<*7(Cx%qR{X*Aww)XrvH-8#&lviGj'
    'FP7$e9$Av8pwDb;!5|*lG#=c)bF=TS4X8IIW5|<>xt^0;cTag4s}y`+aQ?z;3f#<c9{Gt?0sp}Bq|2<breK4YB_m_6!#g(i6!2fV'
    'RS~g>&OigdfX;mIFFa2O_`C1<lI-^j;kzlX?Oo$tGa`y>+_eKeAIgR99)Y7zGF#PI-E!86PwRK>4%hEfP<#*ddR%Xx66DXfcyOtS'
    '9H*Fa)!ODTKA6Wv+!ZRHcq$2<Gw1nV`<wN5HgG&|SL1o0{(XVqPq^NM`!ONEfF4o%_y5K0@jM2b(n#3ufdrEIW)Zl&ohBs#jlhWj'
    ';Q=~J+@Htj_rHWz6ypA+rojDrxSt!wr(!)+4XgKh>}@|<4XWBFYSnR5)U+OMRuzZ2vN{;q3*{Ko_veF)8(vA?zq1tji~E@``!f+Q'
    'A^t!18<T2ZP?Nn1O(<MCrKltkGSgX8X-tFs-(-*LC-?ow^-VnQ!X@b2UN7N0r2GE+z%QtFJif0-mGYHWv)4eeLhn4(Gi}I8<DK)e'
    'C<5HCrqY@P%71=GD!vC*Ohz^7?=OiB62yRMMeTM}E+-k_v8#*nStlK@<C2!{<oPK6^F1SC$t)5274=!iPcdk|9DI&9Oy}^8Flrs9'
    '7EhwIyuh{qM~Ycm7o>lu=-qq$z()OhUyx&n+nRQjmu^E<(8)|#0$;gpK%M~1;4x^IE||LKhdrA8nXEkg;PCX6D%MM;<l7v0M%W04'
    'D7!<T(5V1Faqayn_)CrV_Fk`dO=Iq@)HFnBn|M#87XzQmEIwU@M(a;xx15mI|1d}MkM|-tdl5N};QxG=>h*reUwDOX+TSPhe7t=h'
    '@AXMP?yS1psX4xW?|Mg5fB&i`e+j^<Smz4-`!8%W2}O%nTmSLAyYHn9$39-J@4elD7LkAaepd5is*@J)O<VDy0zY5x9&-Bo>tZcF'
    'E+>|ZaTNgX5(=J=OTZ3S1D~`#;F916A^N3xcFWs+LQaQQ1E-<c+w^jWrumlP9XpYO_d6*IyvNJt_-=^(?M}tT`@K=L#jBHnJH5Ae'
    'xkr=t*8syD9a8K5{?8F;iQCoJAD<Pq+`V7xj`1>CUt+Gg+NQs&b$AeRxWnt(FZcgEZ#;a4jo%qw?gRxKN<&9x4cR8q^E%ax-746v'
    'g*}wndGwa*-Wu$z#G$iGBC^HnurGJf$wP`)Ti@H*A1PVG@%nST+PwfQYBTs9j`!-5A6M4neOR0S=exQd+mpkO`?o3%*g}-qRLHc('
    'bIgEl_T_%x#rQI=82XE21K(L+uX_gDd4J3cj7{l%_v3C+WjSGI;<dx^`v1GX5?NOV!@Dbyhd;8XJb!u`s%kd;q3OSjpGuPc(6k?^'
    'vC3A7@zc<L7*C333^L_sJ{+#pL7uEqeUK<wruJ7NA68Aief^(Z_PS~JyZ<Rx?LPV6Y$fIHfByG>H_c}MzyJGx+VjID$+OLD1BBp+'
    '0n=Yj1)w*xo&Fws9IU7DT{_15q17WyxJ)5nmoVAj5N%%LJ>?Xfk92q!HQp!P-~ZgWcz-t-z=41~zTq<-2mj-K<bxk-s^dwYbeQG2'
    'I!uN?wc$Wlf95|{Pw7h2v%wGj$4bdF?MIS64W3d1{`%|JuhmnQYq|Q($g^MBmxHz;S|hx$d^7?6yuORdQurf1={^4H8K$A8d}Pc_'
    '$Kw`wc|AOTVI;Ylj$~HL>y2Q8`MBbz{CZJ08t461w_v+YYjVuaLqxVR8RKo8c)2&WgEz1qA*$Z{*CQr);s*Ni8rQ=&h}c~mNr*(e'
    '^!qq}zX5FmSrc#EES-vI-f1~;PXZ7O`lyl4RY=Wi`1dp3<P~@LhFg4#O}3t!))Cs?3ST)d%I9{mZdqcpHNM#bCUBjE#u2<7e&z*U'
    '7!LMnA>skKtYfA@wBT+ryqJ9I{+QX&4_kIK%%0j$aFD?o#t6u36j@XK*_PK9Y3;4ks7HehwB6;=2;Zh5#dy>TyT3)ags9pfYNY3p'
    'f_<Z^!(k2pIXR$~As3sG1@?!(1Hz1-fsNsg-SuuZG27V`Z>?o>VDN_|gp4z#FxJuiEo^IO2j=SX_gsf|aV|GGe3sz9%T>(|apN4o'
    ';ma71U}hJ^s<zHzJXnV?uj!pV#{Dh1Y@I|d%<~XFYrTO@`U~Cr+r+2z9EU~+e@Davn+(>uUGz51BCrc0X1Ti{rfnJMJN?aUJ(Bje'
    'KjaXM;<??RP0$`-uNu(Sh!NGM`5A9A7t!o(X3;J7<I)!n=v%<JuHVr|y>H?igZ}_pd*DZW5Ay}SPC$zx`pwqBIwp(tcJ2dvfIbxP'
    'tf%<e_dFtq{(XDQax6MlPBYs86jcj|i4L<cWZ8=yE_Q#5^-+fx-Q)OSUU3)Z8RpMSARETIH-Eo5+8;sY=^4g4*QAm_wg6p>)gNs8'
    '7CX20;C~b65x)aAWV_iEZ&u{zYt~<*ZP8BPBNrQQ26KL~`|XBmc#hSfz0sdDou2dXiu$1dK%1>U7|9H5KJ4JTz5l{ofuG1Tp#EAk'
    'kR`SCI<GD8NBaJ(3lO$f<^w(tOeKS{#W*+3^L$(j$V$rk({0;tx7)U1jQb3-C&UTqS=1P^swNxweJh@~fH%g3S>zY1xD9H;3Myhn'
    '3V8__1k3n&h#7Pla0#sUjJE^2!Mbz97&BKz@HV@NkfMZtuVZ94s#|hk<sOW*U3%&$h*X&0iu;rq6Uv94$LVY~QGj(DWj1vWnAsub'
    '4zVW6%T0;L{?^(t_zw7Gk?HOl-xwYA<2i1xf40l(t<Gp45A2OTxd_PtvT@tn4l}Yfg6DdB*B@;~XaVNr@Vhm}jhxvOu+>u2DQ4%>'
    '0b_6x3h+Utf8NZ#^yOmz%d-$)XV&mnf<6s@&Zqd97?R(<h56i}e`ZszL>l-x_-}me*X?KU7v=u<3C1^I)$QjDZ=WAmPakgr!)L<$'
    'opBxtNRlHJo(s6Bz_YANY|GovLp7h?|Goemg!#VwzP)cV3FCDF%vX$`ix>ZSgSMY-F03kTs_o@%=!G`FV0O=DV9bC?ki(|&`epnK'
    '@hb518jcxk3I6GR%*p%zBfu;PjCmA7%&LO%GqA?<d<?_^S72fMSIl^Y_N%^qyT2{`4Se(fq+m1m?%KTA`>oF#wQSIjz&>R@Ue6z&'
    '`+OPSMD5$Xd(-=^U-z~gUh)h5g|`0Uv&Dr~8~yKJ!biK`+qM7yaUO=B=KRlo-upnHZXxy&^Z(WtydArG0sI7fd3g3$cDl@Q?^ipq'
    '0Xy{HKh=xc+`WJ1{Qmnb+H?NrGyjbZzp%r9veOs8fAHUb7_0LpFg|SKxM-XL*?8(B#}Wl78@w48eqZ!<`^rX{ZGn%f9gcmaEAz+L'
    'gLt=9;2ci78W)iBROD3WRL_y+1HnCY^I-eOoL=qO=ae)eX<A!*!Ikw3@Q1X{-XO1?f%NX?ljq%~-{b_?zI8Xx2Z-~&{n>a2xHQ~l'
    '=c-)*H_31(63o@@-^TZ`c8SFX@~iCQalGCLRDf6^fyl-`K}BBwoNd19GxP@(tONq;M6=EF>&(tC`S1bL@ZTTj<)3ioD?5j0XY<iM'
    '&(ZFX$KEiXr@Fg+#Kh{ZpQAmD@0>*I?M&udP-vg<6WjcZiGT0g=Q*0y4z%0P(OWh)o<N8kvUBkej}QLy?icF~*DJ8?=rMMIcL1im'
    '<H|qz9@=E(JAc^X5j!4iagF1?zdsU<8>r;p`>moX-^=+FFm}o%;CPMP13w4-(t0cgYzJO=X{Q+#8Te>+My>|@;=FEuebL{1193Lp'
    'zlx}Oy7+AiTzJ?;+Nn)6wngrehpfH&BYqBW=F*4WFF%cYQG?=zKj&jP{9<l8=*zLseUs;FT#mrL@jB9hUquiT{pXJB6=Ix@oQXZ='
    'py@N(=W&e3`#GdaANSVo31VaK1|S1I<;e>dhq2a>$LgMc$~k;*?i-N5jzDlRZ$57Y@Ce9@$Nt|Thkl6*wbf?87kO_dZe^eivdy2l'
    '>-rYZUSs})p28afpl^=sD-UQ(@LkALZz9CllA7qp-gBaE_D61heu#(F=8B;;ejd3lN5L-V<6?k$1GuFk_-+H72{f0J&yn9mz=J#G'
    '^cWZM>E_4qowsCMJk3lPyS3YJ4SokPHb0M!=<|qC(W772?yVmU1uS20SDVrEY&uFI=HYh`BY=z8R$RwtXzO7NfN?nAAI}4yxPKmE'
    'VD#YEbkooO$1{}p{uvGYUMlzfyI?GQ=bb~33nliSfA_uw-vfMo#F?5adE|ia-)x6fsr6|#2JWJPP5o*;-@v&2cg(%~+yH)o?ZEa`'
    '4*m_c0z8Y)i)$ai=JTr$OR*X4Qk_5?;u{@@4ft7=^*ImxemuhYyK<NT^2Qx#5M6}y7hryO$^Q@+_DM#1E|V|^{^t$@tQo)@&o}KW'
    '=$o_9Kl3|a#uYgLe!_DM)ZNR#JR-NoHwQMLyCmu;(3+ruLGJ<IyH)iP+<iUesPCIzH|fX=v1)i3TXr5mj+ouseV1xERvACyxdx1B'
    'a)@bfi}8Qs+L)L7x<sHdJVg$1{d->Tb?9dUdGoPNuo>DnMV)iSCeR=sW3q;S*fqg|*B5*fY}x=eV0(ZIC(zowiZr#zv>kG-0(X}Q'
    'j&_$#GNs+$`OJ5i1v(w;5$LztUaqh%^qw=wFW}U#$lWg(UtQ}?@Hv>vD?azN1IQI$V?AnHoq}yE^uHQ(6Z)@2?s3bvbN|6!1y(m7'
    'c$4lFVoETc42YlIt<U#)?$*{qdTXzr1FT<x_S5-(Zd-#S!aCK%d{s%WM+^Aud%R-%Z+wg~^t^=_+P~-g&GxsudHDV%E>y&!HQ>(i'
    'qn{tS|8BenLmUzI8v0MSz|qvyFN&2dyO-b*JB1CJ$cG#N+7iZsSQ90HkubJ4?6$kvWc$vsAModrC;uAbmz?SJafJGG{xLUSX|3wQ'
    'gK0e*Z`X5Zr^lGmZ1Lv{)&NdDV$UCb40Eyr+`jnNal8I9H`RdS<+dO9huwSZ>Yp{AnCpd)nAXq1pWOa>>lSiT;4PKdAb#Gk@77*?'
    'o^Q72`4^h$_BQSqZ|t&Z(~ocJ{q;G>dHd&_|7`2Q_pf$*&xN1(&1&<7z54iqoF5`r2EUs^&besf{_ppk>d!g*952}hbI46E%sb3Y'
    'H$TLAF~7FOU3^`*HTH*N9vj~J@lXEyY3#2M2Ut4-``+U0p<i$O`3v9cZAPDZf4^db7(YKf=3DS(;4bOr9eXb^dEDL=`UiubKkiEX'
    'x{@Wv>X-hM{mS#zAj{RkuOCl?G*<?OI#jhEzu@yquK&_kt4#To{>Zdn!(YQ;@+(b@?C0Q{Qvd7f_uJ-mRj-=;?*Hsh`^TdHd1S3n'
    'R6ugeL)C+1rUAjeu3Yf0FY-0jrJ#g^v#qu-JekDf{s;^CJ1iu|+NGesShsJ`&T$neLw7Ui7A2eCt#BCkD;()SRWm(Ff2vPEo?xW8'
    '27hQqHq3t}X`($PKa*kd1OBG{(gwr)M?M&;iTcCPl3&WNZ1v5s_p7?yz9#akWsX44-$XRq$MsOXl(qOViO2y<Ei*Isxj#f|ia!@Z'
    'yOe@sOpyTTm-Ky+8`mX{vxta<lv*ZZP?r*{bSeLOtm5V(FtKzA?(ZJF5GddKGRi|)7E7o=VZ2Le?z*IsfF)B1Ei92=OUs{1*Vpo~'
    '*UmhZEN76Gv9z2-?UjmPKb<}HA7E7#(`t?V#^r}E+Fqwxyk?zu2to^NW5ToYZNDJcm*znl0G%1vH(POB27vE6%B}2pEAie^-{tpI'
    'F3%%?41%Q#NL^M><3%K}<PH=cWevwNt^zhgd&so$-o{9f*4sI>c>tUB7Y1C)rM+$6%f)d-fU*z;Q_RO_+<8Af-RYMkGOYkFo!$ML'
    'JdEr2vhnW>=J@XCLw0OyfW<vP1N5!`?)v?^7XI7%qpj;Q%E!-boAnE&Y<}0~B`SQNJ7<uw&+p^fifE+7{bDn(T;I5C1OOWN-kzzV'
    't#{+~wNGQC6!rb@N$n}O&ur(Mj{<HvmdDgzo-!l>ldLaCm##qqS;V2MEhjT04qSzVye4I)#ARl<6RV7CT9I<rxj~GVI#kO^wHa5%'
    'gek@^W;rk198Ln|h*V$$6c41k`?NUsv~Zh;Gb~%~7b-m`;c16x0Fq5jndp}UuReCTF8J@WsnY^o17A?f#2;>eUTzj0F2%)odBo8T'
    'IQS6LK~ij7yo9pzaI*o>m-x60fX0;I@xk*6K68M!4q)dFH!m!-&oQ8C?q+z6gA*<vU`f7Awc}gTfD{B8?kn66D(*6*7w;QqfKE4;'
    'jUV^10*LtIzO<fR>C`8hzX8956d^%kykD?!DMR-c6w6+YT-KIxVf|xC6k_GQv<GPpmk`$dQb)gB^m858R+(tvJ2iuTps#!H(it%U'
    'Wjf#rjL!gx^zrN-%hX|)Y0B4Qnv%As@P03aVLsUU9{(Pfg0D+gma8lj6;iQNd~BL=wy{p$E|-WP9&n)exbfjG{)62E_T6tz!DT^^'
    'S~uL<-*D^mntB%Tw%?Qh&jpGDvDVAPUza(3mj~CS2E=HpW;Nhm|9hjtcmxS~{Txa}h*N9$Dk7i{9GAFQpXU2gPK1=y9nQzI9hT)_'
    'Y@5D30Dhk8`7fXiZ!ZkXK%|$gx4wY=8r&cO@(TRIGT?bd);PuLZYkkiK7ZiU8~j<gCDR^C)z+}bsV~ac>0fB!_Amc_T|VH(pC#}6'
    'vgW0%wWw)-DGbmnCENUss`mZ3+S2F}+d2yWA3wW=_}D^xY@pq39L!YmK4*rKYL0<9VLq<fMP1014Su8HQuw<4Tc79NU#REb<RQ+t'
    'jgsRwHy<?i&$dPnWwW_&$h5{B$hNo7!oLBQ7m$l`2{F0t{h)ftNn6Bxkg;!9|7yoI*?}E8$mz1rXV5?Iy7Y7NkNc$?p!hB1#`zb^'
    '4^K$R^Q&zh%BmoracS!s2M;COYkP?2Cvx*gT%wy?zJqzgy|#H-ZrUP`IA4}G^K<Uc9?O>M5H~ZybNe#lujpE$c`Ox<T5&7O*8Q^L'
    '`X#{jiZas%n}5B;X2%=fBtfu2Uve+l*kc4$?zW#4fH#nD_!%!C>OU`sz{`d#z$M_R^0@qF%ldI?>9#aDSkJHdVDSk{7dKqrJT7Zq'
    '<v;<LC1=(pmMGvS@UQKx;n2Qu$hAivhW+k+5SNUxB&vaws5xNHr!v8HIcI+B>;3ZHd+GesQo;4JpO<KFvi<MN0AQ0Z%0Y2x81rer'
    'IdYqCs=I9+^6k2Tt+yRW-Jc-0wAti1oK4K5TVA&cP2=9Km*w9-Whe5~ulhEd4AzK^5Apc_UW(q}MnKW$;yp-Wqvv4n+ZX)a=D<sF'
    'GoAsqH{TZJWh`;Ota~fT0JjgRl8j-@J*Lg(|A<q)zg=v2TN3D(@xEG?w!vS<&&S@5w`GQYIsN(PY%=>jFJt9DEKm2(nc1koU=019'
    'wZS^a?KdH4Bk)5~dY}R1Wj_CZ?%r%Uk!9%`e4x*)n^7e$1rms{N+8CY&zMP(47)(Z@bvA=Jt8t92cY&je_LB$oKstnWJbo|<MQQ|'
    '9_g{FXF{@XMSvrLk4w!zEa<?yk>zpcKG4CHGU<r(e&|70yj@zK!`&dWzmk2p)AqdD+j~dWcGllx04SASB>`I}mGCv8`_X)LvF2oR'
    'eveXQli?h_x7E6@-1j%*A|Jz7UhNik7TGFUz|pWr%K$sB8-0B*z$gmW8N<0+2!R4>rXgCtX+BQ@gsSC_$*ylGAI1t}FT%2s&MVnI'
    'AgP{l>Q(<XG<Sf1k-tRx&$r+il{D#^7TIXsxYVDy7l-r7ejD}u(+rT97`@X`vc`s;d}i`K?Y%60eyL^YJY>>H2^qQcQ~WiAVi*QQ'
    '@|SFJ@g;5O&#+S@-=%j&$b4GyuMFMO^HLTck)cX&`_Io*?l{emo!=1%5rd^kemD9&j&;K;zLLFkCHs(k#uj{w6#ktc{KI>?;L-bE'
    ';9I~}oL-eZZ$8IfZ+*e<0<?^yAC+@n!?1wSr2D0(WG7C&+_DR}5koMH&q}^L$@7hdc$Mwz)jRRM7@miDp*?jXdw<V!G3e266nu}~'
    'n{<quKA=6tGR5+_8}Oyb28QhnzXE$u>0R6l=NtC^b<AMg{1^F|U-bFcnAU7mdDd{dG@>|@ZJVPtBL$Ju0APW>AoV|jzmKp!$pw;$'
    '{n36_$_3};{(h!?c0SPOYk?5tH{<@)4Glu>u{<L=N54mE6Z2VTNYa`1_XqS9*_#rt;PJn{Eq@{HhVXoF-CpUH%g@(`b%4i^(lSz8'
    'c8c*0&!P8Cp8&0s*buMJ6>0FvW*W5>;@^RMv(bKZIW2oem!Dr_=fRcHUD(;iM%d{4SYwQ_6GOIv(*4dnMj%DO`!n2vKX=0YY&!su'
    'PX4eJUyyg!<H`%9=`~d#{fU@_M}F)9^Q|Ck(Q)|&iEkjyQ5hj+hfx2n?(J#6(Y_?RS&yggrcDEz(cB|%$(|a(|7o^my_fUg`f_TP'
    'pHI!#m%p&dT8IxE8hxezOCi~|?XAfNNiqBxdKb0=&AmE@FA{?w`SQND&xc8e4YH5vM%ZQS>y!)HSJbw_LLiSP124F%kF_mRE*L#4'
    '_i}Aj<AX9(3I0oaLGMm}uYZm4H-99A)_;?Yok{pk;2Cr#W}XGh2(RU!$?yaEcbDYPF|_aE*yV#U{BpA4)W3syNB*XNW8gY=y8Fez'
    'j6PWQk$&2?^R`bTvD?<d_~gniabXxH>>uOvM{Uk|=I|7x7v*f3RA~D6d!XSgh;w=`1`fn&Jp7Bap!`k$y3msQHkv$VggCaZ3t(>V'
    '$%Osq!>>X*89MmhJPNEj&9LS>XF>0KhW<p?k0I*&c?oGCNe?T(K0bA2uIF^<pV{C=?VF`H={<Xmh-}Iq5!<1Cl^I;Bhv+&D<KhEJ'
    '@S`oQLE275+wbG1rPY2(A3QpL{`9@+4LTaKQohQ0Tt{VrT#M8k$7z1`8OrlLdmX0gACK<QATH%Vfde@DLcxy=B#G=N(t9+99`uMS'
    'PXbtxPyPg8PGyu3?A+gQPU0f)BF9%ejQY9IwQJV>&ChD?FMJ$hYr+<Bd>w%iL6@e;RtkJS*c|X5E{PDAsQ<Wa!PYu*s<u><cz!3('
    'Hc(?5=<CKn>|EME=W1LWEzsFW<wo>)RIb*PZ8bBp2{Bi-KeXLtVu>+vGjEpZk*-;#rfH)ef@g0vR3?yparbc73F&H+A4(jz*zZ-V'
    '0Mfmu$sf`Ch^!ovy<9*69eh3&(*x{esA75UnHcMm4AOfH>*|o-WI^$qXTGN*&^xS?bvCqJtL}As?~hP7rphA%C{Oeph3*lybws}n'
    'TI83acn~r7Rq%ZFN7gz<0$-WOT<-wxPR|^C?5uJ8JJ|Yruy=JHkN(wrJp#Aqcu)+STVQq2X*@PA2P3=BAC<#;&iYQ~;J3D~SqE-('
    'jD>Z(*+Z@@emn-31f@{xLvzbH;)AhwQ3^9q5VLm!BjYtNYuPCxM*$e`*Z7r7m9Q3pFHC1U`rOFcvmDoJ+P?(vI_TVpvz1tO8W<zz'
    'qB4aG!+uIHfSRP6*T;P%G)6)hQp7*?it%%w<PQb!q2hQsfhHyFVfVWAvig}?&M&nMmzQl*kK6Omfm~|z5y?lh-7pB1UYHo3oddM?'
    '_*GzNG!D^~omGZmO(-S#Oaq#{nN$iZ*1Mgky{p&7jKxpI+q#Z@%KL%gw$b+<vTUEyUd0^MU*96WUSs3J!-F^?L#b(<G^`e-FbeLQ'
    'VB4to&};K8HW%k;9DDj-$(kU3s$^VI<&b!Pi#-)yufU$sV{+v9BvYfaSIa<dhUK^Z&Yb7c?hw{nK};uP+vxRUh^*)xkr}<fXHxsD'
    'Va2;(gCxa%^;wON`|5FsY>zwNjOoySzvc=O5AI$8gKIt>8}~x<5|mmx;{bH;CA1bxT~<JTyy(q(C=Qo+Rw8q<boX^+Pdg=OxAt_-'
    '?CJkt4y+Pf<lL7UBCpFvP$1874A0exvjOM+5T7qZe29&SMegS1<4@S41FKvvL9X(<KnBr1-H46Dxfc*T9E@G0Y@*=#d3}BmKTnpQ'
    'Z==J6QC#_Lw^E?9*$(Dp!*eh1ZEOLjTsP@##>5JC|0o@M$2K&2W?8?yoc|kkqBSQ0G}y^g7YmO6!@i@$rL^Cp$8Pek9w6j*{GtDv'
    '%+Sw_`h^xe{IPRp?xpkfTq?N>`wyWK&s*nBL-5JgE*~bP<=^OnFT}j1EVyf+?zYc1;ar3%1IfU)joKjRKcftAWHD!MtJku<VC+>-'
    '`v$rMDrc3P>NDw2n&niiZ5}>{8Xo_M%xQ1Ve^|b3W*-x>m1b{d9=>JX`JT(E&OPutCHSP~ooUUo#XRT4EIkMtR1tApO*yaj7u>ju'
    'o`=A1@zosltXQPp|AD>c`q`n9mD|3v6^q(71K;y@j5khhxYx;<vIs{=Z}w9pEA!v#Ge=e?#aA0!u_+l75{GBm6iz6~9}o73rO6!i'
    '3f`PCq99=cBsn4HOtNaS5uA%IZ<Nx;RU{r26Qjy#8&lb3TYIcAK1S@EG16CZMyashJ5U%LjwzsIAv#`F8m(<NN6*AP@5&f2p*C0t'
    '&kLTzxgCvjGCr-7|Bbt^kNo5)>o3O0*{FM|@}9Uo=MVeG1@@i&?0eVGP<m^x?OPu9z#$aRvt$1$&PV$NTej_@d0I<%44Q!q+BRcL'
    'nV@U59z$sw?Ty3qD|Kpoy_}j{K6~CzUsGxNyB_NkgXV?v`lB>*xwO~GzDd)&ob#3qd<|oI)w%y+>Gl=VZe&2a!alqGp5IRSuF8i_'
    'u(vYEDSjNuuJq`vEkD=iChemwN`^T<$~hSQ-XCQD8LZ46c*o(UcbHys%XYu~H7*s4qe}T0XLn(ba+y+=^UuQ7Q|Uo>7<mP%lv$;<'
    'YgoBmdIod&h<%1wp!OSbwyf-qnOZ}zrt~lH-<+$hzLh^Zo#J|u!8uX!3*aglKk^|+`Zr)|b4$j9_ogh1P%bSL8=xkzpY;+h70dD*'
    '(R@$eyO7n0tNWzi{OM+-WMo^g0wwd^Ws+$DE3gm>k!4s$3pSt>@B2O;<Fs<tNpa3CpX)TAA(9C+w~WJ!zqWTmjCj<?S#AB9fQSn*'
    '#&YkYn{Id7-Eu3S^7#KoOclCA<Y_d1YTYX)FL+AOkG=0%xgfZTzK`<fxckL^A2&XxXUT}n>!(w3b0Bda?0J$qM%G}xUSHy_x1P;0'
    'U2n*B4%Jv$ZEOW4{{;^{LJh@E=@ng8X`fk-V`?SAgxI;H>U-}bH3ilGPwNIX9(1+50x!<k?{eWv=atSop9S*2TA=W8ZDIO;uCOpx'
    'oN)u3BhJ}R#;~-=hvm8ygE?WWNC!DUjkD(1ozU_a*;YLy=A+2Jo5$F&$+2Gby&JPejEsEh!XYW2Yw#VRT+s}E6~{P9KeE02Ayg8Z'
    'z)!8ml=msDPjZ~=#yDmkVyG{tTRCj8w_bLWca9B{uNhZr7UO5%@_%mOuxVe=p1Dj!7hOcRF-G1h*QIp_`Ct&M2z&@S?_<SF2b}#7'
    'rIwd!0uC}dpLXf7(DWqOvmt-fwQ20!q^w`->mw1%9g4GRdYWr;y!BMSj|UIRmUa2Q{ftmab97A;aIosE2oBcB%21sC<<8z$*rwq3'
    'ybsUK*J>(ZA3;v$8XL%o6vxS$r^lW#FDZY&cQ_4DE^Fd#y-5=kE_BV$*SCCgnS4LK2l+gV#YGviu{C4Pp?!Z}#v0bAHh%fW`v&^}'
    'H3PJts--uSOLM+>URuY*za0$p{?@(q`agbehu-J0d#hRszBiwj8k*cKZv0k=Hl@x4aVyRR7+Q+Nn0;8bhUh)smnKGY@7duvM<5GK'
    '+%bCgV)VwNxf&jG7PffWBb~NI{tR_xsF#vDNuvXmO%R9ifgRo3Pv1Yj^_fbNv67qXfr^EEQe{gFnuXvjCe*Q5Hvb^YbxZ}Nr=S}W'
    'WgC}5SA5_w7fh4XD?oOe-?IN!N-8N=?_4ezJ8F7On?0KF8`x9dY=<&lNBel)f+Y*igU4j3!4&r|HLh(5>{p>Zh{LZXjO$0$t|dhb'
    'w**X+@qb~nTe2T^r9KD185rNVa66}}>J_Z|U5wMhW;Vdd3hF&Amn{6M_8AoB@n(6v#-nL08`p+R1dEo5tq;-INYucRy>-(LaO!7G'
    'tm<&9#*53@Z`Wb{Kwfj^nb=_@W)93F%~@*dh2v5ub^mpc#~h@R#uKAYW8X*Pnd}&(j(G`P(kVVaIS>p1auQpz^U&0n>xvU)5y@mw'
    'FaGMdaf={FGXln*pGopEAua=(^nCf%KVKN@T=7r8`bjpSj>)>U<ktIv7@Yj<Zo+uoJkZT`PtFnD+6x=e7g$q;xiGX@yoZmBIouAt'
    'Bz<F1eyG^s47C-h*?V;t|IWc4O2{WaU{gOBTfb>zE8p18bGh~Ec6|9N{)H9$^{O}KHE}Q4vXto}5UU=LP6y2{`Dr_$Qe7wMQl;bC'
    'ld8(2a~!T*FneDpUvAfdChSE`O?HgtQ9w;rygq!+|3()h#`xa5{_4~M-@o5p*kc@IxE8`o(yz|7F)<iApSIk2EDjTvSH1XnOz7T^'
    '#$>b|V)8Vh`ye)=2>Y9luVoD8Ox0sE!G2Ibop|03cd$x`JNT%JY7bUiPa`?IGMx`Ob8-1UQyaC_aT~$4&B*4eZbqwd{|x<p(D(S&'
    'AA0kw_*Wyb7r6#Xs9Fk(#V2yVa_u4(@2zdlAU65IHKOU0kqumHvhpS0y*^lb7F2&sKdheZP`QD=n{501WAB;dJI-*Ag{j%UrW512'
    'z;nz{4^>LoqwhhScbF}vX-{hk@`A*D^T33o@dNF5=B?P(nTn`&n%%Sig1En}FYUQ<@{Xz@z=>sW$zX7}X+nU-iRLCgvUER|zlgb!'
    '9_pvlnvdYqFOGFyLfb#pxAJ;OJ}~{QDCR|Hs~Cx3d(HDAv}^ypJZGhxM?7Mb6hk*QWc4W=D@mw*{I+Ug_OY>Mg%elQm;v@CL1xG2'
    'FeM(Y-Zy%$NIq_z95WQ%kC@|TJXkU<8qNPnQMN|+7um}37<+AZ#L1wWxc#_iB;xqpIgP`{6j$>;*%N(BcfB9=`+;^*s6q_|XaX&$'
    'ng<($?BW(M_e|}$pIq`Kjw7f1U#>00>q2{G<j;L>aDs7Mg*J_Ue_(8l*@w<=X`fATfA-lL8?wtZb*g)va1#l~&5rJs8kg4JsOOk?'
    'OK%QpUE#1nO`K2XE@sYvq3^9Gq+6#FbH%gwH?G^zIIiQkSOnQWWQSkp{rp$mx*j@WvU%QxYQ%2V7t?;q#&I;LS{bP!&Y-4c^=I^A'
    'V}NQtQ_^kFV8)SYUlY__Fh|f*V+eEPV}D63!PpbA^>!h@gyd4KgPM#<w#KrL>pe}s5N`9J+dk0yqs~?G6F)COt>>6I1ZEesQ!q_h'
    'xZbpIA^T%LEk)$t&Gnvc9$D|&Y9@Fay*|j-t?RGD6lm+3pD&kI>E$0?`wuMFBm4r41>k$HQPY=k?%^fGM%gZp;Zc$Mgloq+78&5='
    '+r~!wm)ruLyFZE&BgL4?t?CEw1q&Y@id(5x4o_q=@cwT2`~CEdd8BsZ{`2<-<5pU=&x@QVwJyx9GbWi3V}o$bBycb6pR032`*J^L'
    '93$om@+ifAKJ%9`rEZ>lC*;n3=362A;D4&|Yx#FMj#5qS)8Ze&w&JXmb={4O33epyZF(=Iw?lOXnh%3(SkG6dUbqq$qtRSz(6=nd'
    'W9QOPnx+dU(!alH&I|1gTD5@c8TKs8*Xa8Sjy%3jO`h-Qid%Ul#(Hi1oTfLQmY*el)RTW_{<C+R<L1EYsOKoAw(=2bNajDXY*wod'
    'nPULTFO(V#j+5y;uDAZXoC)}^yp_^N(pXB>uW&pQwRDNTFXt6nKFQ#?-}5`%h-<SwBm1F!RklCh2elR|CxP07y~OFuSE*H4nOgS$'
    'INujJ3$l+G$F20kEXdg=%8dJS%#HshRb~I7=D@*Lmu}@xqrV+Vo-4wQQ{DLK>hfOx>4kGkc;9;T-l*f}TvF?+`CrZ_*jNFkRriu='
    '93DD@iSb0+_G3)U!BE`lI_y#m#?aV=x8qxyyGq+|{cNZXwwJmU+aq0YI}Q}b`4!};OwP7`Cx#|@bQ!C&*M!&T%rRE=`9t@L&tGZU'
    '|J(U5_uRki%=!vv0sI2t+9+x6F>vX;AUF0s@5J$dJsywz7qw?me0xxX<;n}YhFjX&*chCp@+-aj&xxLYUH?Y=?53P_WIvr>*QSf?'
    'cgCr4U0d|K{Vm;`bl)5J`GCsb!Q|Iw3Gs~ID*t1AeYY=P`YE4FS;V#J=jVAk_ngW9SS)7G+3Anzb1t`-jC0f3b87N5&rI^^^mIHM'
    '7gD+BY_5>|QOM=enZjb0D$Hh!8%+tl|DB)bv5on<+upZ|h`_o&RNq=Pws`t!VaZ{}7{z4d6`4q0Gs?Cz%;FR@T9e3#KSxu#ca6pa'
    'b8WyZ3pOa-)Jroil4iP$N{aar?6qWN0L?V&6l{b_loQx17J)oM6(OUyx3%<S11ocS2%5O{RC6R90pti8d0nOno<?YT92G)DY|9=W'
    'u4PM@PX*d#Zl;hnS7xn|=3>H}S}rU`TSlY%gY<L2pi1+Bcan;q{MBwo#-#eF%+GXfCR$%LVl&rC)|ew|2VsQmJ)wf&2Ft8rK(s!C'
    'mfu-_Bf=roMO%x}maOGbh9uuhFwWVaw;x%5PqIxtUXHloIaZ^zkI-|_aM1jAn(cXDGeIPJda^$!t19>nM^L$qs`Xo*mw*9tJ08#<'
    '8*Z-fq#1o0pE<7lk1$}qx6(s{RBe7MZ)%|#>*{4X(b&sChVeaHGay{yC2K}SW~toxC&dgV3?BV9vmVXf*BtHq<rO)~rk{_j&aiJH'
    'Fg)fe8ibV6>@jiH%S)g5-}S2e(fuH=IDZAB6M0D9ppu_*Rr2fGzJD#wXbfo7m}2%<tGY9x62dc$DnU3;??=`l?d#!D?K`$SI&ZyV'
    'yA(zh)J#j>o4+gPe{k#KLCOn7$P8MQQH$jxH;wFHr%$>vTNrFPvkGmqQm8_BmeOEyD-6)nEJtN`2C+)_uJ=OO;7xlERuGJLxGDUZ'
    'lvXm=0V0^Zit4e!XkvJFkY)NaAQ);Z+7EQzWnHG%^tWP(^@6A*S8&yZy+T*nAsW*bRvU??leTF4^Y;&DPm(r3#%Tf#+u-J3?U~Jn'
    ')|GjMY`M^S2`eti<%w99X~<&Qd)!EZKFhEsX5@+wR$asLhDMbn$8d(Ft?oOI?P?g&-W0N^#MPj*SIa=hU%?ngUUP=`voLmTO!LTo'
    'ni2SDdkkIRMt=<3m|^)Q`L0<+FJSp2YeFM#`S)OZ18XUmCLzDc0;BoDI9Wc>e&y?hm5$^(BRJ@qsZ{UN-l%bF;Hu2?w`L(W(I@$w'
    '8-{@~cGj=%re1A2e=U21@^R8ErSd=1sec4Lfd*f4&h=TM`OS%pN93vIvj@0ovo%Qf`JDCXJqERWKTT)TPyO>NeO{9X&SRQhpLyMW'
    'l0~S#|6Rv(WK7D#l1eX$z_navMZMPBHCMgrYx<Ye*=+{E`bbrP)^Ju7OZ@6m^;XkS>97y3;Rv<9?>@xF#Y}`;J%~!2*hY09ra4vA'
    'LmUNF)N+<F=g3~I85Qte_3CBJ&w5#ZeSXr<TZkT8OC!58bo_6yNmRKCQttt``a8ZtjiaR}Fb<CTZJ-SIQt7MTz378ExysGrl>S%m'
    'IOV9Uyt_RQnw3@}A8D@Q(9J~DUO<JXoAsynls&_Y{b27#qoV)&=ce#`@ir=Uy61Ac<WC#4F9wwl+7m@J=8qrbA;@~^@x30*o>cD~'
    'VuUhl|C^)wv_4=8C!NOcAG^NX%!21iy#4awVwy+E8mcIOyM|--0+voByz19hli)qfzK6H2_dN90^s=8$zMglVspE5dU9Nq;_1@|o'
    'niH=$t(R7lfq(uUbawkeX}$k-q0i~>MM?Gm&1Fs_TSJwEsR`I0nB~oRpL4hw*0@hLq@aBy^A*i<aU{sn>j!mD&G4PH-(#Ayh2=zb'
    '*U!8i=U#C}d%vL00M=EH_d1Z~XI>~v9$h~)ER#qeM_gmZv?p6`J-y_CXq0#2W@-U*lxb`j+)vns*=wv_1%1=|wi#yV9DcE#hKi1R'
    'V>Ek=_i!57BeuEGFo)4aa*p~}M)JW!u6%U;W}ECC&Ft5VA^^DZV5AuR%ze>dEM8XWHU9>(tge{3n<cxElSUu4evi?xx&NW&A$V_l'
    'jzSDD_W1Pq<wi4f{&L)q^1c0sJGz%R`p=EJAlJf7@mluKe%K8Aq{I6k#-`N15t@!qGP5mxr`9~sp+8|GK`)S(JoU9LghpS}CzWy0'
    '_R&AuuEQ8f=cY|H$u(f&ZdsX+AR2$t`V_Jn4H+#Y!A@6B00neyeKFe-Pz3*jCbZ-mJ_UNYR#KVr6^-pzH{}m)|57oh9V{P{Gm6?a'
    'Z<I{K=hd{N{Lcy)Z@^sHBG3N34(yxWueKL3T^L{E5>))CP6)ai2<CgQ>>>G01yyqH^=NiJ&9s0tU#q#kj#S40`W>xnIgMu8(s-Qh'
    '2l83V(!6Zb_9oe-VskEExY1ztL)$>mQE0Lb-xC?RBak2PSsRvp7}yPNq)q%~Gne&HG+ISP(r8?CB)dgdE$^jyx2hoAMt*k$3Y>i7'
    'pi+sMP+#KjAGbe9-|GqmX}*jsibVR{sEetlVgJ;P#Kqn>G6rVProCbzQiRbhUVl7VC8K;Nj%TQ5q?(bt?UPT(K1#Jx;|?TKn@RPZ'
    '#)XXAV5F;QG+NS&Yh1^ScI1-^T2Y!xOJ&W{3o$_^M5JX5%uJtJM`9}qjm6E{yKjZhPH$<Qi?m`9EbhRrZ{)nP&j#evupMkOlhWL('
    '3|2jaFkrc&ktfDCC4Ei4nX*+mj)4a2bOzdgCL90DWC}F;rcyu!#0i<2>UIVF$PL?dwPwf`(muV?k2QlrYWPL4rp9%(2z;4XRxy&{'
    'gO7p}tGMJpI=x~!;d=5@s^RNDdvEPuy<SWusOoGq$mIQ5x?tpp?hKOH+)#7|;v>O3BFh0A+LB*fQRpH-e3D%kAjV)1{OZL0-a<Y&'
    'za`m%3S-SS^Cq20ob2*@Ee@sjhvoq2^TiN)B7<%W(;a-dVYUWjDV^Pu-bXPA4%rKgnrAkS+O@IPopIWqCUynn8nUR2!09owa8jeV'
    ';9k{lIuBcBCm2*CV{)I_>$ki4?jVh>M;}ROTOWQe&1(f+f<_6E{aI#(jJwFi(#jWK8L`zME=A{_D`zbE%xocvnIVhWjgfsDRNEI)'
    '^qc+gBB(y={QZxv=nl!t2eJ(zc~IuPdN<25+ydEgxHWc0bTAuqQl>F!4b^`?fWB7tkN^GXwfw)=m+$6l_wZmw#n@QN4vf)VFGpJU'
    '2i9r5Z#+28``M`^gm^6aAA9od8jP^VJH^T1b_VO-e#NsM+;_<8kzYJ`*)>bKQ?qlw(qM2onW_!mUpLQ>MmVq1lg$C=7_v){My~8U'
    'R9}bb)@L*GKvvMO`KbFoJ+_aGEa3*c5B?^I<$L+`gwEV3<6k*O;f{a*;Qc(<+T+vRcceK=uVC9CFG6FE+Kna6s?RpU1AFnvsBcux'
    'jKR*4K0MJ_jv8G(xIgb2P4+z_nGR$+`M;;x&HbpGw<7*5u}D-%Jo-Cyn?nrd!MXhnG<##yhU{IBI!lja#HR7N^q8FsXs>Ovz-W3f'
    'l4QEv4Qxbu;#Y@bm4aw|O+UCl?vJ1CPw9NHBRldpqq5$?BA_~+T<@P9Sv%K8?7i30qmRer*aLckWd^DOMu-W#?*22~6Siw^>YjUY'
    'QTeBV?RT1Fgf-7pY71+_-Fv96n}M#qS+!R-NEwZ8Lmc7$KDb$3V970A8QWVY*;MhiUl?UewqNCZ8eLYF-B}ctZZv`iyNlndwNuC1'
    '=i4dK#?lobT|LjK^PfrPn4Z2RRfN2RVy02_kF{o5k};_`)RJ|L_6@$tcPAgO8^>sB<j-hxPERw-xND$aHq)&CJ-n=}>k$Xa|3POu'
    '<?rhlQxLmmU+hNiN#rb$k6%FO)l0SXtTH_Qw5ndF*OaH&H@`-m>i%91QGYJ-3e01cz3P1D=KnZf3w9~8HIbLI{|@CEm4Dqv19o&-'
    'TUh%URRh7fcdJvtIJ1qgd?{TMdIn-?4!cbpl3R2@1kD@DHQMv9V)5mI#KD=FO~>a$W7Vv&GzU6ns@9LkZn{FLaa)}y$=1&47@&?t'
    'gyMYnVuN-Z5W1A(fGT!xb>#ckF+X$#&<th9o-|_;RHal}MV^0&Wu88=T>)D{&k<03uMfm>O0`u4zfytx&HHHFE^(POblY*(PboY{'
    'QFW_8j=AfwY6s_|@JD<fL9{33#T%V8?WaPvfzF<gpVDP--{1<l!U4>zPV9%@Tjyo-`)RrWJj)-_^UN-<Dnj-5T(LKKAECMemADIF'
    'Wrobc(p$_b&pR1sxC=`>syr5l^WJorX=x8!kr!6^U{y)j)m2!Khh~mU%+}=U^T%<fy`Oq36>n_^9Z>0vjk!}q;kW5pDP#VszQLA&'
    '`~+&e_yv1ZAy$EU&Iqo6S>paoDjXZWN>^LVRT;6R9dhJAxq<me{ni`N-WzGV_ENlZ%wyX|1q97&@i6S;+=4x=cA25O**oKjfDIy9'
    'gbD^Ah|3w|V`^E0HQEL&Z!cRN+pk@6Zd^;xjfriE%_j_mu(MLe7Q9s%0Y<e+w#GKr{1j8Um1*r@mk+>n!CeJ&V9ttVxz!!IxS|BI'
    'o%J=X+s413BRJ<#O100=bg%P~>MgpdRZ%c2u`Cqca8tgHdff2=avOS%=6AHGJ^9U*L8Yblu`YkMdxg)=+Z&%3Iva6pRxBHI<pj%i'
    '(l@m3nem_oW?9a4RsD9kn{Joe<-7Nzwaxp9_gSyX-EzA)NVRH%)VcV%?%ujrAlHC5F>&HJ7O&Z#DR&~BEp*O;)-Es1m+ebkWXbn1'
    'J6q#CbER(PoWZ$|t*8UO&DY&9V%O@u(`#3I-P)q-_kIpi{#(L3(0R)*hPqny;ro@ly|-SgTmJCkEB^L>hTi>qb=HMa!nh1;-+*K_'
    '>%{>71}t5+ZeidW+g@sTVLA9mF&#$rb#Px)0yB%8U~8f*W#RQ5WFVv1z7pFfo|)6Kce&c~d-UErPD?9|Gdu(pOtIadU2KDjb2qkJ'
    'Z3P={8e!<w*K9_I*`T!xRoXpjUj__`V2F|`-s1#}n3V$Q=m1~FIkIwrZA!Kil&u}H|0_U2lMdnTLIEx`G(I&i?MZc`uNQ`w;iiY~'
    '+`gM%X6z>CxD9&Vm0O31yoh5&VO$93>C@zoD7?e!QuPm~#;3n(^hdM#_2aZ)ypGa^<)h@3%PEP;%KHCZMMh<4qpg3?I{1@HyAbNG'
    '2fvH-(+Ie&iNUjJ27Wa!Qbm#`8~MXiT~C6!+_nWHB^}wk!QWSxL6_5cEBHE>Ah?pHFpE}N(0$(uQzo5M1pk$q$8>GcdI}5_EPKHi'
    'fo{xO#W>JO?+|07GakzXX#L(@Tg~(pe6QIJ^!I;TF=K3+34CgoVO3+z9NS0qpo>?SsQo4T=HSV_4Bo**cg;pW?N3P$Ccks{d$jEx'
    'CJHYB{8az?a{SqUJC6MHkJf9kz!<6E-TA(94r(*i<$-esiFuIwU0JMqCR7FKbKW~xI8S<4RCSb(_W52-gLOIB^W&c3+HCOGl{jiH'
    'E9VuuCyb?<Za><P-NUx0yhkIe_gm4}ps~yp7hsnK6JT(?6<{t=!B>!dVc`nEdN`x^nt?TUz#V=sqYQVE?cn_<1G3lSDp4-d9o1ot'
    'dWSsknsbi#m}ZNbK^V9qAGu69Z(vg{0D}trCCNt8x!dM<bk8@J(#i7-W_rQny!XC`1CAxEhMThwhV7|z%EX@f2lk1@Sp0<!f8+ir'
    'kKFMHtZo(HWDn72In~MXE*kHg)D21It9xYpa7SZtMdyL-m+s*;TwU?-UV4PJi`hm4xhi;PC0p#uT^`?G?#-KV+0ed~_XkFeb}lmj'
    '2`dQ8TzSVM{08Lr*}m=+0(m8K==~jIj+!&bkW3nJ7wC*5J$p;GyO{^Kqn3Q`=w;-A{zk`0-3RdNUt@HxQft=elkQRMeDZ#28B3=q'
    'dINg*J&9F@F;AScQE`!Pu68aL7`I#x{AT_e*s-dY^YAa%HI(vc^7GfN5?BjYK3BYzs^5q!g`Q*W!}Fg}x*+&{nJ0`v@EeXT*vrvx'
    '(m_`Z{daGH`;VAi!Ne&J+-(6}oj6Wb0Q=*W<;aG7=D}SojJ7ocHVNnX|KYpXdMy&a5!)^D`6>SQ#$PHIxK0S{+oMWXb)>Y$>>on0'
    'NB3M0`y=k2`>SKyAyM{mr6*S-X1Y;!ru;U9H#B33XSVu_u?2ea_HU%4Qk3CTa;z`s=GSuBz&V6$l^UW6azk8Qwo&tzj8RlM6Z^Mz'
    '9=|q=iT{V^fyVF=wR1x6rDGd|%o&w}Dfmq$7ZhiYRcyaX);;)}ak1x+tckBO4UgkijMa};u}X)%AO=SJM0ccv%+t8?1;+@bYwB|l'
    'J51}(?{+B*&YReriapJ<;*3jmFS03m1|t}}&xgW{vd<dbFCqWT`5Suw^)1r*P0j=R5X$f9KHbt6ils`<sbw=;HBchMRTmWUDM+q?'
    'QM0(FJ<mB}C*F8>@40{D-pvG=q}kofylQN}r_X?OUoaZ$x`0wm<8L*_(&U*snO=UlDXeJSYElzeOVj613G&6n7u5XhgWtecx+!bU'
    '&8w0Dl0!wegxzPlrF7>hq)SiBFxJe*y(t@HpU9SWW8MswTjtH^6cxYW916z~I=H{!wjqy9on^vvoW0{RqUjohJ@SB)_jS_zGKP|D'
    'Kb*@IWEb!AzmE+i=t0ELi&yb6wSJXn#KuKB%wEViJ~!v;+|!b2YP{CDbk5qPSfqO&>E26|n^RpqfCtgGAg%iW`H>mDAN;gA@LY@)'
    '11mwns>8}3=5ALJVJi{#0AYbygITt>Hf*(nTE5L|8<Pv)PGO6$$AfAi8skUD%^v5{e{}^Pm=xD`u#I=we{hes#+Gnhsm0VJ_FXi$'
    'sw&Id>B-<_r}s}I$jfq#2ips;DKM*EQTIB?FiS>(F$<m8%JsW3x&K4VQz`PzZq3bikjq_Z8#q*-;S0-CoUP72C3H$YJt04FvN<3>'
    'CweAb_%pr=&cv;5FJ6Rc!-{pjH=VhTnN!ApBUb6gJcF7D=WLidOW=!gy0#WLo2MW*4&BK1AML}L{N2eH>A%y`0R!FMNtS!7HOa*<'
    ')cCNS@ReQ+GVMRZbYWp~dz`=PT^gJ68uG>5qqIamPtPmYWpTHGo?_;*{F2an>G9Frw-L*}jIupu5v;?{?VJ4LQQH>g-hE%6sm*Xe'
    '=lwNxdT^Wu+u0ZxY^QZ!!QVHSMRBx3zU<d$Gt+#1d0@;|&ckD7UDRC{tQz+3?z-3d==wj~Z@rElFMrPrUV1I^@{AsjJz(Uu^0jI`'
    'ugr|ipS35=&;3kw7Q}PE10Uk>#GM65r}r;3uaL7!FUhm>X58u>Bj+i=J=D?@FDm=gee@nU#IQ{pA1?Y`#8xb*`$h8GG1&4rtgilj'
    '+;_3q@sVOst(I25x+$>-Xb(6sP?nDlcHXX+*LH~D@Rcri=TKqbMqcf;)3NjZ9783&(K>Ow9ati-_(Rp5aV(SViO=+vWCa+y*Z3};'
    'P2=SPxq!IMAT9nqxE4634A#~@cSKv5*s6)mwDO2oPrA^@Tr0V!bq4OmX5z>^KV>Z@j>04}S&YZ|r|e>}NTr`=i`+c7NT&+9+~R35'
    'nLcG_+0>84I5*9Wf6UWQKc?A2CiDC}pH1@P{4|}&#IgT9pQZor|NUQY>mC31e`5(b%C&O4lsdC;$@G|p4J}Ja7+kq9JZRmB<haMq'
    'QGcY`s;wl5k6;oPNR`w040MTeMNt~O^pCvt#@XlTe43tQr{no_I?p{%W|{GibZVZN=QBU%^I1NV$~`|nFY<KR^Yhb>@i;T3|C^7W'
    'C;7s3oVxSIo84^gA7bA(lSa|xLE6Th^V0s+M=Q7G=eBq3l4F6^Y~wx@f}&}8*KHPc`?owP(!zm_*K)Db?tUDbo#Kg<>K~AGfPh4T'
    'Y~}3)1Q(^^XE&7+LXr*y;(3quH3*!59+4CvgWuT5>(>rKj)FGDH7=0XMeyCPTCI_y@%L-1#&TaB3(ewQTDKWmcOE}ISK2VXFMot6'
    'z)dRxp_=2sGq+Sy!Ug}0_MKdGG#pgxbdXj8pnKMi78^=KmvY{a1(1*v%1ji}z$p-bFoSK3!&}mOY4}~jPT|9*iA)Ujq4gOX0M_4y'
    'YiT3FOQw5da8*EL(#2;l_C3ky7!>p3sN_$G!F9U%x307T^4JK;Fs&d{YjL4www7i9!UpuyvjqvKqxw4yI%+o7N!bsXTq7XrV4z_i'
    'iSt#?6jKB=J)l4J=kG7OMqlXsMwv3&>gJ}UCE6bzs-<)ehFNgG!e)lTI_G{n-Kv`JH7~(QSblR+K&4E=r&(xxz8$cKNg%I5fS`?r'
    'C<t%2Y+Q;@jV;=Iu28^t{ng=?jK4>HQ0USA42-jSY129&SW$fw3R;_7;-gdCseOqyj1qjpo~WGDNN%Xsx<^(b<e0)a=R#O|<}h31'
    ')+pl*+BSb2@fjJ?`{7nO@f8l<ehV3nMQvIxEV$^6{xz*(D*!@#9CUkY)%JH8Y6H9sf=TkXZgH&to+7XmZi5UmmJoGZCq>3cS*Y*0'
    '_~So%?t1yF^m6`pE$C%U)cZ@&iG#d(RX`d_?z=6FZWOQ=f1^nMS6}8eCIA_{?<W}|Thme~=31wnQ6V%pF@ZB{u0GQSz=`*YF=SNx'
    '-#mZ+tFPL+`Uzus2iWtYAnSZeCV`N7;yDP~seA<OlsYGKP4N9PA-Ma%9LCJUU(Hj@_o2OggYbfMhiWZ0-5_yTIHHI^6~ry@eO=})'
    'ZjLlfC)0_VR<fmlQXRn&(hnr3xZMmK8?-kS>eKgTTu@WyQ`2duk7AH<fTsqBQWNOxnjrSVxU=O8IVzWG>3La~`-8fa_WAh=k{vQo'
    '$tav%x!s9;R(Bj(b_hxK44OODen!&)7El-zOQ-9+e`_Mt{wXb|H#3lwRNVb&s0x$Yori;|yax@*LZGAKbkb7-sl?V$I?_GnOion0'
    '$bE7*s3FrU$m2QvrguR*d%2I03<c-C>b_$V$R41W%XqNdRsAj}$pDxg#mL~0Y)lxNtW|YWb?!wv@VhDVwpA^Y5HNkJdWNj!J4^<F'
    '&tvwWHQrecb7i-CYlP%ZOt8o!dyt&anl~>+0W6|VUJ4u-t@x`^8tqL}UaSs~)_RK4@{Bf>CxA)o^e!zXp~&TbmhR76c)wP;P^g?&'
    '$vNypB<Mgn&bD0R^0I4kFtR2si8|}}y(x3N27#WmXCPmKY*c{SVw~1sPi0&GW?t=exsI@x!)NT?el&Zh77NxGZv55s0vnO3m1!)k'
    ')f^xKMaMk4EYCkXBojIz%I1DMHRd7;=lLMN*fqU}=F24K+(Kz<&N2+_)zA7J(yce&UBB0Gv-A@0pJgH$XAK&rFrXb>6QvI|Ei6Do'
    'a}|(=Tn2sZBug^Y(N*hcD~k>9!5<)$QLP-%e&)|KT_C^UXi=vI#4|K5n;gp385fWu^p0pNzla&{3`z6%qqIT5x^DO6`xUN8GLF&4'
    'RgqF9lk&LlZMR5>(UH0>5hr9-u;>Lz7WhlE_qE-A-EP^Wif=wti?^iU65H`=E>w%lD0x<Re(bjQP74$vl<-%RvT85VF>O$E8$W)='
    'ug|v-d6c461$g{Y+YAA211Q?s2X)oDT+z83dum)-yX(Y&H}#z@E8lw<7YC?7nleG_k7XQjf>5dQ8NNjK<E?Qd%(0?ab^H+3W=;7Z'
    'Xt$=@jkv@hr-o3fXULvQOVBd3e{A~K4O-i~Nq+|LSvKjvwg<$IB;R0moMilU{e8Lops~@p9n1k>009zw*NsnSzNx?KnePCy*zUYR'
    'oPOam1(MJ7pK<?#eAMDg^}RSDIn7CFvLCED(BJjUcaR+bQN+mnZ@qqKvpgohxcc_OW9embNc{bVeFt(OYwUY-O<!Gu=WS>${WzU4'
    'T7e`G_Pgjj6dyVF!x*3N*(AE(XuexJ1{=`W+_gR}=SZp|u<bo$cO<`Sc4@yyF8)2rhiPTCV$!`JE`hmKdQ5<vBhyx1{6-FRI&lxn'
    'UWy^Z;<L?Qm-A^{c_SU??C;-9&Q&ts@BhubP0)fw{XTRir64CHXZYN_r@}T$+<QjP%2yoNZ1pE*9<OMjNP0}$PBDqPuC}MpPJCyd'
    'v8i4|wcpI=nW4S5*ZBLYByHK1Ydp@<PEla@Ku>>|WT)y}$U5MfI=4;k#<dtl`$pdT>c0<ae0Cctes2LsvJbbLT;ki<==Evn_0>L&'
    '=r<D+3}QFB=ur_b-)ghfZ)c=Mdl6uHChnR9aYiY|`Z`!7j(L(kMcp1t+LZ{Y&2fhIrJSHlY_sLw*V8t5&;m<?XjF1Mv1NEzmdC_f'
    'LeI)0UUp>A^J_I0Toih?(+=BeSG|sJHxt`tJ~W2d_M7{^h*O2`XAxOd^fQZ-;f4zV4z?dK2!X?G5<SymHKtXd6zRJADaLQPqA*MS'
    'M%raaTaEyfT2g?cem-A+NwP1FzXu)FidYIJGNui;vKwKeN-Ko`#B8-r__y<__G?i+JGs?{Wxq%pF^P9a_pP>D&|cj=uM5cs7#mPM'
    'JBV?HZJlwy_oYZBCq^c1Se|%;-hWX(SA4YaBip-tVz5DJ6|wtVKWF4KVKWHJl#WGQ8iem7CdTXT^gUtg^fTJGf?p*uc9$SV`$;)h'
    '-rLW4i}Abt*-qI!p*YupeX~Jgdoc0u6YiN$yytdJ_dG4_aRokJZtvK%@5n`gWRcDxh}e4(AK=dVGb!T-Knr8e5hCB=qo9`kwr~!~'
    'lE<qN{Hu*7!bee14S-Oe+d;+4XPsZr^B=VT(|$3Mz)~Duz<R49^GquOW{r#6>U-E{{6%C;pclpdAblOgf#3FjA#?RR#J0Bot2SP0'
    'J;<L=!?qZ5yDZffxO`M?=g&GH7%OKZ@*=}In4qnsnG=7~1m?~18<8`e0oW193fOe|{SGSUoU(viB(qw-2l||SrG@0IbJ8}6X=mm7'
    'nO0kCFP>n9&-S1tdcVWAWqiCfF0StWHW+_`ZV$C%yuYuIw*$aR_R}?Xuh2ENK1Y7&?sfhndjHm*UMBA0zu1QfBr!Ehw-$5#jQHOT'
    'A>j(?{-PpRko|0~bz)uVSxoDuh@GY1i(_uDw_5Wo&H4MAv-%f08{o*)oB`;ZZ`Z_~I{tZ$DcS@fgRe*{qIwbq_?y{b)KjfvV|3)4'
    'i7{7`pB~4?pBkl?r$IQ*Qc08CJTCNn$GlTm&bqNVv!~p+p4Jlpk%ByN-U;F!F)=1?pEd_UT`5EWC$>~dkzq6NyY8NkePRp<&*wIR'
    '!LzjuG%p{X0APb|)V5%Jp+#$jBG#m$$Kd^f7U=TKa52#g1j7fF*ADDhzre++Rx2R0&%*mz$;G(#rAl7QSYhAPg91GL%mku)rK3-d'
    '-FMPDe2@iLtG06DT$X;Vd;8xk_p_l~UVwqPPBNnuV-?gmEnVU2h|=z#adsvEz9267BJ1OSAudYx!rIn50J}5rub&5in_JQkGF$|-'
    'B^gEU04&PNntv1<7P3qj)GuGh7vyrwjL8XFuQv-!b{gk{W(o{AoS<OrE#Lgq1Y4B?iV{IOy&^fr#h{R<V=iJPc_xLBUo_`j)N0|4'
    'z5^m=o%=o0d(0Fmlk0Pu@5%+%pO$X(CYiz^(x%kB?}yXcOvc;320n|Cd(u`C1*hCnOkqSm-~N@{Lks`~iNGlt+l1d?x&+}5$!Ly+'
    '09cQLQ)w*-VwK*OaV4%?q4)5&<M%e(@G-s_<kKHon`>QKHR^SbX^STQ$FR?2+zWc&{V217t!fILV~T<p02;CpV(t;xoyz9iCzJ2S'
    'w?Yi=6{D+-UA;cUl7K0qHH?#dL#=Ce!98PrdlOrzzngOa+vCJ7>$dCNt!FvE@sfVCeoAh2pWF^npU-OWj1Yl-bJ;ayMO|y|gmh`v'
    '&y(CNe~*M1KRcG@HYjr5Po>=~7fma|qzvgd*ofJNBhRe&>sb4+^lYycoyia}+hf1u1`OeM`sDL3IY;=UkXO^o3ZPeWM(drIKdi&E'
    '%|JFlk9tKE@1RM}7st6y?!8H8rGWWV<ndZYuv`#OwZaN+oA~U?_&&i?E`>x~<{ICjk%O7n&^w@@h?^i~+s3yW10$w!Zrp?iq<8eM'
    'U@j$=A+fpdQGd2lc+^0izq>{0XcIlsMBwIZyc~o7mURJ%==7S1b#vnAMn@<)Y2xyvUujQSbA7U&Pj(jj2Q+q9ZaHf<$e1yTeBaJ?'
    'wCBjK$p^BRb%(#<m{IBF$Y;5q-?-zX`(*bkJvNLL0DHvCKngZ`@1b}j=DD=)YA#~#=iRwq!n-8g6NH}?Ax9fzc%Q0b;MvpAQ)@);'
    ';4~k=p5nPt#QxS9`Y36v!fb_HH}H_a=tx2TS@uegbz>N_5E{1`i<J+HjMa@pR?res)&g@<kJ~3D(XI1MneA@2BhWmkv=iK;tG}=P'
    '>+T@rFFiNsS1DhSFDKb&&L-slVq^Z^hxM~N*7GEKkM@k4sU-N!@=nh6=Dqr`9nuAN4m)Q3ytwZhiex-4Us(6z)}s|O=8xF<arbQ-'
    'wqqfXwJm$@W8-PE$50G&a^e{LdAa}$^@43V6d<ureIkD<h<i0GJBi1hIY?6ukiYf{M$Z503bB)8+eTw%uagWH;0QK-eQy5ris{Mb'
    'NV;|Q-N0Ow(&l+2CvhJi=K(QHjhiJI$-WsEqN&0}X)?l?YxkUM`E$=ESN@M7*R$UvBs->z>uVn*Z^m&5U>J<O3|T>IybuDc8QF~O'
    'Jr@B*?YO_S*OT#$rD(q0IVYF@6btggF@y=Q6oZr-A6D3ClHa=#hz6zkPk__$*0vw0^JUhY&U9?|!2i9eX}p$>-+uRyXQw%bA22D2'
    '9iim#DRf45;uq5Tn4B_V!}%`f234+5$C>Ni&MlUavFxm|?9^B`ATUIOQqr?s+<SxqHhP|eG5-uTcM8Sh={F`HIxf{_4gbT%l5+m7'
    '9Xu<2;CP0KDU_YLUr#Ubu|fN}EPD<1gYNZOg<MjxmeuTUa46b0h&0Iv5hOEyiQ@x`M1C-mW`w1c*)MVNwg?8~Z*X_Y-vK77q4M`m'
    'zCB&w{4RZ#h8`VPo|*gt*C*U-J!5hO=)2vr{`v+o3H)wv{hf~NA$uLthY-fDmZ+QT#%drDt*f@!g3V|xB;NzvMt5KDgw6oxy^*gD'
    '_BiLm6ULP|Ue)kzdQtZ~CBGMA8<CH>rev*=SL>*=@t#1|E$8bx^3*&?4ql({biz7p88>s$ziFp$ow>O4#Q53wZU~Ez@5Ynd*=IpD'
    'Jlo7JGa<^0+l%|8xY_(2_yXSl`$?Al2gKu0Fvu7fp0}j6sBkP2@9+;WO^mT*TO{{S{i~Yz&U5q5^c%WIqhn)E);Rl5*8Y7;-V2C{'
    'wbMh!43XUR44w)2qVL{I((kIWhu&*{U`x+R7=JJajN|aEed;CQp95UC6y2UvT$A9$mlz{<^DF`X&3c0|O72)<NjUA_Zg>1!#y45G'
    'tJ@7mmfn;xyX}jM_gN=3L)qUZfybGd1{m<3oH;aaRp-W^kgar!G>gw`C&0G@H}lJ`$=m+jy@p=oUTS@A=w@ec4}-m}_Q9O&1iEKv'
    '-|%y2{>|Qd;=RYX;P%Dn_(3({JhQ$^(iJ%rid*YSYnD6M__Bx3XABlhov-hE`axsf=w37)ZCm7$<)`4{cn{EZ-`vbm=kAjlRwU{8'
    'o4EY&a|0|rp8Y^GpdHrP)niSWlg>IkZpbCFH;cPrCpw?E_Txi)Os#2BZa{4MX(-q0r*s}Aig$j%PpX_Rq?^8*uP;)QQ}Iu~KD*z|'
    '(yds$lWVBQ#S@KBCw`lS6^i&B*BGB8<o7(}cR2n~vVV%E*{06oIvvzfb-``(-;fJ4Z}(5rQw>Gmhg@f<-s4+*kRC8Y`)GVWHdo1c'
    'ka{OM7CeD}*trppeUsP=n&WgUsL^a2tic59p|J&(0?03p<H26zyd)nP&1W7+$2`;7I!Ugfbr=s`q@m)Cm~}sMzUVzN=$N?mU&N8m'
    'XdK8*ex#PAt74w=e2b9Y<YZOzw4m8y^j)|HP34upo3C;Capw$4JXaH-T+pNoWSf%PMr>7$LpMla89-wyjw<CN>O7f@<DKkx7jrN8'
    'C`FP-a+S}}kbGD2dpRyVFRgg2<SU&=oz$83*#1V1!f%j9MM;vS;Vth+Y2?hYSi8<5CMU$#uy4n|gU*uiCgm?DJ^11NOd3Yy@@x;u'
    '_>O&$zCgcUUQUfK#vJqglkPS1-FyA~TnE10b~Hf^31eh={a(%-pW|`TIgF_Xvtk-%ET%?^?(ws;`^TNjsJ@Z9lhF83v&i}o@3qc9'
    'a-T5%OTEhxaaFeCDl)d9Hgc7z^ShS)#^-W>L)JTTp5$G|!hW5YC@F;Z8xDNPiNvM>T>HK8x4ITY=P}1<MB(MhXGqgKs%L<hWi#53'
    'F7agM@x=AeL&a<O{-HU%L98yev@|Q#b)UVfvY*M$1wTNzeg-wABnO$$TkYMBd^Yof&t`PiV$Ow`v&I%V2*yABP|b?5zrBIfTS`pI'
    '#F~=gPx9YR%~QBG4Fp}Pxd`(ol-48@ivEOT`Mgr~?h<BkT&%U4ZF*10w@(I)O+f>poguKI^IfO;nfK3s!dQd<Lj+b9HZt09hdCii'
    'E7`LhX}YHy`aq8|DJw{wGmyJWgM<922;V^*)&RJ%Q3=hroA6yRpCQbHYRDnE6I{#BH#ShZa2oepzb6*9O*ksJu~1ySq}2DL)&h0Q'
    'ur=h|@cx-H34c|Z3-u1cS@To-dQ8lH(nqZ21Tq|dD)y0(>!{zW&tvO*7*7@ced*=&ACQ5AwC8J_EvlTqu_OFxtPNr5BgUzY_VeWP'
    'dIZ_mq-5&T_YL-UQ}%a9G{CEuY8fV;QtuXjW}~{0&sycY5)4<)jKjir-)zjN;>v7?(;iv%v-+J-w^3VEJ@|2~XYMtx3u^xYEIK#e'
    'n6PZopWna*s2F!LzT@Rza8saJOzZcQZAT^<MeH3--!4_}W}{72n`rb}!PL!@ewe<8Fa-h5NY?emG`BixVyHpJsf*POuQb0ysGdDs'
    'Q>%!c_4hjW!X&PyRug`VA>R7+i5Q1&j-DzsKdZS?P>+Xv&rgy^7ij<>It3($AV%kAQLhK~pAb(2Pr^)^5=s5UJN&BiK^lUinPWj3'
    'ZM+xpd$qSMth6;hW7F)*oYC)5#%i1eu980ao&4Xh7edX>upd9u2U<t+kKdN#*By<s7UxT~WE`u1H^;~yyuR$UzU8^`3o<uR-};!e'
    'CN3$YwjI_MPgOdX$rLQAs_8T}pUt1r<4kJ)W0L(bU5s=2={)-*pL%-E7V=L&QnPU;{q!__9%sk%=@0t<!Z`C|Hdz!3+3`4rs%n4P'
    '|K5Ggr^o;6xZC&+M^&G(b$j4qXQd7EV=!5&@aQa$y20x7QmxN6%&nv_&sA^-k*!~?8=~Jq^EiEHJUz!xt6#Z7^O8H`8qy)B5jS$r'
    'e~tT+Z|PsqsAshK^_7A>oo;+BLHJznqj`FU<ltaLW0GcBqe}NU+4QnPiumHSE|6LNwYuDM1A%!d4cmb+Theg3wi(m>&q`_az0D1l'
    '{_(?_@zmt$N1-s!(|pfT^ZfI3HusdyPp7lz=lndA9shV9PiH?S&xJ)UyU5a-(3i7GHc$Vb$}gsh9PGEZxcu+<_t9I7r^k3Munp>1'
    'l;4H;ZFWR9MfrP};rd_QI0XL5K{deK!N+e5I2O2<xi2zj8hk>!7YG`)&#QD<^BdxG!nLjivTacVkw(l8cq8D-6laxSMKqCJ@O<Ql'
    'YFXOD>qe^f(JO!aAv+CurafwxrFpj@dtWz}`z|+p7@#5T3g=`$yfD|+pV`HXN$hwg!Y3JlGymTFqwDmh*TWLH#h_8%8@Ro)s%Ggj'
    '7P8nF-Y&#pgnY5I@tNpVH^yjvebl*rg!$9X+)P{ehyu<oLqb_Wy@|OVxuE@o<(|3coBpi9d12(+$OhU1`(b{!Q8*{YE15CAjV?M4'
    'WsPx1W89IB@~qF8+|~LUx?^{rb8K(^o@V{4^?Sx$jr!cwqHcZu4S#1Y_V)J_y2@|;>h)@`?OvhN?hfUAeHAyY%E$HR>qq|QYxUCX'
    '*ZiNaFS%x>w;sLr{8pyyH9vjtXQi1PZCYPHNw@u^GZt`&tya2OrPk$vpJ({izID?|)7Ua<6DzXR8Thuiu3KWHC)Lzg>$F5${9G6Q'
    'BQ!=+jYBz>O}puZ<M!OFOt6}42O<6$xz<0O#2&gc&UZ9u@i+6%iq@@=5=_txIOvPix{<^X|Hm4)te@e+dT-&}9EYDNkN!QO>8YJp'
    'X`qn{FsqsF5&p@D<n82reS~}-ll?Z#D9punc;<#WiU|8xha00w9Lh`1t*C}c<ntb9oU85o2hMk2)02TT`I3et8SxDU8MU|G5i5@S'
    'o-sDa1tvF~*Yc-VD0R#2uKgS9JF>ly+w*}jStuW%&@3gt3v@rtF9?N!hhC6AW4s5?Q@S8LWP{q#tc{AVB0rLxM<Tffl2?)8$iuH@'
    'bXLKQID21fzY6vjH$xd@ES}0wtH!9`miNh^SsnX&AYjhx`XtkMQtTnldCaqJ&6BLv!Ei=ta(MQI>78el@;<_G1%4{Vwz1rk-+rc<'
    '<Ejxf<}D02g+CMaANlWn_@1E{4$C_<@lrA$IUiGxFa?2meB2nkSd;2jH<qo<etP;$w7G7RY)!#v_^I#VpvZOvb8KB)-Vo9mtEsor'
    '?_qI2p6vQv*w26H{9L4tI~2bUni3rBnpsn?8DOrh`>zjSjJ)-{2x0YDag<okGPw9(PJ^D{bET)<njx!MGGm=9r(IpuE`|LodpvP<'
    'ev0^(u{2zpR^q$>V^;aSVPjj*L;lCUC&^6q&x4qJ0v1L2WQL0^sKe%Qn{gm!E4cODtWr3PU{jM!soVZR&uS*yD+uZSSK8N&1TbdO'
    '{oIshxFx-X+P}WWb2@t<Qs<)I<7XUa1eywER6UWr$M-ag#>5}H>KAg-FK1Q99K#*8f*moDn%^1iabGo<0gtBmYr~E-?hLM39~5tx'
    'X>?t8Yoxt7a=jVY;pKxpw`3coBzB0n=7%c>V%CDM-$<Py=N8@-0dpxYH6D7MHvR?J5PRS1<^sB&BTm-KK331!w*RPx8jzjf?JQK+'
    'O|RZT{?m;4o7SJ-Z+d|YrGLLt-p7TTdmI09l<}4QFFqagxNuYSw!kz^RW1G?D@{pRZ<h6amjPkBqpLZGtVs6}Q*2-B3D2@PPPH5)'
    '+pvxL8t4b$4D4n#i|Dv$&OWQ@mTKa|_S2nbY1xlv42Wr<$;2QV`3)KdlYW6*28LZ4K!&c77@^(7S=D-|#?XJrpCa3ER_mtQosV9-'
    '_L<6kOB}H3Hh=DzrWc6ya6DMm&4r%H&Gqseqby64CSZu%{mHi0(iumEV_U2*XdMwJOjyg8&>WE+o!uk;!q56C7zrL9trfq&;0kR!'
    'koTd!M%^DI?ChJtw$x44dH*Y%m1i2U8x9ra2VIsPd<F8Oz6Y7}N@_xS%!A15T@srS`Izb^_<mrT{N+z*Mv3{Ry|~b4r>>qK-c#J1'
    'asW=;6=D}UE*->Hx$eh$=DOVZNUdtUb#L+6?X^DEy-xR%=lx&x*1%@tY((OUVq-0%XXP*Mt=5p<XO*glIIwgaYJl8wMPdi@EVx2r'
    'n}b6~FQh(Xxzl`YQ^^^MO}?#dY2SJEQuQBtw%{72IXUl*Fo#;OhsqcFZ+@P<^J>8j?9d3k!VUd?m_5KYKK4rJ97uzXoHTurJ-?8B'
    'hP*%XPB3Y_U@?B&oVRUiAI+2Ee55!Yti}i%O6D!LS=E1j#vENzs+stNtXKC*{HE|dPf{DL{3+Ho`kIa8NPuOLJUAL3#-7ROo@Sez'
    '^a{x%#t1pNilr^j5FbfRkV`7v+lNIE{_jVKS8#ogGzVeX^-kxHY*ECt8yBnTIO>$h4@7*mvEl1IlLN|f+#ryZruoh7dz<Do=~}s)'
    '?lpV&$F0u)y|Z~P_PY7k&I9)w_1jz3m?Zgr8{L=?jTOs#ZbqFh=-)beV<-*Ca`2&prVb-%WO{r3bkmAI!JM<txX{19KkpoeQQW2v'
    '%zM`Op&X+lTSEQ*?z|cKA2jnMedtMyUhfm9+3%*e(M^T9A!`M`>Um-s4EGB3PR!X=V65Pv1+L_z?}H}y>s}>dKS(2Y=!gx??-O`8'
    'hgdVns%%plm74np=PP8h6y%&fe8!9{31h_M%-dXJ(KGeHv&~$hnF{&)KJ3---m`S*-ZV)I8iVRs=~Z#P?a*vw*kgNc-9*!Ldd`si'
    'e)8k54d~hT_G-X+w2yNm9q`0Aw#B^gB!;fpNQ`89xpS|KzK(5x!_6kF!gry^`Zc1xnt1;Va02J+&9UlhHm%L@-hDE-24k!h!h2uG'
    'M5Pg#X=>}wN`hCIp{cyyXF6WVO%BbTHagSz2;?W(4Q=%^rWdoG8{x=DEd1;{HF{G25WC(<IaIr8p>yu;jJKarF?hEYEHXEP44MgY'
    'ovPBCI(C1up55j~nWj!Kt97c91;P7CEWr7lzBZ4T*p>N@&|ryk5pA+no+Tz4)H3gr{kR|=;Ob&o8`#IT9Hr~P?N0VColmRIF%BDH'
    'VqcjWH*S_Xv17qm(~Qq~y}-6|WGQL}7s2mqv!pc@8y-3UO_;lxRw?hbzEIo5O$>M1rW1@pLFX6PhLQSk=I)4Tux8o)88k&Kc-&0z'
    'b;omTj~`8%+2{7fcGFF%#@v|e#Z!%>_saKB@8+-T#;)R8e;$+Vlkhc8{6&r7y*0si($H}g9>YP$xkGtsJtl5SJlt^J@Y+w?`Ge8S'
    'G^0YZWyX!5p_NZ|cMA=YQ}s&K8&q;ZoTPV1|MXL^i*?Ms9<nLbbI}Wc<hyFv%-r1;URpn=>M8!7;JMt)aGGUo%x>tZhS()DpL(o?'
    '&>oUFB&{84qEz#5%YO>n_Ren~_i0NwoB1`GNWy*!`w%hbBX*AkdJ@entN-uV-EsKt@E$GIJosDO5G%%Cmb1ZQ4s*{T--EptY0wQU'
    'hvG8``|v?5j$~OqinCMs;FH`#{6ex9duYt9IQaP9akx2s4orN>$d~ky#@bG3lq{S{Rpv~RJ%ku{0)FKi{c2R>bkm5I<CI*RSM_2z'
    'FpwLfYhh3JxE5FV4_{D|{$mlnUh_}r-z|T!ZJ*n@IkiaM<2vPLjI@qY|EJb7ujX{cIkiSGp1qzc<|80GpU?iQdriW#V8dU473gQM'
    'SIZMx*A?cXet9|ngf1!DGDG61vaidNVHQ}0!sVyxRY3aA$n(0Ek-Z~w6T$s}dwQ*&=~}WWmb-dl?+4W7wEj$`@wxe3OnnR1BG2;#'
    '{LIGpX`cWek{ZNw!KiuUv&QS8_afr$&BQ(#MowBbZ|^u{yvAxjRr)3@R~l-L=X|zbjGkj0T8F>aXN%AB5WXJxv18_i`vxSAkDF@q'
    'T=cKS8S|Z%s;TDd%c)r+IhBZ;&y%g5UXKSg=o!SpO>R+PAHAgd6387h?^_=nUG)TfWSrls`Fg)6+u~DIc%Z?Vu$Wf-uW{yVn!zgE'
    's)>2HvR=3#mF>cLsh<{pqo3g>wKIb$Q?V+^<*{5c*EUoPN1tVh_2{_0JV$hper5tLKG-WNH`H6GoR!iS?mcxbK=Z!AHmPn#-gtm|'
    'W0vy~jylPYnK}uV-?K8KwFPIr#u_H|6p;DqXE+`Ue`_-yEce*Q&96Ojgu1tYHD{)04v$mb%eQTL!I1K`z-8lXwHTWmj7PAKgG+V4'
    'aC0nc(*xpj7mV`_byq%m0evgJQk_53|Eh5se?-+UeHhH6o10a*YTCQ)ZB5q#nQLR`Dj0*l?mN(Dq*K7p6LSq}?8&Y|bLvzeht>FE'
    'o-KJ<!B|*h`>Xc`m-(G}+%?HQK<z*qb`6@3mX_zbaETuSoGACN3t~o$y=asDwTz!vuCdc|ds;SMt!J0g!kb%4>oGe#`K(t;DdzVN'
    'KR<RoRDIk?y+@Pz*1PWfRthP}VV_KYD%Be*J?ZBXdF)W9#eM!zhgac-pZwc?M)YfNkNnK^Dv|g+c=M#DtDi?>UGD3n^5~(xiM(rD'
    '%Y~h({j%39l<zj!<K(_lf;oo2VPT@`uWtv^o&VIox`xYRlqr+l{>B_V8s|A-etmjht`Y7AbuX11YHHF!-l@lR$Xt&B`CnQEF{m=>'
    'HXF<4!{!ZYvj$nV|6qe2Ft<+JZDV7@$)CT}{ONm(WOBjk=TN*b&m;Y|S<0P-7wf~S&oS}djEs%@FP>z-lYDV%aLoH0q*;1<1^vfd'
    '7o{cns5}p5-DU%_dHXHKf`j)OIGiSWGm-9UUeKe-`a7+3;afAxTTD|g4X~AsuIm9SJJ~z$Xvpn<No}#(Uy4V9&d_$$S*Gf})EyrB'
    'ViE8E0j>@@Q#4nKTOgFjW-K>ja$i{oD|t?H|H?k<o5r9d{;nAMT~U7b=EjDU?ii7MHmLyjp?b4qxc*i7<4ficV|?{ywwRZgZ@`Xk'
    '`(ztjVT<CKrZITvcZMSw@wKh=g5|xZIfxMxE=#RZ<9-cqOies<W%`5clH&&0!(<08=sb{)hFxdf-@e{{zQk=kG_qDQ9`?F$l-;h$'
    'kFNpdoDi^4^zYW!T=_gcS{t$@kZ&jdI>R<AxL*)MlU_cdxpc30#_T*}1i8WdG;L?j)xAQx;U><<k{?I1ndm&0QxEr9klq5Th1A^d'
    '!hHm+*yB-nsvLin{c&2mavFLOe1ynDsNA*2IVoG!^#5~kOLfOyEMFAoiz5?hE|1YTMflmmpGoh)z65?l=ZVK4@gik+f`1_37gIGP'
    '^j!EAe9me!jzKWjm+#kKo7P;`fcxI}GwS+E893rA$>~`L?;`aigXV6W0q&u92zrva_9V%q>x`~Z@%zCT{zhpP^e=lw?0L2yy|>vf'
    'WKJQ{HFfn_1DKmqZ7}cHzk^KW&pr8kNqW!C8B32n8JptC*-p2yy`oqKN&i5_XTrP|FTzt%s(r`yQBu6flWhx__-~T`YtiQir&r=n'
    '@RE@HpOHU=S~1+$=9<9w>buZ9SbYsY?fLKvZcGKet0V8qy{PF7Unj9W_{!f?+8<LdpPp8vZ$>Y>Ebv~i#xUH{XZAW&gyY~>$E?FX'
    'JeF8KiI^UgqpvsVx%^d?_-f@%{ad}!k1{%L>?zsf;E3$<UckKlM{^q3dwP9coMWH+O|0vhzZX47UH>O)`&LwK2luzA<*~;DU+YF~'
    'lVvwIHhJzRh<h|YqrdNG$TtA)T6j><+u}6uETf$0JXVR>g8$3*E0i5MvF!}z42Qjoev=;|9IN7T1n#A7xVhDM6%GwChfv+7a096x'
    'A<a(i#P=8M5BF(}!Kw!H2M#ixze0A(b;8IyD-JPh+}y+CO7_HS53!U9>>PQICC(o|7cub0SJ8<Za-VWf$@fs~8of)!4!`~E(DU5B'
    'UlNm4dq>C4=_Dk)Q~&xx?*Kbpda(7c+>1=}(d{Mf;H*8_7zchYw(ro7t9&54w#R?}e2Lxb;(PUu98Z{+8PAgy9^>G>>Zrf>LN=?a'
    '>7QPFhjY=vNh|#4^s)-q%&EQ<p*&wugH})+2CLz=seCWZkzv<BTXkYvhc822yR>RFyXXT#KC)X&3_j{#%sso@DgG4?T)XHEpnbWy'
    '#H-P-!1SV=AWyIKy8UjN$F6_f<w9|F@@Y<wK1;0&bJhPd_{(?4c{ec$={bS@c2RrhAD2@<d~VC(a~tqEh>y5yeZE}+?!bexx0cND'
    'W5o~h?2F;tdCDJG_;Fj8GS7u|Z>~$R?ma@xUpSD}-iVPY*e~SA(fJUp@1S>-8k3uIY-~8&ejlJty;4qb>_fO(V)o$DiFF|l61LsV'
    'eH_^-&vEAR^(Ei(grh>eOE9nCb?@x{X~myisavT8e44-d_;2`9<@JzzuD4g*-=6)EZbAL))TjpYdSW^BYasCvJo^{0z@>Fe?ZZ*('
    'KuW9Bus=OiEuCoB`!Y8$_b%WVg`M-yh5mMX0P4Q6+1S3CR?pqQ=4Q->=9IJca)>ABi~EKNccbq6`1}7ISrhxeyL-&WS<Fk1?@jx6'
    '7T1&>R|u~wxINXY;pTm{tpJ%n_EY<qp0lp3-)f!;^jJx-YdjUx@a&kz%B^qj9nOPL&46A{yH+7qmQ>DvaJFba32%<#B9mV6WY2oL'
    '%N;-BYqV*``4LYXdqb_u7wPKC5S&H22f5k%F}<i=KTo(!0{qu?|D^m)IbZKPRqFz5KKDrY=5t~9uDf}r)^;zm{l6H`TH_~XmGaiS'
    'v%NRDugc4@`MHnl<r?J6AvY9<s`HK#+dNE4E4uf~{~(VVoAa`sDRXYgfDF&SJqMaAQT2r(nNjBYI<Befr(rW4X9>OwYy;f?K(gd2'
    'wMm6dlQBX3oIj%r@7Jd>`pQVpF+LYfj#Ui7H@`vbPyEb8f6~W2N6a12+e+VUj#D^ejP%Ee@KZ>vP}lZr-}5G?!~5_o`Q#uj?#OR&'
    '@nz^5jy3E!4<y_sj=jTv9jV-Z2A$jd4o%_V`~%Dx&#fa<xt|@)7w16#VHt;baA-V3pyB-VWE|Hk)#lk?yhm|8$x0oZ)Y!Rp8vIYp'
    '@mTRJ*2Cl3)KbF^aAa|N+MdU@cXuAMbj_W4gdhCCJkov%YW#wFE$$nf!TGL#9<ZN+x;?|EuW~hCRn(6C;Qbc#QPer4>$pGN&7{9C'
    '{nqUNy`2B*zJ7ar*uT+d>-<b<^=FjkcNA`X{QXtt^;GkszgN$vGv~|oiM)ocOt7BaJ@Z^R-`n%jy+pp}vue$6f4cu^dc_8x!$yhg'
    'Sq**<>DAdgso1#m*V+uvuDoOUV9P3zEipRnFQ0P>J?9d6j`!bqj*7h?4nzA2++8wvr<nPC;Cb;et)%$fjegsZF~VIxjqs91au({n'
    '0{rLP)pKE;nv0pEyZ5y0FK517p4E6;Hs*Og>zaY!j{c=?%T1ZT7jf7<_Q!?iZd+v?GT->8I`_4Y=V?xi)xGcenyFu~`u-tKmJ_a*'
    '(t~5PIn!O6FgD&C;h5gO7}-DPcZ}$nCr1{u+~#)+%jDkto<7>{9+BA>?nfZHPv$<NAF7TnV!ahRcH~fR>k-bC-qTrRZvjsq=&e=U'
    '`wu4e`-^XYI`B(B<Ii+Hoc8f#tb3hA$J3kecwmF>gZy|Wc3l(SY4XTBVgDuQGujiP^JwgJR;|9w@z+oF^_Bd0%r&a#ugqaR&Zc&H'
    'YxPpmdn{Eho%ZOq#`@2h&p;nOO?_J*<}W-CiO+<52=vr^yMz8h{5;?V*wz+y9XY<ASl`om{qN|!?aq;RBDdhnXn)M92aodBF}Hy6'
    '83Nv&uf40|-dPr23{OlMdA2ii-V8Hw{T=iEa8NaV4*NY)d;B!{a^(Lv<Mq79^jB;iBq~RR8(Dar|NpM5ZrBgPKkeEo@)`7lwrd%?'
    'L}vp0d|GzQyx6#_=_fIG+>YY4Rk?B7=Stuo6dCz|u1waE(Aj}3n1t;2TRJOuPwvl4N=CxAj*a!IyjU;EcZ#0*en#2vv<AXGu5ERZ'
    '^+q-sY><1M!Auz$cT2DPv%lLzIcJY@-|v3z0r_%EW=YJ^-Is=^&h(cJdSlOM4brPR_mvJ}x1m_$K9ozBct~3JfK_KK6gzc$2Qls<'
    'qvX^f=;ai$w}ap8Z(|EqT#IL2@7nUtv+Wp5&_^fK?~wNv^C(1oc8;rGf#Y&Hs7)MJ_c_enh}XyFS%3pUpUns2{dT{iXl&kjM`x~C'
    'E|_zmeCXRTljXg*!cNC9OnfyVexvbTh+#<1FPMK9x1w~KT35#33`R;{I(mY06f?zF5Yidp@3!<_$6;rQx|6-|a?6?pIUSvAck!Fn'
    'J#|kncOGxYf%11{UB}3}*!gQ-{FxQUlYEUmCw?kU9_*y%N1d&!GjCRJGJCIB=P(?1evibPjh*Y@vsGTGZt>e%7#ru^L%9%<N0L)F'
    '`7G$_(Z<hV>{Y+8(0DYFSzK!rpHGS1r>Sq!!B4S#LIGw?#?dQCto~ExO^>4yjML$+VeAQV-0^$J^6z!OOzF{vSdxW3isNHoT&|=0'
    'USn&E4kOY(s7)Xll&(5C`beK6&H<22@lk_Nef_9MIou@P&-wd|#%3Ki)$LJX=~sn8x}fJw`o0a0Qh)NEUd%K50_wox_A~0oMp@R~'
    '^#txXos-kJedZKbdW`v^6()JleNYEA+ViK-*=w4<f6~`8lHbfhZgK8McrIq)IE>z78XFzw7u&s0P_rs~qczd@jPigS7c{S{QSfdt'
    '<2Li{yuUTymi%X*_U?Ic<c0UxZ%jW>mS3?s8}q)6&$4sRC@vIrKURO$pf@_+`!epgWUr+|bv9yqfEP-0BG5fl&q(k-IDIRM=DNlf'
    '@`r2Ka!ohqjQ(+#8QWK9pL<f!e9v#=t`F+FQ}Y%5f1ZK8<`}T*%Yc0tgR6Eqw}Z3j;wQCyj9@4Y*FN`f64@fQz2f>`>Ai3Ehg{oU'
    '46-j?UHV;sli%PR^%_Gbk5nx(ewWBouIqWidsN#<hO->sqffoI_wnDSWviqx%y?d>s^5WRCD}B|eud?eN&Z{)`BeYCvd+Acw+XS7'
    'fTKeFR_Q@!K9o&iI1n?vlxycS_nOOW=H@9ij&y&UPeIiaqn;^*QIY!DnD<Sq-WpOPrSr#%LyhbEfMHU9FFoaZ(f+I6==163{Y}r$'
    '*gPuV<1p;k0{y|f^e@sgf;s0C^MK+PWqSEW$;qeR-?xH2RnJ`qV@%pB@v(p-@*=>+E1lsyPkpAIfw~}F>nyzZMptAE#!YIvve>&M'
    'OE={!ogIZu7F@GFR~F|zV^iRJj!M>k)!h3EXL&oW8O~*^b5$;+Ne=JW-|T;wu?J(-?_-Va%k2BSEvLhB0ro%eH_W{RKDe~-IS7_o'
    'uh+A=*T8z0+i}C%o@~o+^lP{6yYTa+ZxHGWxQ}Qso_piCIghY~)Lcj|=A>)<@muv7W3=z`qQqeRQ42K5wn$(4zXPlX=OoRw+^6-m'
    'rhECE$*#Uz2f^GjJ&6@gfH@`|&3<gJFqnV3ax6G!4p-^THBmTGeGVAMIW1KcHwX5q!gg*MV;eqWumRZy0k1&loEf>(kor#U={&tG'
    'uXpmTY>(c2R+jnb*bW}O-jL<iJ_*LQw#NlN-7U$8)#N6&sc6lSwxd&m_4cZ$Y1IA}>b%e&PW8EJ{+n}Y*6_x@;=Tem_|uFmRs6=G'
    'aY!w4o%8|evcz*J@sm(ZYgY9sLd;D1h9%CM+v7yf8#vEfsp%GHqHqE4jIkNaxD{WCWuHi`laYNJS+n@uy}||VlH{6jemMRpo*C2Y'
    '$2<>lGsvt2o%P|}#UO3$x+HU7v7MvmIIzpL?8_pKrPd&>#wlDsW7jwZ*Cg(l0c@nc<OAL3RiA=7D6ETRi&{R4-fxI4==rwmr>yuJ'
    'Vo7)8-e0`G8{6VImC@Z<cm33wk-bm8PQ{7kJTfN8F!&aXAxFJ4*<3rzr;M#nbH)?8#?+M2x?s(v*YR77J%FCng@s%9^-zovF$Len'
    'aL2?7%`={F>SgqsM*KwjelKt2p=!IyHL|C1fA9mVxFcPYw)5)i;5!q8{*V|QJ=e~0#`lCWe9paq3)!j>mN|;zKUv187-#SB^b>p_'
    '30PMd$806JZ|mONmwOGaO@r4Sq`L{fPou}nUT__wwVH?RaPY$X90o_t{Zcia7nrZrAIaI%Zw%f!z39c-?SUR3-LYpLFR~%#h`E;w'
    '>v_Knto6bf&sW@f6@Yg+RbO-HZOOJ$=pFut<bN`c9N9jYBc8Kz0X-v-!vs%2A(+d&{rMsE8}xelgT6j==D^Es#?$~8|E7RmMZ!;z'
    'oM%Db6XtxT^UlAYpl1=;p%Hr}kY`~z@BB_=t+S75-D_k=<n~sKITyE2+vS4l3&pXbAHtizOZGQX#vkHZo<W4)13nqzh|f|BD={9?'
    'mz#WgQaO3`K`N&AqQ6Ct5w2b0dYG3K*X3MNXQ}u3xDyMoe9AYH`w#aGE6P4BsTinL|KCrez9(AW#WoPl0rSIjL{6c;VBDX5(^~C$'
    'yo__;zyF~*GPO_2uBSbAK2$v&>wMea=RSM{ze8)>)A7x<6W{z<@@MyW4DQ+bv{$ZEu0IL-aoq4_buF*$1FVMGB>O+WFw=9iY<O+I'
    '-j9ul?P$wCUAw0-F)XLzzQ=e|x(0}`@}-3O|4zbu-<Ef8gADfkd4b-(yl>J4l3VS?WZOGTUL!J&YrrPk^)5J<$P>u983=#*N%uqG'
    '_fDv%x4BMY@6|i*^?TD=1$}<J)!QJeY6{41<8hWWzG%nub!V<}33HW-pQ~uy-Y8p3OW#rSIPig!UrDSDxy~H?zKM-n&@~c4JP9_I'
    '#*U>6aXs4a)%TJtNW+H&c4MeyBlkh4arLj<XPt3OBklp~_LtT+qJx=;k$H+=D&akcXMR>H;E<_)y?nPi)xDC3T&s;*U(AP97v`Zx'
    'vg-L<m)Lqwz*_uG-MoVt5;^GlkTtCnXzsy3!ZO)Qihq!;jDB2P=Rew_KOgR=IFwXPs?u|0uaD4ED-t_a<52c@d4t?=Qp{M^d}_z2'
    'MHXwn0R4$8zQp=6(?tF)^k*Mk634m$pV-acYreD#<1`gdnW~j%PA`$!lM2^$UL20GfR{ixFohT49(P)LvhmNP2N(LDA=xbacxGJc'
    'TqknG#c{vI^#lpWxr;lp-}kCU2>tCtyj<oT+5eoePo`o&svaA@o{BrmyrD0v+DBFlK=@sl>&4hk&RUz_qzkHtvF6=<IXx0D*W7E>'
    'joNd6^X&czIp&y{#hZ$6nRz&k-~B7NZzkn}!qAX?`QBdX=OnL@S$pnPALZVS%(=Qw;#!6$Gx9z1afJ)GE>wO%f3ND?^WwkKwQl}9'
    '=70Qq?OVmqm3t<+hqkBnj>dEaHfr2CG{4#3$_JP{qvB8q%N*FS&S#la^t0?xe<tz_zNy5IY}s^V8`#+g=675JJnnOBU@^Mr-;Va`'
    '?>luyx&|;#HWdxe+^zi`^n+-vrr>I496|4D%Zo7P06f*EPSfJ9mb}_p?IW%^3-{8+wGs=Ep6?pB@Bj~woI_Iw`pz7|A``*CB7dVd'
    'isrBJj6D*~{b=9kcHZfB{z&bE?xT4jE5-m_&-okGlQ;i0$rkhV`>|idjUC<w3!^sq`LzP4LBaNeH2(~GPa^I$R2U@i(A?Y?As+zt'
    '!63tZr1oT!*fQl-T-%PT{7ue`&$2BG6u15D=T>GDod;r_t@4()^I9>v#rT*yY#ii-4m#E!*dmYTxLo^1$<~MRcL7d^WZZt7vHDDx'
    '$Tvu|xtK#>sX15`*O9z$LT_@J7w(JU&A87+`&zGPJ#aF-1PSMbWb<qRet%UfIO(Ut9C=On&6=wMHg(1FL%4_f*c0AZm3uWjW(hvV'
    'HSmAc94h|MF!$2USU|aO7Tm{?xe0*{1Qw1lxt3q0Z3)CP1uqw>!3dAdVCka1c^FGa-(|JVA0*f1VJu|Zm5;-Xa5w+Wn8&5NW6u4}'
    'nDuz3iFT=t>tikj_N#C<etK3;E?pr1>}a?%ZpiPb>>WJ%>^5_QGu{d|RmZ}_1Lq3tsl;wvd?<Q-r4a`_gHt*l2madJ4<4zdgj_2t'
    '{BG~?G>{rIQzzrBW71qFj$ygKUC%5z|H)Q(WnCXMfoJ!DIc2#UeV5JX!S~U7xi0lM-?QHFpK7VQY?V|0(R<n)x}%5RPh)<|;Qh_d'
    'z}JIbRz@Fv{Js7wi>;^Z9>}u^Fp!#Kq<W|BTE#8$s?R9S0NY&d`mL9X62~ic5_hG2zD+%VBhdL0)-Q`$Kc7b5RkgM}zOX&`U&|HW'
    '#hF++cBdbG^^Pqd_O~_PO4r`D37F^5<pUJ1d(ltmIe2qEgT2RVMEkhl&FO#Re))QH&$+n**oN={8AC{Ga<JE8kZB#juc+~3Q9Fe9'
    '{)60>Nqdy!<5zpuxbc1Kbw9ghdq`}ol^XVE0asmchJ>?jgB};R>rQpOnu?=3eYjNKG-)p&uCN_BI4av`eAYd)SEG#aBkf$QwVz4H'
    'C>w;v4V`{>KkIQ1ff0E3Q_8Ow9rBs5c51#7ZN`iJUfPZ{F#?kh8dw~-TEERhoH~%nH}zaEW#^I3&9CJhjF^_2@WES**==6`oA0T8'
    '`;&<USn*F<ll)=gA@_Vr<kX74{-$s8U&XRJy?23A7kz2wVC2;#7dJ>R2HB&$KmI!-`0;;>Ww-s=0I!X>L3|v>ULzBmv9S|3_kqH4'
    'NX&0{W9_Y+r{!NT-oJZrYZF$=Utqq{eF)37Q$C4cc{_HURf}=;@Qv$_j9KANZj4#mo(H>T=<oLN4Xnt2M?RgKrDR@@3C%Ne0h+q='
    'rLH?PIUL7s;`n!7$4qvyoO*`eEq|R3YN^CnMqpd5X}>LaET3*(&x*Bv(HcT#+HtaP@?(xp?wf3)>Bf;&spjk2;k%P}PK@z<*|-kD'
    'ZTR1Hm&gAR9`!G>c}^VPEj=sj$H(r$_u>9B_1CiBV40OTRuhi^#~*BgadKSU^kE%l&ikqKNzu0Xmy2ZyWaiIO@;oUX`XCl>`q}b0'
    'Zp0HzeEOSg7e2RxOyM%_&jj0>?VUyz22Jk;wO4`fP;tfP@|X8=QaJ(e=p@Fg>+-wD<9do8-Q=n6VhD_$&rX?-qnDj@<lmVW;pC{_'
    '%jpBNiThYKl2r?>W4&_Du#V*WZgm`0VTB&B^|4Oi>0uvyZSx#TO>y(C-KhGdAA)}BPQA)M)-yu2D!V1`L&l*y*WG>Qq`z9BhGVwD'
    'zl>SpzU$%om%7wUaPRiG+L*iZ^RD)xnV-U8^sX>b%$d1UV?nR8Rc4H}*tX8oEqbxy3?jF*zW+YFXJYuK6!-Or&frh-w?>26F@`6D'
    '*1mR~1=nQa_%>9}`TgVZPY17UdIfM!gXH!s`yxF193PdjVZQ5Jf1&sNdjA)G4)Wyt3Cj=W)=aYFAE=LTazQ2^^H5yX!v5HJb?F7q'
    '`H7$>h^m$0`Y|8!4_u(NMB74RfMesnuo-PEw30i2cQ5gCLs(*!U%#h=bv*xU>g#Uu@yEoi<LmPh@oQF1n6Amwb-t{dJW~^SV@|bS'
    'B|V>fl`AcW^8<(K{amnHXDgWC8#Olu#~V}oEA^W{y;G>Ki0l)!b~p56bWLpB^1of5xO+UjMh?FD@7F0(Gh&TJVd@>+xxsbCpJ^)>'
    '`)_gQvPSOu+_qQZ{DBY--SP+S?l&9r?bgjc)F0*V*85hS?ceT~hj5DVb-6(u?xuVhl1)W(M7E>m{9ruzA;P(yw3at&coXy+d_d;U'
    'NWu-ke;bzzVv`2@DdB!+($_Po>woRKoVG!XD=qO??lHYr97fC5%PqW&sWZ1?tb1o{@iP7tu8HU0FR+%PzZR-~{>ONm@&@rdF*?Sv'
    'kNA|5uVbG&`nmG8`8mrQ{>p5nu-_a9<+?NUzT*B?s8J^W2e#n_pGD&0=qH8RA*>hoEwlCR1J4Y2{7A-vH<9~HD|{btjqLln_16wh'
    'dZIo?%#3;7{I8i>w_km&d&19ZEi`ZcufFkH!{gz&Mr7<XZ<2@oC}=y8_P|zpT5BDIJaCccmoe+_&B8pJdc^nnp2ftfANGCR9^%UG'
    'k{J8VIC+Nb)r-MiqbB0daNF{y+Y!me!&9rALSESZEcNqFj)Zeemzq5Xz`IKAGIK|0to%~vlm!1%!L_Z~z5Gi!FYxOx@&ZbB{6YVo'
    'L54AjlluD*@90k|y(9KI<eTuDI9Pu4hs(hKz`nQR=L46wi`Fl7-|wgtvcMn>#Xt2GA1!=r_<s2B4E(10do5%6HP&|r?nhT=PAZ&L'
    'w%fyF;hsrke{XNb36tw1%<u2yof7n!ohwmu9;y=#_QKG`5t}ud&8&D*rd4{tcMR%|;1^%C-6Z$Bo3Bc+9sCvY;%Yuz-zCViX6o_t'
    'FR^kR3;(*~3x@Fcx`xA<&unWy%H*&2)@4#T?Pi`Gw;>-_;c*nl<^Rwb$OLg5h27~LnVX37zOSc3wUo~2-YkgI$Qt!btqydT-YfU`'
    'B13T~#mUrj=lJVpPEGM93_~%ff;Xi#rhBc`yFKH*e?`7qYaIQ<edo;FL0)o=$$I(gOX<(|p~h$&GzQ)2hiUfmU2bWqb$;A$kLYxk'
    'x39P7F3=Tiom&jc_ZYp|yv?cC<C-<o`;q%Ah~2||Bk>%L-B_O?Z+T0nqu;%<yR2s@tgnR^iR9D77v#FI!C&N;fBjW{nPYGKzRW>`'
    'e)lAELO6iidC4vFwmABp<RQn?Zs&Do+|QzaS+PEHZ6?NTxb<nIM_QiN6Ru5X*G<saZ(|WRCz*E@f17T&Z_*d{u=O|&cbR!6?_htY'
    '<8jcl@L8oVPU!ig%=xyh!fR8wDE$7Lj#-fntZOn7ds}GRpXU5#j#0@l)uXD)HJAFi33Dx6xdtl*exMJ0?${F+M;dg!)^(d9b6QkG'
    'oGkl2`5)>#=_fTQ-L~Uqr01r<BPm-rrq_vE`|H$ZeK<8rQrl3lu8HTM`}v42j*oLn?V|LT2<n|KN%c%OWo8z0G%No<rCnKb+DH)o'
    'FMi(LLXufWTeS}Xo6{yS7;(IT1m+MnWiVG&{`>aVJu@01;W*icR7gN`w0e5_{MvuX?cpTv!s3-B$ArF>6WhY3-N*RL(T>k1YIR=P'
    'N9lJZw$Ry`NY(`3H)IxijL)@QrFAv*iu^gRd?vSn<m7_p)cyk2EtNg;DPNqHnewb)b^la1^IFlb<t1eA{Ihw_*UGu;cD?aX<BQ2%'
    'Ah_JO*Z!yPVDI5)cW_qk^5|{^2ByMLPOs4+UNySUiDO+^KKZG=bpN8_9UZejr3X0)hVDFF=VsnBaON{}9t>?W_HNGlF4s(Pja>5='
    'brD-9IHQ;Nfu#T6YoTxa7Ku)fYkObxD>-pgBmKmCNcvu=K5Pn0F4Z$=RIQwJt@Sk3=N++)BI=x8fzeEN1+W5l5n{&2wC$bhJ;lEb'
    'fGzRLxM>{Em$UWF^e_Xa=;4HZV;GNfxvIe5bm+_qCK~cD$NdueNBY+1wJk3Z^C5f25v&c=#XEcSQ*4U7l(A|L*<4(M{U!comf@-R'
    'x$>{WPJcSX&SPBDuk%NDc>B~tKGJ?(ztrnd*Hf1pE%dA&m+NO(p27ZJ_1hDlLu(TXrpUX>QJLSXIboOGtNbPC-pcl&8~OG8E;&WL'
    'A>$!RoGb@3rju8{QzF_`-p4Du=c%kk<(W9cmBzWLzo#*%(BHLmGjI<q*X#4*RMli4&jkHi51fzJFJv+QQusHei&$IGjnL0C7lY@l'
    '_i=8nkkDp^`zZUq>3NQ^sGKvE*P`gB{pbom0JT!}c{9k#U$xJSjTbpDs+a`yn$2AC%{%rVxwOBsq0xbR*e;zN>J;v+n2W|s;a<b&'
    'F^}4VnyOvo-pI)Pv!0CwYnuBkvrqJHJx$}SX6wx=+l%-;d^cyl|B~0I`YbNeoqvk<zeZ0BCuYgKXZFpQmP9ksUr3Jb#ztOReE1u5'
    '!X8yU_i^mCcc`}!yc!4gS57}<E#D>g3A)&4cvsiJex@Gg|L3t98OidWpGD59;O*)<m`x(Tiij6^w6=s^rvBx(`1aB~3jekK;cw_2'
    '(ED%2kXe$0nUalS)19yLVm$_W6)IYaokTM95w+}!My+wOKdysh`7O4$+1rIaISC(IK8W|T{5}0H)*qb%`*|HlQTQJz*^-Gt3;!Q8'
    '{J+wEppV`W$t5GZEq&1Sw_)`F9CUr})8B{Lc+U8yeE;KKBi_o>IrMn!UrjL2f~CTbra4%5@a<lBqSFR0zgzLS@#pZAx~F9h)}?}X'
    'RcoX%^>>0TB+qeeGyj&)UK}Z`2J1QTRg&IIx*^FcHFp|QTlW>t?uGa>LR@uKamF=Em!f?kCz0$VdSAm?)H{$~Gz4a)#$r$FN>5)|'
    '$3fgvf7bdA{d=A5rJd|m^byz&IX)cbzt&rlr}J#-d&zoKFP&Y4xF^P9ne_DyI9uP2*nb4tm^JY|a4J}Ilk*2Z?S%6UN^~crYupvq'
    'qOJ`S|I>@^f1B6i-q=rw-7b`Fycnt6Zs;e<=68_;2_Gq9+Uh>qtGx2q)@A67<@9=0I2vU;*OYU8=VSEjRW#H%D3EyrcguLsB1>j@'
    '{FsMhhW+b3sBt#$Vb$L^bMdy=Cn&n}u^~0Kw|C7PtVoiFF|dJpy#8)LHm`paJO(Sjv_|@Pzp<d-2|YXNJe2F1vyZ!XK<C|-0U~=F'
    '(CL?wcjXr}e<`1I=6ncdu$C2SkF_@G2bE2z&cB-5)B}X#C&@W$N$=TjS-p5g>r!We`yG?rK>D-r0D9biSTC(GQ0@0eJX6}x9r0S9'
    'Uz0w#**@gNxk%3`C_GovliRdDVB!Y_*jR&pu!$J=7Jen@ERV11Z21pj10kPUe>V2eL-`^W@oLlyHp6ndzD)1cj-6^6!@o-BZYgJ3'
    '<(n$LOz<+SxRIxLB=GfqpnvJld}iUJhCBm)2Hj~#;S<_dC3(i^GZq$`g)xD;SLUm}N4EKDW6gnn5lUx^os7)E{H@co#3wW#k<8Ne'
    '6p?&x(Ng1j93B>D=S%oCnKRG!x-kF4X|T?*wK;|uN__KEdi1YgqJL7yKBqbEmg&P&gL_63KO?UkJOtcGeg=21k~8Ubu}?vr!#>H_'
    'THBt7>Cp4!zA$##S&gN}fRT5QN2}%K^;T!a(3Sc}h2e^|CTp=VUR*05K2C5}6ka**2f4p8xG*JMFFw!qWjVydYJ@e)JAcZNk;o(G'
    'I2ZH2{6Fy!*|evS^)=9(#;145dU7q{A;xm`TJcb04O_ouxxh7eZ4;+S@CVJ=TanD)aK4q~@g)3tmhWTXVrV+3xf?lk;AVWaAHhM%'
    'j=}j#j-fMS|MEF02zJiJakWil?#BcR<S>H_9|6AvXMoSJ^sxbkSqR@R?iB9dR$=__Tnr!3-^K5QX4Y@{F2&eG#wN|f;mLc3?jKz<'
    '1568r5kxX`Y4B-GyqW7{HzfN}Kg#lhc-zsrV>BN3%ElRp`kYH4^WiS7s{IQO&{+vIW(I0LbkC{{JrDk%b<sQQwfQ|}X!+6twg=-N'
    'TD0fhB&-Kk1%H?10ra;u*^vvTIoUq+epF8#`u<$@m96z!JWJzD;g6*A<8s{x35ija&PTsp%;dC*?0p}5DSqCP%zUAHXGXMs1y*`g'
    'Tc+t_&(~}3!W!O5@q8}(Jy^0USYeN(s}xcH(RUh8oq*0*wX(MJs15HRrljYjvH4u0{`0I3jn==XwHD6(*~E{&eZ~=|Gh?gRTzxg1'
    'jd}-sze(~w#b^2*aku%5<{~|s^=tWF@T2x0U{0$wVsEfFZyokG=yhtjq4PgEzfQ1YXWx5*t2&Te*lpi6zGfe_&mqw-JYJq#$ss<k'
    'A+48V2?eRQV!iGpYe~l9nsvJW)SaY%EArkanVU<ur<MOc{D20gHYm|$j9;VgYJ01D5TAg4N6MFbSEMu06<bnjri_mB7?-+1#TPr{'
    'R5-RopWl;ii+<V~pYt1Pq%Y^ymP~C_NO~L5DVAK{_EhVJt;OJ@edp~@VRq@g-5pxT-&&i>Z;5rUyIolA`t>E`LVL|Jf%Hz)z>J}5'
    'b{t?mEk<;w!k*)N>nh%5OXdES@Q2Q37yLwWJ?4Bp$R&=clCE68ecs>0m*d8K)&{-DEv<1gA$`I02W1@uGIjYp>OUx1dB=4hiB02g'
    '#cx!y<@GcB_B!nQE)2P*%i*|i9XY?GOGVXLj2!84=i1=tY58u>{@2%LdBuJHwgc4XncPIi0w){4F1XRFNdDa^mguv?aq~)veOTdq'
    'wj^1!AlmMwhZ|~Z+q;3|Pc7MVgs+Bd^`)F4HAeY)e&2D9WQ#I(yTVj`r2F?(bfStgqVqhwb-H9L#h)E-*o)S%i*-FHbnr>P6n_s&'
    'ME7UWU;4osJ#oJWu%C5*3$t(18QZK&4n2wIHp}(xeP7Xy``|D>mft1%qlT8oIz+vg=6>{pTEj7MF2n&m_EVa%)%vH%M}*C%=4KxP'
    '?d8OEGCWTa_xg!!Db$E6JvsF~?t$HyWKEO%sQ~*q*yudgsQTqq<|s0arT)g>M5`|R04cvjLQ`X7zYTlAzFtjg3gLSKkD*7Yy6dc-'
    'S|u&hPxYGJ$6*8cxf^?U=1%7}!!87N8}|&+GTdNJ*4oEOI)0_b<~$vjo?8!Jmg&8f6WY+3JHgJEGp64I**k8qr@ONZo4wtiEoe;9'
    'Lr5N>FE93;vcL5?k)GIW=W2cTd#54m0Cr>SE1i|=7vk`x0ZeP;jx*mi)!5Ar;!E(a1M99pw(M4Z`@;2K;=Aa<Ke6$ZpJFaPF2o~9'
    'cVXQKyzmn&ikgw1B0DPndaT|J`{1(QYuS&up1BuDo<XNu!%wTR7U8o~{CdudUby1=6zSzvU7z4<7}kO<-FfDomhl^;t8U{7=@N2Q'
    'RG&8J2Tyg$7pVFk(`w;V2Q1^4Vsln4c}90QV_Ut@8JHKBB;(0GnrR#)qhm;pYLcU^V-Ci4k=lZko+AIpdJO8(rz&0xECPcYr}Tf`'
    '*Ocodp-=h9$vkPfl99c)lCx&%Eg$Lm8rQm6eqLkVgny3mTi_u=cEc9eybC-J+^bzL#{Ic%!|p22w2WVupa1>$>W{1OaXZ;u{o~zu'
    'p7+PqW;Sw*e_#D`<rE6xI0}oQ^Cc=4-OwxE+<0!`=6XW*Q8@9xOx?e|;&q`|_!3=DLg#v1bVoOnk?T30JDE<ee*B=(!r5dsqS0oP'
    '^>*~v+a!E{dz-v$|9qRolhJ1K=X!LEUq{hjJLl@hf1?Wdq0#pP00'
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


def main(argv=None, entry_state=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", type=Path, default=Path("recurrent-symmetry-release-attempt"))
    parser.add_argument("--artifact", type=Path, default=Path("recurrent-symmetry-release-results.tar.gz"))
    received_arguments = list(sys.argv[1:] if argv is None else argv)
    effective_arguments, removed_source_argument = normalized_arguments(received_arguments, globals().get("__file__"))
    args = parser.parse_args(effective_arguments)
    attempt, artifact = args.attempt.resolve(), args.artifact.resolve()
    if entry_state is not None:
        entry_state.update(attempt=str(attempt), artifact=str(artifact))
    if artifact.exists() or artifact.is_relative_to(attempt):
        parser.error("artifact exists or lies inside the attempt")
    attempt.mkdir(parents=True, exist_ok=False)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    wall, cpu = time.perf_counter(), time.process_time()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(
        schema="hepta.recurrent-symmetry-release-launch.v1", status="running",
        source_control_commit=None, source_ref=SOURCE_REF, source_ref_role="Original vendored files, not a full checkout",
        independent_verifier_executed=False, mechanism_qualified=False,
        independent_scientific_confirmation_samples=0, ci_approval_authority=False, merge_authority=False,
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
        execution_plan = protocol["execution"]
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
                       expected_arms=len(protocol["kernels"]) * len(protocol["arms"]),
                       expected_physical_optimizer_steps=protocol["physical_accounting"]["actual_Adam_steps"])
        try:
            import numpy
            receipt.update(numpy=numpy.__version__, numpy_file=numpy.__file__)
        except Exception as error:
            receipt.update(numpy=None, numpy_import_error=f"{type(error).__name__}: {error}")
        compatible = sys.version_info[:2] >= (3, 10) and receipt["numpy"] is not None
        write_json(attempt / "PREFLIGHT.json", dict(
            python=sys.version, python_executable=sys.executable, numpy=receipt["numpy"],
            numpy_file=receipt.get("numpy_file"), compatible=compatible, required_python=">=3.10",
            numpy_policy=protocol["environment"],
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
                "recurrent_symmetry_bounded_executor", attempt / "vendor/scripts/hepta_ci_exec.py")
            executor = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(executor)
            command = [sys.executable, "-B", "-u", str(attempt / "run_job.py")]
            receipt["command"] = command
            receipt["worker_dispatch_attempted"] = True
            if entry_state is not None:
                entry_state["worker_dispatch_attempted"] = True
            write_json(attempt / "LAUNCH.json", receipt)
            execution = executor.execute_logged(
                command, attempt / "worker.stdout.log",
                maximum_bytes=execution_plan["maximum_stdout_bytes"],
                timeout_seconds=protocol["execution"]["worker_timeout_seconds"])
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
                schema="hepta.recurrent-symmetry-release-result.v1", status=receipt["status"],
                exit_code=code, physical_optimizer_steps=None if receipt["worker_dispatch_attempted"] else 0,
                physical_optimizer_steps_status="unknown after dispatch attempt" if receipt["worker_dispatch_attempted"] else "no dispatch attempted",
                independent_scientific_confirmation_samples=0,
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
                tar.add(attempt, arcname="recurrent-symmetry-release-attempt")
    data = artifact.read_bytes()
    final_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    final_self_cpu = time.process_time() - cpu
    final_reaped_cpu = ((final_child.ru_utime - child_before.ru_utime)
                        + (final_child.ru_stime - child_before.ru_stime))
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          final_launcher_cpu_seconds=final_self_cpu,
                          fully_reaped_child_cpu_seconds=final_reaped_cpu,
                          final_total_cpu_seconds=final_self_cpu + final_reaped_cpu,
                          final_wall_including_archive_seconds=time.perf_counter() - wall,
                          final_cost_scope="Launcher and reaped child through outer tar creation/read; excludes later provider rendering, allocation, queue and transport",
                          independent_verifier_executed=False, mechanism_qualified=False,
                          independent_scientific_confirmation_samples=0), sort_keys=True), flush=True)
    return code


def entrypoint(argv=None):
    """Preserve entry/parser failures before a scientific worker can start."""
    entry_wall, entry_cpu = time.perf_counter(), time.process_time()
    entry_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state = dict(worker_dispatch_attempted=False)
    stdout, stderr = io.StringIO(), io.StringIO()

    class Tee:
        def __init__(self, original, capture):
            self.original, self.capture = original, capture

        def write(self, value):
            self.capture.write(value)
            return self.original.write(value)

        def flush(self):
            self.capture.flush()
            self.original.flush()

        def __getattr__(self, name):
            return getattr(self.original, name)

    error_record = None
    try:
        with redirect_stdout(Tee(sys.stdout, stdout)), redirect_stderr(Tee(sys.stderr, stderr)):
            return main(argv, entry_state=state)
    except BaseException as error:
        if isinstance(error, SystemExit) and error.code == 0:
            return 0
        code = error.code if isinstance(error, SystemExit) and isinstance(error.code, int) else 2
        if isinstance(error, KeyboardInterrupt):
            code = 130
        error_record = dict(error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
    failure = Path(tempfile.mkdtemp(prefix="recurrent-symmetry-entry-failure-", dir=Path.cwd()))
    artifact = Path.cwd() / "recurrent-symmetry-release-results.tar.gz"
    if artifact.exists():
        artifact = failure.with_name(failure.name + ".tar.gz")
    dispatch = state["worker_dispatch_attempted"]
    receipt = dict(schema="hepta.recurrent-symmetry-entry-failure.v1", status="entry_failed" if not dispatch else "launcher_failed_after_dispatch",
                   exit_code=code, python=sys.version, python_executable=sys.executable,
                   received_arguments=list(sys.argv[1:] if argv is None else argv),
                   source_control_commit=None, source_ref=SOURCE_REF, source_ref_role="Original vendored paths only",
                   worker_dispatch_attempted=dispatch, intended_paths=state,
                   physical_optimizer_steps=None if dispatch else 0,
                   physical_optimizer_steps_status="unknown after dispatch attempt" if dispatch else "no dispatch attempted",
                   model_calls=None if dispatch else 0, independent_scientific_confirmation_samples=0,
                   ci_approval_authority=False, merge_authority=False, adoption_authority=False,
                   **error_record)
    (failure / "entry.stdout.log").write_text(stdout.getvalue())
    (failure / "entry.stderr.log").write_text(stderr.getvalue())
    source_path = globals().get("__file__")
    if source_path and Path(source_path).is_file():
        data = Path(source_path).read_bytes()
        (failure / "launcher_source.py").write_bytes(data)
        receipt["launcher_sha256"] = hashlib.sha256(data).hexdigest()
    write_json(failure / "RESULT.json", receipt)
    with artifact.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as tar:
                tar.add(failure, arcname=failure.name)
    data = artifact.read_bytes()
    end_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    reaped_cpu = ((end_child.ru_utime - entry_child.ru_utime)
                  + (end_child.ru_stime - entry_child.ru_stime))
    self_cpu = time.process_time() - entry_cpu
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          final_launcher_cpu_seconds=self_cpu,
                          fully_reaped_child_cpu_seconds=reaped_cpu,
                          final_total_cpu_seconds=self_cpu + reaped_cpu,
                          final_wall_including_archive_seconds=time.perf_counter() - entry_wall,
                          final_cost_scope="Entry failure path through failure tar; dispatched-but-unreaped work, if any, is not claimed as fully measured",
                          independent_scientific_confirmation_samples=0), sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(entrypoint())
