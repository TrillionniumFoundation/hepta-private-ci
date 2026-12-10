"""Self-contained Hepta head-symmetry numerical research; no CI or adoption authority."""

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


PAYLOAD_SHA256 = "b95a4fba6c422018be8f2abee4f6b3a4884b38bafc15c11f39a433c3ef3d7917"
PAYLOAD_B85 = (
    'ABzY8000000t39g*_NtWw<h{7>o)e;Q&2S6t>uNaSeH~c*#Hqy5JJT&TfY10y^k>fW5!(T&p*#T7tta@5k}FA@9V|zfBm%!BmeT('
    'fBmn&I^CtFH`m&1`k$};|I?oSXS~IiUFYK0Yk&RMU)r;CyeZZApbesMSdG%!C2;%d$uXBNZRR`sb}O-s-cg$w!}EvZoo9x&&x}cw'
    'eSF55@v--vVfqp74>MzW_z1Ie2A`R&8p(&FUuLV1lkZH=K{C>wlR&ArH%dL0mD-oAB<+?m4rfa0+!bf!*KI$mJ0q(doa58z6-UYL'
    'm^Iw!P(Mfe^X-%=^J7+@$C2BKj>#(uhNm>pPSL^om7KpCx108Y&z<AYo<|4GJOtW+{qO9O#CqlbN9RtIq>bdJyiQ;BU+|1u6n+ih'
    'eQl&z^_`MFhl*2I73*ohZ@=z*O%&y;tMywix2iuad6RjADA0OSZLz96r)z6ub)s<A*+%wSyIZft(_VL<cE`I<<nF^-Hx*0nR%d-p'
    'ni-Ra-5DOH@<M^@lu5^XS@QBQk?nALSV+@@zMu7nkri9gBwhyX%$SFn(Yt2h$MM7HrT(lL__6slb58Mxv4S<9ojz8LYi4ZsAFJBI'
    'H|FsSu7S^lGbhMq@z-G%-csMlP8t6F@d=;l!*%`3hmpk@?PoLg<7VhP*7?I&q?ysY&5V!eL+mTu5B5*7vpTGYqol@NvD%-?`D+3D'
    '3454LVIS*SzbQ}pR>kg2YSYfKHaTbyE8f&5o#15~%j4A8R4qe$fcVs`*EY7~NzLwWY8Ku9939eM(K&6TU$D2=#yC0G$7xiDeI1^o'
    'RI5he*o}@_;}j=rE~mF>->9NIBtfGZ9Y?N^W0Hl~X{5n02^Pk3@2)!Z*{r^c<Iyj?Hjc(1JIVpC1-UY#Lk;B29l&)U7s&$V3!C)S'
    '9w=#6K^d)UGgYzMu`>SHD#^2jvQi(*NqzjG)N1WE$jt@T#jacJp^#~m8<eNI9WR7@D`|LZG@i~VJd1Hhr_n*oDY>O{nAiE3)vCvA'
    'WX8$(CFT`J4Hw3H2RZ!;6w8Q6f5uq@{@*KKqnqM>#U#I$@uFv2AGi9bepg&shij*b^Pwnp{|?WeC}a5-$+sQ%wEjM_j76Z>&jhY('
    'DqqjN;>a-97+!0`GrmrWvf9x-?Dj;l;v3Ev?z0<(ARA7-qkPSpO8OD8Ifpm8&p7<TF(}Szs?=Z{LUz(;U9mzLKJO~$(VoVP&#-4L'
    'C8<X=x73%}IKwHey;DEn*x~m?Nx}uJ`=UPTPw+aWk*$@q-eu3~FTu8)a8JONz&e`8TfG7MeGHtwzPH;QkfB8Yx?HhkHFaYzP*S;5'
    'xBO}TtR!B8Y*(}a=pyL67wg#;?4Sd3Y#X&e%%A4kkTWHbL$S8>+{|#3nR88Z-9p`Tr0^rWMZRNP(5`}xeP#aa{NazTnFD%lWSJii'
    '4j-taE9J!WIZHnL(`9Car_2~7vsE2z@BI7`etdym!{39Ok9O8E4<Be7R*mcfuJfJEHS^stqt|M|N7w>8P)Y9RDAe5OS~ufxXa$>S'
    'IwaY(<QK_<Wh8ZL20v{F)^~vG55H~L8<+IJS)G_I99~>`dbUk1ApNhcWW{~L{;xjRx~JS{gjKL9A28S6#rHQ~WPidYvs*@X^U;q8'
    '+hkNPncn~(67ON`QMRguzJG#s13QK`&GCYnaX);BH8tj6nc;oSV1Doef4dpnD-K(OO|%K@II3+2`qN&33~0F@IA-ZO+1JLP=WBSq'
    '6Q3OuYz*j~a!Rge^f6|97!F{44(KaLR=C{I+8u^&d>Wt89x>aYRnwE!Nz!DH?rT-FRqz^oY<xhU6Qy8-JXw!yoWmlmTITSo^`)C@'
    'fJ_a*C)y*>C*whSRR?+EcBiiSZQ7f0hI&4RpCQQC6yB?`Jy<>+!>(vB_b~HySU>UsStfk1Gy9quw;Q+L=zk|GlwG#RT3^3fv3|7s'
    'I_?wqFLW=IP3`0xr|`qS!a9E*?x5r6(J!z8iQ@WC(7}D(4tpg3sE?@uHZlwpx82oxYgo_pX&Y0?I}IcEgzFdKb21of;}Euz`5J6Z'
    '5~t)hx`8@FxezwUa(d){aXr4;)pq6#zhGQh*sS4tkj~rfCFtuM*G20ls!=&!R(cio<I$dP&ikv?yiEX~9J(p|e}a7&gMaxH`*_U8'
    '$*3JY-1f;*%>np_I7p1@<YMWPY0AObiqvGZdU&4MlW<J_T9S21RYvk~2SXW|y~+r5JUh%B{W=qJ>^EZH7-V5f9=;@bg}SGEC$oA~'
    '7twa-qwfZN2VDl4<@(%i^=e6|Z6c+yn#@e6S|#6=)dwJp6E?<U+MBPN7jw{iY*D9rk1E)qXxoo2;6DQ#*L*WH;W_7JKDJf;kdZ&X'
    '!FJvbA3{eQGZpq`)dGA6_#$lWt?Dv$<yv5^I^<uk)+^dO<|#bG%D@JBl{t<pI$68;q#fC~qW5w5>q@dcCh4dv#&X1UROY5l|Fgf3'
    '8GLRFb~(Czoll3aU*LDg=)+Nuz#n_T5`6Uy{cw$~MQC+UCr@$XfW8@?e@bJ!!~CQJemeo3Y=AQ#{sNt4<KH`nG^huGZAhU_HXGzB'
    '$DHv_IcNL&*m<=x#711k(SBy(ubAN=ut|hpYvHp6wr-n}uA;n;!wBT^Q{VvdQQXHXjnN1BV6cgGr{54hk^CI`Nc1lwr>`iPL4G?~'
    '&Fi-8E3SbyAZnksDXyi^7v}$B=693226kA}ddtW)TQ@K6T~@OGbYuMj`dj}39C$<j;rorFPuNb2!q#moE0G6#Z1>eW?A6T;JMqby'
    ';~Em?ZHIu=IvVJvGdpInowfnz%67#ydNq)b-kEH-V`RRuI4-~rjI*OQsR#2-v~xa2+VRkR)Lf%EmTz#sVgA{%JiURf1MH_ncDprO'
    'ckcnSTaTM9M_{*{5Z1Y#hMn29-4QY$yv~cqe9guNm@`nm<fB+Ctv`jmP$Kw!b5F~sWlrHf;TY^zV^21sb(r{lDPTDFej&fR0-my}'
    'gWPWrD>MJ-yBW^wqs(vkcrv4U&N$|^J`C_>o^b~q)E^*A+tfW>LzrL11OKwqZEw?$JhLqsX0Mf+uxIw5^nPJ0w0PATE!P#oUdwe?'
    'oiLx)Nc>Q~JlT61!v(#sS={-W`Ssg}(@X(}gUuMh|7n)R=5^*bt}`Z^U=x$o4E7)nQU`ED3|JxifISrZwn$5R$@dU`4jK930dRmL'
    'a)5AE+-KCkh2c<pj8>p`qqE>gq<?#N@{XI581URz0(e(Jo6N8ea*EXl=#4gCqYvzXy<g++^L#xo>oj0|^OT)`#ldKI`f|@{)L5Ug'
    '#+uoKaT1_kh(Ay#2|s~eB6cF%$#IWZ3y}4U@9l!&>M*^Dd!hYDPFZlq`uTWsf1RQc&dG&&qR*!JMsec|JOp{-DLM`Z!pFylukq<R'
    '8iS2-@g8wlKXE&A5Z5w&%D(B0A68Bu&MbYldS<mHS@9#aUXuGdPaZSWpG*BU(JKr`al52-)6%s}W?-$GgaycsfK5QGZiQRL@yEzj'
    '+i}^S3rvareDw=B_yp`dw_|hihv&u#=bVJ2d$5(k-mI7(*v7qzW2l)&IQ08m2zz#5?Kc^5O)jg=^xZ}ZJY)6efLR)xZ}b^g<oxN&'
    'X#*!1ApX(1%4ALYK$sV~XY~p{`;6^<%JAJ1>{}R@@yrwP3~-!r9oOPa&lWt$^)uv0fK~U~{xpF#0iAbbP#JE+KKiDtso?id@Ed%;'
    '8k#8cfbGubN{K71g|9(bIGtg=9Htv(Oc5PyGum5oydK_L)BB<G3+0YvnLeY{M$YP*pq{+W%bgW=FjfH^@P_<1KG?sabUZ+L#QOk-'
    '+>zYg>@n^Y!=7Nf0cYYK3ZIzAZP-}e_mS`+?j_9I>|I7?7yJic9&OOu`7m$Ctf-?-_qvVLh7~^2onCv6^!o+;H2BR&1=nTN)pyQH'
    '0-3y~BYCfmbj90(KN*8<G#AAGIFA%-ZOjAmpJkg0`g><%SW0RGa7$vml8Xa>j5mOfr0ve>UFzfh@$B>@73}S6Ye+jQdfdSu!f*D>'
    'AI6VkeRw9!y_pVRj3N9a<9?*>R#NGIxbNWYzFnH%s`bEY@cMi{7Vu@jp2+dgKiBO{CLav4TOWP2ih0Ic;4bbJV_~u#S>{p#uK0re'
    'ZBgu?E`Jcd7yJ_WDdXLs!x`|$tfrhDjdR9&Gy~fVT<%IbYh2?Q!)}1vf-A+|&_DPda;H<+YHxbWP04Q|mJ4AF2M7FV0@y11B94MF'
    'mE>F-l;sHQ-u!fF+zJfv><HU;%!X^Qk-w6(K95f+<3I(ULj92$7vTGz$AU`sNb7D_x{tVip-vE68Q}BKuNoKrf1plLm(6Je_)ML4'
    '(0-27IQfOKnm8UeqMP<BIfJ3Pftx(nHzN^0)cSVn4{)tF%-#TRBCZZ5Vrvrr0L&S=v+#a5*OK`AVS<mvy+O>3vNwq;>g$}Slhr43'
    'ixy#2jy;I?VjRPAs^xj{m=47+M0`-hDd5@_#VF9mDF*W9KH$Fv#X*oaHL`hqRKLRS4)SZlL&dnsPl0blj2*bh7ffqJ_Hi(+*k&`x'
    'ZD(5V0!Ih#7$<lSl205X;9JJ$9l(ne$0Tm1^*G-GUd7`gfVC~aS`(T(VG><U=U)8<w%`JsWHnjc?<3ql(0yM<-KnVfI$p<kX?O&='
    '-UE-kJLdF;xRu%4-ht!H=$s&rI0!q%FrBh`z`D$eHI1iquSUNiu%Y+th|eIWyPL13>h(S!grn=v3vuDn^%`NJ&Mdps52kz!z?P*<'
    'r~J)j)%wK$ceBwj?F=Y>#<*X!n?#S)jV@PMgXg%@y@5RBJPWRg0b?J0S@->C<uQH@)tz~Hj>`Y*j|=!s7~jxy`<s#3x1W|VZP>cf'
    'z<cgYsWAz!k$JkX>vKHlToc3u9~3JG|K@BH-wF1>w{Mx?@%{twjP~_xQcOv4<CkK~1M-!~VYM5>Chxw6bk&NZJ*=Uy0R`VZf}KSU'
    'D+gdV!4|H9$Jn%Y4%+<H-gD&M-RlG2>%n@ww5!?Q?p;ILm$)$5ZqSp4(|(XI*a7dGtR&f#BYzSe6SIHadxI9(=hki#em+Oi<764q'
    ')mjzYFRnL9_CWVO2nVm5pZLr<?avG32IDa3YmwXSNEQyv=V6Q(F&*cD&A=o5nN}Rr-sk)V^k?D&wmQMwywP)h=zvYQjFhvHDYcQJ'
    'G0xAhgEmv^4&s&3gyIpC(PKhfJ&)n>yha!YzVirJyvpADJRbFIK2R@E#_s2F7&@EBWHxGLAEOre1&ZTwoc}?b1Z=yn$BQ%i`s6w?'
    '3ykS#MXZQ0FY>wY9^@RrQ1(9Bdc?c<9^zrg-_PP^GArc>03TW4|1BBj$bC$GyxIYWJmt2V$5(_N1BO~72PIo3d{??sa7|Fx5MODX'
    'CW}|){|{Jf#Wn?2A^8IiABU+4o6!Yd8ukgB;o8m^-UWQHI<%YT*O|o?GIx%#1&YyMz}_cL1NS_>CKR84lWkoNZWiv{JI<@44J19m'
    'd8NLLvTmIs7i~Pr7Ro@uJ!ri#7r<>)eEAxnOhso0^u_5MZ}kDn9_1ep=kYuO#^s}1%}f*bM)``^GJzW$lACf9@x;I90Us;%23+(j'
    '$7x_U`FabStaafvj45+@1YH3gyFb82G28p~G0)@c9H(&HeL?IE_Ju#w8AZOKUVLFw7*;`yk<5U=QGPDog6vekW;w=SIGN$`28#*e'
    '=R}-D+)Knr{KgUVBO_TabR+a*`#AHTV9)AlaE{Lk;Aqfm&b!hC<22Sm<n}0Ta|RxDtv9$#P(J4r*(b^krL`O7{(|wV6t`Fqz70@M'
    'SFM)a?_DXTm5rLGnID7w{0!QyO)Y6}0jE^!cKB$sTvMC@u1T~3@*ub`v!Of|g<K9W_AmI^agNCHLWs%FK&34Ck$Ql!U{1$datSzB'
    '>K{Zdw9UrCah(TiTgtP+T86EwD@&1kS`t?Ds>{gh<ov&X{Sfh2j4N{dK0|(sb2YZd8Tkstf|s+HKgK_TcZ_cimWgdH_w$wH;cwxe'
    'JbA17)yK=O-p?lZZ%>XeuA+{697p#akvEv8ZePvj>+T)=*L60i<o27}V4i<#23vpBPfwfMXz-AB?c40SItF>146t;4-0rX(nbA|e'
    '<O8!q;gxKY^)UsX9>eb{kFOn3t^s4GmN_Zu`9}})4DCFYLouBB!KXD7e8auY&?c7S1}Nj9gzLz7Byr3I?9twfD}t{kira5ue91wa'
    '_4Tn)#`Q6c59~>?kH#XLIj@MGiSZa?hWVHa(+|$M5!-SMbbvh_w4Sa!j8IO`ei7&X!EZ&E@c?YnC;0CJ%k$xS@tj+}9^<E@xL_NS'
    'a8bO+?)i4V6Y+e+&G;;^nP5|34Jj_kal6P3@|;bt;4{cUNT!7x^7R!tnpHi^2%`ucOI@RPvRC`fh<v9r3ORQN-p=pgWN;tgftb%)'
    'si&E7O|zAf%>1vw_XF5B;D>o!7;yg?IScbIEXSYQUChITqZ?e)0ZwC*jTRjEbq-EUkHquPml`u37ZW)mm@CG?%GWU+OMS2(m^VaQ'
    'K7#$g7}6Q@$F*P+shiQHUK?WE=D1<D*fNkCUbWtEr+1_wVgbFk4g>d$*cEI~AN(H1t|$+G1liMIeXRtr!=BYwOkG)h+Wx3{lv-dD'
    'hBr?JuH*VKVEjJiJjNeZedM%29xId|1^EPj-O+m6gv}L!D#rQ^Eh26;L~bfx<MsmNK5X5+SPgCP&$n79zK#h)rh)qlY;l$1>{;Ul'
    'b3G&n4Qnl$BY0kl@oKQ49&pwkJX6tTVfdBH0L6m(F^vC2da<g9<Og^RmFqi=|J-kjd^+ZpwPGy+i}`iT5evSJya?>l5wQ4$^Q#Tc'
    'cP!)FD7Kx?<)H22MB5>5K-(npbiAg6`9u+;BtG>$CNvYiSztU7A4a(V`Ob_Z&g+n2j+S2Q?@7)vPwR|eUzfnWf6RHcSw2nddoF7+'
    '&KcGd{JqEU*fSA&j4@VkpaZWlrr^JO0owmR<)VMcK~w%=G&%zgND|-hL&^;ce28@;{{Ea%j-Z)7h2P|HLZ9@WV_y+J4+o&ffIppI'
    ';A<+`2hU-*-{)M{{4e5nV6StY>7vj7{9|m2Y%#^_{UIz>7QWZIG{N6tj+omY(&c^x7z%T3JO&K7WYsw2u}K4vu>bkx8(Hun@Hf1^'
    'I0L?Jfd5`2UW=ozD%P2tvf8gWbWTw^+EL8o23YP~b46`Q9MyiI4H9wiI2yaBxOPUnAo9Ma5V*=$?MAUbQL7Qa{f@~Cb5c~##PLrF'
    'yKFG$f*fLd5ILrH>*&Q%yhZ;7HUjJu?2~hgU`7Gu^1?^L;%$yHj)#i!kpiZX>e{n|wH4an@wql1pS5Jvngeh1d+HbH7;)lVSK2v7'
    '`dN-8zvWUzPVDsf^t;k0@MZ0k0cVDL`UAXY=<f!P>2B}}gJi(gq`r<$jWfpZF>ad14GXY8`c<C01B?)U1p(!}b9w0<QNBU8QIE8J'
    '7M>EslL5tS{3Y@>%$Mr5`+T!GgUx02HTDPakgs3m7;^6S<j2iL|5mPV;d9gmwm<1^c)o?_MR^?396S{BxVhr9;P0K;k23qTRLuS('
    '0<4p5_4@^0r*Tc%*B)LoSzWyy*m_@oe44NB8D8_2ef_cp-i-01@_oil5l`ekVp3P<us_>K=`qe&yW@I>!v^ri#glBk24gN_D9A}p'
    'k#!GX?f1pCOO|)UICj@kF~5Uxo5kwH_|h=X(ZU=a7h8W^9YgW_mv%8h#?0yx=CGwWfZ3P87Ve*}d3|mBy^3v0s(EO^`=5_?c<q<x'
    'hcVk?4f6PDXv%x|U-jS_@pce-yVae=IpXDR+W}b`On2KJo3kgW6}Uf_FS0eDxBdombs^!~a1@ZujGI8jW?w~p!$$<T_`>SjO86MC'
    'N{Dm9_}O3<fsa5;-M-W}fTJ+)v@)wF_FjJozUwzGGz`e^Q!ZE+w($h`B?3EmDz1Ab#A^`Suv$B?H>Y4lSVBF1INDL*rKiwikw<i@'
    'TDNz!j7m^<V3oe)h&UXt_0R^dSp>e2VpNlQmB~B!1NeKss@*3Yv>QEbz77yqkGVf2oSesCdA%0M&XahmbxWhhVpM)k?t6hV*OK@+'
    'xzww4FP>*b`+@q#b(~~!#m3Xx;TU24%JTX;@0gDT{#lO6f~>ZwUZSGoKDUE)<w3PX=+}YUGJBBowvtT{c_mnf?qPQQDDBUptg|}E'
    'prn8t?Ix&)(j#?ayW*p)uQlMxR}FX#$ma1pIqr%3j9x?fJzs0tWZis<SU>8Uz*8chnXe(^^SG86n}GitB3{7a2Mik$FO2G5;KAo?'
    'L#eQufMTs-pGJyeOhh~d_m!@3>!xCbcb;SRb_1|~`sZV8Mmt}6TrG2%c(K$F_uZM&o1VG-&2v=Y^OGJC=%_jgL0%4?;A&Xcbj;El'
    'i*+#GhOtA`2lQ$2Uc-3%A-*W)pK2?xev0$+YJ74V^nYZ%ux<+G-9bMXC5_H0Z4{qH43=qg;SZUd@Vp1$S&wQVz~4|#)0NkRgHr!Q'
    '^>@~no5#>mZY`g1a4zfL>n*<8HLBA^ZUk5=uX$uOkZr0v<oQ6<A9(&9^VBRxfn3Mfo$@+7v;kq3_<k0BAfNOrB2LTf5VKh+)#Dlc'
    '>;vN;=-Zks?)N!T0P_QvC%)9Y<#o7-Sy+7^=cc^Ik9bcW_g`)F-g1?%Bjq1Mt%`pGm-~hB5#&X2tTl)m{a&*TJlA)ETaM@88JXZ('
    'fVDzyo7$Z>K6TT|^&l3@8&drp&o^bl9uxN!HH+ZG`MOYEwN#@v&SvGj1mSz@W6A8zlX6G2FLql~&NE%aA4yj*FVM)eJRc5r3H?UN'
    '_B`Hl;z_%KGNJXs-%y-?%;ZhzwXl_37GPX`{QN6jCy8@7rQ;&@!{bl69DmDU9JAp9?OP3eXn~P>2Zo2VTY7Rt4hQq=)zjHJ!P<Ue'
    'J@J6$|FT&w$6`Djzk%HDm3rO8vDv-P`+SXYYl@G>r}Pya6c=;I!6f8)>0};VK!4w2V&Hom;Nq^V?A>;2y{S+=SR-wBW*1%Q&ApG#'
    'sK1OXxrf*%rFE!v2}6KgdcbR+6XXDcF2@z%2Zm$%Eaiim=h;<Pv$?+i+)e5my}D;Mes!h)t<%2n?UTA>e%2r8YncCF&t>~qyG^+-'
    'kGXBPdw>l9dzph_;y%%*Un}EvPaRczVB=aZ#{ircsTs57`Tri!ySvlxj_|Xi!M}8EDq>;aM?5dy-^|le^<Uj9J-eF6x<t$oZRhE5'
    '?nGI-KB3(|e3?9!83eDdDPXBYoeU)3udb<nX6Jph%=pZ3@Q`Y}<Ezs+1?N+8{u-Rl=`Om#PdIJ{xc(F1u~Ea#?@1isj&X=8*0aQ6'
    'BI0h%0C@4qHPn=98Ci`u%E2*9KsJyM1HVDu!JmgV7;Og2GuXexJ#kD}gM<1XN26bSTwX9~f3iB}AUR;2#ZnsT6!&W!fkvuNz&pSl'
    'S4z0*pe#HJS?ImVf^PP{$wse`jb<vD)vgM<q<bJ+C0=og#@+H9Dega6eO9#YBlQN;190mKP&(vTMLrL(rXLBcTf=yHQi^Tv{O}6T'
    'O9GIw#<pE~>{iFyw0*>UALX^+^(V<*UrOCDc#PZovfMmJRek4$C7FcrjEed$QIpK$-|=8iG5%)aWusASPEy@qJt~m}c%r@tUT1yh'
    '9wdwOqPNZ1{JUrNzyAJzf0%LG_cmX*Jm2u~F845AH{2KFm6tI7W17c!n<?=Cx37Dy5oM!}MqI#e7oQn}J#|CCP`I|?v5YAYPoP|Z'
    'eLSSWaEvm?Fahhsi2`efx%<4v2xUm4dLiQhxDV^ofurZOJO`~ijTd)bo6}2}?db)V$qKQ1_l`Ei9;}i3bkSyQQSN|C>5_tVDUWe~'
    'pW0ww+z|Hf)RMLXiOC+tGX$45=D-(3E{(?&Vs{^$d7U?l*^FU5So{V1U&2X1_0%7qA=Tw0?nl0W_3V_p<uMj<9mN!p*B{dl^#2&^'
    'L>xgi9a&hy5ur~y&UGmLQHKhhAzR7hYt=g1hP~ec|DtuH_znPsb}Iy%cD7<Qvza}4*ALm=IVb7co|kll-mjctZ5wu^e(enSOm%Uc'
    'n3a@qS;DDDQ{LwHFb9{%xOeT2N;w0RAIoI-0ZyrwbZ&$=_3gToxNcZnr&n&%-a~zR=AUIXHeXCuar~20B?X%gWAxG-<Bvb=y5;je'
    'u4RSAV=?YTeDefyAcY_KzAX+JzK*qp6cetoII74Wi2deyygY`5I1=kK-}A6&Kc`fu<}|2Jh1HKV6}LSHOd2V5z@zB@ZQu)lPZ0yu'
    '$E&!_V$fjU6Q(;kzvB5~*2jRgE+UV3^<(|%e&qQF*<MMJ9orFmAM=vE{92Ij(Cq{4L9QGR_in$JS+af{n`z|581w3ZEIsyaJdN!3'
    '_xp_FbL|&CU&P5pE|hYmYoNonanI~Hs+d)*U17P`sNM{=GH|O!DtZ0oe%oh#dic5<_nuy?R>$TLo~0w-Ie-j<PpY1>+MHk45xF>y'
    '*O~#~3HV$Tc^TIM7T0f_eT-Sgs5A9w7OLmWxg@@bNq@|-zXI^4me;OzhYKC+WE|O|K0w5vJoiLc6JEnT*!I-d7IX$|Ss(0t=Zp2z'
    '3B9D6EOx!|&^l%(dTA=~%>a9<uzuxjtqnbfx$?d0M2ET?rGOQvHgmL&PtKs6TgRT2D6sR~#OX9dPFD*SQEQ{K7%IwR{g8>cw%{JD'
    '$1biTpQXMRSjTQK3X=z5Nw^pKTNPw$8nJa)Qyhucw^IEg)rg|KdTj#MA12m~#We)q9ffCJ=fiRpWiE#GI$m|UvkV1o2;eW|D-@HS'
    'Qw%U{RzWvmpD<7M<629=y`qR+E3s>7Zs3DDVx2_Y3+9)Bd!EW`C~7R@i#5hRJElv?D+x5ST!#P{zDj)mP<!#u-h;fRLgXYlzYwu*'
    '_)K&hc43Z7jA>xZ?NrYHVc+F3GkR}wQmW;my1_KgsQ=0tb(OO*#@E1BzPzV&bK?i*UN|=;UZ(;l+b0xza=df%T;#?uR?Talv$R98'
    '?1R%FJrZ2gYpd6B)w)ssnQHNd`|Y!J^5PzF2<%UyxYGgb1oGKigmvA_*LbK~aTfk!d1&lOrT(VTrlQWqsPlbQLXLTawY_L_#I(1C'
    ')Y8$mAs3=NB<J|No@`3-5VzgeI#f&cCG2C~gNgiTEPMI;b$>~5FJ1#7_TgsFX)i+1q3ElM`N1T_9#8BsJy$U|MDYyR+cc^l;#9dI'
    'W&s%jY*X7Y*|!c+s;y5)%q6A2uopE=(gVjgc`Z4`fr=jEF+Jzn7?<vKAHDa6Vy`2w-AKckQtxMP{i3CMX3;Y$@?Y@YSKWT%XVItK'
    '^L60sllPf0o*5}_R#)oTnC0$Zt$EEI<Jx|`jd4ttH=mwG&g+@?d-FbTfp>(DGv-Gh^Y0?xC*mBU7n$<Ef9NH~I4{_wyibv8BX)qL'
    'yzm2KsK)THp!y8z{RTaZ_UAd)q>36T%rl&>jH>_+?clm2&PgLT&*Nb4-6^GdvEIuzupS=kr9^E2)=KbP68F!uHu&e%4{2|db|2)d'
    'E_%~p{SE9V6+XHhr0zP_E0d!VAxArOqt3dg1(QSbF(uABI!(gb%Utb~?O=KLUde3?KFS9hKaSO>{Z#LE-?~lKo5y5TyHD3v1u!nm'
    '=YToy-+G<F7hqfsxQ>VYC?o9qbE~b})?D1`_Sc-%qCO4Ud(1PWeo%g$`eO-mFuOvy!;ZfcXLd*VfVpNQSL2VRGJfWLP1<0I^$7{}'
    'cv`-S@d;K3fw8N2aA=o%Rz%E6)Ckc&duLehJ;?;cjCenb=ugC)YgkD>1jfR+I_B)c8|)L<GmOXM=S9r{@2_L|)C_wQzMAKvFDzN7'
    '!KhQ_xFRNr`kLIF2J0(lu`?DI)jEJJTwxC|mJ2%WBCq5%Tu%Ks^Mk<W=NM4Fn|fC<#_uwm^Vp91`^t9Edd<R5sz-GITaDxC&0VP*'
    'z$O<Lb2+h+ZVjpLR`ty8v;5~+-UAk1?#E{9$?7&XS4%$LtoU)W!q0!JpB`-Q0iJo^4kkATd?(=V9oCxIo$k$L<9&@!EoB6Hc1-Sp'
    'Q33u?k#4|yF7GnCO}G8MWQEGXl`A)WFa*s0NP#D0j;UXlu`0RolGm=NASbPgwUX}eY}qoG(b$-#V;TE|wcGU2il_a>Yt~sPvkqvS'
    'F^p!NW^Do($nNOTRPKe7brjC}ld2t04>RC#v$p!Oszc!W%a>RuQ=UdJ2Kav(TTkWg6E_5`fpI|A_kK~_=bU0~$#ckhmwD_DYt&O`'
    '0CrJkwMU>6Jbzm1Uuxw&qFUp48y=`uJ_a0=xaTNKK&~9X6)Ah}U;pu!`@G^g8<MP6)c^SFvUg;q{?~u~RryqF+fR2}mlfBM9mW5w'
    'Y#m2Y>z{62b^%>(cZ#ew8nvBVuWfzV@vDj~DUF)%sqU`f{q?{9<FBsSZEx`4j{i9yH>dx3xFn~ylRNx7fR^^~Wx?vWMmL;=&5-SQ'
    'H)FGqUcMn+ZFBkbVP}XLVh3C7UA;aa`%sZ5EA7$_o8ZW%73yAiYIV5herqlh7giq_1u(4E-jc6-knGHs)DW2G&5QLN{9Ii?4yLTv'
    'unK@l0>58ugOviK9I05PQE_F^20(L8zl$ek&{!ugz=EBlGCB0Z={kxnqX+lap7wenPu53i+PA}5CwNTPO$nq$n#kG%B)l@~Z>p1y'
    '1sbuC?Ed6FJv3iakR}`Fy!!3=N823c6$ijZ5^JqV(-7yW-DjO6XxKiqJJxe*4EK|`E7|J+EOc)_T_5FHUy~=XCff&))WhaETf><9'
    'aP47vwAaJEy`D&uLsy!<z*@ed&^~MrT6iC6?PiEoSKGb{+Vj`}!rE^K`pcB<6g2SYN$MWg(CJ5jaMh<{O!saZ#xz(yx5kFgL9fw1'
    'iE4=h?02+G>=kx@Mkhd*7~#eBy}MQXd<(8!1aRMzV@@lc_*{Re0E&KLMU4w!+YMWwxv&m^PHkh60fLX={iim-?o&NusMW&%;W=0A'
    '9(`?%DS+tdO9SR&W3^Wdh!MLT`&f<AtV}vxX^h?iWK0{_5oQ>0PE0250a%g<o_}+z3;4VDa-OZoAG9uT4OkgKwf!E*&mQMh$8KG('
    '-#a*R@5IKkOdNB99Vp0XIdj|uwz<FK-cl!hyA``t4d$-iwr%M^6;=HxLrVnX?Z6)Ft*~{3b-A++nOdOt_o?@6!8jigbz$IV1`{0X'
    '9`1+hmw9N-aSaD#4bki3`c`3_6)`sK0Pu*hZc{}5aDVKk&PsBSf-dcdL4iMZ<L%BehZx0_ZT(#*ra(xivIhDz1k0$&;N<qxzNXlR'
    '<I8#-?|>RA)+>-_YpXU}quvCvZFJ$a;lYC6)58K}RtH&J)MlU~mb|IjZK31fWeoLcR*QW$QK!LXz_@U1z}CO*UG!~y@-&=+Cz|y2'
    ';|x5I4QzI{-h!@do|6~o%E3NNJ6+IWt2#AMFM84RH4H(Y4%651F<VdWlfE6>;0Y}7S<{y%&vKoW_JESE*qsIINEu;M=CTX24+!f%'
    '>A+8$t?L%{%aL`M&k|(-_GY>BWF7WiIg%agOzz_**~o)8(05qnfXJ4;*DdK7GH|eSa_;~-x(7S8$BHPks-qpK*yaT1F7bPz++rjo'
    'vcaCQ6M^&{G4P%Wd+@mM`#*oU9^?<JxRyJz&u`azj~}kDfPKaB5F!Wfw@2@XduGWG3FRB?G3x?@^_g`hzt5?<1RK=5nB{Klo_Ya$'
    '@e=o=wOxCE{%p0VJj1yXTYR5ub+Y2J&h-{-#SY{PD@p+U;M#)R$xG};2Sm`rj(k|t7TEm9%jTa&e}g^-Ufa1R{ffG6$@u&!?CtOX'
    'x&k@__DAOOz~ung@qs?W(9I4%;|^%g#Qx)HCAf|^KoKA-U}MZ7o5%Zg?{*FL*ODWw(oVtl9AG{6o_u|KHoOnIOg31?F<7QvanPQd'
    'O9ij9<KD%Sg*}%*x3=Ifb6Z#OSFnD4d+!dW5g$X*sUNAiAKng*#d<ALwH^GA|4~98O0`x3A9Y7<d^$D9QMVo}xcXVCN~)rGp8Q#F'
    'NdB(wIt|aSR8*y*)*IW3^!ZuaRvU`@*{I69$_~NDvfJ!Ty1yS5*6PDl>sWZmA;tj%xi%GXJR-}SMp|D2Q@RIN6usOPnRzrRS2Qm`'
    'o;K+6w1I#Wn*h}t8;4nAzq0pE;5KD+37`Toh&Z|fQ;$4;NCp0oJLz+EZMQTAKH0%9Wzo?FTy)k61`5Fyb_3X2Q0XBCXV6@y*0U9?'
    'jvIB-Z@x9RgBU!q;n5OqbO3XN`FSTBo{eQk@LA(tK4jubZXR4yo{VSi5=27JSRiOASu|&Kff7KIR)ivl#gn6uADY7tIT(c?KK&@>'
    '!B7~37zY-GsFE!Qe9aI(Agn9RS2RPg#=&1&H>$vT-oTUvF2FG)cV3lTS%uvj$Vj_|5blDa3x8*}=>>Se2N(Z6kP>*7jnIL^is=RR'
    '`vv#Bd^;%V04f3di{gF9h9+=PwJVGno8>|>K{1X;eQLeodbO&J+J6sgf&xn2Gv@?QGHwPVJb;a$Tr2o*fs#fug>|5&cKH8U6zVq<'
    '3$B^1m&aLucm#JSS#kGit#u$Zts}T$3Ei`Gu%6Zd=!~(9r)zNQFRx-BG<gbgJ&AkK<OMEsy#Y9hwQa)~Tx&2|F$ib%hP`DaTI;=G'
    'OYcVWb*OxKvYJ`cv;gvBD8dvT$6*U}N>9D869&Uah7c<^!^Rq3s{}$WVID-PtQg@StvT$agfbN49)kG=T^#ax)&i@mTg%N<r!hq8'
    'V%_b{#xWi$p#&gX5f&yP#Bv8ml%)fhDsZnT=OAMxNXH=&$o*$AHkhk@S|Ypz{n)UE2$&CpReyw{v_1~Pm6GmE+joRUSENFge8B=U'
    'n3uh`5N?A0z~5*OgdXofS^yT-f_3~EFt>3>IEgaMWqZGed4LR&-h%x?$|E6^WUd4u>tLHO=!kX!_XTX#6X)_~-!hg&Z>{;^fdK};'
    'HFPg=1nZ;-yVwW$f_>0y*u;T}1{Yxu7Jd=DRKEaPSI`#PU?0J*f-Xo`2jHmHvF<j|k;yBl%+|pZbpR>MtOIlGgIohVvkqOwI_wWq'
    'ATri#57cEJ%=o$&ZucH+Q1055N7+83odkJ+IiuUu`1rAb3HN<MharNVlyx@{fd_Ptw5~|jjpjw`wG@;I7byj}O?Y+%{RLcm1R2?L'
    'dpQFLxbV@Zm^}$06NC7*V2RDXc=(GUrQ5a&5M7UWkOB6Q4#0SNGQfIHg|;$0tG~H|y+PZvUUdn|!uY`c7V8W52iZq|Q_uqZ*_Z5T'
    'z6U5DGw>NAVS>;K52Hbv2NdE8@S*~Gil5K60Fn5dG8aBGj*&(*(XM0RJixml_&JalfB@Esd=~C;#{4Acggi}|eYVk0RpEL%bPaTt'
    '*3NtWzK2$q1#_&<B|!NAI1%Ak&@P~?!@U%)`!GI)B+&ssmnVSGE(2u*J$=y{bf-hDzm-6zxUE6|)*}juV}U)8JcML`1JDjI-(2!Z'
    'eGwi|pTjEHQW@YC`e#@Vp>qK3umB$H)iNmi7;f8M3|~w^#=xfz=>I*)&^H>&{4-Ijc1wgsxV)mz0BRF9zecfgV{_`=$*;f|L4FZ4'
    'oX7{g9hTH8L$I$A*u>2sLWl=80;p&eo2{{+71kDf2L3;J)*cfse`~-Z8(0(91dM~Pv1WhR^C8&{w`!+AF=1?E$J+q+lM=3xVN5SN'
    'jOEGfzOb>3wkwjWx8PnX;)^Hlsb$mz)rNHe>Siu)-U)0o;1xXN3C1Qdd85!miar|m46xGy<QtPr`7;5FNuX0aG|{?QC&E5CrDr(e'
    '{W*)u5wRNDiW2>2cDA4f6SU8Sq0ldZEk(PE>kgD}n*ny(;~_R<9-LpsQH|`LIDi5$1r`wFnvkzFrUwkFZjlb%lhGP65gtCV0%~vW'
    'E1<s-*gBR7=qw)S)2TqDt%`%sZh6B^pQvO;dvd}9X0Q?dH+;i<5Nl}38*z}{!`i>J&N|$uT21H*d}hy*VPq5D!ye#6G1TBb3m+)L'
    'H#R21+i2$>$8VTApBH-u?kD~zHyT@5lC#0`X&D?t7vsQi1>m-!Ed26&D5VxG$ZnN&xHzzo^obux0rpOE(TBrY;a+;+i%}P-5aCI-'
    'H1bG4aKCM8cBZ|1C8Aj|Vg(1E7vA*nt!QCWe*L~RhOl<9AN}tI3!m?=y(QMcZx}ta31~wid?xJ!-4}TV@s~IM^?LzB3w>M_<UHZF'
    'vwVF~jMGOBG~~EtNSJGkVGALv)HvLfP_}i_Q@9U?n8^2I(Rqv8(k@>^>9sW~f6q%$x7nDA!`I&CkKw!F3-u4zVgbI4uOr(0cuR#e'
    'EfJdFIE`^K#91)5)MoYw{Dg7<o_FDL)8Nl77m8dg@TD$quFbh!tY&OJWV2ykSz{mg6)XZEAIE%I5B)pc3vCW!H-S^P@+a76&;heW'
    'JfalF`?ikTJqve|pCG-m3>)@Py8`AwoDmTQjC&XwC)ow=C9o*26^8x}WKXzW+S~>$SIHO1!QCAYb`W-&^ETF?%kkaS8vu_o_Q)~O'
    'Hs1Jt7KbgqHUDDKE=WCM9hkcZy0bQr_n~}(os?nE*?4*-UFUWW>>BuLA$w#if8dR|Ju0{q`K)csLc?YLMx5S6osIy{=y;gj0cCcF'
    'q0}l}^9fiE_FAFmp%2{}n*iRQ!dh_ozr*#->v&ZO`0qNr7QpW-d#|-{2GNWA7tUAnkQ;tR!t2SNBL)virY<;lz}_TZJcJWq=r=C}'
    '3R|D;(>+)K76Ts_Z3#z}i(3|W@5cnL)4I7$V&Pb9CgVjOJdAV^b_;y;i`JTjim`yI!t_9Skq(v$RzOBjUa^Q3INBoueFR(&m<?r-'
    '-8a}ZQ+WO|MV}7q$-;PuV+Mfb*!-(Ff0FM$57ps;H_z4$F(zU<+vJ=8^#|wvWOH9~d|AS;fr;D*@fF;2`s(8S<*8_*#l7x7BnpR<'
    '4zUK=G3*WED0n`F_Qm~wT-$z&g*5@+!o6!?^Gfq;Rwpa2H=XX2$uu20Ck|C-MNIAA?+<GYeg*77jB<_zM3Z6-VIQZ@Vjl&rM$C;p'
    'zo0XRvB3`v6Ke?mcMJ2KtPw{mFN|^Ia`C<=fh!NmPud2}NtvziS^C9>HF9a~HaEmSa4q9Qcz9+ExDt5B7G(#yAz*hO?NO(B13V#v'
    'Y_LW<;x}NUSmXW^L$YA&s$e6zjR3h~deQ-|2ePAAI1XkFw|vb>2iTfF_`c#e0pm>RFwuMt<@KM;OpuM#Zv*#YI?v?~c<u>xYbl;x'
    '@K#wxy!PBO-h%H3OozySW}rhbhoT9J^B!u<<Od9f7$2MwmX!qe!juf!n-{ZNdgPH^YcU<5{diANXjlMl5Z;T?hw*gMi|Lon#zpoC'
    '55Jg3{5in0Ddh!tyArTC!S#i4t|BERv3+f~5Pu*SI{*hQ-*?nLDj0`kxU9<Y5Mi4o@+i5)&&h9;<1{5*#1usZ<6*Gg7hE%jsmRZP'
    'jNY#pm)i<k4%iF}HHqt^+_%C18B4&?8uP#Ak&l6V!aFDGbN@m6MhA}I*mJu9Jm%(9C&(pkrSS<_M!X7tE5JFAppR%5_ktr6et+K='
    'kvamO-N&%^XTHvSZirhsrp@J9tfPpNthPptuSYrFYVRH6L5J%BH=a`=9J?orH4QK{e?k3!iE&~a$~L4Mw;?5aUCT%|R>%n+G1xfd'
    '?{I%Qs5ZA}SR`TLS^;k${`{mk58({P+gY4e_*Gbo*fRACVsMXQric%Od@zhKHm8aU`v5jx!9rK!jPeE>{a`-;-?r6&>rL=O3O|pr'
    '<7d4pJPXzhWcN9aw{@#s8@1zBV1e!S<Y44+o(guj^u-m&k=1Vnu!b|3!_{JOuR^}sm0~PlQy7*3-)-~|f5eDcSPXJ22|j>j0LU>A'
    'ZvpnZAjV|!LB32uxdeUB<3}iqj@ioN1;9NoxHi0468ugeQn0xHH+MjIopU6Nt-=4uX>-4Wu`=Wd68WrBT9)Mn^dWK-;5Oi^PI?A@'
    'gyImees|=+WPgGCGyOnbE%>yaIWp)JVzvDJrLbGD7b#2AVO$FRFJL^heTdb{^2)Erm^g7ZN}mIkfopJn$&a#Ou(cZ-;y#<}D1MI{'
    '<$UBl{?7|95r-hQ)nHv7duE69rzi!0&qkPM5%JW`QD5tu#|C71xTO?$?@9RCobY%K=3;u1J0KqULarlH=Pu&t6^sRQ9Q~dQvT$K?'
    'fH9>{j7{O*?s3mR4>29co7<63)Obt-V>5X83CcO9xuOfMmG`;?cn!!X<!X@slw-SC7C@XC@iE~8(w#l+o!OIYx)<;j&_(bOp#K_u'
    '25~Fe9psAKKH@<FU>Cmm7M@~$+t0FH8Zcd_xEuIC%ZzYsg?%pV$NM^?55!o5S8b8Zk_?_O{tzLae}bIe8P?3>-YLU-v`)+pF<Xvt'
    'YD{O|kfUSVkA3EX@lehm5U=)tR}zn5F~SmWXZA^gu}pD&^VnlP_kl>Sv-O_5umMe^*;}}e<m0ipSNKz_6uX5ng6~myo&g&eN_>P~'
    'L!JIPm%!paYB~Ooc$G>~P|tC#!RBUU@55HrD&nn}>c7*v%6qU63pT#6)pdC+6tFPteeTcm*eV^C1RR|BD2{Kiyp?rmY!ZG%AHDZ5'
    'PGz9Yc^tLwbfIG|3!5;%W0rnlKYuHa!NdB%CWDN=oMw9WG2STGUgA1mSIhncZFn#yxe36xect}oPXPDZ5*J+rCZ(4vIBphqZ>v}e'
    'lZ-(YwgbY7w~`;4E%ohAKkBR1#vU#zz0GQ)^4w2N_>fI*k8{7TM8w(q5#R;&x#ipp?XFkExNi1<@HNL7wO~cqhGPYh1Ih7-IzZoq'
    'pL1nf<Wyskhc5G35!Xlk0vv_-{*H3X{20g=$O5+$z!iInh^wMrfGtIA`aPz6!ZiZ90KX6WHCQtJBg`-bo1fdVn+@_T%A;89M56o&'
    '+6>?r66jq6ISA~>3FFC>pB8+E#>Wmbv8z}D5OH5)1HP%e@zcWZF>c0e<Rj;)BE|u8lO3ZAT(5bB`<-wNmtcEwTrP3^=<ZQWL1o+<'
    ')&%_t@_n#<4L%o;k>MU+!}tlxD38U`dW{X1-=i2J@>Y!hvBJ<7#aZL&WovM|4SPy4p8=H`Mq`=9^+XI3_KNcIU^`Qa(ezQ~QMSlV'
    'zsNVixE-7W<`GPW1FXRmV;DzMX3Zsd_&%+RqypZgd;*o+2|iMa+p*@7KFAq+ws^+Tr5M~F@HFO0Sw1-W7B}G>N+o`4v)C2k(k;#r'
    'n^spOx7Xr}48F|~<AS-}ol2Grb}^Tazrow(YssFYP6Q}>kF9~20dY+i%TX||i1DclVg@T_`F_FgnJpe-J}xD`T`GHH@n<R@<v9jA'
    'xcNeUEEakIzJ>Tw1bYp8jInL`5n(AE;Li*BTEOAxHz?Ld>pzt2{x&M&&e#B^0%lT0Ob%;8_I@5)BR);G+s2$O#Vhh0T)E5<e^~ra'
    '=+6rCH@W>ui4RqWc}~MIEX-|Hm>+<Bt?J+#?jnElVtHQ7(V-la`N;#vf_xGEBJ7D*&M}g`5_p^0UyT2&h;@WKXYVCF^@dt0mGnr}'
    'y5~7Nr&?<$J6Ba26|e%5BG;>uBv-0+sZxVqjwEd>wMt`KQ9Mbh%KqnWCvUgAhRjNO`r2x}WZwn&r)uJVu0C4*JC#p7oei(E=fG>n'
    'Wp8tgjD@}&t}C_7kAv$1e!HwPtU;f{>)ON6Cv(QC>SpVv!YZZc{m=ukoE$bXRmUFwJIXR9Asb6e&7XV1)ZOxiaF)BozZr9IpLUv;'
    '(tH1ZR6&pES%b=`82A5qbsIrQS^uZ1Hr6{(t|rVs&nohYbTzIAUyGRJ?CN0pCSqaJxA#w?1OZKZdb3V%m3seb)%zP|elKr%t9}<1'
    'hHyQvbp5w_7T&7qQ%h38Tw{eQnAA9mwm84RWyIwGTyXELG=*2+_wp2ByVbFelVFL}`-L0+y-%GecBMg7IF2ed^<jWnF{k8O@qCN<'
    'x{ImzTOQ6gr;@vBg}fi-iC+_kY1(p{wFIp$tn3V+Okch5bnSts0(gjPBPyP8ZYO|7J4?0?ri}Dx%PQde@EV5)ATQ){cqJ%8si>@9'
    ';NDZXKU~K`YaAy0t!)4ukp5^JV*6+xj*4}dfL<*RlX!WU8kRCan-FVN(6x%)nI5c{Rh?m~Y~6}yo#oLw4C9GBg#F!sECir~`y<$f'
    'J=~`@?F2vChGOi@?wQrXRoFch+!F0GU1yuy-S*H8i_gDzVz}TMEpUIi3?XGL)*03^BG<yh`#T21mVa7jH($FBKL@K=ujlyCd``K2'
    'HWvxnkDt0jIP_MquZY6mRDBz(m7-HbRQ!t4k9^Fb2qAA#o_lI(e!0#Fmq>cJDZ%?yG@Y+Qf}{vT8`%Gd>Ev;R^&m4^3y=gu+yhp<'
    'EJFMIJwXL9j2e~njGra?J*-=X#Juc_pvDx#5j<Rkp;KPki6IGY>lh5=l)PW=kg0|3Q>ENHRFgl;u3p)?(r)K}D$1_fkSfZyA^Ekc'
    'SNG)F&Xc#*dPS+$c5<y!Z%FkD{^x8}NpY)E<Fh8$(bcEt<eGR%^ncwnR5G6>mv^!rrR}7~7OrCDrXN<l*;9dSFLy;n;&O-05P9Vf'
    'h-F^*j*%gjQQIN1vsWZ;eFwIC%c@~Ov_*xHUc)Mh->U_`RSHrS?!Usuf!T+x6^|w-$SiGQOT?rwx|LViP%{cO?nD`G`S->Y5En9u'
    'Fuv<Mvfg6UCMk&nu&<h!f8I<0W;SMU=HIF83rg$B#%N0_eN~?u)8Fz$FB%u#;nRP|*BCGUX*_>y5VK)iw$ZIxFMw%>Z8$X+m5I@P'
    'PWsbm3NG0`w2s&giKZFG2rICG>-5+*dN8NpK8dGCa6vGZDZ)R+K6IstaM7_6Z6y`h5oUF%aSdgygV9C{k5@sr5=-b#@%;mSCD(l2'
    '{D-P=9c5H0f3+sK*$QK`Ma4L)4qxP1j=!r4=T%0c%D$))I1x+c)f#)yJN@La<8`ICYCd89$n1$q7i8q<^1o%>*PmjqsHuWA*I;#3'
    'D<b(gc8R^fejUMtr>r8JM=gG;RDZ8p3T^yG2&~F1XT@?RoJV9>RGO-oa1V&BmaAFvOe2g7BXroLh`PJ5cvSGM(jD(#okoR;W^4B5'
    'hOnXo)_zM_5UPHEJJuNB88%NM4MGNc%qub}%H4`_K1_zN8-l7P(Y5T+O~A7*j8RimnONqxiuiKXeZ(p$dKIc@sG@ADN1s(Ct~Qlp'
    '-c*Li;7}x|&znfv!#PG_-;au+COKF`a946(@eMkL8CoG*l&yjPH&;h|on+abil|B6I73<UgqkX;+G<l|fQm|_Lf4<~9U!wJlNMp6'
    '7##<*qGr34?7{Q?hofN1*KqhLD+K3x=I(%U!LyHePmGugKZIEtA=_u0GOKrHW2!?b_htCiE7*jIRf6o=qeEGrDa*zqeSHpj^&mBv'
    'T@a#inZo-$$JEHgs|k?`!F<5hu&x$K71e@xZDmYNY#>ki+v_#D2VVmL>+-MAg?moha8LTGP+c^Vy?uViDY^}MjhQ`OrLv=HE@R5z'
    'a_@47=RC%38uJT&-u^emJp>&fYQ&FeEz|g7Zl<qOv#aD9%FBGU*fB4!E~9OSoB|hfleP*~PY?8~8+|?*b*w$WAN_u<JS6IAyqX!%'
    'OT6w*V?MODCFoqTRYip>LAL(ln_td#<RU63siVb+t`zZqv+LM71e6ymD6zu1khy$K!2Yx_;*1r%6g|RdGiLKJoAacMcO;^@0>8XR'
    'xpR3&8+G#zm$#~JUOkt8Z3x#(7C{?O1tf#4rRd!_)XMZ9D?HKOg+EZK5b)NO<3U(c@WHE`Vw9>e5u4y%lp}s5OAp*%tzBWiJFrK+'
    'O1_8Us41W@C@1AgL!u;j3<k*_eYX4dS^CO9*~T@ZXLAa|zfy{2X!6X0tY1Wz1YY|dnbh)o0yV0@eXl><7wiI750an3h(3!R0+m7P'
    '>!JVTRe^4`$(~VAG4vq^n`M#7wyb64;$vnMD~x(uWhSZ#Pdd_%cOSzlK&tLjx>zPvv9YScH(M<2y*6eUumZ4`XRkp=pI&uQrr#-x'
    'R%4Sg!{)|wIKrcs=d0!&uER#pvQO>tEFWd%!FMK;=drl<#J`I4S-P&*O0`Y}^l(_{U##3r89O;z6qSX)v5E`)rj9o5=0)YbS9W5*'
    'L~}dJzFnrBasJhEBqyZ%U>iWrgp8sccuw`o1!V9lYzN67|IOcn>-p<zO=5OKlfcI1_GG*kpJDRHK9fJ=@$G(BdM<mfxSuY@jTNlR'
    'lrWX9?%!mce~vv*-wM3Ns#!?}H&{6+I`3GPXbLo&s{3-8#7bD=9wzuXS*5RU<<;<_n=hhD{I;lI!i=sC_GDl23eK??dJVE0;?W@7'
    '#==}%#n?o3Z%<{_z0@>|bAkEia|WMlPD&w$Rs(&5YivjtM76hBC0iAek1IV>i+Po|UOZz=4aMK^HeP#T_t*&=HMoSV3W0@8#GGuz'
    '%KW)Z<{x{&<rfiJ`EBk@*1_hZUl3tJy0%=A{*TWU_U`}knW9SjPtPmw3#$P5{dqs`-M_i6<$JxY$M1VtRN|X*KAy|ZKByVK?bC@u'
    ')<X6;r=}1ZhKaH27eDh;vpnZM55OJEy{oJFX9+Wj2KBsatEkp3hpxqSqSB_+d`{WDw`-pqi}T9hzrB{<7yM2I$C!_!g8Xb*Zd!j#'
    '!f#_0*PO7c<4RpJ9E*}~0c=E7B>YG{R!vU_j7$?;Q-*2LZi?$mbFY4{X0EZr4hn2aoXQ2PnOEQIYUzl$=?=4XIEG@+%f1DlO?xkR'
    '8(|EAQTf3Mc@-#D{c!xoxpe6mK-O7FT^#f^*Z6e~gw0A=ufS79MJrW~(^~AY+F$`3i*+(Au5Yr(x<09L8>>SchMRde@}|^1fR!@a'
    '3wEmbee!Vy&u06G*>fB}?{MEo#DD4F9A1q`p?|7WyZuv#1IvoCDl$>=|2@0TFy%j2s*l6pQXc#;2&~47xEzW-Evl$ZnO9Mlb&0-K'
    'tbB-#Uh*HnjXJi_V-{Y`eIesghIF}?@gnoN<e!;;)ur#Bf5Ck2+#bzKnf#*q80I`Sc|3#rL{TXqzUG`d2k^Qo@W|>S-`5%OQjFIO'
    'D*{vJyh~ISnOJdj3~bg>glU%8F@sF&mAg&yN(Ui}J08b@&!e4ZozO*Ax`i<-st)v?_aDD1Np!o3lLdfp%zzJUY!+_byWJ~{SBc!B'
    'x*X*`$AQ#MYfuW1s=RW}O9u=oZ-<i<`}+Nm5=$2Qfx7Ne)dk1cJyq<H=oE~~_HVX6inJc@8d>h%bc~*Zu~JN3PzA>i&)@u>It(eL'
    '7E*}5uO6BI;m3tx+Qk4a&r_7%Q<<`gBLyo%Smk`1Y!g<XK6yNns?azWy-yg&FYFz~voYN=1uRZuBK!zG55Ion!9S;riD!V`tu@Z6'
    'j>>FBxSJohOm_BRuPVg%^DgV2dKJ(9_PYFs*O_g^_X^znUfscb1)X@|n)<bL&<%E;?l6|L#RFT|dcVmX_%!@F<R?oX(Rk%CiwjT%'
    '5FSQD6&;dVN>L79-+WQ28n8IzisXnYAqe+jb?+1Rn__5^T3+)XKCi1ehCNXX0kL+u+JxdUFy2RgI1Q`|+Cju$TTEl(criwbYX|my'
    'mLFn69jy#Q{t(wRWr_=5w??JdLmn@puh!_PEUgN%B08+$GgvjvQh%LZG+uW_D*I%K6lO0^4fm)!@x5B<ty|kVMbsr#N@wM<Ul^+l'
    'YXy5tT$D~g5FM>=9mEA+ByPw%*Gj%y{i##%trOnE&I?#8Pv%|aM)cI^YaSkZ7Q5x~Qn&`jTYhGXSLiW0E>dvptI+V&4f@LI`wt!E'
    'Jm&N)uH9nyAM3(mIjHch@~FYSX8nG(C~mpO{1)<A>b5AK;36sp*|U+m9$A&Ktdo3$t|6zVvX^gb*!nH@{@&fVw*hNWrF79niif*h'
    'd^6{HtfRmvKKEWB2783%I9Po~6|_Z6<Byo;C#=G&r7S!oj#ogIIy9M|skXRoZZ5^X3QU9hYD>6(@70Q|0zdzH#kcw2xqONDey)Hk'
    'x<6}0N<0$r2kEU#^;>spVK3UE!>0GjQ@Pxq=W+tL3oz}I)@)UJ){%6HcfsWyp1eY`s1$_vj$0;Mpo>S&$CoG@SPk7^o$>mfb!W0F'
    'PcBm;4qw9O3}3QSap>Cbaz#hBzwc{n&#S9Lr#yG8JjH!N|IfQ(Ddul%Ggc`ou*p02fqnVIo^ZRs)=!*pbj#xmroc%*e7)nh`@k9<'
    'SQkFpzu=$e*cS&AVnv@SmpVH{CsB`M_C3aM-4h=RtGrG0_VHWwZIOd3y&iy{#uAF??Kxl%og#<C_MJLKChVk#nBu=b<>Sipa*&q;'
    '&gAl|mO7=2E->m;GO+`x_C4Ph@zWG4KDQeVo$yfjF2Jn0jTZVPc-XhRS<Z)nJN&8JxrZlVFy29@R;8@W2TN6^cdYnld%$F2$+7f5'
    '>QwaeSC@*fZ7lWzbp!GD@#lN4FX#*M(^<gA7yQ3nE@diCr}+6)D%2OXy6wNo;9THV)JL#=l@gE0{ftKyr_<QySij^?ujQD3sT7MJ'
    'q)PgL<z5x4&Skk@)`@Ctu9J1MA-d-B3jNX%%%Zybn;&A;#QA<m1&)16v^V^7nHIoah`2h%5wK*l<O?OWR7wQ0r;FGK8>`1k*WO|^'
    'X4QVNc%Hgj0*_?RW|i1@3^HK234T=_;j6Irn6Nm&TRvfX0<H<Z9DGlP<wLYrJ(aKbbhk#iB+R5`@cAmozG#DydzE7r;Q~8UsS`+4'
    '1+#I8_4b}ZE~qN|T0Z@Z%5}O?Z@JlEURL5f3H%%CdJj1_cIAuMSf1m<_zCDJa-b{obA;nUUXd@b2+tX|c)6N5L4;QbQw*@22cnam'
    'Zd<H0U#Xaj4_W?Njd>g`$9lzSH06_%*fr>%g>4(l!j?AiSZbM$=*JU0c-In(9g^?kaR+{w><=C6upZTS-%iiVJGq4oBiVi9wxt+#'
    '{x#(+9+~?k{uS&VaYwy8u5xasY&*#=QeJX^$3qwS9xPRZxmWSzBECL6CNyPhQ$9I{%^~jsVz#u@IY-?+D(f&Busoxf_qM;h<y|Jd'
    'VQ(Yp6P<GT7&pMZ$-DT%BCpy@U6xk`y9&OcdSp2xJSj(JRp%lG$>aGH7lOG;Hp65kTYC=*KhAuW=t5xSq5QC4;tO;VM&1?9Pb$f~'
    'NwqGG6>T7_C326U=v+v>=UeC5PwS38WY4hA18gnRiBhh$d?+s9k5*v^{`JFL?{rd8Ul;j;KOgQ&W!lqwZm;C+eXD=tlJAFaW-jtr'
    'c2G8UkYE=*#%nKm-CAF*x_CUhv3%pQoOi#S>IU}ghIs&9pV2B#<#|8(sW=s_`7vKluq>0w5<lT-T;g_r;Bt+>KdtFoM~jL120Rgq'
    'e4FrN<*o#7N3bMxl1*2w&I&jWV2@JVsHo?2fVW{DpX9Do{$14gE&uLtR#EqdF{uB~4`|K1%}R&$@=liMTRD0aJA*NQ$?A%DId=a3'
    'G==x_6T|-D5Lb4ZnEnqf6vmRxS62R^#2#@R^8TqpWwp|9z0xU8lDeg5zn7JMR%+!Al4_$-Q&m}V6?Nx0uJ6iztuCobZRdV|N=ilf'
    'tSD7i+WNImzfq}w$~9%{RqB;$t@63`9Usd|&)MmJ9uoII)93rCu%Q-iPP(Z5$vgAD*F}CiG4`!4h}lVT`r!{Jno{gQ3)?}8@_VC`'
    'reyW*FH+u7Mc9^iney(#HnWKsD<m6<zs(de=cp*t1^yuK0Y7V{*I1V$Kgof*BtehE(tQ{BT074Fzf;#xtm0Q&<>T|J(W`U~jjjAY'
    ';%?gjUoKxpFfY&#E7&rAzoS!5!#(TJY`3t*MzUAOI?t_AEi2jXP6caCDo$G=du&#x5}sb+xA|vJ;{WDZYik+P9rAbS_j`>`+b6~J'
    'K=1s)B4J}tj$jM!-gD2#K=F+y=o9$K=rz}QERWULX4_8XIa=Yfh93FgK5{>m?mu4*L1(P%to_roh0oX|Y(B?)O;|Tqkj?_eC)gqH'
    'O%?1WcEKhlcKU(OGNsRy?jx%g;F8H`r65+u7#PF&*oi$r90s4|htZFprFt!XfARk~md@ydN4(Y;bniUhFkKrh_*m%FGqPQT4fyFU'
    'Pj;aA^uAr;v*`2zT>GaTsUnB-9JP;^{5{ciEU6?X@E*^>a^H+&20m?77l}tD{n8%RlYi}o^0%i;h>m?;w;hO@ZTLKPX0zIooCp2>'
    'Q<~#`+mT8-g<bSsQqrpo?A-y@9cvO;#~XhC-s=AC#8&j}rIRgT&Xzend#}p9)Q<4&rzPr6D?c3wK3_NS#Jb;YINlSmiifB2^r@be'
    '>TxOWi98AAwmMO{zxa9n82h9Xr_guk7mT^Hx)%Ce@OQ0nLSFI{Cf|L6x-8rIpPt_@=JMuq)>5DQk^ngw`hBY!5k}cW(;>(n)v}eI'
    'FWM?pzgnSuqH9i6L#hZ}EKV)pCnb&PWV;8f7oC8(-#$_2u3LD$vBTOK3GOqvs{Her*QV1%FkgGXJPX>UHGLK3J(zIa`exq{=TW>B'
    '^)Nq$g16L-*$E(c>Vz00p0ZIduT{DGd%kMXDam7o&t9YUo}CWU{`|3J59E|Eqp)|Q)v+W4tt*}uWTWno?$Kx1>6C*>GAh}RqNYH?'
    'TIU#Zi2vd<#QZXW-$#SDRy4KrB_i(kHZ^ngXPITTqnLC4#U}?T0bL`12EKuR8A_0Fn|kB;n$_dC*{Rc7c+9Bwv8QtW8l)q%Ip!X0'
    '_ZCkQM;-r%vE*Yf*0rejR~Z)u9uz9#wg2-q=3f>8wlf{ad%%@|3uW9t81JHFS6EE|%Hfrr+*aJvcn-;zc+cTh_?yyxu~UjcuFGRX'
    'o@XQ93Ss?#D}ilxv3(JI6YSCNYxkS3_t^=?Aiv-Crkhydkn#Vv7L1<YTLv1uuV*8|J6+rdJP8bI<P!3`eJwOQO}HLUL+XKVIAUK<'
    '4Nm~T`Q?74^n+c`qy8hpuM5Wc!F|BDu=RoU;Nu={8K=zgQYLyw#8|$sxz_Hg#d-)?8*cw->&W*4_olDEdK&}gym##N;dZo6ewH<?'
    '%f%DFdT8_XXh}5zT2hLwi1<t1e}J4D*9viut6xHfJ>VH{@{(gV%)#CL6`i`0d1YUf`)Nhs-9((gGzY)zJ(c`qT|7aOo${gNeNfa('
    'u$Epv;M}*@FqV136FiQpdunEYb@KZF-nsnUT54jvI>SeEL%EM5bw{UR>*{V?#;t3q_#1Fj@pq6iJ6xQ6Wy-)c&6WcEHgyk`5Wntj'
    'eAtA4_TAi8mpP`cim?H&#9B}mS9J{iD8`v{UHBVxP6Zv{d{q0Vc>~4(eht3IH3Uyo@AkS9uHU{Lf=&*iJPgQon8yy;3E#h;_=TrN'
    '4_IE1_*fqAf3xYdha8h*`~bN2B0-#hJtsfejnY@Ph2Q)G=Qe+;XK3YIgP&MCDzA%;a*IB@<Oe{P-g_FNO8I#SohoH4VeH_`5!)bk'
    '!+W&R)=Mw=Jg>Fc7Ci}3g-(HR&8b`TCH(MS%;Ql}<sbI%+Z?1zDDqA3_Y-*jyS`4)mI5A8BH!2~PCIgEVY!_dd}+LtSk0Ko=@S-2'
    'o*4psE3XNjF7m{95ZZm~scaBWz;8U67wq*u1&sL^>DL+MZrjbe`8Jm6p5iyi1NtD>l%rA+n<Qv=aDCay(E-|bu)Wx0^mZNJ547!F'
    'crU-MJjR2iU+TDLGhBb*;aJ;j89i70kK=NB6<n9YxHPBoKEPVIPA6ggKk%6ut#xm2RQdmSLPjUu;yR!$0{$0`(C)X3wYJ{J#q0Ec'
    'lfmEWKuxf{q6gu9{jg@e)eyC*vyh%e^{(Jc6TWsZ&PzHn-}a5Z5R9Krmg2W|yw|+5dQ?$k`;$*$eF0+M@C27l!p9hl*f_u!vc9#^'
    'KhE!(VQvWbT#HoFpK^Q`<QmqoncyByR>vPOg6`5>^oo#ejEx@X#4L*A5r(T`jsv*gZCjn-zTg*XAvb!vUr{s8=N9)~EDvx@-gTs?'
    'zejlj8Bo0bhWwC?zSvyI(>FZPstMUZTaR&n;LiLWx=UOD>*p~K)b9bOM*j5n`TTTbK1b0fmf$@B8?lpMR{K)VDA)$Mhq_Dn*<_~*'
    '0k;?;PdRP}5!ihR?-e6<-*&8u&{dq%1W&ACI(&b(Argxv!hC$0>e%aSt#rj+?a!rqhrlr|aL>}1-u61Ly9T?$PBZJ%{Q}J8j`Est'
    'R!40WbsXV0d1g7J0ogX}<Eo6h6V-zKUaX~DpJ7}bYb_nnt}KkMY8hxV@_kf`y%%3+z2EsAsWujQpI+XtpyoOLfAH&hZ9m3#frG=?'
    'Ro4JKUqu@&PH(6EDA$l9$GqWj26Kb0HDb*oKVIr9`IB!b=OQaGH~l?7NxovhbMKPcn;W`Y^s;>S8K~oQl2n~~(oEuJc+5bO$A^$d'
    '#^MAc1%4;EXJ4cIwKrL&F9`&kMI35W#Ga62^*2Y=S#E0V+l(kq#$!9>FOB5*dM-};1X=&-{lE98tvv4S(#hO5o_P23y?@|X#TRD&'
    '{eG~zspadRc;?@&<-fw?{%#EXn??34_Qp?<0=`K#pA?hG`|C))b?i4nTU+LNc+w^1YwepOgS|iL8NVL<MT#|iFSh4b%qyN?&+EV2'
    'YMu*0yuk7un3t{;C&cbcJ;Tb*tP-Xqn}L{K$U<=vE9eNux3ITwKs~zrf55hQtVO&)JDUD!9H3WpavjJtowr~DPn@rskKe8zET8@#'
    'xfSD7IH%H@B%`?Zw5wPnn|wLdEv?U+UU59`_W=hF7Fc`#vNw7S<dGdSb@;>cim^-XY0K&*BH-PxN-$X@f8ZBAux*>)?#EBNbg}M1'
    'tlyvSRjScur`mtR)Osw=bQm!^eks0D>W<$eaAdVSkJrzbg2iHCUimR60vnjCQj8aCV97S(sfYLce~hKRJ!4URMvKME@np(yPxmb4'
    '4lk@vf_=H;Ph%4~_;I^jSMxhY5Z8@}o4)zw(&v7TGvv=en*hF@#R!UViPwLRy@<V}Z}>_WuDb^!eyR=F=e(EXy4a7<-ivutoC0tQ'
    ';-L%1@kc*AZ=_e!pKWL^52GKrNnG@&=j#-D&-~fJc-8vbHF>K;?o_^UlwL@=43?8A<@<+Q#1`+dL5%nJcwNr-YZKZh{ALi~aFV;)'
    '6Lz&uli&B!7{1Eu^UgDV-UIv`<L+3?yD8mM!8(gXe5>8}>*!l&SidgVd93jWQt@qBI6nOBw>AC*>{G7m{TqLPb!>Z4?_R8<jP+pZ'
    'b8gu9MWi4LZ#9avM&x(?eBV+{H_KPTZ>*8O2wi15L3K4dUc;RHtXqHkoX|0sRg7nSzkhzOcv<mLhcGr$mTB=iKMh&v0mw=ogZ%9?'
    'C*UrurW|9`Klw!dg~-^$R7sd^q*_9hzYFNl%g%EWKl?=RsS&FkK|Uz*2F>qrSz)($zL8FGWPh6z>N#+6jDPY|ATI)6&({^~%fNj4'
    '-^8Y=mIz~NSf^0tSp4}4*7_(v#Z5UcyP#d;z9OT#F|Y;bU;kvoep`=T$^HvJ+ieD;QV$u~PC7jszg=Pz*tE{A!{`sb(8d@QUrQD{'
    '8=BZ({C9B|{DueQ5hxD^aUPwx{-{6QvvtLD6drqTfVJ&9+Fh{c-4w?vz5!+d9M-~qtC+sw5yw!-2Y%BYeRlFETZ=VE@B0^R|IPh_'
    'aXkO@{Cr)@WB=RzWwuUXx!u8(a_zv~bS*son``?2Qul7nscPNd;0NleE<nlNUc47e1r!5@!<@jp>EhrDa!?XYR6c!=F#&}{SJw0V'
    '->&NSV%N@!5$0hWe&cLBy3?yI2Xgb*|3-QM{`{Zt0jvdd>eUzah#oHaJ<P+WSqy0Y*LU2~%gMgVmxmZioA4esFU}Xaw9v8d4v#&r'
    '+Oy-e2e-4j;r?&<x5bBB)E%$;*2l5G>c#FZW<qZb*Ruj0hV?NR8|(X?PFLRGx!axGEO}gn+c<Y*?X@;w)lHDWF0_r0x4ILT0$r0t'
    'Sks98T3WxuHGj&#<L7Cg_0j$f+8kVGaNj%FW!z8l9UC|M;<et`60$qr#=i#q!23m9pWWm`*BrCX^ke_C2>qP1*KNXW-^QQ)ybG$w'
    'a{YgUZurAlEw|`jZEDqrzq|2lC*yhEk@I@*-nwZ@-TB@o0L|{miMA6q(kEb?l=s=eSi9Emj4ktt0$u(&(0k-}vG*nxANddNscU%{'
    '4!WcxR>WLl9dJcEos3V8x)<-f<$olNAGYn-F7w>>(Bs3|`5qqYM}BW#^AYjhiWqP@KF_PGCMQM}{wPa(>$uwIS9-cmIXYc)Tif%y'
    '`5oKyek3E?7Nx+OJXZv;Q`*$hqF)JXiO?rinxF9^-`~T<?SApTB)n7XSpD_B9_YRHzHWZZrkB>xr~Ivky7=>XVI9Ou3t-;?@6`gh'
    'TZ*J(vFiA(m^67q*P7vP_8d<9%RwgNxmTVbW4>zg==`qxznx#%JFkC0Ui3echMyJv&*Z;2=YqE+EeH2i#+Uq`Z~W7HXY+YmpKy^u'
    'cVSMFwTHW^9^lb-qT%T(yZPM!^S5nLi)&65`m7pR*UNcF`F2}t`}wd=ig!&P<izt>z_RSt$)~uqKj+m$J}uReH|pdK&%yhRF+<Ml'
    '7oI=R>_xrC5PI>8PL}5bf5&y2SD${`3B%7#PS({Af9)T~<3`vS9(~UTj9DGN&~h`4wHVsmw|e;3?U!j|zpv}Svu=ML(BY!39hu2Z'
    '9WurT5jz$lkNvGPJ^5~5cX{c&=Vm({RZsdcPCCM#2w*#U;zun0d%~UwO#S!#C2rc~8D4cBJj36B?d{e3!*c#Vf45&RhjFoc`$by^'
    '_gnD$9o)^`K5p>0z5Z=mT<@d%_>1%BbQWLI?ksqGt^IjB{M&?2rt8abx2G?AbaL(0$Ky}ec=R=9`d4(-^nK{g$!Pl<g00rZUg0x|'
    '>-Pb6{Cd7To;JXm-8np$!sE{X)7)80+wPplMZ5PjzdQ9YMK`g8?7O%+pTL2!%VrNl{%QR(n0s`cZrbIW^1eUc=#<y0U32%*PMj<C'
    '+UcgJ_s*@U>;K(h3bf74`LFs54OGL}@S#Gi%zaOijDCkb-dzYX4E_J%Y5zdh{&(@(*6-OqgXcRxIXTAFrWx8#j2=7r_cg|jc@OWa'
    'FE&B*yw^cYX}vQ)+0I7a((hYeJEZ;U+S3kwJV1+s9!WmhPaK0c{ng+MhHGeJ?qA~iA6Qejy6yYvT8BUA!9;n_j<DD34&%lBSQqX;'
    ')*j^+G<WhP{@Lc3eD~EfG0djNW-|q|7mMYSx$oxAb=duDY#ikPPK1oQeqo%~>9P6Ux87KKatH6WxD@RijvGGsB+2IIeM86Jal}_U'
    'rIXo!|0jInZ2!Hl58k;j`?hlPyKg?d={45L`J;`E;#t8vZ}DLs{}OTPah+gJFW8{{`0;9xmvYNd;4vAX!(`U@{9n8-F44AauZ3+h'
    '`L3;V`?|MGe0bKYyYUgsS+%3C=Nqj1ilcBncfND8XItOS>hf#rgU)GtA|cPTcX-Et(Db9Juei0PrOr;f)^Bg~M>65|_gQtbU8Ekq'
    '!u)3Oc=x%!c<pV|*<qYUIo`T-I?ldft?P5|o*$oriuvbQYu@@W{sHVHueaZPjxDbpi_I55!dKe8`4fseepQ?Z$#KRJC+#udQ##7g'
    'FK|Sh@P!}m(%AE^tA$Q`=T{uj7vzif@1E~w()Z)s@df-jPnh?$>Ym@!top)r?bx#h>96VeFc)t>&(g2wTHQJOMxOR)a9wsi0kCfz'
    '<2ugf7)fmEys*AkYNwSW_JOnTum|wpt`TiU-XHSU9s7d!diXL09c5VYk(85nIP1>dZhLeg_H6p%aQkw0>i2uR%9uO*{*Cs;V;{q~'
    '(cA4^VQ(YE68F~I&^7wgRE%HdKiHN30M1S05g$Eqvx&sR6Xv5e7%sip)V|QI3uI4zC*DR6V5k1ZK5^V<!vC$@!;!d$&t^;n?``$%'
    '{F*)?r&~X*KcC+v@Z(;N{#QBC<k9rbcevlnm7fpGFY>RSbCdLXF%GB0-@gB2-sJt~U*#68tNZ!t$NDZ$+x;}>i{EMLK(2DBnEV}Y'
    'HFSjishhlxn;pz;-j;^EdWwFm-g*6%9KZGpyVtjB_<S{a{?eP|zgs`&*X^|~rtO`_{d4gDJJ0O(+`5gi!5)1t=p)8_v>A`Z!rzVe'
    '2FT+teEGJ@miOdXSDSs{apzh3_&wQIyYowLFm3~O{j9{_U2L)K0fEmIW3k)+z_0Q<#=I3?NB!rV{??Z1;=0%?s_l)DcC`34{>x*('
    '-{QrW9QzR-ZhA51y0G7a=y})qF<z@b`l&ix#`_V#GdVUd>aMR@=MU+{u(^+}uY<dsr~j|t$*^y>|EtLty!y%;8;|$2xcby@KPTJv'
    'jJlWwuX9OoPQ>ZIS#ST0c})oSZJ=Lc{A$d8$`NR6F&>kYif!2R)#7&2jgE2ce5QdI(P3Y@fh;UQ_WP9g7JKn-blXm3Z2Lnz#u&VR'
    'Oo{zg&zQ3VvaU!6z2@d($Cv#cr&r&KQ3&_=k;hswufN-4q>-mb`6Pi?V64vLSdTRM2&?N@rEzZr*S8)Fd@^!d@BjI|&q6avH)>=0'
    '_weu|JUQT@TWsp_9{eP_-L3w+-|x>C|7~h&0Mqtk+E+dQ{rvKn%dyup`U{5l-C%`K6}T+KT$YvA_9DfY=vP|?{vPw(pTFT+Il|m^'
    ';4N}rzkl6NzxQd=7wg&swehdz@n7kX{&Vy_&n<0xuc40m%2!x><ki*Q=enTZLlJE2@)dK%+Pr-GjJ4g7lU{SYSO4jH#N?;-_|1CI'
    'hk1WZRKhjk9ZlPH_5AXM^=k3Ey`Kx#o;T)7^!kH$K8r`W3g3MqgFbLgo@d+p&HUZ;v|BdkHS5(5h!glOVpjXS`cKyPrMK~eHJ*$u'
    ';`nQh5vQBZ7u?+2W7#{DWxvoThx9zaFHMhKyp#Q#@gN=$V!w(8AOEMm;QlO+-^Rn5z3W|cIqXjX`W~?E&BGqTIF|tH_Fhref0d_u'
    '?yD|So~O^}$#i|2IFBFEr;y^$@qCH(QWumBZT-c=v+I0z-F*${ePm)kWV8W*&z6TD_-lZpR@-0u?mSmpe!ri~IghEdH7@z1oR%if'
    '^U`0_<ka>UEgG57lbs{58!@)G?eg&uC)`_SBj;Ygw(RHEJ^p*Xuh*9?{{3Ij`?U_i9`@0Hl#A2#ne1Yok7&DWrz2~0+{8F_-iu{5'
    'Usiw2m+GE>!`y9O@(1x?v=PM#&SCh?Wg6x<EYhgyL-6|4{vT!Hxv7<E>}XGF*0wI&HG&?)83(+_Dz9y@A3P)fG3S77^?&#o`{HlB'
    '=jObQyr<1(0l#bQi+lMRT_3LYZ>m4x?MFKP+RN)l{XVRzO~hll+%-1uZ#wziJ!jLN75=WLH(+l^><uz$_2l2>(Y3V-ZLj%348FbR'
    '>QAwA#2OvOz0!XD$2^cucHL@D=GC>=edK{I$@W(qgZ`6l-@sER;3wQ;lZSiz{ki-7%Hi_ii;QVMv-Xd3#o)X_X7aitucHw<<oRdk'
    'dQMk4%Ior)7|N9|`gb0S!h<-v4ElPx@6T))$fxTX`g)byz<oU%@&4`D+o%7#$2rwEnRu&rdb-hguRpCg!PwDtzQxUMLVNL+$K29+'
    'h4#poTo+!y+vx6Ft}pf+ZtaPy?Tm55_6+;^Mg4vMtap0*>HH``nPT57Jlkdt#vkPQvvXfh;{6Wr%O(9oZp6JiZD&L@n6K%v+uY;u'
    'eMPdr#>_!CbDjGL6Kbzdew#DGan=a?Vl;8AuC_It<@a#ubrwP|r|5h9v*lBa$MP6QFCQ-+sh0%vb3CE_H@)Wjt+xBiJ$wD3pWtr2'
    'Wz&Zc*Vp)Fu<!a1NA>3qHu$Nh$0Z!eEaJVNP!2v{nw-Lj*VLcdo}UkVJ3E}cdaDJ&IMKbBPQN~g^F|l1;JqEE^^4cmKsnsciTbcR'
    '_sR7vxi9rE{E9e7$mipWQI`$mebn?1;P=Gkf>xYxZe+lF4)All=ld?0mK5>!7CYknu)CL+`KP+1UQN%v9F_7mKjao;dh9#@spjw-'
    '-!GQK9xa2}1U#SP`)mP@FZsFr^xX$@2lV7|o-aScem|L846x0^<uiA$buBml__ZdYccv@e?@N_<55I<nn*P9AGu}FxxAm{XdziGb'
    'jp{$D1>5qz8U@-Q@x!_>lvBFgi%0R?wZu0j%iXmej{BCH=ZJ`1cy8-TYke(_3|Ncjbploqo|cPa^S3);yZR4n%g}d+I_V*Oe(8bz'
    'P2OG5rf&K4u|0@!k3J^4^_?!w;;(6;?WcW{51lWu`8Ue9a8cB}hvaoOQe(Tmc!PaB((8}nylubfTdwb;HUFtUR6BPO@d(f&&6z|m'
    'y<SmW|EhbkykD=^`a!sVyT9KQd%QPi^9!GM(@`$Yxod5#VcvA}SvP0qOFbCYfZU<~7W)ih8J%ox<5W!_edco;y79~KyDYGe4(8yu'
    'u?Q1udJ$t_uhKH~v9|NSh@Uq-VYhc<{Y^eX-qgW^P2ujp<w3WY39xN`82X#P`l@B#&j)qx??1fjmWLtyO&$i${rOJg|6OeQ^`{sx'
    'ua|CrUM+61<{$Nj#(jUCAF<C%lRmED^=G#_!cJE7bNsG;6P{c3J%^?7AxenN0DJu$Z}&q!bA|K6K(5?s<ZwM$+i=6%_i|^x`wG9@'
    '|95}keeAX9@+bzeFqED5{Itz|-*PmDalqn!&J5;fVLkK)XYcxE)7Pl&W!~X}ZuV}|r+zRCrm3s^f=R#J-QD#xe!K3!_MGnSS8nDj'
    'w*NK0>w9O_<{)E!DdwX{cjPYCg0wT8+8p|=|2MwkU9W%sb;hvVok!ivdv5H7)@Hcolhej`-`(|hx%{<O?>Yl=kURItFVy%s7~t)5'
    '-sWU)|0ah6dFTNz@*W%<Q!k3^Tr;2%ZgX9Gixgcv^!_t`s6YAc5A4~f>n-;wVjrvn=DTuQm6|;Qt^8kKYXW-nlkUu-kbhreYEA!*'
    '>ufGI7cs{;0{v1%nw{LWLl)-4I_x{~`0Z7W_(m_E>%Q#z)90Mlt-pS+|KoeV*t9?W&42j*;k>MtCYqeG`+WVp9e=bjtsnm80pC21'
    '?fj67#Pi%f6W&kj2R=a?1?TeJ%g1ZvXNS8Rf8|WaxdkV{WxU74cV7S7{whs9!l1v(4ttN@sh$5H^%CvNkk+<t^5hOU+xuGMag#~c'
    '+~aOuL4TfYTi5Z&8L54rdK;IzTkrO5HY@5G>`i!`D?9yK+k0pBY+LL4Wp=Iq=bFB*Cs8{iTHxzWwvT=DeP1)qLhP_Z>x(TojbP8p'
    'rvH2GNw+gb-_i1l4VO&}qFo2q2fJU}uCBEGef77#>+3uTJUfZc2@!yAzvk?AH42#DzisqUTLajf>*;!q?eABufA>%CzP}Hi*Mb=N'
    'FYB7W@8kM2)}MZ%kw5m-{4TRveb)F{BkA<?t^RS~`|kA+;dPT82FmaBMnS)qaK8HD?$__O^}u)W<<+Oxues&eyzA5TsAo^fKKgaP'
    '|HZopzU0-t{k3@OHWw!ayORkhUqUb0C->;`yAPnt_vPR9(5|A~_uD)}ZDR{JyQ<0gh4&|m?|3$7=G8PYgPPA$eUSGt>~Y!f=(RW4'
    'qgeJBac$%Kq!N5j>~d6D$?tkUthXFvK4CM93Ha>URUgHU8~Yi~g26p7uq!uwzTmI7D-8{2!-0;Do4&UA_f)9x=f?M_4EuzDtfWpG'
    'o5j2OV{DH9_uk*n*JlOW!L!=4Oq!Vnjl6tnX80_dS=b;ie?RicEcRb~%D=FOJK9fAyeHA6@pl_eLs#&7y1_hr2hIg+iG5bV+15>b'
    '$$Eqh@|fozh}bv(%xCP*u!ku2=UnpsPq#BZ7YutN73jkjczzAmMki$f`qbccI_AULUi+iT8!kRpIG>64|K@x7c(j+O+siEN)6+Z7'
    '#(Esj=y>hsEAGFO+g-i0!F+;fn<FN=;C|rDtJNR+JazmtkSU8>U$l0HR)cfC)bMhi<aH-)y-e4u^joe7=6$rf?t9%6&s~p@2Du(B'
    'cHzRhVZ+g_2SCDmXHVMNn_v3}a)00S%N)+-y4ByG@s6&Tp}``(^<7SVTddI)eIFj4yZh_%*thVy{WjBUcCA^v)hsk~WUh6E#&&!%'
    'viL40>dUy+=KS6LuAyN(FSsWuz1O!OPk6pK@3Gy{BKKD`y&Uko?bZfB-+apx+#c!6<u+D#hnAXnO~*@EcRKuDS8u`VvdSS{Jg7Tv'
    '@&fpLfm<CvoE4w*)A;u9)`xfgjEeWNbspyMHF5JMPkLB)jy`tY<B0p$2QjbCj}Tnvzy6^gcl(~^o_L)LkAbzZw41)>Ge1GrbANvR'
    '$J~Z!M{e?S%b#=AHEo}_rr%Yo7lwB$Mz{XBIk&UBwXL>SSp~GhKkKc}-md<f-_fk0>6Iovc)#4r#5=Wtd0$onEq#6el^(y*Rj|vq'
    'Kjfa=Z2s9$Z@2YJS2-}~r+LSB)YVFG8@<VW0bZ$E9%^dOhw|!64SKIGs>`#1`+NH-cLwLWUwfYRY_u2e_A}bbogeSTYwB5_ul;1@'
    '-|c!Q;mv2&$`5PO$q}!ugZ*)?!Z5FWkQ3iM6X>+*3wW!;ZF1ea+0Ym_<22Kg>Ga#*TxT-=CvnMZFN`K;$9v}wFpVqrXyVUjf2;Lt'
    'XIB=&2hKXdxjop+{GMHYC)QDR-(T;JH(looPn-74f4kK`;STN1Z#4q#Ipyt4z7E4;OyV@T&eHta53hY+htqk_`er^F#!N0ihj)F$'
    'kMiGdX9{u*YsIg67-;-UfAybdfb*I#^lN-Mzh3-ocB?CFVvMJL{q`LnMr*sZe$aNV{jtHN!Cjx^&313<c)#{A__Oct))T-VAwF+r'
    's<C-vH+J?f_e(YSxs4BDKH1^+U4GB%q01TXe{Yyaey85D-_xR#HJ9#PU-GQF7+~*Qc??fQer@L?HgWOWIrL+E!#>r+{+Nrywyitk'
    'Gv^W4baiMLzw2U(@R`{E>`sm%{>|vmysn$A@3N_T!Wo3~_&j*-wHFS4mdpLm{;n<#zegu`dkcV`#<_zy;|Js3z+WQfaWweOg#V}f'
    '_wl9ib70@wVL!=!{Yx`vsI!0Z@7p@&e!tpDYmX26-}-G$!EAc%4~seQk7JSj{)o5UTMuYtFo!VM@mO;chizl=+&`oq&VFl`_4xlr'
    '8%<4`*wmKVDaiNh4Cb#rDsD5nu6Ygp*z~=*h!dXk)aI6B4iBtjzwu2z+rpQ6xg^CfmLJ#Rb*|G7b2LDo+B_Ga>mh9wQ$pLj$GHc_'
    '_BN-qH<ydgS><_VaKA5ZjCGILcN)*+(X+&#bR5WboW<GI`*q(N8`uw|{S59PjX}3Xy%>4hgLz`$Iu<tQh{o65#kO!Qtt`0i%dC~3'
    '&Zga?nzgtS=LJueIpg`_*WM{OGo0rEzP|GPa$iI9Hxch4hjY4bIZAwHwKO@RKfLQ-gfcK$B%il_An=_oAKDR%jRrOwV8o@OTU539'
    '9O<Z;<54_shxrg)AK}KIh&*_kSJd<{){}4Zk$SdpBL|L1zaQ5geZWVpe-mu0@xIsN82buvT5o!bkkwsmv1@abE<8pB`vI9Lai0|L'
    '<9J&e+MdYcMS1JF-1)g*o0+<8E}YR}O0CT=g8M?;VdD&Xf7<%LfREdpp!MqyvwUtd^ST<W|2oI$c{uxVf_W{lM)VuJKbM$uBBnqO'
    'a1O>T$5U(cWV9ICbKKXw`*oXDugH9+I>$<=YwzSh^L$Cn>GG@J4XxpR@hpcilx{Zkb19!Te4g_D4R!Fa=garA>d%0C@o;t`#?YIY'
    '1F@FMv4pcs&%gWmlh>RipVu^X@~Qfglk{B<s*~<-C)YfwpX3P21K>B1S)YjeU;Kyj8F{Ytb)MrW!Me=WFJl&5wv49YwXOtYOgk45'
    'ZRQN)Tg^OUKAY><_>OshP5!-~)`>ajaJCqq>t-f?;`|M;C4okOp0?BL%x&z;$!96H^K71H-E1IU+uqHNIJB~%jekyCUES*Brq-Z~'
    'tJUiZ&(#AS=QFbofzNRszPG`|INR4>zT)|SocT#!@;ctQsi*!g=Scqbd<Dm*CUsToHecaNr+@tn<k70l+w5}7dh;5({MEmHUVGNv'
    'OubWwb@+_wc-Pc$wmx*wBQ4IFb+s*A=67?<njB%c-;mci9A0}k6XkjxVZO0<#CzlN;HqmH9l_&AON`B7KGuTI^TzzKk3Y=;U251b'
    'D*Z${Z*}T_gE_wT87d;c@A2+V-B6>4_#E3t51H-k@vEHTb<;6o((UVAzah%UZWdSE&WZg)UF&teU;CY}^C(u2&ZXVM%{IRE@fX6m'
    '*v#TBuW@Gnyce%Oa}V=u+nF5R-_O|l4|oD+xPr~9B6jc1w){qq&HTe!1bP&=IBTxa$*mlyMc(%Z?zwDwpMRgn=zsCyfqnrR{x(mz'
    'i^m_@d;N`e9z34_FYtIDE6-vqy>|V2S6_Pc_HhEv3dWfDP3K;kIyN8kmAwLI<!x{CgLy9RD;Z&a4?WtbuVyL#yQUxS|N39IIoi@l'
    '{#Wb`(teVqe||@jI0?ny(Qo13Pze8(LiykL>G!|C<9{cD6i$-gzs299r!X0hM0qSpPx3!PGXCeE@zcLC4$?mCKi=cb|5Jv$?eERu'
    '_<v`I{cbQ)d&5Hnm|{OUwJAq`9wq*V5wzdOi8F*rd`!C6h9Wk%ki@oa1J6xSv+oKkTh|nhqlE7+Gjd*gW)7y!HgMyy;Tj{;C3PSL'
    'wNWo+(~VC?mY)qbDNKMjhNf?gI_QrH-12Y)nyItp*_i*5%(*rE9NpMb!OhkPpaM5dXG_V@0)fqqu{qDjMz%Z$B^ev@S5WD8ZhB-C'
    'cuQE@avao28A!$$NMt+^ZS8nY9RCPv70wAD*=5p<Q>K_oNOQxP{Km0x2w(gQK%l|cLH&Yb2>3bd^alO|*>xjyhVSae-|)59YYpH+'
    't!@o4j{t&X%(ccrX<gt9&xS@W%q15%uY%3V#h6>;^*k+255My|HnSuRTs<=-6~3#CgN(?5q@23Z)xW#@S{!=!)`%NitKnJ~xRd@q'
    'dZRUQePDig%E_3UDXcLyu!O|5^R=gEYcQV!kHLDU8LT5S=Kz4_IjmdH2m9sY2?;-2!~JzKGfNnL-i~)is3nO<Ok2jkHM41HYF53T'
    'Tk?9oyx_an^Iu~FR3DpDpdmOjx7e;VW5h}m)?*jz+2BqZRl)D%I#Tfy%*7M74dN}I=gMan0(;&~<>5W)pHaJRY?sF22<^<(!FbE<'
    'b@URx3)W&_I=UO2;hs;-O@PjmjFpOj_h!_wXv~ALQRgD83e0=uVz|g9@C-?Xdrjc~iVWW!F-<SmZeGJ3v?)~6N%!6dJbE^=R|!nu'
    '$9!5EvN<<|ATv`_Q_CPT&MbR{bs85#vPAey2EK%IXQ@%L)T}wb{GY(5SxC`LqS^npyUdEMQKE^bz+IUoD}$5af;p1eg{cLw_gsMg'
    'ORNMQ%*@=Ve~s{-gW66_iJXxy;GTiUUdOP<tqIQw>c78BvyT73n@ho{ty7S(ty!nQ8*s0+TEKnOMyZT~IzO#JX0Ytn#jNu)Lmrm&'
    '^8e4g87~UdS#Rh*!Vx49y1DyzQv&pM8oBgkq$`G)ZfUy@?{f-kkL9&TM3Ai`HlG%z`wF~hNrnsZOhWle3j=ur_!0g+3bI$3Wme5H'
    'V}!h7qK?Z95&v(@X&KbN{`NlqtUt>@Hj(eM1n4LQ`iHwj+3)_6U`-%Ha^Oq41(^kUG!WKqS{gu0|0nPz<E9R#o~mMq?sQ&WYQTS~'
    '@Q6<VHcRlgV6L?0Za<yyu|5U4W}OWWBp9q0<m$-exWob;2t*^J8T>pBJRN9)rE3l4Yyx;?34F2?;4`2JOEx?Oc#m8HFE}xLU#Cye'
    '98ufxdd>ZP1|@Ix%Ju2>-ZLF^00SHr01tvp2P!e=Cg{#zC*X<Nkbo~V;9V(@nFlnKDJUZl$Nkge5pD|jJVla7Cci7)q>4In%gQ#C'
    'Vs3f`^A=!==gA=|_2b$vLPGSpQHnMz<-jC?6wj0ANSqqLD;6Wx=Xx;>gThu5K~y|<y0!#W^gIzzNab%91xp0gH1p->CR4}8BDo~4'
    '892EzVuG3*xgLf^^<rw({qN89&{L|XfW~q{REzECEb<OxJ7cqi9CvHF92qr}V=diBfDIEe`LdsCYZUqcPHPrv`eFlXg*%f1Nu(CB'
    'Q<A@q;s1p#6uD7Oo=n$Nta=Kxo2;Lu)4RDyO<PeeZf@I5I3L{|3vH1-1w!J*lD>4xYHBM-!SeMZRdT>p_6Iy|8@o)4s3EKuc1ZkW'
    '3g4gN{wyysA|gv37%8Trs<!xgiAOZEcfqHXv#lZKpR~4fTV>}YpAdUN*Ea5l*i(EzDbG26KPY7<)KuT}&KaCzN_Xlxsi%hNs;=!!'
    'WSdUS$en7oH_^;|vbROs=I{3t-Kyz_OVwFaB+O8$4El|@BUY?6{hWyO&7j8VSzyE!6Jq;`X{-6k&CO{-_m^ls1&ehFbS8rNXa}&K'
    'ED_8t5ep#^Q!&aX+axQdwv>b1W5g-d+}8AfEULl#1DZOKWcv<LKAm}DxvDw#z<f`<>M8P<lAY<Uy<>{2s4mIHG49{UWrg7RdG?7Z'
    'efqSwo1$QwoY6?M50Rg|*~ET<|1aaBkl>uMU^Jw!ph&chr(DR6<v<TL(3fZ^XW!kKDOC!Q(L_r$eQHrAILdhe|79S*>Do8VD6ftt'
    'N#8?ne5NIp!<^#%Fhh~&mQS})t_yHJrbShc%#M3=WS5q3W(Hw1M>y1*+#Y+mHQHopnT!VX^<nLbke@G2yp5;&Yyomws16okFYer2'
    'u2rzoykrM*vySToc+a?4m!oOdiMm!q0_VF93+3bxLrf&|NV92f<9H%TUWNJj1NOV6qhv}I_GXvyyEkWMR31NVQISKM>@AU<1JMpm'
    'ALO>e@5{vVVw$`T%jE^`d+I8c<knO1c{C-~E`7J9{b;Sy3$58(temMeGM`+E^e(><cMA6nHd|({;?f3wIfqm_i=L~G4O%TIQFDh>'
    'hUKw?H&;I+m3=rg4Jho_8O35;>ovTqfB!c1Y>jGXhbrfz;T@-Bp&nQ+DnVh+9OtN7c?x#SG>5gU-8zxTB9{8=u}KBmnvQL9K00Mu'
    'M3mJQS-yLvX&G6uqJ+FN?*MkLsM(T!vi<23rR<H8{`u0i1u}1=0L>|)$P|!ING}3=a~4x4&gq;=<UJ{w=ZdMoy!g{8(oZ(h^#Q%)'
    'wrj&)NjCLd3i5kIw^UT8?n3v%QR-XLQML=Zw0G0bi01X$*PkM7T$>uJH+Vm;zP43$M-_UoRh^pDc0gV)tR2k~klVC8&f$)iOpwD^'
    'NI@c<87b3KGLYB$n$D*Vh2K%1vIu0nS0p3LS43l!OV7d>c%!I{h4CJ1>dEnrsxvpIv5>zzevf`do307<sGn-CCa%CPI?|nKM1Cs4'
    'eZv_uw$WJT?ATKzjo-~I-MM)@4kSBu^7Hsv0DUqVJnwx?vCKl&EMo5LvIq?tpKL`G>`Z-Hs|DF;<1_p$StPy~LjQi)$}Ut&a@ip@'
    '6}()X1qC}=by97d$+MLe6+!-@>I<xS7H1}ncGI_>yqi%tPq$z+l+Kijz)xy5wfreynWF+Y=@QjM02#Vx&g9dg#(P*NfK?R{?&5a8'
    'Wx9=ADls({LC^Vyciu*YUZVU;gd0BsK2-vjeRv*KfX-JQ8J|qo7M^Qe3bqs5o$Ka}AN748q_a(~E&|c~bY0!28c2Ax+8cy?#$_dw'
    'g*kF&lXp^1Zu&zkj-WR~d|xQivpWYG&e;1J&&)gPrl6ayl3Jh>o<o=Ez4yHZneIdyog1J}ZRt3Lzh8QU$Uwd2MmyFUO%zRMayF!s'
    'K*aqyx=gaW-}ej97jO%J``nQQXF^q1k>M%17%$*ig+2~5bldmkwf+wD7;bXlSFlYiq7$YSKp#^*DyvyIDo%!0Sz)bKAxU10Ih-cF'
    '={sB0f&NU>@{SVm%onEWCojtZD;%F}#jNb|XoRGo$#$|2>#5nC7vcr`7-`3l*7VIQ)R|ezdLm9gsid48ty&s6(05*ytj>jvSLlq`'
    'Zv^QFzV8sw@0z)wyCS8vdO&>*_cetxDqOKTC0_cOsL3cIN1)DQN@{gwP}_ia_U@|+!ub^OkLXe0M_Pf+H#xYoi3Ymh-Es9*yt5?0'
    'R|@EOAtJUo&?jPb+-P8{6jTiISPn~dWVt|hMY;f4AqRr};^nCa_(vp4VGw_+tyOXw(yzF+1$OZYpnp#d0BdMLMg*c%2IzL(13eD1'
    '*Kr9`6GgPl{OCVRlfJx8qk=sFy@xU2FOc`2p_+UI01=#p{t_)xf35usx+-x!MWv>jpWR*3|9%GVe+yh)i;BuMeKi9aEn4IZvi7JG'
    'X?&siStH8w)22r4j&$2r(!eI_aV5x{{@^@!fY&rb%`c&bc*VGQ^XbWzD$7%+Po|JwC=uj%r=EZoO3zDmR~X305!~M_0erAoFlOw`'
    '8$PJn1!QLZJWA(5F25VT{%-EfFcOKhRzNPf_R8*`=Pu#+z*W;cDa~WDsQCWyd`(*ThHp-7&^pA6Pn)^Ag11zLbbJeQI7jcSc%`j5'
    'qQ33n$&3ng>Xs85ctLa(d$pm-G1}=q$dZ!{_}dhYB^xEX9zTxZwzODMeQ!5qMjo76e7y+CWNBX}s;Qbw*s}`!>Tfjp$dq($d3wO|'
    'fxQ6w9Pn37E9QwnpTWCJ^oyg}LX@Wqzyn#RQpv9Ek4;%*paXO`&ntgzXcf5SnE`#j1w@@wl8$UO5ItY1;cu)Yn<}2FE?1-c0{cpB'
    'PgHLFl>#0yL7u_-%Vg@6dg$bA8ES_*^in6$)Q_+>%h;<Vr<m?mwb_?PPaqFgv1TsGu9`YRJc_hp1iUH&9b>wJYY-|k%8I}_hCnN2'
    '|GdGTxLD*^23~Rk-hF49{$%9G1yR{MAd_>D73KzbAL+NFKcN3Tybtg@!~2%uJl`$v1ZP$-qD_E*DhJl0dx|U>0C+<p>#_P;yS?)='
    'wB-fxC*tig&eF{AUdL2Yb5Ajkz#kWbh^aegQlcH_meiM@%NBnbHRvN|6bx)`K~8{{)-KAI@yVNm+|_KbC#n?e8@bWn_S|%*nGO14'
    'C8ck$j@-}+IabuS#LH!`OlC1)4K_P`hMxG|$0KaMlmTDYz{`vZGGIG%m6XdG_MfBu#FRje#Uh|P3ip=+KF!5Vsb1d)`j>?wh8Tmf'
    'A&?W;OBl)*lgsf5?2N($Tl{6{FK<TDa{rHgVIKMBLs@2EduMiT)UU$YeFghi-7@zT>}jy0H9)>@l7ihV2XMBg#Im4HbNKvkZ0Ouk'
    's)JXU(+w@2KxP7ll8?aiyNz1;PAQt3LVW@qM)6KUtui;c{N{pA3<YuFmf{N)0soew4rlo0xb_@m#2#!2FY#=!DN;B?R=G5Rzn7oj'
    'bKpVYj56L3Wa8oHD!$)_?@tzhVHnlo+VhY{<)e+5TRWUBNz@F_UW5zaOQJgg$}m!Bc3$cBg3Da^zDz)$q7DL?n68qddPkY*sQR9e'
    ')Y}wQ;Or^`F%4fI*ude4hDLch1@L)DxQ)D}b9)DvJ2Q#=7St;8>XYjiQ_v9#MIQ90fC-jo;L`xGFVJAIqck~$nqFCj?h-*6BWB+K'
    '<^}|4h6V6^t<E;y^5W%SBPq+1N9oM)j0^B>wsAqn0gXq%cbhrwY{b1mi;DXIvS05Gu~kEu5a9haRrA{QD-&!kg2pH8_ZiLybQGP#'
    '{QyQv>tIy8n|ZP1Hkl%$4HZTp^FU^8;XXvfaA967++6`Sn*8Ld3EtNd@NMR3N91`8bROu?BkJ%I)8PDJzaHAm(&U-AORyQtCD>>o'
    '5y0jn31wmqJYHmAle{s-IESUauy<9qA&7xekXbg$ywrpH28<Enc^Fy(HeL$<2Dw+-@b{)}*Ev4V+YoNkf{X>aA@MoXKu7wfj`Z5D'
    '?-(s;2+tqE`K{ski)gOHdh{o>kz)zgzccy%;Qc0(Ec5}SHu`@Ra~3Ma0(}6$(<1sb60lK1DS`7w>mB|L_W}E1fH`+T0T@I?pHKyO'
    'OSh4JI6Y<jeJ8|7k-EqGG~oOtFVhd8V*nLaD6>YmUU>e6dO+VbeaHPqV&z&uZxIEI4;aA!eq%u2VAJmK-y6gX%5fgu_FKW<XP`?z'
    '(B=>M{eU``&NWk0q#qfuNRF5f&QC+12iQ<>Uciqvo{xSEq=X>`0T~W5O<&@9+Gx|_{$YQnhnSI^@P7FD&hdWrci^`$0-Xmo@D}95'
    '0qAQ47;Q;13g<_6cpgTn`ZR;*39^JXdjxb!c2j<y9<Em?mVoK;dB^MeUEA<f?&GqVWL$v%@ILT-Lil_E7?#23C*U^$`Mv%A0kGQ&'
    'F#w#m?%?-}bcUFO(~lTjV7-9Z^&`+brx#8Sn*QN>-_FNiwJ;g_P;EJG{jQh-7I}s6ErvK-j@Rxl0sWU46EZbJ1eu!|E;*TVyTllT'
    'k<mP;2}tARg_SDEXFVPGMX{ZRrlL=nr~R8*6Hge}`?+pW0(Ln1WAcg^a~u6Xw&hZ=!BU|2Vr2*^F-E2dww)E#h3&ct@p87N1N)Y~'
    '(_D9KR|Wf4IER9|*k}}NUN&c?P3g`)0VY+w@>Qav>Vx?zbv)X~OWN9FU=Pp}>OYpBKdg*S!Je5}mr0eVwiF1(BAnX=*tDO~cH%~P'
    'b+*gH=U_j=9&Aw2iABW2NkNENTJ?05)Ws@R*ojJDC)DOgsF<Hl`L7(4WDPQ~k7wUN*O*|TEMX6CPOk0}H+2n3eu`#C&s&)3hOnKP'
    '>$RhaAytb$9!J_20s-(M1zLBffgvtM^oMS)`w^Kb(X&(N(_}&Sv4ZXPL9s{*;LP+Lu*UmvKS=AM!$1}Q9u2uHadq0RZ=ZOyGSz7X'
    '_-PEZezG;0nKYd{5`8iAWKUiD>-uCb4`jrb7Ro;D2<rp9<xHHQwne~!us+)%3w37KAZxs1Zj)+Zx@;8;?WYChx~US7*J7Yk;6(<y'
    'W&{dXVT)X}z1NeuOGtn=ubR-ccP^|Nu%ByI>qRl}CxnQ%OA(*P?ZH?rf`+$giM-#J4X!57Ou*wrw0*#@pW$48Gc`E#a^l(am*8q9'
    'GwZ@+yR=VVi)dkIz^fAI8ZS}X`^n*aK{mAK$=ro%hNTVnai&pCWum5<qv_9pIV7-WcD6XUZ?s=Wh!>5X{{qevu))4|%5)3(zc~*@'
    'bra<{B9gski{yh8RR}zgo9MU6ZOtgAeSh){WC`34=uVN#7Sx^E+OKj4a5SUnzXT&*NdlsrSFxXuVP)A$5LauW%H}*h8w>m0E)#QL'
    'ucH4Jo(DSqfVvZGGt|XXkl9iMcA8y)$toSoNG(7<%g>2O=PW<Im?9nc(_lSg6YzJtKE$7>OF4bJ3gGj3x(D0^JaygzYMusSRe<U0'
    'yJfL7>FbbRYotf8yD69x84Un;a{qrU0=|d)26}(v{-9E?T7FJp&5RIv=XzAPGnSc)DP7N}t60$28|}Pfel@gD^F-T#?vJzz?z`H9'
    'e5l*|E@DN_EYAcB-Bi5oWNeS7dv`QlMWdw<`&d>p8QR-5=p{8ldjRN(ZNrA%XNfjhI{Bm^+A(+*<jTvdgX^lxL}k?TlBwfO2K1gt'
    '%i02rZ40e^NnbB(*92XS_64VJ-Bl(B&kt&Eu@~dHB{-LfZPdvNJoDm+zedL8_{H8lGb-v5=xUG`d5!*LTRNTE=RG_AG=yh3wx+r<'
    'x`PT!00ccsviOn+_C6NOug}Xom7O@2ZTJPSBsnpX+Lm(+Voxurwjal3N+U)81i5~sYAoBt44txivitg>@wao`-`LX)y*L!G+0NVp'
    'O{QdSs!44JAh*_$P&|1HePq*g;4g2n8S(=^f6z~el|=*WN3{Q1`7?I}d76y!akS9crmVt{PK^yIo*3W_;LA@}5C`{x@{p9Ae-R6a'
    'tkhw>c5Y|+IjFDlc5Y~|=jS^3jCZCQjr7n|^~}wSkBw5SHktYq`a}OrM1zx8#IQcqU;9Ac!uSOA<CyLKEunIZMWU>gbM-8UMkv{{'
    'Xi)&(q^iA3v=DI8aQ`yL8hrm6*c$m#w8$&qPTRIbTcTbrF@Y+8W!_m?y+m`C0^gaz!2g@B0lWD2j$-`d4Rp>L_$z3zB4YPezRZr#'
    'z+>+YwL?eJkBJ%xfyhpzD4v{p`5uaFwCVfncNkCHpV%C*C9S-*S0Pq^$9NX#FT{H7de0T`x|g^yp2gl&ZAv8BU%Q2Gm2wSdb$tG^'
    'Ua+-3NQPJ)<QJ?Lp6`Qxfcq%~z}^nVgWO$r9;Oj%>_RiW0_mU-!4fP{{bbwY#ajgLv68wQ^4HIo;rTPP$HA84@{;+wpJb*R<nS!#'
    '_!fxMBF<Tw6t8j&IxCu|bRaM5r3^OLl4&WPM~VKGNUZ={f&Kygj@UW`{qDB%m@0O)*3N;c8fRA%0n@`B75d9+L<_6bU4u;YKRrM2'
    '1R1d?`V)X(_Kki9Ox&*D)yRm5YQ-dwR~|itM1;GvPMgvM<IbFUWb*#U=OY$x<N@fvLhST$FtX<k$)&ZLK06C0nxxuOHThUCY>yI<'
    ')ub567mOE2#j-}M9f3Xpd4v8Bv6c6SwQq+W`eJFa?(mZ%=t`)mbCMs%o|>$JlCBJAQrk-UWN#;)GuLNd_(k#nPZ)52@caPdg<s@{'
    '%+y%u@E*~Ur}gaLcZ;%x<B20%nCvaDdNFF_9Qdgpkb(Y3e=GX`@(|<?ExGOV4z^h*FVawxE3i-8*h{r|w>*;(SP`!MK_&gP@u(IL'
    '@!6y2d8{-)=#F;uZN;i?7y=O(r3*}7-+1SGz4#?EA*F!%4d;*aZ8{rT_+Z;2-u`IsPg^_xj@(>)cIW9hlqduJ`@YGh<5)DOD{1*@'
    'j)wkCm&<b%=oxHvwC&M<CaMjdq{)#{y9j58OYAWrDXZ}&Cns7|sUwIVV6(mr><0<(Bl-@qVyLgb$V>QcX86FLc~Ndi_53`Ffi@=;'
    'p7TlP)FN8y4DWx8^7qV2cz&jaj&{cE5HFFq?VVc<KAX9o?wTV*uy(2Cy76c|2b)DnDvK72xGw5AmxuZS)(18X;QN7X_<g-2d+7=j'
    '(6q^vi77Rt3G+O<idAwkq;wXP@#xEX&z>i*6R`li^qpSA4qun{3)nca>lznJIFG^3Ok=-VG0Ycnj?ZhAeO<5b>^grs;Q!KI!gq=e'
    'pHh;1M&9u=aHm_>Ih?6?`gG>@cH<Ws6PKTkCM*5tA^#hGg7No#khl6mQ^(H&$QEa!5}!V8a`DB;f-^0vcQ`F-?WX=9zT40b`c_t8'
    'i-Y}#z9{_nQjAc3weoONs3*W>Y9fgxk!VJVEGKH=vwEt5eY8LmXy9KR_*T*~5L2(Q_2B{pc|XLH>NuVq&&m9C9PNsWD^w-e33D<}'
    '{LndObe@Ke(vNp6fu7Q}p}t<e`gS4>?N<VyCpqv}YrohHKlsyvC}0a0%-+n^9ngOPwxt{w>@(Rd-%VOfsVfZf$C5>HYV+@exTM8*'
    'AAycJ!rQeQT!LB=c@A6sO9bpttlj*=05b-4QJ5|*%u)yYA9L{3@;~+wQ1(J|w(<(9u1Q5ARVSdAKwm5`rlP(Be$$LRbppZOtuB+@'
    'MoASWfV>(lYmiS25N2P-In<>TblQPX>l7(qv*lvrbMSzk=F=^#mj*>3QZ;=6y_Xa8P0z_`B^GHkutD|rH8lw(fU(h!BwA;%@d?QE'
    '89d(s8~Ys)-0k^fe4@F?nEHBRMe2d=FA^aY*M0!_JJAzmd1-Cj+AUz$pff<$r4%p{`U}GnY^%lwnYpSCxL4g$<^1Llng^0~0lZIK'
    ';jCEx@&fpm(+v7|i2yi6O%A}X4UHH2ff0Bo^7u|?RI)ppRyS4kuvSey&VfF6)l)?2c}?vtTTE@69A(dIG5W5e1}PS9ISGNLFRmJ&'
    'LB=oX&J0PdR-jW)z(aGxH@9%^7kEBkYE_L&`<%Gx<yojcK}LKgx%?dGlUbPKnA^$<O8f5f0TZoa3HQY^qdZAG<_SD+)w+do*tH^p'
    '@m_sI7}FvtVS;jcmd-fV;yA#FC6A%J1+F4TVikZ4U?B5B2Ln%O#sy>r*l1wmYT^Ott9EwiV-Oo2BF8s42hp4VI)&NmnCy&Cl1(p`'
    'WG_ILVk7l6>BWTFoSXtM+{gnA5f>mcwDZ)KRBAi_ilJ&<!1fJnF*#7cD-rMyktQ}#r{|XbpD0|k4Kf~NvKOHZ%X8cUp*_zP6>QPX'
    'Ur#IP2zCaYg1!#oI=;AK@{}k=y(!qh2jQWA)m8T$#<uEI+w900<c$IP&T@UQ#f#;|EtT5Kl9i_=r-96b`)K_8#u;TA_vd;TUx-g&'
    'qb(3~cRrYifZX<q4;R}!?Dl6vJ6HB7C2oGg_}!SQ<`b9c8sN;roOSmB^z#;!a_a+A#-yY+;N>dL)PqIUttFj6@95Mc$v9HdlFVBS'
    'Bgh0$J>D<+qt!&sYq0qmABL2lf%d@WC_;<acHmD}ZkE5V-Q+VA^|>P*4-uUn;)PBDdp#wKfertO7~D_`*YJ)=&rdDCObzdR4r@~+'
    'E)hL989TXrWWc+QuY9hZBd%m{{$0GrRTIQmP0mIQb|Lz=l~!ka;-1av%o3<cOY=;{q;hlB2AgCbDxwyU$!I_yQhEUTbVB8f^u=v>'
    'jQz(N$j60^K7+=8ubDf`x5kktzXj5n1O)b6n6(3VapSTzohKDh)Vz&}X9kho{(VPagBhOKV!(6;vYdikkvCdCBBffowI!O8cy{yS'
    '%-WfC*xFE=f}9<a>?4fnmZ<^qOaROR7`^~Zz~u$lIB=IL%DXfA%kkgT^7Ln0Np?1<kc94Qq9h97X=0Rs|BJmu%Bl$a@>o&<6D7GV'
    'Q1l6&6G=ym#BKiGd4zc0U{fDpJs+LT6PFVaaQ)E)oo#w_9?j{Fd7vqF)0ap)gME^+M#p1(itbPzC&2eWQH>7{b#P;o-2D06#!YVg'
    'Fw%F=Vv+|Xd)s)$JK51`oKeFih3(L^V!IYIedh<fzcrrMW?^Fd1>;pTQTG=ceW04XM+_N|!^NPcY+a5Dp@|#;>IHqUB~&%AO@pnq'
    'Iir93e9gKvG5qvB$n?x2^hn%fVJLt(lxoh1Em)%|HWMCgynj!Wn7ZXZxQ`s;5f$)HVR(v;7-$FUuW5-kU5nX?saU|1z&`@;jvlI2'
    'wb8`f6jD79lI=#LZu|U3KR$Xs&=2~cBB9|YyBuGvY<V_;#vE5&MY$Yq7JBaPrqA$g9dM^Uz#Bb&+GuGLzsimChWl7k?xXSi{EYJ5'
    '^hCs<0+0U`ozEZh@r!Ju6b9%zkxCUawv)_|&QnukPC`f>4)ya*zW64_&ki6T;C}PV2IQ+D0zY^9&S&F|W}PfCc@Jm>98r9($z*Gm'
    'lo&M=t)il>zWc_%y_o(xJb#Vx=CzAC+=T%81#E(9f%?fU0DBfw0pw8_h{YUpj2tmJCK+1;+VSJkI6powo--n%&5!zuW;(_f(MJ;E'
    '^ZENR=LzrIwdb)Kyhon$?(L`s_LIEXrEf`HI0mhrY%+Ns;GyAt9}GBe!v{Q*vkqSvfN=o}ngvtxky%bWmL*lZooE}(4IJg8$Soeo'
    ';{kp_dcWHIV2RCR(9JGMRcA2`5>YRbQ8mW6B~gl1q>|I4^Dw<*4$pf68^haReAMUixJI8sXQSCtvRD&w2J(FxxtQZ;Tx_a{&zIxK'
    '@%3U=PwPj|U&FyR@#ywEQ2r>@2mIPb`Gfp5pr6`)XMj)b%ygMZPKKBRj-iSPwCuR?Io7H!XZjoc0A36%usK3kJs>^`c|5fWTN`c`'
    'xnOH5dLFCO!0_`iC57s!Q_Pn>gX~_R&HX_BpuE>G27@{ChS1?HRa%Km^R)C6^gLkOr3`Wz7$mg-i#uj1oSaAUfagCfYZrZJHQ+m>'
    'f9{hyhrq8V%<*Y`B%TNR0X-_g9&$L-z;ywg2&7I%@O#P5qx$uP_yYKKfPXfg-TI(Z;8&10JO))wEy0!ys?K9&EHiQt9Le5qa#b@H'
    '!P%MpD*;ct5A=87W?X;Z^VS%Xuyz&3^G_C;_^y{r){YXJBp_FePg~MOIx?hKI*IUHdFW%k>05lB=j!_eeUxRowGdzBG1}nhlj`)j'
    'WKlYfXgngjU<|x^X7rcH=5`Pgur2)Qr$zqy`FNk}NK^5CJN-9viSAH!ISTWM9AS=&nE1}@__kK{ovVNir4$eFpn^U+2kf5(0sITk'
    'dkToEBy*~U3fShv-kGYYt%UR(d+CU1u@HHd9PVg8=d)Wc#@w)mW(;?thXQ?r_X$*CvP+mvifI8hc)n5NG1%Ydc%<Hy7wDsn!3M|u'
    'MpVZb6y`Uy@?Up|#KvAOk0Q}HdEUPl=1<4#c`Vx{6E@`@>ss#NOY~W%V2@xv3D(3MNfUEKo4>=uHOP>846+0G^v%%plkKG@)mUiM'
    'reM(Nhz)&&9Uj(LkzXSCJK(1S=&v@02m1o+1uXM=GdoVrMPboG5n;dkn4F}bw(9%%Kfs(-Snnjo95wWz+<Z>@67bXx_-$z{av||1'
    '&#X2x>KmV)2KZt&`MfL7@H}_ulg1dj40sLY7h_=4h&&%cz4@r4g>{L&$ucUK8%PClOZ}J>30P5T0Qh0<UXE<wL+<bzJkKc62Zu2S'
    '^BRLROIcyU@r7u`(#n9c1Y2{!X7+OPVCRM6X!`C?&tqD(Ywu?S^dv?*^<a+x^Od3&&eIWFkk8F7IoY+UJ2}07Kc$NDBm|jr!|xv0'
    'd(wIDWlJ$Bn;7?1K2mHYHCY>e3imcWg(}#iWwlJ^Q!gsbHCR9ny^F_K+2ri*FQBi{-j#XH4lR6;Kj=f`KEMcb3>$v~iFW2ORuj;H'
    '_Hpf<$840Oj&LqKtug>_d`98}diKqbiaP3}6)O$SFSgj~e_Fjn3cO*bF5N{8b|=f-xjEnXsRme$M!Tdk77y0n<hvZ!eggJvjy|t-'
    '8{=x_8Ixlb<i0>{rYQoEDzL3()Z<&4C4TH2$L4)`i7{ZFj}(HwL;2P`uQ(g|c}%ldSW~+)$V77TqiK@#2)b2>;oR)};qxTS<&H%j'
    'lS28vNBJ9dIT@ar8p3hm5VplUOTh4pq@<QTpV9<Pr=oBl@r&WJ&{0{9KGje{yPa*}bb&t;2V=x`OW$Oks)nf3K!^o%lw?k=E+ZwE'
    '){3dHoi#RSV&1iH@OgFdjxpypMiK(OKVg2=6~By<H^bK%*%halvOU$7Cwl=jD5h@~O|wAMpZ{k4=x?FBqMrl1?D*X&&1p2EXZZfY'
    'q48&2OzlLO99AM3xqwYg*R~(<=V1Mq!vgkFXTPt|BN+=7=1G05wc;bm>^11{3)NDr0rxzQ-E#i>^e14<s8VdAoS6$(=rfQ{4E8@='
    'yV9!==dWW&v&%#gr<OZ?!0+Y}o`?B+C#+H0c+_ir(By>sk0rD7_epE)V~`~yA~4n46&g|Gz?ieowM##Y#q`P9RS)<No`?9)<uRNi'
    'E#*dDOY#Br!8iM2v>XM3T1Htqb7^{E)Sek$d~pQ5wu(ds`IruJ=6m|U&?w@=(9ViCpuaKDdy|jK`R4!<^*9baJqvwG9M^nduD*5V'
    '`V;Kg-(<xLeZ)VKjX6l5({->{%qC~1z<f#2kJslXyI3(Vt};<rxg1#{V0n$c0B^kzku8#W@V+5`e*OmZfn8ql>^u^V)XWkO?o08U'
    '31ADRd%k&gvNWW1eva@yZ}{Snco;(h`8G<Xzz4HLHA9dOaAWD4T~D7KkVBC`y}+By6UiLJ3<6K~0FTYVo<aJkyO@SmCq_`}myKep'
    'G1v&ERDBSMl4pr(p;zQq9$$tv42}H=_(a2)_u5qvpX{$OO{6cO>ioS%LO`!7%Gee}mz8!7GJPEv=?fc8gJ7h-Jqv@H-9=*$vl8z+'
    '@{nI?*v}!^ET*iB5e1{^DpBIIEt~-v$M0a<fId+#VO9vHSb$+T9pF8X&4_<-a`c{gq8AHI&8Mg6BgF4O&wy8DjLAN=_TH4`s_PH}'
    'I3*!*VJcLT&w!C@R>~i2zC45M7_NUY1$tM7u7)`o*%(u<(f-&B?I#EAKewDrt%6zBsPZlMbrg*XEiU!<gwT1on?8B@WaSE=ziu@M'
    'TPnz-HmBj(`CEfhTt|xf953kn8T4TwVXHGeW0D=1zAiFa&55YWu5;|k8^Aw18}4f_;`4Zow1)DX2`*Kqp^|)to_!1zT`(7wY|f`I'
    '&i1&Dcffa^h%qo_nDaxMoUYvzbFgfT>8*VmYqk_Z&Zz-wa>aDX1XYgb>AORzWO?#CQzmt?8~7_)dyV5Ww6ES;da~S%rA%W>I~M>G'
    '>MvxZi-2FU81R~*sGvi|VUACxZo!@u;k@?-;=8QN(O8bCFu9mHT><uxZRPZy09KC|$vGC8&9bTA$&1Fnn63;D@j#FM;rzRNY;SIA'
    '21WnYG>kBx;pz{h8P=!-9-NVv3Zy)~S+45aT6}Rw1^S`)?!x@^%E{+IKT5I(^o}uI!0UO<Yo^853(ahdS0KLhz&<=;zBI@Qu$^R)'
    'NXs!(&LP7#Y8t&fkIX6X+L%dnWCE*)WUwFZk7J0>GCB&1VZ0_7HTd1~3@OM9!Sbw6LUk+L74s+yKGzHLok{E^-04f&_vh}ays2?9'
    '&Ru*0?6m{K_)<&nju)Q|BF<^f)`4f%rY4RzG<5@yi~|Aa&$Ye2{pz&&%?aiVAiauczw(%IWr93|yZpp>uOo~{)J<!%PCvYbeTcHc'
    'kFeLq_BeL(`!UX2yaMHo3G$3#&0mT30OCE5$Ncq9pKBD($|L7Xl<7*mJsvicz9&2L!xWBVdz31y802IwF@_4?FTGL#{j2+S*4iJn'
    '>43fox)|`<3*M=iK3P7TAK3Hjg}pSzxCWYX;@$M!$p00-#(+0i!{hbrC7wS|a~t31>Ye`~i<HA>;;MiF>@p-enAtY)0$ov+X&dcT'
    'jD$gr{k2A?7rz2LnedvmCjVdM^oKEO?w=5@@rqScD4$F^j~u{diJE3nky5ay4Y0xOU^m?*yXoEY>DxPWlz#A<B@OFU?63N{!{1L~'
    'Ha)F`^ONb>yGW`=$@cIWjHpSn<Ny*nu!lKTjsK)%1AEm*{UV*;kzWzN0melBe!?8*4d$e}SpQI6yiyzkUTpCa;Qdnnj9hZr%;|Dd'
    '7FDdMpHwVP)U)52n4hcxUb@lS9s53uJX?Z)H}xY}575R_t~u2OQ=e=76SNPr%i|O5;Yftz`<hOdW@f+BQj`Zd77f2RVDDY=B+vuk'
    'G4zinNZ;?6vlo^W@f!pCtZx0OO^&M%*nkul&r?&fNMAy+I)k1U$Q*E7F6&X5N`Lvj0QP&$nci%VjCmF4>|^F)oxx(NVLL}!rz)J+'
    '*eKc4mmG|M+l%EF`@IMRw8!{<$}|MNgYy!*oFpgqj$qHKCY={bRGT`{RO04vM5X9Q8mpsh`V+ms1&BX1y5RBJ4C`G0?|PlRYKacq'
    'c>;3FQ)I;Uz#V|Cc7<(fN$!Yr7JGkp{~^Z<I@Wu1{5oEHClO>!&9LT{2%ki?)71qroid`^gXGrfU#&j@{X;MZR|I<k?ictgxZzoQ'
    '?`itGx1A7U_v@VsroqHm1{qW^FNSxgM<@T8f8ab3uVIa^7lM9@K;Jnk;I&cb|FPd=m!3i)si~TNn1CsX%a+fhVjGfIX-!U-uQ@Yq'
    'O=91l2LE27ehTbN4Pk%CA9x>E`^_lj`ART_WOf7{0#+%Rh@o(NN`%U{y(8#5-TYC0qQA-KJwXnEbdoXW7UV<5>)Q~2dRKet)1azE'
    '#DY*wIaz|8I)HAI%jA<1aU3rS8Wr~6+<y&n5af$~tC76kPnt8KV2+|XOiay0-JfD9-6lJIYcJReq@|Due|0|@(l5x*HORM1Q`3$)'
    '%IP(S%T}s4C)dST5m(7vU94*RVB~4O1|7Q+liHaF<G<qf(tcxY4rVM)_d%hnYv<?$;`ID137?K@14$>jsp>CLt$zM|A3E~)HY!+$'
    'cRyU9XTYcO6`zQ7zVWH=lw&ytJxl=AJxeSjxu_+A`HVf%1~mfr>5JoYkiTGG!ud()f8h3V>u*(S3RoXUQ(&&hCSMAq0A5s>5J+Gn'
    'D9j1}Lf$9E{$l#rljU?le?+2TkC&p0=Zbh=C@+njjXASj&4%qP_7}DTn$!LjY!C3E`%B!oNeOb!PD-kSUHP*-fahaA6XH{}r(nMh'
    '_m}Z{vDRNkCc(y^emvLH%mZAzUQ9(Jr*=HjpW|G7@)mF&1AiIj2v(Rw-1jfv{0k!PALFk;FQs@$Xw~V@3*dMkXic+9I}3c<rhWxB'
    'kh+U&6=V>d4f7-Jo~M%(d3}w)&vk4ed*t}1iN`ebv7NktELDk6d|3HuyjJuX_U-|@<N|ngMQcO&QT`Ma$Y<dkYP?1TYm7!We}-9t'
    'ZZ@$uoiQ)=7FG8q=ttsDgE*H96a5lD(O<!9y4Kem`V#PW2K1(JJkZJmL1cL@6LM5GzJ6w-Vrk^+y9qYW#xv<g(TjlmBoFq0cM?wT'
    'Snp{7-tGL;hBi^icJgFOXW1qDPa??2Xpw*tW$R=_jnLJnKk;i*(_@BR&x@{xB$^i=ZH_$PMIG#IIL}fz_j4d!zu1B8I%bz+0Q{a='
    'fK6iG2Kg<YoSI$?%0~Z#_wyPao?|+nb~&L_YiCJrepCW-RG*~@$b6f{+etxlRiumkJJp6cvG?!@)?5Mp=xUf2Xb)n}IOr>&7xU&{'
    '^z_Ut^p!KW&z5&yY>L-Url{Db=@X2dkHk4<|AYPA;=gd;6mxcYe8XOLIsI#L-iITQ+R`}>c691wg=rUx#I%3wxJU?FF!p!v|5~$!'
    '{&Bcp3FK{?Uu1(V;Hc^<Br4cNYzO*Hh!&NVNckzKi=&-`J^zC~Y4U5(9@DS;z2!K!HGQ<OV!zlr#p}h%tJK7vPu|2Q<-dS!t1Sa;'
    'G3ZfrPhR;`%(pmrJV*C>o=1?6fM;N>WtF!0b-KZo5#!U#Cv!t()f(t3$R`Jz$OnrWb)2W<Cwhq&Z4T}I9QCO^4^E*}6{Z8SU7|kN'
    'I3I>H(HtSKu`k0)q(9kD*t13C{`y|c72*r5uZDZb9cACuG$?FA^~jr`UL6~GKJpg8dy;uF=>Eji!rEw)|KxpWKjom$KCjO&if6Dn'
    '!vG{uP*$JGXsWuRxs6NNFeKqU7WBV=zIek+?ekxf?QtHJ<Fifew}ehtET@&NC0nLUR!(W#PGSG`^B=_@9EyDrm$ETpR^Xb_bNx%k'
    'kti#H9U1U5b#>)Odd`uaczrw8#Bl$0myhR4um;t(01If=<tWFqe=kIl_4T4yIMm**X?6MW`9H?1QqRib_do)SDojpht?t8mSySL?'
    'ptY2eLU(_{`z7X^Vf|0h)P$-P#`9Wvr-w~XmkGBAuJ}wC*S3~cp~pU`w?xdkcXqFmr`aSZ%{>uL_2wu2dpBN|OY!!ohhlOJh2qI9'
    'Qjun_=fEqLkwDjONu3|<f7s93JHp#jUK7RRS=jHOG`swe<A&%yqp$CwQkjugxErv)93lPmeDjS7|4PPBc*wW6MzK8O{iD4K_~=pm'
    'Z|r0#+j#LAWKilTX->rC-Bu<uqb%l58P^H<PxiAEL*BzmzU2!xcoHZ^pCy9*5xPXA1wC5%zBcp8d6N|~^>r`QlArLTfIYno5AiwU'
    'HOGM`dSQ8$p90pTgp|i;5KoUf|5*s@h&A(hy-1lul4YWRw9&*R({$aUx@wB)kNo;$yihRbF|h&TOb>2hd%&kV$CE$p@+dhYa&c7C'
    '`k9|%Ih1Ul$FFZSY;d2T|FZmQ-&$prhw~zcg<u?K@g?#q67LcMcJ$2i;aoG*4u7WaTl^ONe}K<1UmW8rpnpJKxAAyS-o-wBfoA~d'
    'RU|_spG2~Ejz;$pEoQ6+`~F9LM>#!UjW|A^VmwW#_SmDZr4MT5tTwb0_GnyDjlD&AE|@!Vc8gey1=-yUdji~}56SbyQ`^5HZ)yVj'
    'HB?uB>I+>YWkgLS8cm&;#-OjJIq=2)S)8s2=({*eexe7g`5E!}|AQU^rgspYNBSYwn44(g*{E|VT1*Q#V`<|TlKnHik9du~hcz~G'
    '3iML)_<Di*l!hHXaHQ(Z)ASvcM8N0Oo0S{yE5Ur<%>Ko$t{Tvz@&i7o+Zt!|X94~)z)q<U|LmKd0ob>u!E@e1H!X?oJVjrb*b`@N'
    '8n&AnOgerTnl+C9U*6uVIdLuN0{uZ9@ih|QDjx0wV8DznCQ0a}10f6;F;oF&`1Lne?m=5Z*sjxkZ%3Ri0~+>_JI9rowf*2LeGWOG'
    'bS6ljo19rcXbc!1EpzameL9)Ws4^Y7z1|Qx!lUt@S*<k<>idmf>oumeulUh-<IjU}CqKB2uBHBD6S<>&YuvHwm2tj)8`=BUV7)v}'
    'HecC;JpLC)<ouF-q0VR695-^sUT$|AKi4O1yH*H1e>#nN^{E?eUdQ$Nm-boiTRGWP;%VN*8cdv*h{he&hTGZMk6IP7L2u)F*c)wI'
    '<8SPLDo50rx{U?)$DM2ZZ_oF=nHAP7FRa)8&{_LETl>z?zSR4h-ml=LT%3RDe@d^{Ih`~2jM~_9T8rWHB;U*T&fz+=U)^G5`m!$0'
    '8?!%7ZSecc`MlRf{6qMIv-r)^uwL<iV;mvoJPyyD{P@zb${*cL|BqWcuKln5wPgRard{C4x6zdS9dur&c3sC;Iyt}fI;z)0cX<mv'
    'zdm&Lhv{f`n{4X6VC!rqR<rQsdD%3t?t5hoJQL$dk~#HCzMdwVn&oU4g{c?1L9SKwt>t-4V;qxC8dw!NL(bpM2RYh9wwHCykfN(<'
    '42*1R+9w@hTpMgcXIY=*9ioMvMK<5_z%9Lp&;5@t<=uS_^nvwNxqfZCU<IQvH-7HjrqBLi>h|^{E1GtzKMTW6vEtPGxxZaM;a??v'
    '68O8V^cO!ze@5PNJ>S+Y(|S~!jhn^SMtGbNJ@ma^aaiAf?axcdYu^vnqJCGZrbTV;)H_qs>*vJtoZFx|Ux$NP!+IV${-EzIFJz~F'
    '6_2=)-Gt|J{#8bfx5~lvXfOUac6c0Zm*>~|fSz5nd(ZVE{7QixIn&yg=k>MgL?@%B9_jZ3Z>;@8mzvYKJddlTn&XhweH*j}*V3O!'
    'E~>kYs4&=0F1;`H;XyNa34y1>c}4xN7g=A8*Q<-T;f83sHvS+v{xsZHo`<z#<O7qH3txNr`j_$z_0MR(kHDuJ_BPuSfm?^ZrQi43'
    'sBb%VYuu~*XW{|*NiJvi$Cf)A^@f8Dsrno1%l+Z}F>i2$yzW|vA3=X)yhI#d8_(=<EyOblBcidu^+~4s8-FvqgtgwVk9hMJ=O<nB'
    'P}#qZM|#X{>5bMA@rG8BG^oqG-m1;V`|dEmM?0*q^qVzm8j;-@=S*)d7T0%k>#!fpnn4Z!7M{m;>vfh7?P0Ar4W4JYAip0^>w{jH'
    'M<ty4-@gy|1Lz}em*Z73r<_)%w4B<P^~@%zm$Mqqt@7Ho!(wmiOoNwZ-W~hd^uYMrGipf58n*>i!=)G2oyvSuTuofZ9=_DuBd2%j'
    '<U*&vbu7oO+kG!PehhsUH8Nb(*jX1*KXDyKzzd0*ts+Nx@axsB6Ro$Rku$cCdrBJNup3pDL#t)?>J|I-*{HcG#`{jT(v9A~9$t_6'
    'kr&>&-o);W2hXH;J0r_qlWsN`CgXh<zp=KEPf9W$_{HAn7Cn<bXm@Y5KjX1e@JFqtW7TuRMsGLD)sIQ~LO!8&2!y`Gcp=oLl+Tmr'
    'y>xPNh;bKJq^JGzhoxKhWqj%9E631k{dSzLor>R0i9eD(XhlxaUypeE4f?Y>52M<kN@sF6u)@Lgh32>RYeTzRpk2uIM$T#$Io`wZ'
    'dM#12I0_4X6iu9W;01`D5N~o8*RH#KCwt_`_5bMnB=RwwO3twd@15JY=+u_Y@vS}`*t;9q2+_zL7e}LL;wJJj82_?#EXFStfY$?_'
    '+rjhSdoIzJ_Qxtbnom~s_&p>WWYF-}{>NmyuhU*#W;C-=&cT^B^Mjj;U-=H#EJgkZ@XU<Q1iyrStK%mlzcU#R>U0J+Vcj22Y`-;f'
    '(TJ{9>_xrb<61GFik}$cM|>0cF2El|!d`0h#Q1ajGv^~UR6MF#oLYXhohwzGb@wC8_dcAFpX+WXg~`|&kzGCZqgv^&You=amhbk7'
    '*G|yC#C{!(N#Cm#eA*#@w8#@be(%|nbMH2@{7o}Axs}hPqx@~3k;W*hxXyZC8%JGhMm&Xd+{&o#TRl24V=H<ZI=#t!Gr5dwmnHF$'
    '!mv@?jYeEkG{*S8M;lT11v-YWFd;9KTZ{Ct;?`*l+;P3qo6~*~&#1f4WV_@pw{GH0a84HSaIM4FW^So6qFo}ox19Rk9*)9JCs(Q='
    'BIiGo?l!(;>+q_sS8UUC2JYq6b(YKSCfbf0q|d!noIyT1O~;Gk?6$Z~t?%y<{*`qRNMCZUzU_R`hp%V_UZv>eEBiq7vblENyQiLd'
    'pX$Z5L2J$4-m{4(xjieS=Xo~zI7K9zob~;4&HLybE?UF(%r@S)Pw(HNy)E~+d7HvVkZ<KYn_HlZo`F_QT~|aq&;YGIy^6Rl-&zKn'
    'P^`~;q13$=E?w0JYTJrtjna+Q;$yar-a_<a6TOSBlUrpo+4MHu=f%Z$Td0J5qqRMEpO^1lcxddwnsm_(ZB|5ded)e8RX-y19|Bf%'
    'DS9d`quI+~i8h%Nw||`Fqa)2fH`}g{vyF4`-TKWRTB;8iS|5K*(PkAr7FR{PtJZ$2TbaKHb}@%OREZu+4O-X6Iejg+&ct;@-#Ls&'
    '_J3NbzJRpXw6>*<XJ639I5)fU*?XCK{l&CVzfIAnuYp#r^;OV_ZqsUo-;dU?vc<M+hpJkR_I6XRyrB23MJwKAL}Nn>OtW3A>g9zt'
    '>>nYw-mZMi?1=P^R<ZdqxQ1xoS*?gxyY6|>&#e~|;7UERB}6;nqwlr0^enVwjr&s4-$q}`Q@kf?zO=`y|GMW?@_A7y?!CBn3TQ*x'
    'Y{WF*eDR}TLo~*1($S}CiB`s^Am3k1h85C|FSHJzncg3?Fvh*jMr{!`REykRtJ#RwSaY0P-P$<bXIi%b&eLj+_OsZ-=Vre5Tq{<$'
    'xwg?dl>TS74xNT?R&kmu=6>YDne`UVewGTwFtBG&`5#aD!ptfbXH#oBEf$KiLUB5uJ(a?s6xcteK@iM~7FvfQg=qKZ--p?s)&6++'
    '_j0~JPX9BTN73Qmf9AhWt3UJ2e0x0n-|=!xbQEn~EA=@^2ipDD(6##WVZ}ysS8jxkTJUI8zg-IoLX*`7njiCO^qpbl61w$6qQUfH'
    'e?lYI`6yTFt_ru#``DQIkD@W{LQt@*S$-P)w4Q!E6|GWe(?51`RtkSkgQ@*A{W&d7f6!m{n_Vb{Kf*%Enp!`K_Vg|HHk&`5_Ub?L'
    '%Y62K`)hKltLAFFbxyRgCn8w%@I8o4<pV5wU5ozcVw&i6|I%If-f}r1A{o%ZFbO~&JnlCudU&H(eW6{A20Qd!$A1&IfcuGQI-<8c'
    'J$qu8u733_`mz&&#S94jr0ZAiEq%>c+Et~3gEiUqqF~!URMB8`Q>5*faUW~JuxM+TaQ!8ij*mm__K4{F3l!3%Z9e&)k6zs?T7!MC'
    'B|_ce;B&9%C3=42aLn>OJXa8Zwa~`eRTujWF}!25UV8JlWHx%O$g_SflrX@0U{0b}b@7JYyQ0@P_YmLC8ucp)leUlMZo`Vv=ewe>'
    'L%|<k^j)Vpar4wCdRA23L`M=5R~kR}B{n|qCSGqxOmSs=cLXyuJ`)*VAh_rq-L@X@OK<O^FK{^?XXrV5-}oHlyK215VDTQJ0rlK|'
    '>OEJ#AKyF6lfq4c1cG&THouQ<#yx0UaP~LR!MvB(rN3)eH?%LS%65uA=bQS~&v&0dYqQmQ(HRx!S%YibznJ#~{jjacR`sIqa&PvD'
    'eS8B`o4q)>cKtwxM}&rZ3-Qce*uglwW$u?lOy3>vJLo;WiO%S4P5VeRKcRgdpaCBkI`^&rwW_R1fyk-%L!gpyKtF2q?B+2yH@#(8'
    'wO9b+ea)41=6~1AdVkzswTH#qtZ^aXxmbCP;*5K!KiBr|trF50&a~b+`j2R~yHowa<9Qy;zT0uZYA7x=zjn1nbUisrx?6SVnqkeU'
    '464n&QOs(gi&%YiU%mK)l@l*V<4*KLU*THt1!ns7Bc0n~<lbga-VnmGx!^f~&Q}nagC!TXqR+Iqd@a_S&Pa}o|9#k4?9fONO)Nut'
    'cH7Av5`D?h*L*7!$H}Jj5mc9At+$E?(Hd5p#|~(Tgk!+GOnrxji>)Qm1D$tE_4GbT0Z;Q%O@K*pUF_O^!`To&Awlb0Lt^`0p7;eR'
    'fV9?VZhULM45Il<KS7h>i$nY71n5EE;Xd_)P|*nUV6m>?EmzvF6BG+HV<oY21?_?t6YY@z1&?%WC@|RDS%c2V5bM{wP27-s*b^Va'
    '8J0qw$9C&1WWV>C>T_P%)3rpa^)2xy66Vo6DN{DnGnzU!N*lU&N6)6QSm1-K7(o`$_=SSN3OhH9eHZ+#un6o4_`7%)&1teB#f{F>'
    'd>G%~%99MRFT{(j8~8UVTC`pmC-VoQSH2#KGL*K+XGO1wd0-qw8?79As5iwrpCld7DmG<9XZ{}N?dsE63f<;zwrb7h&-Im8KL*`u'
    'uJ~%@eg{L||CKuD>MYUv76gwkmmotrXac?=C8lx4b4Db}iI=vDu0>}v%KiRjUDoYug~v3z{p5XnU6pt8_djjCM~q4KdS@Cx;hnfg'
    '(*ciN?lq|wG=6=Jd(B<EzIh$XBU%qRMp`Et)BCi#yf#<MnO{BZ<7@DK{oF*qc`|0u;C$VD&hgr}6FfkS75(T#QWn7j6K9V1*ay9#'
    'k-8<%GS-~VP;pJ)9ojF=RlAP$SufhpKcCe5-h>>3Tqb(FK*s+ewQ3JO7}LPo<R^)DYkr3$)asJtP!Gy+fNVJWZWGVF5(O_r&(Gz9'
    'mj7~&#Gh_-hI#JhI&|gl{suaOMZCMW!+Q)`*yEfg){5pSXa;%%tu@Ynb@A`lP3g~D&94l{m-?U@%{oLEUZYPmQITWr|7cd_eyQ<2'
    'A2dzMIq#D+qWAvKuc6o<TCW_*G@gIv{#FkqxmM5v-lz4$)l=&$_E3CZP43|oO8aVI>_g?+jL2|}=b`C-N_w55dC0BVbw3N<f9^)P'
    '<Ilkw1+tx5dq``ts?6HeW#C1ZlQ-P$z3O`Z>q_6#=eMe$0b0vKDA%_=+L`Yc1_kIoIiHJ{pqB~^_JdElDy<RA<a^pK@20j>H01h0'
    'K2y^3`VqbV@x3*Sr)BU$GBQaUl20^uu3bCMSCx=xza-B9_EnAd=COeYzV(>SdH-G<qA8vS@v_`5V@!L}<<_%naqAP4;5k*x=eCry'
    '_{?J@eZqJi%WyJlt|aGftbY*SBAPp+!8A-9G;?J=4bF_O#;9qGX_yR9@N7Ci)y0L+qdZ6MtrgN4E0KQD=#QiBfb<=bJ8-Bhy4A$~'
    'kqyxU2wLzs^SRZ-BVMKU{N&rD(>0FKe0aul<yppO(03Vn!JnyDp}F?uI>hrf*Qjms+~oMw`CYVcInwj$g*JH1%ix3TB$6vR*f{U>'
    'oHh8G<omEGXbuI<d*DczxFo~fzSb#~ZA8ZNA+W<O{U-N3mZ7iEksufHM7xpFg(?Ra$jv%8oL2hLZ>85^jA%R+IMNuu?H15S!1H?V'
    'G>=vJ(tU2`n$_K+J1Sp$)w7bP;MHW%58i0ZaI&m%ua9Qy9^`EK)_X6X={<Xz_rIEr!Jcfxr&unxs-$PbE?m;sevNa{#I!H{e2bo4'
    'J{UIUb>htyN;ju9;_GPdm$Rz0KN}HjxE!1lL>KE=zj1yIR;=5wj-qXiE3X}NFt!_Cuh>5{O7CO6_fj7c_cTz*HF-VhDfOA%Th55i'
    '<yzl->F}ZZbn|Z5d(8&x4_Dz}>CxB+t02D+b~JS2q12y*4g?vM3$AQ?5-)8XX-}50Sv!V)80!t?#Q7KYvR+G*KEbEh0o$gtNA~!U'
    '^p-c-a2+!8CLLUmAL;vuM=i<ja*m$eDnhO`pU)+dq1n&Rq7RbyVr<|$OS}W}m*}&eOPndT%Xu7ZpLRCUjqJV?<j#ZV-i-lk2wL$-'
    'CX!BkVxDiv@s#|y(s{elTD#2S$Ig}P_iKi1khT;1Gcbm8=t*BlV-S%|$2Ll{(Sie$##K4OF-V^ylF#fgoO*sF{UMO0q%$Z7xcE=4'
    '!<5cE+0>-#*U9cLFX=q3g!6Z?O3MA#lFoe8tP8m_VBXy%ds2)6ya>+7v~Oib_PgN6wZ*tr8V#L=aW1SaiaFA`+6BZ*G@qCHnMXDa'
    '>%m0RbUk!&){zFn2`=>qZQn9qp>sv&cOBcNB(KRfle#MVF-`z!lN|pDHqm=q@zoc$^T;kNZ9AJ1@#6yV=_TYN*&1E8>q$>MrgR}?'
    '(@Xi-I@5gKaW*><?E~2-8FC`FW$u3?TZnkL*Dob}71v^a=v3+tt|vRCnZADH)CRvCr+>JU*Du1Z_3UC4S|!a#q@UrCMI+Lly0Ohk'
    'vPaJmWptrK8~kgup)-)UkH%;Bt|aer&<ALpGVU+3-5YFv?vn2$-r`jb!WTySR|D<!B6EynI~NmsqR!^ENOL2*7;?fs!gscVEjP)x'
    '_A`=`GtxOE9o_3$k``#b2k?35D4jKpVN)mFdN9(ytJPwUb)hvSn;yQt()E5U(q_=lYM$skY#~3%j=mdH@|})57#GK$)q-#4ew<QQ'
    'f!#~%+8~~CORT-|UuY8_Y>Wk8tS%#AE5o-M`=#jIAA;(_<j=40^(A@O-TPrrG9T=0tPeb&?%7YS3&>;h{QZl@n8h!jvgc*)M~WZR'
    'nO57M-b4RQwk_h7htI~2GrgV<>6z8Vm(NS=q5M08cW3?wzsh&7<^P_`r|$Fk@a5Vh-l6rt4B1sa(!PIVpVs@%H^<rTe|g>h%ki^*'
    '&a?)a{BjR`(D<+tc%Qy|{T039UEid;G3_<k#a?;WtrpJR;iu1Lo5#DJ=|5@9g1$aIKay7Mr4?)rILF{!d|x}sI}gq0iPal*?XTBe'
    '_;`e#$IpHG9vx|3GM;Un=$rS%zWi0u3h2!Fc64JOMRNT6Z$57YU3+@|a*kI7lcC!nE<$6z*Bgnh1IS>ZBYcAvkI_u{?%t;_&S`2L'
    'o@gv2t4Swxi(BvOb-%$MJ#llV5P{al820cv{FELgU9<mL_##P{{`P$&^VtXU&9(jG(_VBo1MuFpKU}PcM{GKy1$+afN3;-+DG30;'
    'WjV3O@T=3AE3SVH*;lzC-S0Miw!TRpUyq;lPu`>6j`YYs?P2*}&>M-D?K$pt`}*vNy-Vtd&P&Vk``_bZ-;fi`Gv<w6<ijWMy!-ED'
    'Pg<|}RQ7zu7o~j~>wf3Jz8pxe<#;E{`&yCs{rJmg@U^C_{Y(xB+k$xvd=0+KzJ~VKbinq=GH6_~^frTUA--^lV2eJ|sj_uHbBv{1'
    'XG6MQ<8t<|OGEFZ_f(;4MO)a(od}I$kF8Pd{7}cj-h(%c)jH=cAAx<eW;J2MeL4>InReS5XIJf6o_I{IopD}_Ym{wpBHNv8yz%Z{'
    '4#fP&-(0Mjy~w%-@?|s2N2kekX<QFKQ1OGtp!`M3#}xan*%tdG_9Xc1iOwMD9AraRTUOYZ9A6OwXoz*1-E!dX=b%x4_lM2>S20BO'
    'z2H~Pr-Z(m_$?X#<9Mw*;2107a^~k$tWnz6^c!76w*Q+!&j94b=f0YJ2W&+xYv>)OtVz8CzBJOsmdoz@*v7R2M0D9tRz>=^cI}NO'
    'J0Szsrz!C=zY%TW+lF5_8EZ7xU;5(fCE*9Z^7=^sd}^$Ai|nD6jWtj{Q@MXP2`uC9)VSZ`SU2g~1?2-&zKE2c?<?P+=?8=?Wj~<w'
    '-N$~w?mzbVMW;~l<XE57V`4wg3pY~U-M#;6@JaT+3m+8g70@Nr8a<yE-RE!ka;mN69e$+&{#zuys4o377G&EobaN8VL1WD$wu~6_'
    '7-!)Uy6`dfSMm8MeF)o!*M0XWF5VehL{FuB2jD&M&y90vu1KecOt(via1-+lmc2Z06_+jUXI2S#mJgEiInodI!bhfmM|_EX^XY68'
    'oqD}DU}X@0rT4srjh{O)&h=9=URK}3$L??(&#AMXv0AJ$aX2qsg^Pht5;Sl_Tv*0~6(DdSF%;m3dX2QtR>$g#$EiKo&sIz6Zynr}'
    'p9A^==#=E#ABC}yV}5Vepi6*%MmBu0&_^YRj%0{q3tR!o%vI$hXs~bi7P=P+P^-hYv_p)XXvijBrS4t%M0>u{Yp<0X`#iRT!+gj<'
    'zr)1Exh*XEZtEJ7o<?f|JQ1)##EXb_sujd4ZNy_*d5tyNb~J{lyj8ya*0qrIYpJ!-zAd5i1)ClKrle=(v@X~lGVVyphSXltdCa$1'
    '$C}^k=o;kd<$c7@5tm1kuuFzbX@CWLy9szZ%WK-VO+-AtAmS+1)@Woo!+y?r8|Ri4fmvy0*{G|@rhfCC68I_jHsl<wufHdnJasl<'
    '1WZeRT^|jc(r8$#@p+-Mkzr$t7(aL=csBEPk~g&P_S9<ufXcD1W;CdetwDWI|MGdXx5en;bJolHxIU<Oxn9f5T`HsX__Jrld<}RL'
    '?I%9p>t5UNV+Q?a6TYdK1p`UxKKL`+f|r~o`EZT%3_2#=(Z;z?;c4Xah~}aa=}r&#3Pl#0&bak9j+|F77u6ojfzDg;jray*t-^0V'
    'uReBa4r-UKGRL>se@s?iKWn%yRUeECfZi)~PLFss%f%S~1}t5^ZD8O!TPHWUG9Uavj1O_}J9!;HmvogbH_Q{*8ej^WpYAV!<j_a7'
    '?j!X0#652bf9d|l^L=rSv+7de3=fP2A|4hDq4SomVZB6lV026IJ>@TFKX+#vUO5g@Z2<$8ea*%{gkEo#)LXx;U+T36FA=!I;*r+%'
    'BW#pNM#uOvj*-<%tW&a{Aa(6K{lC$Qun+!_<MSF9ni`*6mqF0nsOvc{yqIhp0IQ>9e3`ME9OG7T>=fTR-0_Rm`rhBdxDbxhTV#(&'
    'yu<R^j1K3{C|Y)0Kb+tC=QqadNLg4vikNaeCw#JE{~!2r9_S;D$qI6azN2$n`9b>-1&u)|8B=Gwi{z6J+*Y9RY*B6jf0kMo_u5hb'
    '^_9o5B4aJL1A&pM3;ye6_`DwJ0fsE6^Hz#fEJ5H(77{GqgX}v=Oc~;qdtczca`R!5KB3nrIYna@yqD(kYm|$@;X`W&9~+(Vc9u`V'
    'xIekK^qeL=$M{_(YpCD<ZhxvRt<wassfU$yU^~kHuCQha-ABm5Bwitq^d;!#uoBPGcn5CS*>SCCCXzlL%z1qBx6UDucnRRA+*|qh'
    '>eh~aWc}zpS4xbLis#PH73ZK8lHPzg5XTH2#z7v?fI*|iGc$aKtl!IX>l_T6C(X55BmMYjp6}%>-j{>9KFKrO3cW`@+J|vZxt5I!'
    '>G@-}=YT!%H>CHl?kVQc$?N0}t%IiUEJ`2jD@=gK^)`UHBt28$<JW<KD<C}{F`Xs7Cy)4~Ok`SjR+S;<A9$p%H^y1-$xR#3pNT$*'
    'M*{PW#1h{f>vN8I%<>hc0mh4x9f(+_IB%CC<1-s2;4g_clFZ$9Pxmz6UGx#(*^rG3`-yEZ=QQ!ym#~~{F7%!yy$2ZZHE8NL^pjYZ'
    't-O=HO16PtMC=%ePeB7X*~9(2NSB{A1lHcmi@7Mg^8+8HO#B)jWpb0m;tH8Zwi73eb&|5;+q885&UNN_Gx(~&J4@aY<ADYu`RXre'
    '^HaZUif+aHfl(vM^;)z~KIu$3onFFzIM{+nJK1nfM9i<m8m=C^FC(sMtQmNSZNcvXnIV#v$R=0oK>HWXUn+<zuzv&JC*(5XKz}1+'
    'MBWGR>+eY7QhU~MIRQ<|IZirL2~<LEK<>skhINYX0`tT%8|fE0g}`3aON?7?$96M+26n8uDy;A?=QUJ|7TNjhUUjiYBHX-M{zG(l'
    'f?p~19)k`qAHF3L*yK843<AHA&;?ZzB5Y5Ap%9;)H#{G_q8<Aw$R4KWUeD4`M&l+q&U|D;HnaC77DnlsC$d|ar?eCA|1ala%C$TH'
    'jnLihzCUN*ukEFJiSvYz1n4)$&}T}CHH!`@-(&JzPtZ!!V?2YQhb;D4wlbaXr4RjRCG|{kZwhay#{&P>E{n%~cWkko{QREgb0LMR'
    'GGnaeOZR=T=-?cJw~8F10I{L)1^6<#ZjUjFGG=1lYsT?gVTS)dy$&>n{=J@)nwRozsANspO*$5orH?gCyGrbP{F!mFmlUtL!@gzh'
    '$)`TnD0jEc;5nubjOgS8xn#4g51yxR<!|gGeCdKlf5yH;OMRcf#%8Rkao&W^Db5=E)|H=eA)iG$g`+Wo@qGFcGs-sWJ-wvtv&3h}'
    '{pVVmF64P&8$#M08Fr0vZUt7jDbA^(GaETjf`<!?A^d}!;7t1DnrNP5#0h`nm$aAsjAwTr@FZX-=uF)7x+-k{N}U1Yxg+?wWnMtF'
    'rSP{3W2xgzL)$4%Hl-!)TTA2wwk-Po=>dPy{sp-{`}iK%N}uwYOZO&ufQX@<!)kdqvU*Z>o>Q{)yhvlsOx&B)K?E+Ukr5mFWZg8D'
    'TdbRwDbjz#F%<SA4Doz{+Xg?<d6o~}lb{{Wi&~0U_e$p=a6)qMvVOF_jG-jm59e|T-o<qO_r9SAau7cB%1zjqO1_GBWco#h<)gy!'
    'C1b9MXBs?Bj@LMsiL-XCROs19diFxc=77^ezNJ0Ux*+ZQ0r8QL<_9}%4m=lQ#iCP4`yc0F6%X@a!5mk9iez|T8@vk3`_5V<zdH?w'
    '^DdFoG~m6>h=p%w(8bqNuUWeH@t<iQ9FC>`8Vh{jBfoY6+xUr(TgGgWoUX7XoLAb`el(%aWyDrF7q+t*Sb<mGDf;QeaaqpsV13~^'
    'cg6RjXu~m@d)*Ra7BcWf-|@*QY^NNbz-d$$8TK=LqyBB~7T=Be#Q4i(9t#RGe6}{HIF`FqI&dmK1NnrPLly=~*p!edMJpgXG1wds'
    'pA&M%Dt%0E0%y`r=AK;<FKnB>&X;attuxk?@!#-OCVif9PDJ8t=sZi{iwY{Y7C4)yI5rO1$oe1AVJJQiixv7Cg*;ASoxX=GUoF?f'
    '7vGWN!+OHI_2$`wkBL=!)3H5{-#ORLroIM$(a)$Z5YJQV%6VD9y#I1U?A5eOQu9*dqqQHvmwol~&Jli+Htbwi#~+VMx6sdaBXy=W'
    '6OYdObME}jacXR5$J5wO<GBKVk8@1&eu;S5uTj_TK9|2SW+UdYLJlhDU6+g;_S1On^!nrIbx?DLYP|gW6+B<<MNz!N;j!N|KQ`jE'
    'azE*esP6_rceD?MKF#kv#Wuv@sp|;8qI;!v1)r62NxZwL$1Uf0cb;P0L(2+Q_q<O&N72B2yuh&G?ti<}6-)AYck%5EY<U(|SKXiW'
    'TPAj#u@s19R+qoVIiU{_4J3S^%pVijc{5*L=^+A#FJ*ah4J8K7U$vfxLo@ErK2(w$y)*mUfhAg1e#pEt_GPj@F|uyND^9cyYy8$u'
    '>3MALtjbsL1^8_|OW60QwZJ~*sPx8oHTqZkR<&=YSA@Sh7(*U&uH>Hf8Mv4KCoaQb**~B1MkS6?U<Ys0Y4Iul_V$*ueui&_dEw2<'
    'l?sKor?+7Cln?W{A8*sbtT6pCx1N5?@+I5;`Ewoy#c6T&xB$ui&pfpL{h$A=wyWcR{*zgdqu#0ys<{g@7u%u3(A&|Xk#KizoEQ#='
    'Q6oYn9t6i%Y#h1%O$3^k!if)O5+_L2Eqq7JkBs92CrLl3J(B-9o6oEuKby{Hvw7iX5ZcopR&H+3i}sKCJS^I|!q1;S-->kE&!0~}'
    'rc--H|2Loh42q@MH21}fH@k2i9Wv)@TS%IOfIwh|tLy;q38QDUb&g{)EGDF&O<f3tV>H_oNqO&zz>sjv>&io{yw)qj!MK0y4l8F8'
    'svjuUfdVAL$yVP6C~#4&jK;Z~C`d8{L%i(i9alI`NC^cnjlplM<hiYbD2~#z=pb-{yh?%}zqeYQ9F5;?Ejx>S6MzO(_?g&snonI+'
    'OWJmM{Pf<fNETiEAf^Gvwr2&F7~Ui=3WP8-;RIt*F-S5O{C$E_hoqy4*KE^4S_%N&Pi1JaqC|6f$HAL&(TTAx7C=lc4;p}BHiJ<h'
    '0KyEm(FSi-(bD8p1*Py|Q-w^HOH#h+{Y~RLRsf98rCW6)oR=gNaspfx7cv>+yR!LAQPoQrD#bH=aKmx2Hoh_-bHz%CeSuS##$6VP'
    'n)#N+00dg2i5tEVb2`e;7BRFpR@O<_Pq?^7T&RPAhAsl<%Ysg((2S*WnpFY(E$=#R@!Ww^%q9T~r*?I5?!1=|&8k&^VirHIv<Z<|'
    'mw4WellIlK=2aL8ixVdWH0s2Bx~0yjb^r|%Ltdi*f>IjpL3q1G=URE{Y<pHPTq1$*_G_5CbO0cBowJXEE3tCcu5Nk<I4hbpR4a21'
    'W^sxBu(FeMNo(y0=M!k6aj_8G5VTh~vJfG|6vjCx!qPh@c_d|$k-sT{!5{G*DboANRvPgQcHW*uF&rsypt#jbZ=Cc-|F$_fXM%a}'
    'g`+b%31<<#cX(c)DixlkKF7`^@p+0sGL2h(p24w{0yse^OhGU5Tp}5Lm?LGR-et!DCx84`?_Do`Rm+zw=gxzmBCQu0L-Y(%0(ej4'
    '{DsqroxDYvK$;5fBe7)##RW#e?2`oc${!@@|8m8;W;h_@`Hn~t*;e3Grf20cu9dth;@?ZDwaIXt8EZANG=LNH%1~r>#E$?5;NO3_'
    'OX7RPXQKyWc>&n7UlRL#eq01XtP`(6M<hXPIs$9~dOJ;qXMIil`{IFf_Zw@Nu?~N=P8q+aX#10b7bH92WZ#y_;6vcBbVL$?Oo)5K'
    '?`^SeS!)EPdl`r#0zUvOHTH)28Jr^|ABa!EDS$##t&cF@J+S<F>1H`K#d@+6pnjZLN1>3hgQo?9QWenIby3(0<IdNwWT;%5)t`&D'
    'c>bcziP@JMitLbrN=hLq{#E^5J7LJOK}fvE>+VFd?0F#zla!Dcl$9ixoPRIi`<$HO(_G=M-AK}-D(nD5DSU~}q@41#L8G(`pC?FQ'
    'PCHYX26d5zSVm>Zq^Ac(CAJ(0md}`TaiZ2$Jg2aFm;eZ%0P*8F-Q!%FSWkYAC^8hE_hxdAk3jYS#ayS}V%Lnu93%r^*3aO<Dc<;C'
    'Y+|pPn`Yu!Bm+-fv2J3{0wD3!T<Kyhr*tt0e4jys#&|<iKm_13=0hpIli@5{kv>R9XlpgE-UC>KJSmshG1`chzE!%-?A$6-25@yl'
    '1Tt8EptUE1$L&RJnoEz1P!x)<)vwnrO|MN(6si|xa1L~c0Nswx9P4tOYkAjYXJiXS18ynjQB0d+jn^ok=jGW+dV`J%P+Nx48q-w1'
    '_fOW<+?SgVT27y_ujo<JPAe0vG1)}R*%dk>>Gu}tGj4A=2Z*2{^|$Nd@;W4*kX(;EjXO8xB#OlQQT$@pU43i4bZ{=2C~d5n&A?vu'
    'u0JW+`sv)&ye6B)>f!VATu3Id2OXUlFu30nDG%YOAs&4LXlO1S(%{Q;vU`F&@zjK@O01idolJv2P*CPo=*&-Ktbfd`64?dEs4e-X'
    'S$KxVWfq4@%8V<DA~^K#V*i#g-Vj0amm`YpJn_D6_hkE(ZU{0??XfOO^|&Zca^4--KlCpdgQW}^347?wXZX1+<xZuHAPelJ@I^VQ'
    'I3YuvPuD@g4w-z@--+iuaxSqRFV}+fK5rjo6wgYpkN6FR{<JKt$ijnIyND|lhipSG#k~xALV=+YzvI`amMR{_1@SmYIKQ?w6M)+Q'
    'iZ<w=-DolJi0rQYd^6Vi)U>)z?h^yv<ZmXgd~q-?c2J>cO3)Z*@k}vp0LXBLulMx$**G4oG0!b!hw#2?8{}niP}ijjgPc26kz7Ff'
    'oF$x=Df%(SOnTQ1L8v>>qoI@jV|_r_kz^Z$$H0!(?U%)(Ph+EV>&*dRKmjD!uA7L?d{_PE=-&Xc*zQ(dmVDteg(9EU$JFhUjan%;'
    'Un&9dX%0%0{$Q+u`pwb5fp-8zk-_s%YX4}BXpfeKX06O)aqI#De}ACgp}3GS_PxHwmDk{X8`{e#OD6bB6bXd>E@U2(j}p(r7@zQ6'
    'a8GZv-n|`z4QOo1y*@AI2&%%dz515k@p!KJg*lHx_B`r`S!226qI<Dl0&6Sfm;iG6iXUu*-N=s4gx|x^mokcB@!4ju%jG<6)JVo9'
    '==%>B=c?-8_y1(wg4J2ypE{EwAt%LW_}skY(mG1kJnzrSdluMi`H``XH`3MfB*&EQlo6;KD}5?Aaf>_ijLp;@N_x}Z+Y@tdZ`se4'
    'LE3tfukkpmob&-bEog3ghaf+b=R)iQu4xa;ziDju`i@<HpGsho{QDrsr}>$hw*W`74Yv!@ATd>dOzuxd?XR+FgnZLJ!Ps}Bk{)H@'
    'WyK4JDgFh2lRF@}RRrJ`V0kXw6~ul<k&N|zFp4-9iTfZx)LPCx0AM0?0zgrlBk41^9>t&K`wDTPPnqnHc<xH+;Psm-M5I78GB{3i'
    '8OVSbt`kAA-h2N}|IhHZq~2A8zwF4M=jUc7xG44R6TqvaPoPkv0I>^svCaq*tHM~I(f!N@Kq7*iPmN*C!QE8i^8PRURH^3~g{&It'
    'ot0p+;Y5IgX$N>IaJX4S5AsW#X)flq$5|G%Ki-KX-6TC_*ey3CX32Z@yv9U}VRadUQmYbh<Q9wV@+1A?_{W33)u^9EajlBo+4go5'
    'bf%DcBXm@j)dq+;))oKpx=MPj$ah!JAwVXbG#}|NtZztv_dVSzy~R14z2td)6Y&781Il;DKF+kRGj*MJSyVF6JZZ!HWaT;kL;l=|'
    'B7l_WJf0bBKx0hneMvjVkGNnn3YJM33%@i9zWZDlZ@g2_gs$V-%C>@CC4B730x`-?DkS;6`JP&a-5rHHsq>`#TnDzzQpH9!Usd+~'
    'gJ%{WK6AUKXPy`4xMCZxuutf;FNj5<$ReFX6k>PoY=AHJpNlf~0a}=Hj1ch-bl4DfTRMhh@Z+Tq`)Z>K;Ug)i1wbfh@DYDj@ddU1'
    '%b8uLGg2?Mm0gS=ut*LsVZUXPx!t=1vu62i)ica9UKTtimWx9FAbB18fouD};JIoJ`wl>ADNs-QuR!oU88<<n2LSrV3svy2Sw9Nf'
    't$I=Mz)U`S$1iM-!6;rC#~oKu&;{nrup1FG4FT+kc?EPjHNS(5Ip+)@7xAp#A5WdLcS{sG18oUCq@;?tCGE_GF^=p4D}1)So{;-P'
    ')-ALBtyzBc<h}9uAISD(OyV1Kg}5C6R)U^xnY2RJnDQL)p)aqCz9aWPqv^#%8vYA9d{88&Wysb_!L^0`-4R8&QnJ4yiz^6v*4HL{'
    'T~>Gx@-5%#S!!PFb9<J06Bk9m9-0L~7yA7D%~|~mnGJAcZZ10aoJ9PM3wJ92=Pe^?69pL}S+wF_P9gz+6CQj=_#v`n<eUp*E`!$<'
    '`^KL-)$)^<_OmoB;+w}ewcZ(XO7q#IZ%)%x(yyoF1VE%Ho;V-Ievb?v(*cDG<|t5CO%;F>x>QaU!)D-jJ9$3#4}Cy*KX4buyOj<!'
    'uOFTOV1sN_x?pyqMQ@2D)<;Q?@%%{sFnF@R6YoqX6NM-+e2{VNSdWcLoUE#3iorAQ=vnf`r>wZ9;MZcT&~Mst0-k#3gF^RGMxPUU'
    '-&x6U(JiaBO!&DB`PyFX|1jUrr($_A2I3ajevYvUa-4>&NXm%n?)Nkw3IJd1mn@6@iQeHCC4FIS${m2+8TjWG0pKRvw|DbwP6FBz'
    'kD@sMi?TG<AIXNLJQoad>$m9@vD`Xia=d&PP2F$@FdY{=&9Xu55(5rJU#4PrqzY^`N=QmX(di}eF-`^rKb>+CtLW<lAS<o;Rdf>5'
    'c%xHXh*`ycFEo!(7G+A>ocgzViRGsu+g5>HI<)W3x0-KXo|!Sr2{GQmEw))S-$Mbfj}Qr`oBC<4Fe0PcKjM4v0U#j}I3=x{@Em3f'
    '6#O9`&At!->ydEE1%nzWtm14LSCZr_G>>RIeHpM0pJAJUKYh^N+}gCC!AkG@KEtob_Q%BKV%%>u-@R`yp{wdd=ZvHv27sn?gp6mz'
    'dZ*Mm_m7M3(jH~#F!8f8WVP0-*N4m^V6xB}#!0rJk~O>dnVGh|_ARtu^f`d;ac&cD3%2XsXYWefvwCz-mQVUo5;hVK(3GpM&u24!'
    'N2-8+cQMw*ipIv;iK0uPTO__&Kl!3Cets&N+aSq#57~-hO-P!S1(VQ|4LV}Jli+8@{DuY{R)3m%MQ1WqnC*M_aRY|*oJM^9Ma&U4'
    'Dfrdwx&-J|pV9WP{J}Cj-;H?#<mjq`<Q+80d1pV@Ir(goSvg=nW$}2$BbYA;P_@JgZoByI#`r#gr(DPmlDyXV4UHW1x~ArUgd%Q&'
    'lpko@ZVHT;!ntu19u&Q!e+A}J_%eiV?&Q1SQsPl#e*Th7N+-Uy_f;WqeKyL+_;0Z<C?Yz$J;b^t{ODRnNIt3k@+4o0ri`^d8}BDQ'
    'i|qp%dy;P@_RO>O7zKadhC8A;(rbz_?`7E$ZP;g2Eg$(TyTwg%ob;UheyPTWu>xQZe;JB``7aKVH!|K!`!3fa<9Vwup7&rb51xsF'
    'pAAtQ&9j+KWioL1G+D_#qB$g*4}hk4ZDe78;|%qy3abz<5$gsX5*Qtk(0>uM;;?K?V-`~5)?+c^VRvIq`XPz-i3jsuU`^UtbW#<v'
    'b-t;y-pzUhng>;P0{57d-#7QRJBZ>hPBP}#sNWDTC*G&eCiwr`Mt|O?<#TeZm*D;xgOHo4Jg}L?oD$dTdAZOXtWt6fhkE~3S-*E='
    'k@2i}VSAOeAH9q*_cPZgNw)*&j-{B__RO`<^rs0LLo&=c;m6?btr9TQZ>-B90f}wuGuczI->YNjNj!G@AewTZ_^VUWeE!#16n0AJ'
    'w)Z}>=fLI!9Dz+=U%IcWiWO{*BwNE%2WwHa^!tcU;yDq{1ALeYH%mN{Z8J_plZlC<$p~YvljmIVpRaUsY5(ZrdgeS*yko|=KH7_C'
    '?S}w{LF>!l6|~21q5xJ%I^$r^NkI2{+~4Z!kMWJw`*?feoLv7~EJ&Gs2m!DZUM}e$me^?G-#Z_L21WCq7^kyZn|7dzml<msD&Ovb'
    '|K79|UQ79JPY&YjwC1n_f~wFXBp*Jf&d5&Kg|t69rVQV3am=wn87owN=JslrOqLO2*%@Qm$+2uuzz_{eNzRV(Y##}1^u7efe3WYL'
    'l=8>ZJvtsbt+v8W)K6kbIsP_?-(?-xpP_vU^~Bn*XV+}sp!r_ry&C&bMh9W=CFyHfhJS-YQMSQdlZ;e>WX3PCe?S(I_k7Weu)5Ur'
    'lI3r^!+`t^?oQe}z(jRq{5}zHw@Mt}rSB}r(P`r+7r(&u51zFSxwr!4-EPr-uA!I&?%Nxmtvebr_rW@(Fm|nnvdL_$h9aWC)Wz70'
    '-kXT`0JkyTw}+`Sz;SQHt797Hc=&^HJshuW_%^%B=bazVi?NM}$J}yauMt-p%CqtEpjfv!UpIdx*FnVK)%ms_?8BCEGgo!b!20aW'
    'Wt}I+&%TUPScKv@yU3k+7G%S-O?VAOp}Z_w+&}W0&0l~oVEW$&dA1+mk3+&BV_<mQ9_>YgeUX^MZ(y1jW68Qm;dlGJ`Ebs2J!iUy'
    'p3xban3FZm{*yt!PmgH<KCyu{VayQm-Ic~O0bg`-%8%}A3L1K8eL$BEs~CU028`oa8FadOgny24-6HAslH;6&gnx-KVxOKR;J;aJ'
    'Fh(gkmdqlY=Dph;-^=(W19$a#gOSB*#+co~HHr6GKWc`u|GWr1&de;vfIH&Mp?Rx3H&H;k(q~1p_`D8dd^>P6zs#Jx?cY6XvbuYg'
    '+@DWmbAq-fF>Oman3JAB&rHz`zlYXe)7}%)9^--sS1sec=7aOh^6HVSC?HYX*jL)K!okFsefxZ7V8P`1I(;P{6y}YdMdMMrMd303'
    '6u3C10lMzQ%^X$i{!zn<M>76XTz>k!F_s?h{zfyP9rigX$GT!ohU@gW!Iwzitn4Pk`}O>c9=}Cna!(({282#OOT~JloQk8|<DI`@'
    'Cp9itl1-=Xb6Mo%G@|pb(fHJ@e&&l$#2VUJ{zPrl3A@d}3f<Wqw+x#jW%qo`?nu}}kL^=5&DMDqx0%<<wFPdQKZ7rXtKIMJN;VXI'
    'nQ)$=oX1JnAPz7?`+NU>W~`FqAnoB}UvL2XaQKNowkCWpXpS>(AV+hcu?7M5LtzUVB^19nPQAUtd5L)BeLV9(GUg|pt+R+V^bS+6'
    'EE+0);<I+`%T>{cH`IRXzwjep&^VBr{D@qZvGjS0_ZtQ2bxc+^Pm7x^-p_?|&}3Zs)P2s1k0;KM@aL)mC|5M;La|K|+lFsdjzcv_'
    'VIDwZs`!oi5qX|mjN^s$_ax?C;G<-bJmRZ-h9+dYlHJRG;dyn*V<lVZ;tz8dqOtuaISPMJH0r)cvS@hA^e7rRvoF@nv&e`E@ilDQ'
    '@qLh4V!V&ymw^L2JPJj_h(eL|Au+zAi=r=(@7MCV^Uj!Ke*U9pg;DZZucLKr+im>-IV6mc<^3yP*gwbPq;r^&4`%o@^jLI`6g}g0'
    'xci-4%X@hv@=j9YL(U@0L(FSk{LXXI_%At^BmAnY$2G**;@rrk-R8O0qt0lt|Af~k_&o7D+rWOExlmFH?>F%x@QH^_133446Kz#4'
    'h>BxQ(THMIB%8saIm&mSFw4f@``7GZ=GleoA%`lr^z&0|_(@@Pp-YQqr7G{!xk>$*^jy>jNaxQWr<C|07xb32I~3oAtN6Q+&RWK~'
    '&}-J&A_l?uhaa+8G3a~ciF`}plhVGXNB$@AcOvI0otuUNU9!0d*H5Ufi6>N|fOz@5(Oi95FpK?Sy=Ay@o)B*jJjSM=fzVDDu%h$b'
    'ruCV-mya~o;QylnRt7fmzTpnngs3hB%??G=J=M?$a+Hg*qNuYCzPr#k$bLiAJIKNs05|4W(R{lL+ZF4X!aT@^93pmtYx(_J2eL}%'
    'soVP#7}z#Zqk<a?W#vnX{C?zGAa5DEhB!A&KQk`E-xSS-oI`xpqTIfn;d2jM_*%{=h7-+%ek6+P$ou8@nfX18r%K;nEua63V&Ev+'
    '^FGa2WXxad5z#DDhcM(3<5d0q{PB4`qS#kZ)%ofB4%@pq^S2`!;I*qQn+s3Lxn-Z(ds)b5t#Mfj3|B#q!@zfc+L%%Lm01rb8d<t|'
    'H7De4wBDL4*l{dpzG_|<=l;c5bZ)*8FmF-ce}W5;KJLf(j`BaKO@U@Hy+1S79l6LTeD7%bc5SXcZL}$K6SZ6`>AZQ853`pPrXa={'
    'iG3~W=2k~l7|OE~d9kYDm8$QM%4bjK)XGB7>UR};;Uca&R}*%OF1+<?1RsZLj-D%ZN6kVt&c{Q%=au-;RWtw)G6h8rQ5c<@MLi$b'
    'eu6&@brM3+lt|=Hyuhxy97IEKG;=J8MjI~`+%IX{z)BnIGu6$$^cg+*w$V5XwMtyFJNa+u3#n#jpvRGQpnW9!xVD%+?`WK@EL*B4'
    '#<BcoYmE58b9t}iEw4>f5^HmBTOS|oNwO%U(jC@Dohqwf+a;q^)ohlVhw~?EYUk!Zg8Yx!+q6)e&GSEsxu>7`Qt|0WE}Yud)6?wd'
    'G(Vlse$fAyruL68cq^6i(`iPjs{M8UXZJpz9slpR+eC>PRW4)e_Q1u4)eYCj;9{wwj?Ut!8m!K)&33rq+Da1h+(hjl()F8dUFg^A'
    '9%nC%r)U3Z^Sw~&UJDmoLo(#-b0hcS`_vWj7WaxqJ^tp`dk*@v)p=i_;B(tW^K_f|py$(=M6)cvF+K(xCohU3mRG$icvf_4F816&'
    'U|zMLJ1}NTG+b_NrnLTH)snxPwZW_(Ka3U61y4UprFoIoJIu|CKY!*6PgZd@3xEDB&h7m4$It03{1N;ty%q9rdD;{DF%0rW`u|+<'
    'Z6=F@{aL+T|1<q_T)j<a$IMz_4y~VPI6!=e_yL;i;cw_hEbHBF+%!AylfF?up$M^&qaf=|F^=UUZuC=Wq6pq(D9@h4^I>gdeJZ1v'
    'p;4m>O$Wwyue{$7?>xf4II$ztHCgCuYWh1a;troW$9o%2AuPww*ZPm~PSz8Q&m0R@?_%ABYi`Bw68d30zL#Ecc8>3743F&~&)|<a'
    'w_uARouYsr$raSGiko_^ora*r$=QD&th={G?sc@dcHiqOf3!HiKKCNO(YO3jxSYJ#ij(){d(ZaYC%5I=M^V?PG8|chUwvYsp4Dsi'
    'M@_3I=>OKc&FER{Yu9aBudcr&J`_#fTT$<Ma(Nw%bN;4Tczv!}-RE(E{<}@y>-5Zi!5_`ez4yhn_w1}Ex3b-R?&iABOEh7Nh@NW$'
    'r`2-S_3?0AdQH8P#=Fk>&&!qnJh}GV*0Q^)S(pduPs`qDZND~}c6ZaH88~bIeSCc#&GNklT}yNKM`T-$x>lFYTJJ{tdW%;6d-#r8'
    'Xi{DQceeMp>r|sXr6+Y&vrd)6Bbp++HO{pHj@h*!pN=I}baTdyz=;kR7bS|SvR?Yq-JwnnbOEvxx!`lyK!McrN$8hNZYnqt1<DK1'
    'k98wHw@$Lck3_z-DvAr8e?U6VlK2^#(Ep5^@c@fMa?wX#Xtl`Kll(_<*`;W1xy%`jqaYKl;N^>FZ&dSz(s1DPoKe01^|%{#E7<fn'
    '2A<TR7jnJJAH=u1eaCt2=N8|19__JBy3FU#Q^h?$aDGHX>+nt8+u87*th9ZS2cD@P+c^!!$K1aA4)6!?pRdMFdJ)kC+1T5Gpbh4E'
    '1G>L-KtluFB+>!>T%wuag`7tg)5?V#257t#<Ob<>B0skkCi2RpE*RH<(v3{v(<NCq09~hWF&L9kqfFdeQuUcsA@*Nx3-W5GKDURd'
    'XC`cYsgqt~to{tey|aC)s2N3bRAbF-YQRO_CH5ixOcPIkg1)Ec5B&!i0u<wob6b;oclI^exo&*j`jEzoo6o+>C6M~1#(yIZ*346t'
    '-)GEO@T2RJ>v9nv(s^4lC*$_ZIdY@ecx=iB!5A-l;vMGL6fS+ASyw{(r;_==?Az6AG1&t9D)r@RZt-Z|B=f*uc0{}EuM+0~dG{@%'
    'bI=VxPdA%yi}hTQosGDFMRFMVDf*q}d(t&^r0&o77|u7Vs>1XVBb@YQpul?M+cHl^&<WYuXt>+oHQy0yEnj4Q?%jJP&N04U)F9(`'
    'NL_v@8e}ewcW~XPb338$C&!c8<E&gLu^u{aN;C~mU1#Q0E8o3poO>4cs&zqZppu(%p5PMASF>ZudTp&Y*dDZ(-1tV)L@A!nnROG$'
    ')QN?LFhq;>5{hasgJ+p5A;!Sx$g`nG*AMLnXEQq<URja;m`B_}-LLqOK3^M=H^{MqL>{>OUaXs1Ptxs5t2x*Fl6h;1Gf6yJG{FG<'
    'By)E~9o5M2IT7CsA*WM(g?&w+5pkWA5&F3q{1Q3m(y#W!ehJZNLEmr60I64Cz5b>VHs`eI&)N1p`$>{>=DHlp#^m4AGUS1e@X{7_'
    '8PTv+HZ<oLJ8AA^#uIQ8Rgps?o=aoCyEZzXg`Y+?27lmF6z_J{U+7#1)EB<jca<)n_czvq)`R+Z9l3pH&>H0mr}<`a?9;!2%LU~h'
    '=(1Y3(0i+!9Byb$S7{lq^*GW|xK2rl`HRx&5>3)tk-w6S2@~~7GJdc3emPF-dEk%^H=gVbo%O>P^|_QDD=>3$GZ@r)r8Ajhzgw)2'
    'qA^B@y09OU4cpYHqY`5?lXSs*DjI{<Z~kbK>yX~wV;c-jHJ0p4N8KD;=h@O$11?ecr$l|_QC9ANURU6z-vYbE&F@|XF2rakbynE0'
    '73Xhpfq7BaNfe=va$MVKD;n0dWnL`f)Or3Enl2&7i1jjguJ{}oYqd`mQzzc!2l4MBK9(MbI!k5)c+5rMBhCvwKE%Z2Gsn4-GhX-V'
    'p4F-kR6`_gKIptnh2EkXjB2?yS#h(A1N=<xtrEJo@sl@%pMo3MXkH|mh#q!L)FjBu#(7+mk84<C&rM9EZe%KXtMT3e@>*_e(^r=('
    'xwebuO3Ea2yvUI=X=}^AHsrmK-5bd<#5E?&#(o@Q5&rcbbbdsGh?njM@qlyKsK0TY_2=4$XO&n^de+Yq+0a~vI`;XLcI;PhN}P+?'
    '9hS6z;gf6Mr%s6*b9J_rBGFI#b3bkib(r_Fm%*)*uN1MD+;FE_Bz?#_2>QDpKk*9K86R<zDNE!#ZU<y%v`PuP^=dZN)&4H7K_J%&'
    'yy}OdK@p$AS>SjVpF>eY1&t7*4djDp+Cz59wH3Yzeq=TjWVyu6H90R6`EuF!w)x(&rT38i`;T~wj|N7!bki|$?zrybJ%8T9k3{rB'
    'XTNi;D4xRO6F6#hj!D;M-kh#ka?hhDu!l(>gp5kBS%;g*7j_9=Ag__~edU>aq}p1MZo1-T2^sewM}T-A*__RET@r(jfmiEubB}d~'
    '-_ZjeT=+K`*Wwn@T;wX6392<<{}Zrkw;9Q4Zai{r?lZB_k`IY9DD79fv~lgYF|>D|s|Xss!v6_83CXmZv>|@HK_9;NVXHjB_*%KX'
    ';=PaJI~5u~n&zArTyOBI)@OW@Yq0}H5Nkfk!>3!iLRS*cEJ}arQtB4QHIJ}dhz)F_Xl5O`k*1p$^<hCD-O--&K@vPw*azZT8yLsl'
    '$LxJC#_Z(Kz)0yh2f43-oCo3oPx0T)3q5z|r}G`n+G29-j14gE%Z_uxE{^w)aU=2EL=EWvBU{wuF}&77PraipZo+BmuyVcEx`w)_'
    'tsrIY7iW=Z_&8y|{Bl2gesm_wJB}?v-WzgR$SSR8FmF%r1fk1_^NDzFf=4kg5{*Zt&d?`aYFLY0(x-ZZu~jAAZ>0Q7kQKVQmW{^j'
    '(FXPj@OX+ZYG2eHzC+}VXn&LO?t7e2%sW$Y>V&PK{ZU-+lFk_T(u14_8OKla&OPdPcy=B8eh59GljDpwSA`Rr%#pny8hhQ*z?$=b'
    'NS^&|GjAid8LuJHZWOpJ#NNc%vSQZvGD5D0YIKHmO^-9y58)r_zK`wfnva?;k3QmZUh8dUM^FAp&?B#}D|j!kB}xyymqn(n!!lJ}'
    'BkfT`*C9QO&hzQJe#t@9`sJ>j*RTDZEc2DmL5xku^<y8UXjHD>WB9qXfB7K#d`O;P(0S@!<1A~xcI-d>635GU23fx)@mxK3^?PSi'
    'JkM8Yc~;p?JnUaz;&RS<ZCyLwGj2Ye(hn3L@ZHP$Zml+#rO0`AuJOH`qj8vc=+m)8JXJN?WPMU%A+B`aNzjm_Io1JNRuGkblOCY1'
    '{X(xS<5}^(pk}bJ|ApR~6>s32f{d6!`reE^jp-`YyW`I8t|;G#T8DtnM-(&$;k~U9l74%{I;m^lbW=;-Yf<Mi-JlZ~JoRi~(>T}c'
    'DsA3|+!wNmLz0VAoA)PqO|>PP!}e3nw}swjy!WojapK+gO(KC+-KTYPJq}y>#$i`UpL+Z*6@vo*jB5rY__7$YH_Xa$Lre!cw0Z~0'
    '#jV1vE%rvdL-Dd@h`21-CS;QmEs~DX;HK@UKM;>g;xN%`N#dytjE>4r>g`ERoSEk68v5JlTg7KWH7GaUDeNnfRUfk#VXM%(A`X0I'
    '-Gpl{I~$@M<ZKo_T0^pXM?<o|f<}EG44ZfLMvOJn>!I*10u!zAeJnp&-jHr08Y!abVCgooxvtC}@AY8I+Q*wXpDG^-O-9xEpmXmQ'
    'w~(zu{)c?7jXBACL(;=5XFl_yUL*WK;A?AOrkNhVCv88+*n65I@tgzEEgG%^n-K5cJ^n2#W+$*9WXICKPfbzh7di1{4@U1(`=XnD'
    'DqP~k^T}RL_QsIUVEvtALZh9)tGWZ-i$l;tY<Gy?`zN7u^pu?{@R72<Ki9j<imh=>B~pA`=Le8YyPw!cG@6rf5D^QP?@I6^^$gaB'
    '1%F5WDsYu+!S9{Wl!3C=JpbO2_UBugPr--I4I6tq_+YttBiFm_y=jcTT;uj#-7{5JzsToG)z??pG_0AP_ZR0iXk6Y@9XEB4r{e%}'
    'y{gM}d_ZE?;@E(|_Zj$B*(WDevtIGBUEB|WWG8%6(3`l{e*e&X29Bsp|G~%9Rq;3r_9fT-9NyPgO87oE@wK8C4;s8i@4}9bYy5E2'
    'QoS#z*&o*nnV?CktmE&$prLB?F7x()7lUrLr885S>V}ovhmGssVBW7A=gf_U1^<(DkNzF;_ulZFu1RFbUNlLr(3%T55bs_3J*p=D'
    'BK4m5d-WbPhD9EB`_r{E#}@^%7K7M}IJZgdqlk~Pj!o}<-m6{%Djz3%OsaO|ihUoTE#j>enpc1K*?OSX5AEZcbM%a7w4I}@S8-l+'
    'SGu0bIi;T-fHgs%K*^_hjNxW1WCoobj)9XbOzC=B=8ALDe<E3dzIZpOldI>dIBqH~CC`C%)bD5AFs_rK_s935sNFaiH7i-3?-_5V'
    ';{3L#$tCKwx8BrPnvrGDNH^{~=Z<&NYQ%LlOgdIJd9ZPo65q>n>$4uA#(Y@yue?X^?MK%SQ`ZYW^m`{_y-i^MXzx`n*sHdMD(@4n'
    'M_WtQCnQ@$^hl{4AeZQ@?qCm1hHDkW)z^h~w1(WGJy@bPuDVV?-#I*izr1e6b3A@uJy4%fhhSP~zsma;W7fD1*Iqnn-u1i>Irq#t'
    '%FjDsAfG(VpPV9MuI<GB)*hXm=Sg}k?Hbd@#C~{B<?bF=-s9?fpd%m_zY=w$i#J(=U(_5)_xgBIYg75t9!7~+j-a)(IzN%W@gwsL'
    '(HK^sujXCPlTu#A9OC#?C7Nv!<7+L|IVOE{OY-wL;hF-wPkE#0!9sSBtQSu7AE@yO+pEPj3Z`BwQoJbT3%y$xb+)_=`Qq~P&=*M1'
    'nR~T>GvRSgleHq!dsI*GiK_0Mq~C|<HKS5p)ag&H%eE)ybxHY{r5sq_KR>-Tn)lSL;1%^T5GVcQ8cElwGYR<|=P@cip!&)}hk2#>'
    'PBs_B?Gx+X$y)1cl775op7lkY8AX@!tlzy~(cCNR_0GGjBlVs4pF_8Gn7VBL9kbTGspbP7xUr&%TZqT!a2--DcOIXibi6;LYtVm2'
    '<qbUQ4<vl2L?iI;AeOY5dW${#hu`<%YuqPDoXuqayQB^n=QfCZ5WW^UR`93wSdWg!Bjk!l_Q6{c3v~mYA;y9UoKZ?va*ieIz``b8'
    '&9my7#Mpp9=6;F#u#Ll>@sKvo9`Rn%8K>7M%&reC-!JU2%s!k7L*Uwm?g(9`evIo)%Drl*>P^YMgNeG8iLuJ}BmSvq6|{id9>z>@'
    '?T~f$+DPB8=nGcndOj-WmwjmLe`w`qdA7^A_g;1_=TaVd({VjQu9IQt$)pc)ok5w4U>(<?S0S3`I-U3H%5)*}=rOjeHGQ})sha$4'
    '-7k{mv%tQ|yamW;wPyGC89CaGm=5@!q+cI>C}Uimd^Yi@`?=8isyaWW4wQNB>c>RSNv6kq_LxMBQuM<F{UmbET<&kMj<JJ9$gz*`'
    'n(k98<7_g=R@U|+Jw5Je8L&=S$}4PN2JTTlTlODepHc0zbI19Xz)6btFN1E~3Ps*7u&b!CR0*^5P35~RK12I?{pYR?Jbl9{AV!5;'
    'U9KVH_3%uyo?G%a$4cl|=GsBeC7E|-T&U(Zx(BDiB>wd}D!gK%_JF{eEl~?v)MO#P;F9eJynyN*BWsJrJSWNTvz{yS-9#=r*Y}4_'
    '4BBD;4962CuhuxqjPnLQu=PF0VdQXjfpOv3SN+Jff;{I)bXvO7zMn+x64|o>a_Y*MkB=GZ)^E7?2>g0cJZJRI5H&$jw>qOvEXPV@'
    'y!9w!AJ@P}Z#zjRHf+LP=t3{cw=g&6Ez;)VF^aPkk5TqkIfbah#p7C@gM3f+IA3SPN_5=$V-_9dnhbQkrAeOm>bIg1vX}I_XT%<p'
    'd;Hn+)Zf|lvGw?|K4do}pSw^!z;&#sq-8(*iczCx@aE;qI$p_`reWeb*cFk$F*%8Ag)R|e3^`svv`O+u_XtV#`IEonTpR>{UzK;d'
    'KMC7TaX(VfIM<4M-z{`M+!b)Nf}fiA3O$FfFN*6Ahg3~Hrb*H7Rr+_i4pCXu6{@yQ*?sTSn2RLSM6V#STRagXMt#}wQ?t5Un|)Du'
    'd`4ZM)HoB@nKgfs*F~iVSVqBnJe_ZE+C_&rr#oIpBMv6%pm~UC;tbnC<evir!L}S@*0k-Lj*Td+Hpkgb?2`OG-m7({4@2Qwy?i1^'
    'Pt8ll--TVm`SWyubR82Bs}Oyd)cdk91QHty-(-r%ahzV=8~aZAdX*0=>Y|HxLB`0>WNYX?FwK1`=4kfJRQ|>oLwKiyBR4B#T;mLO'
    '1^hI6?;hymq9%vJgljCh(ziRzAIZ*e`&!<7A;%OCP=0SM2Y^}Sy8G4jCv}1z>-`xy&3gWEoGc?pQ((H-4x3jKJxL3~r>*EV;nU?k'
    '?T)%dxsQ+U7qp$Iiz9TE{<(Y2@YShWb(|Ys7Ihmq?>o6iM!X<dV<C&*UQJth{QzfLPW!r4-wWE~a^j4z?JjX$df%npMK)%Ve<$9p'
    '?JU-hMX&Vpz22yO{p*M0n{ls#V$RER43X^<U*cL!pNRAms57JD4T0uO^%8Q+G0(TVIY#O`ac1K)msN|tMfM2EK^JwGjrX8V2-!BX'
    'Eo4^dDtHjT_sjQX_xO<4%lK<^B{6a--Tz@-fcyNM?Ec05ukIhPp4%05Rg*saO;q6ev5dp6uYu=*ud2CGdUVN~JM0r99jEx#UA4jo'
    '_!i|?+DyGA*HV2&joFnx`v+4WXlLQ*zPV=TJ@#nLwBJX~YqVc+JT~TQ$vmfIj+!1jcrRj_p@;r*hn2E%Q0v3QO?};a_2IZUZ;)fD'
    'ZvV?O8?RyMO12*K<->#C6G`60wJFM|AG7~zY*+)-4-agCyG{D-42;{otoWq2_FYU*^Ey%QqxU8-d^(oLwL>(IGVv-_N!H!b7~At*'
    'TvOoOfyusxY#X%R6#tPi?O4w-#)8--@dL3|&~=>BYJ$37E4J%RKa<R-jexiQp#4(443!V;kf^<|?Pm6~7QPTcgEQ->?p5=|8D06h'
    'PhRrONlYBuv~0UTHdZrir=&j{{dOYMtl<7Vz&~OgGvtbR{*G&Oqo<gtCG_3r%edE;F&&Sva7Jxs<;zBmCieTV4c1nD7g4W6_yEGY'
    'vzr*7js+qPlUchy-Fr&)@=WzcHpa#^Fpa%T^jS>QgaDomxXeeqn4Z0rF@^{{z&zt3CrJ3f+V@z}-;bUd`<MkC#<jqEZxi-;(0@1a'
    '4!qx#sflrrEW3XO?Vod$I99R)7|R#exc=^#Cc^i=lyx~Y{zLMX+{B$7zHttc`$h68#(&Egm+|{|$EJD^5KrH8@4U@SuKQr=UkyDe'
    'RYOPiu8QIw6|K;<^?Cg5sXmsT?opdXN5w~UG#B|F(mwaehL1LLN3VtG>!o=Y=VYnBQ+9-^^Kbz^XNkIyQnzBv`aEsB(LN);F+?nu'
    '>zprT{W5W%pjE~v6%?jJeOA1e_6#u><Z!S*0Q@xZot?Y?E<aJ<8NIbqSSN)6YM`F|g?LU;<@hr$M%S;%sF|pLs}@0D?>L9OTR8(y'
    'D}E!L^f=iJmP)?8t|~Q>UHgFZE`8d2>rL8vJN2)sb(Ga-Ue<J6i2AFvC)Z_x>xb*V@9{By0+%9wpH~h05%tc9@1ZU^*Zs_>Lu+7p'
    ')~LUR`kE|jtrCwZrEkk|78Y4GZDl=r_Oqeh&j9wiYb}H7f@5J=yOb^^@L+C4dO?$QD5Hnj8`lXXy^`z|#{PA#GPjuPhsx)1UBTKl'
    '#^sdn<BRd!uE8j&GcnG88v!rLSSQlymZ3>wb+HZtr!0HIh?=UI`zZC>C2D8BZn(~8QXhiP@TFA*u954C=4BmC^ZC;Mn`JL0F@}|g'
    'HPAwj^XNohq8Aw#ecqu?hkS<Wizd$GOz1jCq5n))N#EC9{qK*UF+krN{CkxD+MTM=CrQxZ6U~1&tBZP*=v_+Z0QIRP{!q{->@bO^'
    'M4#Lxd`iBRxaW&n+*oJ!TZr1iZg&^cQGXxD1je7${*rZrIQ~RuZh@MZvUd(*hNSm4avZx9bXPughg{c__YwB)XEoQzb_PEZHA&_D'
    'ucLL*IODvAEZg<_%jfhvFdnY4`cjGf&oJT*YsYK-;^SYg1t915K|EXYs`fMLVjE);7?m4xc3@MXmS^%DmygE!6kmtyPwPNyIt1PU'
    'IVo|^Y~_dI{X$)Y8S&|k+`lBA%dF4G7>fhW8P`CvN}S6DdyDZF?s6&TXiq^~+umii1<qfuD{9de+UZza`o9-hAJYYPIEUE2uCWpG'
    '_2`Nm_x9+Jm}j`koTpmThwr^RmwF8SPwV+<yHV{^y(IXL!MhXo;=Mmb)b@;ZtoR<%`zEdrz2h_Ak2tGe*B(#fVWdwS7*vH@;rcu>'
    'KDIn7zM%bz+RifK2Bhl;vhO?TIKYI9@kff+(eIL9Ca`#PE%Y+)9@h%FgP2pqzWw@<^fKY^ARfMo<5R7p><z2)&Gj?yb3^fr+a1<_'
    'bBX*$2>+$|KB0R#;(75rgzON0L3LkF)Gsjn=wb}_Hudx+x*={Zdf&oEZXOc3@{MJ2W&>A#c?<Ft^qAR07ZCN<E4QY6S8sTi4`4pq'
    'km)U9zt>Bm4?&!#z`dp0t2qA^x-IFj?~DZy_0skn6Nu}Da-AuaD;e*rlHqHf%Y<WesIP{7+3#o7W#*oXeAU60^o~Q;{-rP>Ixi@R'
    '!6^veV1hO>u}k8b47^yfrV8vW8b8|xICJoK%((ZOtkEm|@@)56{)VwPGES>LOP>zTE!jz=yF{>&SgxCAIo7)$>(d6t+Q4|LGppk@'
    'X`d|TN!SkQNz!-SQ2rVC)qTbQnQ<5qGt8>XsrqqWbZkS{4C0&?_DL&ULe(1OdsNIu;-p1RJ@AX-Go3r#M}4JqXFMkrhxx>|iEAEb'
    '$B$S~Qu9@KL$Yn;9y?@D3!N+Ros178z6)3CyE=L@UNiSIwwadb2TA<IxG(N^CVf>|dyG2!k#EQ6J!@a@eQs)w%P_Gwaa|tmPq?Gq'
    'dhV0`iB943B$r*U^*eT@<XLxgufBh{4vH^4G4FYPXfLF5rzBRZNIG{@=G<sq|Bm;1w&>}icxv}?3^JAl>O80TG3Nk0lHD;6xbur<'
    '=@hAPD_YX`igOpCul4=DCTTSNzROqZ%{?@3U)X1|j~{AEaxS4&+MwPB$z=3S=9(z!b(4J+C2i<@HT}DakIJ5tH#6VVILkUeO4M!1'
    '@QEg4G3*<Tdk5Uh4q&{%b0qzE^I>!0a~@CP-iI+W$SUN80Q)j=&!(N3q1!2bBJHYb#jKCj{!$lJHRm&8ms$2N$-6g>6(r7&86UWh'
    'V@Uq{fUaVG_&CnS>vhQLrTDmBTAYg_*72f!eve{}kH(eu848<Toy$WU<BWZls@G&1*B#@pH^2aK?jYlW754X^jxFhPWIZS=hWhY&'
    '_gXl0(s>wPjXf{p8Mg;9=4AZF;NjATD)0Zsdg@rnH^%uWMw7`uIgd^Lo%A_A@Vzz?a}s=1<nA$lOz{`(Gf(@eJBfazQf6>3%}4y6'
    '`Qn?54JbLAts`!XKA4<WYSNgj-Jochf0yr1;oJPJgFHapL(-Fe?u>ki%=l7AVJ{mBC;mnLSdz|EzLwFSQ__KR7fVp*<*t{fz~(PA'
    'ZP;Yq*_U$mo)&H2;vB_BbOUC9Xhq^5ALXQ__`KZHMC?ZPxVno=Xg_1R*Qmf^y^1;?I@d-$TRksb=OI0YFJd*CAEjs*F}WP+7Q43D'
    'd$m^9XG-;6Wei{ZorssEdWxiR+oE^$KkU7p%BR8JO<Y=2U0*2f|J}L9?@so*tf7WWM6^n4Vd<VR$^Kw6$1Qaxq`yMt)vdfFhTrrb'
    '$X<RNb4ic$Xyj`BX*()UuLs@hgJ>-4+~}H|QZE(HPy5FkWEUfkE#Yqwd>~tna(s3R{0wl?LSO4X@_}=&FfFG<-ktQ9Esm-WJjV>|'
    '7RmeQfE;*{TY;Vq#jQVFa1A51z8>SwoMo_D>>uz8(d*dgFP@@Zv;VWn57DPo$tE*47k?*uB&T`}J6CyLY{tck{)5R_<Z5?K<Z5f*'
    'kaGZzL(MzQ!?gdD<QPAT?DNjX+KaiD|8<AsLG3_0qBDEpIs=SZQT-Q0{M2Io2l+rYJ!k9C-Yi9p&g8kjp_VCX!(k1C&7gWjTLEK;'
    'R^<mhpzrA@%?A+M>_mO#dym&IlitMm41fQ<9t;dHbOGjf3t6*pk?wVv$@f?%s2e_#41HGQz;HiYPu4<X{2<eB9x>bI4!sFyL+Pt&'
    'Oo$)X*p`@YqH{Yb|JT#IUVDErSBa+*JuKJ4AC*`2gi99d9xuMlc>;0HyZju-Y?6B4IpJTFJmJy#+KGNgvCrY&4=wRlabNLF{*vw|'
    'oT8_TjHSf%;Rsodd|33i%osDB;qor+pL1{fU1t7VbcDRzgBCMoB5;Q2d*Sxf^HY58kv~1YZ$kVr0H#9RFLV2AU%qd$S-x@1`lW?l'
    '&8hdQ9_cDqG8fanbCf#3;PUzU>ewmjBNS;p-aRYaaStxCo6*NR#g8=ov%c{x*Hrgz7kM-?FY~`TAG2X*FG|tF1U1y89!ok{B0uwS'
    'J#m34=Q_eR>2D&R1a=4UOHr$Y;}%@UBDJ>9sAqjwS9+^-7vx&gI{XXuZ!+S=e}K0}&Vp~(kFuY_e~rEDR4ZTR88<f}t(OJ=(_{aF'
    'UK5;6<l~{{kH4R7MJ=nCrVcoBY@d)$&+;-Pd5C_Hg8q<CaYX!V$+1|rx9U<3MSLA(M(0|-GOdcW_%yyQ_7t_Zmu%mm-jI&5CdQ`e'
    '{eLjFL-yDn)1S`I&7eIs7kN$Zjdf|yCq3PPJ|=S8*@mrU`!rs@8V72lpnn2*s*ziqna|ooe+bmW<5<gGyrD5+Y$bI4pyB+Gc)L<M'
    'exPcn3QU-&!KC%H&wN?Bb_Mp4>_Phy#lAl1bMQSq@Hyt?*hiH&sc(vUix2p(dVUxFcIEFAdh(~bX;yBTiW`WS-0UmA7@euhGT8K>'
    '&#Sc*^Go=^NJhyql8tuuRBuwmAL8#X>ic-?p^SyBv++$rR`C9+=V(5qWuRP3Cvkq1|3LgEVk2t&H}CN|&7N<*B6H=qt_<U}XrEBe'
    '`waQlabp?d-s)NF9`o%?x+&8AI4eJO-L9B_>%IyK`%k)RnqP{1Lgp`Yrs&+TpK0o<T0H12#XS}nmvmn@C?5Z3IS=O8m3__FtJ|LT'
    'r1?!bZsc}07N7A<b1#(7gn7&><g?NlZNbl#9!0iFQm%7tknCCkI{)rYfBh0;c<-0nL`*Y}dIOU#a73>x%tiY3IgT5+C7ah%#7~VL'
    'F6tb^7e3fe^8KB>X8-wfwXK)&{Fb%@;qOn|hO~BRpTGA1DLV&ynwHNA-Op~_=oz-cHi@~!zG~n-eA{_*>LvJvgzR{>fbH3`&Y-@l'
    'F4a2ixt>w%R~GS_9M@jM+#!3udKT(#e~5TYysn>NRAf9$yvvrkYu4b6u^uk>pD3xh7~knV!a0_)s5<g4un(C3SN9wHDSfct8D|T6'
    '?m^hWsCfq;FY=PcC58PF{G>%^PVZ-ukEXw8JuuFR`x+}#@#uWMlYBaHEfCZw0e+Xx?=M&55Ot3ju{N3KH{-X8uxmER2fXu>u>B@_'
    ')MWbSb$t0zj3AqSfulmdwn0(*f49+_#F{QuU3O`2XU<!mv%CC7anIpQb5{SUx$|7yTNyna#ea?DK0N9-ZsKf>Gx)7sJB4N8{2<^_'
    '9>&1LyMQ-F-Z|Dt$Z!4rY@bA&%NL(RBM&rXmwimOJ+f<k#-<tfes!MM7Uf<&{~KE?sVgA|N5<p_j+zHzMe#gD%;Di#<oE=7&7w}H'
    ';aeAV$8Fu`Q~D#apOLkXY21{|>$g>1V;QG3)>ZX;FQnrgB8Q)CsQA5De>pbYw^jH+N-MHquGr6CZv3~511D(}apF&CQ0jZAe=E+C'
    '*L~<0)3VIaHDZ37&^JE8SPPwp=B<1hw+z3JC-j<F1}6Ol##mB5gHQAtsXvwuYLAm~MsePfJPKoAUs}*v6;6_0q`s?sd%lK@G2~{_'
    'kDla%U&vfhyB+x7q;4W=q~899H;a45D=*8pgPQ25lP_YvS#)yHxoFnmMC+pWNsUFtS?~6!VMRoLq-S+cBB#8#ZcDvO)J(M`e=7fO'
    'Z(>@1P>-AO5CL+PGVpbA?df~FTh!8(evG`f3BIVM^$i{2le*ldUT@YGll&~U$v+=Ys<v3FH~2ruF;8Jx5<b^NuDQU~(OMM0zyN=q'
    'd!Fnin8;=PNBH6gwzZMZDsq2k8h-`(`gIO<#yHjA_dek-@?)hwqj}Olz+h+gfYbfF+~P*$zm&PAci^_xlcB^cj&|Hrk91P#gi22W'
    ')?M1D0*9EwVCy=#BKJbqXhn|8C6VjYu$DN}^Jn!Q3;hC4zVst=UqY!L&rug4Q8$76dLDz7^6{$A>`O@HY|8f#eK~qOm&o6;4J0v{'
    '3IC*7H!p#4)wO0`fc0Q|gLN&=DXkyF>>4O7u0<yNs48FAL5+T_iNtd1y{>!qh4?A(W1MGqKR!O^r4)V>HB(|grhJyNTXBxBo%h<g'
    'yZY~Vk*evh>l9Rt`Yeh3K)kPf?OoG+M%VJ@de_i>URS_Q`?>}?>DgC~kt;nYg_jE&&L(_G#I?~A<m5|SH*`$z9&cCRnww@FW-EyY'
    '$<Q$sR{RIo>7nxwpO+;+PvqMO+HUK)A=h%YlKx%P*V_x(jeN1%PSvBp`^~yM@cp2lMX>QXM=bHYO*8pCF{iDr9R>Ok_}r_I3x&*_'
    'EB|Gu^Xa<70&E-f+k$*}lJRGLcXzlHdva|#^A-Cuf1{RuNPLjSeeCj_elB`hSihI%qjy{%y<_&b?`Ra_cdYOZ>=o9jAbquJPjJpj'
    'M~a-2%IRq*-+}S0XPGs&<aI_rT*SBA&&?D3_=0C8o&{gfiF1RVo5-_T&sSMC;r}0b^r{y0|1^jG6tbLPOaRXJA>OZ}m<z{B_5R9p'
    '9Qz6sE=uH2vA^IV{6~uB)wo5jT;`dvx%bT{XQj2vu9u;(GsyiC^-V(a{7OC@`_i&%!X6U!T?I`&INKaAe^5u&tj)?;H16?4GLy%W'
    'cn)fhc$xVOX+6WZKd!eE$F_`dXX*Aa&NP|p4xi#b&r5$a?pP<(c+BT-yhmd<EnTDG0j<V5ema-`JMXcR*u_*`f(LVoHqE$Ztk4}*'
    '9gz3kXSt&0SS8NyEO6oOWgp!6#LA_t^~=Vne)611+F*@DE!fZLtggoQ-_x76CDqyrA6v#+tiKx5-ToSK+NiaZ<y&$RdenDnKk#{Y'
    'xHk{Rs&dKroEEuPl+Z_5j&px_?&}ffz^#D;4!M6M(G~iS<T-v5+fpKi@DUP^(Ecicd6U;_pOvItojbA9x~Z%Ig0tFwxXy-+XU3(t'
    'hM%B4&lYk(;F?Poz3+zlmv}bp-)5}8YOE*gY^*;PE!nfltV^Nz(VKW4>%s@*5Qefopy312*BbG)ciF2W?kSI&g4~OV>i`H`Ufmc+'
    'tds8_+Mh{Zk=P^loA&6w$2FC{the%sA6M$daow{=Jqk6>54|D%oM+2=kpFm0qNWJ@PM^<G?l0vYoELg6g)C0uOr(7zY2nT2Uw%Yw'
    'QKI!vWLn&xP~on5kLo2^m-0c4C^2rSQ>{%~_!ho2chi+&5665Az1pSy&<kYG6CwMP{Zr(c3Oe^}QGXRU3(^CxsO^^7(=Hnqlsp6f'
    '+j*sUA@;3k{g3C9qI>j&)A{KtKC1cDFIU&j)R_KXuI4*&tVZzI(sX6|H~S^se_q*n&z7RW_CK>@6LBQnD=NV|MwZ5}N;#GAr>F8~'
    '9^RXh4XXcyiNi*I^g-329ihLbdqyqUD|~PAGx|K`M4le@zHFJl$$T`_r4m@qmoBc!o7V{3ZJ)pIqAu+keM)Ihw6AoG--@s1Z>WI@'
    'ABye7xoqZp1ZI@SbKlEpum}GN<@`J;3q+21FAA$mF>mX@@vUj2w2pK8L>_M<2OYg(Ub=g;j;i<$a@~s12hC@^yNaD4uTaM2y+MxS'
    'It^$2%hUDa;{3{IOZu#sr{x8Wp;yksJl>4`GxB%u>(6aMtU<2Tck0~7PV`kGI&T}f;&e81OmC|1nZBOqF0i+TejxifeE0ej`U?tN'
    '%cJW>-O~1R4YUXPu^!F^aS<_p84nZKD&BL_1^FB}W)0P{*@KUGzyQ2T#nRAo>!vUf>Gh!XA{~x&LL*=E!5r0d!Iv!3`#8=k^IJ3K'
    'xwz4|F1_n{(H+e$8FO8$x+Y#;<Yi4=t}88{$Gxzimt<i~68*U2nz@1|XWXOETK*cgM89+NAEveFc)eoaa;&4+fiJD$z_)g!`{}%u'
    'PQlCisOlN0US6H;|6AOZG^fo3(f`6Z2L=#EsmdWDAh0np0fgX&BxEd>P+_xG<^TTm>z<KVqRR0*c|nY3My>9iUf!F&GmoR@bfhse'
    '4nv(^Jw=RLzTRt$ImV5o^A7)y<BSFM134G*<9e2;(MWm2LD`GPE6?p2yQcJWCcO+!Y0&|Plrfq%?Oh=CrdQWw|M#C!i;>SQRTuLt'
    '(C>&FxTu#>F={4ItIGPD@%tasmx+8n)tF8i!-R3T$o}9wXZMlAzpW$k^s`fT{ya%H+&|l*dA*;cM@94}>QX}T$w~fgju#1zSj-&C'
    'EY~cL*PmVDWK_Hw<XFdLa9z>46X$Kti3#RyKjHdG7xLPVBXEaS<vz6D82K~u)i^(Y$pvY+3c=_07amDl^HRdsSjjw5yLQ1rnehe|'
    '%(LTIxHd>sy6~Tm5%Wz;KLGs0knVw8f-n1@^7yK;zsUXBm$)9{V-D>5Sp50b$l%Mw@N^c<sZZZ=*7VN2(70R1`fV!a3GS8Ye1N?W'
    'F5;BVSZAXf!gR0s6%ZE$7xsW-v*4-i0fP%R$M3#+Y-e;HmV1D%`<Z$Zt}i`Fuc*4jyINvT=U6-Vqg>=A+aI(poLN^G2WzBfm0>Rl'
    'Zq@hGfNSC$_RVr^VU7hdmWAO=>`nN&)zOP&&TPFm=Vw5ErRLLp6<Oun5puhx|L&U4v+3memiA$=cE%q1KTIEyd}jl`Seb_cw`fXw'
    'Xvg1YIW;xX!hIdVui{=bNAr-@kb8M*ZWs@h-r4mLy_2)*)E3SR6SHJo!c^Dl(H=(f_t0|aclfx+sO_*lA)lJ&*iUE=&OEO~#eU`2'
    'iOwi-rng=8e?G{+T?yun9s}oD<5%$6QTP*u<9n6!9PoWC(%p=svjsl_ux7h&W$5%X$pP2CGoJfM3D39jrRaL`3$t-#EgsJ!)$2Dt'
    'rSOwVY-@{{b<{yF)hUCkoVmp}<7{kT1?cO*Gk6NO1IclsCYr|P??88fFAuSW4r2l`f5pw`kndB_nSr;Q<cfWOy{?NV-P6z<q&In>'
    'd`)Zg9WX|w*$-DK)D=%RW8^`r+UEm*DQbxjdpHE7w@CM+cKDRNw`AMR`d~kQ-f&dNe6gRp$9gE7u31jcUna1{-4>r++6$NF*O6X5'
    ';5~|c>E2@D%bdA)Xq^C;3-4txY1!zn3ek7OeO7}*SfzPGe{ENI_P`t?xm41JQL*-mVP<O*9d|rNNlWnOg_oJeoGs}+0Vc>l@_3Hy'
    'Yoa#Y?SZ)ypIpuVKD0>A8ACkwtL1vPbC7Gdz<hB~JDtoXkECDrHfp@56%XguKfMiNBWg)LJ;?;*;UDKOqbnKvk^Nq>hwp3l!=<Nn'
    '|G(MHe2&GO%DFuQp410wK@039e6zDY)Bnw8ns*en1=sJ-H5c&hyH&+J=zSO5QJ1;Fk7P^8RzCkWvIqIVPakn2k`b@-$Y+_k_6J@@'
    '-JR4%ydN|Cn+|fU*4>y3j4}G1)hia&FlP6@;Zfsyyk-mdBN@+j%sfN1p0<s%S=P^d=NtbJy=2C|=OgEMdJ67{?wj^uf3%*OuRH8('
    'F4N+Bqkf6)1o;qItp>^V4xCrxD&nQy;g?VLw7C>}!kiG_zLma|f{(*uU;0|HYc=~zX}_FTta|Bd>7l0PQKTAHqa4<%<%fqbT3Gd{'
    'F^|G|b>2|*Mij(B9NQ037}<@5T`SvBV3$>`W-Y>oUHbg|{14l!7z<6k0ss'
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
    parser.add_argument("--attempt", type=Path, default=Path("head-symmetry-release-attempt"))
    parser.add_argument("--artifact", type=Path, default=Path("head-symmetry-release-results.tar.gz"))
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
        schema="hepta.head-symmetry-release-launch.v1", status="running",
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
        execution_plan = json.loads(members["EXECUTION_PLAN.json"])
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
                       expected_arms=len(protocol["arms"]),
                       expected_physical_optimizer_steps=protocol["expected_actual_adam_updates"])
        try:
            import numpy
            receipt.update(numpy=numpy.__version__, numpy_file=numpy.__file__)
        except Exception as error:
            receipt.update(numpy=None, numpy_import_error=f"{type(error).__name__}: {error}")
        compatible = sys.version_info[:2] >= (3, 10) and receipt["numpy"] is not None
        write_json(attempt / "PREFLIGHT.json", dict(
            python=sys.version, python_executable=sys.executable, numpy=receipt["numpy"],
            numpy_file=receipt.get("numpy_file"), compatible=compatible, required_python=">=3.10",
            numpy_policy=protocol["environment_policy"],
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
                "head_symmetry_bounded_executor", attempt / "vendor/scripts/hepta_ci_exec.py")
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
                timeout_seconds=protocol["prospective_worker_timeout_seconds"])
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
                schema="hepta.head-symmetry-release-result.v1", status=receipt["status"],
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
                tar.add(attempt, arcname="head-symmetry-release-attempt")
    data = artifact.read_bytes()
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          independent_scientific_tasks=0), sort_keys=True), flush=True)
    return code


def entrypoint(argv=None):
    """Preserve entry/parser failures before a scientific worker can start."""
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
    failure = Path(tempfile.mkdtemp(prefix="head-symmetry-entry-failure-", dir=Path.cwd()))
    artifact = Path.cwd() / "head-symmetry-release-results.tar.gz"
    if artifact.exists():
        artifact = failure.with_name(failure.name + ".tar.gz")
    dispatch = state["worker_dispatch_attempted"]
    receipt = dict(schema="hepta.head-symmetry-entry-failure.v1", status="entry_failed" if not dispatch else "launcher_failed_after_dispatch",
                   exit_code=code, python=sys.version, python_executable=sys.executable,
                   received_arguments=list(sys.argv[1:] if argv is None else argv),
                   source_control_commit=None, source_ref=SOURCE_REF, source_ref_role="Original vendored paths only",
                   worker_dispatch_attempted=dispatch, intended_paths=state,
                   physical_optimizer_steps=None if dispatch else 0,
                   physical_optimizer_steps_status="unknown after dispatch attempt" if dispatch else "no dispatch attempted",
                   model_calls=None if dispatch else 0, independent_scientific_tasks=0,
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
    print(json.dumps(dict(artifact=str(artifact), artifact_sha256=hashlib.sha256(data).hexdigest(),
                          artifact_bytes=len(data), exit_code=code, status=receipt["status"],
                          independent_scientific_tasks=0), sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(entrypoint())
