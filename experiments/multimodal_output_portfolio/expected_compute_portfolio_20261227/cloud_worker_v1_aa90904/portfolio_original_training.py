"""One bounded original-training finite-portfolio study; preserve complete partial artifacts."""


import base64


import concurrent.futures


import fcntl


from fractions import Fraction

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

import zlib


CONFIG = json.loads(zlib.decompress(base64.b85decode('c-q{&Tlb>cmhJgj*oqA$&CUICR8T=gMFj;>A5gBMB7%6s+h;FUR<){?b<WPcGapwxL}>gQFzIuQK7M^hYw`Y@bK6Irf7xWAjgi#f{@33ECtz%npje!uZI5wW+F@wiXA##&DTYEAmnA8jvQZpk9V}o7mvRWiVG!E&2^_=z_HTc4?bzFU_SN5b=SLi!Z7=)V|9bz;Jx7u6UiarX`}+moWWMjAD1!g};%B$$`gfr-5eH&N?``J2j`Ht^>>U4bm6Kon;&K9Guz&m8|GP@NSR8=`D2`HrZ@a-CYw?i)@i3aA0@9{P-=Qhjp&g9&agQQAnxs6`4rtaRUED2JdAmf#jl%0S$^O^h|9-I_|GwK_!<%!<{EK^zuYP>}clUhyyMEb6QL*TFe>+L%TU@+Y@$K)SpIq&Fa@pUD7p=Sdzq7PW<BW|FghK}bjnPi=Fbtu5$|gOUaPi_N4C>&2_n(P>*`JF0XMaBxZ@xdBJv-W*Z`b5@-6ZGBH8>X!{QKd&kFT5S#oovJc(=h2j6yMt{(tn!{{Dx6oBvSo|0Lb_-~O54#ci+q;=$QDxc+;by#Ay%OVbqkC%JterEM1VaR<Y(!1r(p$9*3U9L#1YhqVL7MG&vp3g7by%%yBLU~mkj5syJI#wY(;a{q6_{r9x~|DF*QD*R{Raf+nqKM7ydw}bjDOS`U%BZR{it0G;`W+{pyF^41_FQ8b2L=l^$kfIB0&%r&q=m*!Q9X$B!3je>W_|JFY|9;XR>vFHfJ!Aj>U-u}1;WYIp{V~!nG%a3^E<_DjC!h%5CJ~ej2$w|*k1WdECyGuW83!jQr1*tXtjF3cL9jUc7t{YA==VPn{=aSlocVJT_$=xLB;mV(gA}qN#a{R}Md9clZsR$QO}nV=FeJ$^3>_5B!TJbA<5aO76jRKBzxpQp&s*Vi{$pkTrzRl(+yoef7qb(^>|z^8(!<%p>)C*1is4T(w#O2#hcLxubYN430TnGmkOdcbbYcCB$Nm-d|C4h6J+c4m!Y44|Pr{=ZZqput__j~eh->3GQq0-{$tW9f9g_8M#AOJkm<uF^IS$F-EaUrRK#>gLVHEP$75-l>c??77e;F|UZ2X1E+qg~IjN=g)R#ZLVc?D4xXi2z5ty3gYeDv8uXBP?l;t!jlvEr`@oJJ^z{ObVbe<=8`1LmIv|1SZvK+HeMO&5jjQUO&MHdBmGj38;s3kstrQ4(PT9AyfDZ4&j01^UHzzpx_Qc4>y9Y0t%izn0wpB4GX_t^bL|5P!B9iVVEs1&dTi6UF-$qx6qABfY>a{KPMwz&I#E{NeWqQN*euY56#Yki{r)SdX@mzpn8A6N~v*0Fz+<6W}upiDHOP5H>>~#XJodD!>tkL|rc^SjI-(B3UDD@eyZT)FV8<$mc#=3|8DF$iJBW|1H4$uZ91wo8Uj6COEj`7wA%84NefW8x;QTFepOf0p{VwkS*xPM+ymw>UUTdcZed?(vDC4k#jMeVE^iy@IP;be*~BW`RC&Wtl;~?UJ!?H0;V8F-=iHnKrn*w5ZwQRJ6Qq=yuc1HH=s!>plJp#@-6F76zcrd-2Yz$%zq^IKS@?7`)9yJDZdz}9$gS+VfLtFV<>{Kxc|pEAX$Pb_6heXvcO8hBa3TMte{QQVI0P_v4HvO3jeQ`e1YWXzYLi8p9im7c#Y@cWP$58jRnPz?IPzoh{psdVHX)Juss|rjGlE0!zW$Z`y+c14#osNMgMh<)c!-ke;qLYEckzYf{Fjx;t`7d<A|E@h=8FzzcB8=bupAKG)5h_U>X}O%A01{qRfl9h0}!3Vklbpy^T=;_7{`;Uj)p5r1d`m%>Q(P$rhGfFb+YXG({G%)g}Ylb_0SSDYU>F+$Bk$VjYA<TncwR+9e5}MhaiDoj>r?{p$+<Ke3p9=>!w|v&DO!jUf)=q6msI2<8NVjWL8nu*@I-GU8*!-JN36qJK09fujLSc_f9PEalUzT}blR(*M5&nE$o#{{%3}KQ}?4J4I1MQS83&;3R{(0qHV@(-$;DGrnKYJ>t-~%OEaMT;VvL%TS12bjcq_3=Z>G--Q2pEBwO~Oq}`i@dCx51i|`5fD>fk7CV91F5-I>ffk924t&?OQ3mr0n)fIVaf*$?N!E2e*2Wo>LH~;S|5L#HM`Hi8!bkp0IRwu5j7_0<VM2c}4ddIz`ysA_+bn4p8&a&1U~tFtQQ!BGz(>&{3Lt^)7Ys^ze_i4K4<-K}+i>wW4nr1itX4y=P1$B=gq@BJrjs1f?F6;o9|U1meFQ<*K7!zTf7L+lyt5wNWd{YKhH+1zhADTeeBYf_7)g$z<%}7%vT4w#@pVn^gsYQ3xzi+c5=L!2(cOXcevKnIsA#*>x?jEo99s(=g{e76Q>kDE@S$J@D4*>`^3?C5dOA}Y*&-<jFnXI5uAVoi(k2n#qmP?1O2n4Zi>x!ddc&!my+OGb-hb5>Dk)2>XCBj1u_EmAMB2;itURnYC*8$(8q?A43MWhj$D0=Tm9=`*WQlxs)>rB=rRvWvy*MbtGh)rBrTT5%s797PG4Fd~=fSiOjjSy+if}xdZhsGDbG=%(Ju|O@>!gxyaasC!@-B1v-SOw|@dK!+7IJBEW~>aH+gH0B_2bc6g-1ojH@it)ro#L*4CS`z)pwp*bNk)SF;=gL&)m@Z)CFb_0$zl(Mcka2P(<yF*H~G2PaLRLI`MlWiX~-GuX~8->KtCRhl&F`)??85<ay_lJ&u0;E5hJ-xP4~l8`_ZD^;+IM2j;Fn!29cw>y)dTUR!ytYbMftK_9OXeJ&q!ySOA?w<%P>kddV|+c6|71$WYJJQ{3PM_O<2gXt|2r`{cAq0?v_wd^4wU^9m|q7zv0J1VHQy5&4tIi(}aJ@{d1GNzYFLi9zskmMmdzp6XF9EAp=#vfv$U8jezq}%fd3)+u%D|&6~)E<d$Sem{B9?~qdv%W79bijTxuyH;R?swzeBEz1ngYI$AQbYOq9F-b$po<dqFfCi01Oc2@V;0z!d#4dgCDYC183qKqs6O@$ET*VLhQmM{YUkUdY6f3wuqv_l-gUw5=jpab(bf90d9=g0N*z}5^wuVrCcjdl-XozRwI3J{T2K$So@Cxj%8{vUJ7<4@r&I5R!PX^)4i*Pjh^a`l7-V8JszH8~>)RYY_Z9@uH0Oh{xt(<1gLk$&X~RC)o32ve(QI+XVPyT@{k?yRgx5UM%PVQVj6)kZdb2xO4zVMvQEN>#b!P5&YknmN+1|A!-fAUag_!Mb4Co$keK5G8Jozd?wlDWxXdgI1U}KDyuLC;SlYFb&gbok;Rk7AXelqP%c>nXDhhK0%Z`Eq$-7QOd7ikc6cyrkT<MEc8&%zRd_JKZWsI^5}_iky8Z7{t90-52Bgn|7CZX`=t2~V$1UJ>Qd9$K}!me}K|xYbr0YleQDTj~|I&|Ngb#_$3+%&1akx_jat4VK24;#{U4`8(@Sz1|xK<BXOVak#E}pGpyAm(gr@`Dx{#)RadZ|EjZ(i(A|4gG)QD-bPJxNt7p1{<Lgn-#1%nk87>JqX*7UG8-@)ktvPmn|)Y02fNgrl2u3jj2o@$dDJPdkBCU0k66QEWMw)-gXw(z5VIEC68r&q^RWxp4#3t59i8tfaA=X(W<32gc<J>DJAUY}$gZvY^z~rL8#d&APU9x*B4sdo?2d!=wNF{E2HWtX{j&37_>^zI#SK~q<GPJ~9vzkD*)n%|GaYET#<Sq9c<xSuE4x$LUm5i=D1&Vno_@~Tti_+NJ6hRn&(GCxR4V`C&*<HDU>BHn`Y-m3t%-C*D+hfRM^rlpowSeG#@wy)Q)daC9uV-sYjEu>iierFc(mcuVG}mnr<_H&VAxoC$6P9Xo?)Fx%ZSU6BO_VBv+YE~fp-&><cm1kyQ`hJ(5XS!=Gb^nmxE23zU4W1>q;aGPbQaqMGh+96uvepa2n8UjhM^7;UUSU>h^84$3eO76KW^$&syia!GWNEt?GMm@x7;W^i87nv#?A&8CUK4UD@qc4hM6-mOWdK<dY(O{#lLDvqUJ(Ip~yHUdtC8j*HN1eYBl7gS#MEGfHlnkI)iQ^omipp8idK@0(oLrXvoRqc>Sq(P{lL$pE~Hn(zE6fLrLPz1dPk9OO$g$%er2kqC8b_jqUem$A-|+4c6!)vZ2T?T-9?I#qAVJ8#!smNH&Nwbr-Optc$}K5g}|GMIyyRiCiY<Dpl|pXb0}Q?4Y|p~Zb>qj+a3ewXGWxTV7PEOqJY&>QdqS{dJongd{Y6I*h7YE2XPoe)ui-+PrG%_|I;yly{171LV|Tx$UKm`^$s*W9h3shiJ3N!QP{J)P)VlM^sO{taMbv4Ntie!ZHDq`&W(+Xtt_)%Gs$%{z?SX<@Gt-&=N@zG4=hxRTNC;MK$y@BIYm#&^4$)*z?#Y&{P~%qS%yznJTwI-1p0-sKjL>2amxqwRFMAGO8@;cnWGBmTVbqSA4PO!pd#pGi-w@;j$7H6r{vUJRy>o);B9>zmE0R<Omd>|M}Jmn~5*ECV-$u@DZULvRTiVqg9$rg~=y8k_2|1svVc4<FW{_X&`zY>R~pG>{}}y8K=@uPk2?iT(o5?sH&nQl4#&vgYP8tdwTlkG+~y`&h)B#ao&+BA}M9ABuX{C%{&vhjL9cSVF9`tsYfU-DoK;Pj3}WV61^O7aw7<rcVcqZPud|j2Od-y9FSLVmoltYORK7*mgUN1rRdfY1`J0YS%CClJ&Z_9YQ$1rBEYOZu#rKf;JAdcZWy)@J_1WwjX|FM*s2)^Hb6Hoh>u>Mld(D?+d##XPh%$iM#BeEX?*Ddp29piVHY&Dg0J+^++6&#}zIm3(9nMr)Nbt+;?yVZn<7?nvL(k97;})E}y2AYSUP^OSi7_F0FzQ`kD@iic5@V35tu8dOU7hH3`|0iKx-nh>En%98nEo@^!F6^*4G3Cxgmu7NcYoM(XM|T@j;GJe)A#*jvTv@jm=eQ3$i-J<>N<=#rQ3fx3dcxZH&$Q@Xn1l|4=P<O0uE@BoL;_39whcOBwPZ7~%p`W>1i(++9Xe5$Ho6WzRV&f`g)FXOjXq2{Z>M9M1@?13p}Mjyc2Uh)`W#x}TJc6jzm<QxzKG5+k=OK6#<rBPMTqDz7a4e>eM?ugbF5iq>$4C?59#p4X^dA&<z*l*Q3{p-%!4r{++dhbf>$sXjdl5N^c#KkJe>)kM`E-8(+R_dA6WqiTTkoBrIVcf2Lo546Dfv#lu1HN>omPO_9qU*(-4qDdj<nSVfJOxz@0}%;&TiGoN{Wg6#FE{30zO<0&moOeGL#YYX6PhL#2}t9tK$y+EOwjKA!gb-~y-w#c{(_O(ym8uRcnzYnt?x(`_?-mx{j{+kZ%{4!%&6UOztA`1dzpX*nEPzmGv1a}0clh}Mb5dFnhcLV1}cT+NOlM*EspsnzrbwmyAv;FyYBIpVeL_lNZ+m7@X4ohz`X0PD3D%2qakhINc#w4ZG6F%i6@Uy0iW61w*A)j0j@nfwOx{_laDLS!(o}I+*8t_nWW&n$qTB1jV=jjHqKvPvq?ppvB$bs&Y;tIY@6Wf6zbUsRH3#{PeKoLm*E#r9ka*WsOecB#>qoO<;AuSca4hgbB)!k4VJo%@_Su^CN^5z2p&d<N`Bp&ob&5S`sjXm&&1K}haKn%^Q;$mNzA8^VI|exoXpy@7xqYc`J^*~x@H&u&PCY1<^E+5Hc??8slXUODcbF4>&s(UM41cHJC9Chh-Yotpf8)WKAnS|<^;d(Z=h$VQy#j^lxAs&xbGu>s%eSA38`3GkLKc2t`+n%{u1?8$9biP3{g|6ai|dE;f<}$t@f&<FMu8)kcYMzr(5FzwtcIy^FDjU6pxpKd;`Q@)N}V`a#toS73JWEYsm>HEo#_CF@y`H_^0m+ESEGu9gli_sWI13v^QXTp!gz>8V25^S1|DtbC3PB8M+*n&u#oMX?+fr^o(jz*53;2OK|)t?@@DmpPal}I9;A#{=IHsZ=E}qSG_!!)On0sSp-cftzsOj2Y+%tY-V()hx1i*(c0m6r*azfH};h;e_u)YjD}J7dt?P^AT8`W(He1ec)$V3@pp{sVaYkZqd_KQVHX#pNr4Xc7Dq4N>#l*l%##h~kv-q>sb`eh;7mKccBUdU^)iPbHgiqGXXH=oD6m^vPNUo}RR(PZ3|F#kmTl4Nu(o2KG3OdqI5%xq)8+6U+{|*l*SiZC2$j`ktwv;IGk?rYCs1tt(W;cXbJ)ig7FXepcrVY+2hyLact$-_w!tdJ0P6K#V|G}@-awR+Njrzuy{K_tkE-k7GJpwWzG9~;M;>}H*Oz<sE8o1A8q&tVV#$>TT$@N0v#-b)jdMORZ5rEb(;9tkVDE8>4@`U0+C0CAp!Sg@b9=GttL5BolkqOi<$RW5S6#LD)Il#HqhlF?zwWKsN0Iw@rKUmf<)6w$kLzXss@kf&OatJSD03U=Ih5>5a_2h><~gxdSaMkp-c<M79IV%eUU><@+Uo&waEEK>N(#I<XrvB*(5f+!Sr$%u2cg_G7#(6G=!P`fOd#{o^-*UnEPV<CxxzQ0J?hi96}VU<v8}9(jFp5{JYFi?bJ58i{j>7KPr>>}a8XR2B^wOY2{b-4h(tKzeP%}TeG^_|9%S=cTa>WQcgo};0PWoolt!i%JK3x|I?**w{>cdYrF6E``P^a|y+wpxzFpi!J!r1*2n9;)>JxmCLlQv89t{n5L!x1ExiuG{^2Hr22EpSK3*E=^Dgldcn4Iz4*m}TMgRqV|lbqIaqMbwfl(q(b_|R6MFx*d(yxpczOh_gp*Ff%-BMA>5*jff@y3)R!`nv8KeF=9E>&BwPs7>qR<W{DaHD7ECE2S3g*$6D{f%=;3?E<4#_V-Yk?jjGw^?p+zf8!jTiRSn$ZiB!ok(2)5-gs3l;n{k@n4S9XG~Bglz#`JqGpHm9+ms<2lf*IfcIvdN47&7ae<`IQ1Un2NFXmVd*QlmP#M=_BB$YkWD50o77u7{$kw>r8=Z##78!f}6=4<Xz>qjXIS~Th_&hogJ;NWYqyJRNI*oXFwth@buKR@j3_RPTj(kC&D{;zjfO@)s^`ZU3>zLljMkXNV}gU~&n9c{u&VA{rI=6XKM{B)NvOMEpeLjE0M5OTcIpj~pP_E@XBDBP}6*EdZ!#)kWraN0a<J-3QDI`6m26kiJ#^(OFfb?aJ_T)Rn<1Y&|aoT{C(mC#f-*I(H*{SM}Sml#}0JL}m2n0%@8y4QYA_pK~*h1Mz$M*K_?UIR-JMx|<aI)KVo2UffDK|u_{qS-kYgs9LM@M1~2I<;(No|NnJH}ur^zPG!S9@(}89$0{f_{+1L@o%m6wd1v6DVEY;-*Waf_JXA;N0fLi-S6{&8Ffkvf?KKjkb9@3Ps`1_@?&z^;Tqb6z?L9KlTXWVFVl^~W5GL3X3YO~7<VT83-cVE5ClVE1VK&jUpb5$)|UF>!|=koCiXp#rN!m?odMMsNpp-xN%YtbU;On<tJturtkLIcGgAsI*}mvY5QtQ^3x|y~TfF18xjqTY$K!4VK>xh;EP8n%?4%d8Fhi~koY`4eK{Lwh0j{or{CoK|A8D`|U1rsJ(de*^+iL)*hwi%jU=_&dw($b1_s~g1pNZ(CtC}cf^I>9L)y3`<)}NJnv{kuA8Jux|&Gm+jF;F)4)~A%J0a$%>^F?d)X*tENkDt{=rCAk(yc|*3XLdBymbhsBtkt<8u}dtL=W&gjbLR`6O=>yvYR2k#v9H^|dyKqKj@6IN`A$Wqr>LPo7po+Ou`zGG_DhFs;cfDF@RFx!&p)~&9l3s}cl3_ft+t6O(=ZW7z>iQL6JnsF9Z{A|dr9_*TJyp$PrKI$8~z^L>%*UdEcHL63(qlC{roa{kd&^_ZbI?wbtt5O|K#b~cB6+JH`(`%vN#?+>x<{=bOHBP%2clP$#lC=6LnC66wdL8B?*?ao%4#$hY`jk%ZG>1Rk%Laf0RN6PutA>Olg@@vn7NE{Fy_?$<H;8$>_6~+gn6ly!CZ@BzJ>1<fezffY6)3vInwGcY(Oy{aIP(N`4S_>?aZ~(*e`B2VX-Y+I!kHbfSz)<VdM@?@l;5*Mg+a)s{bK9$v`iK+5UwH7@3#7=Z4+MQaUy`UbtjIK`8<S&ULbcv?&G1uPhgOQzk){@Yc~@*#;%PB{OPa%E&@L3(Oc%L6+7<Ivhv%;p2RKEP%UABpNAI}A$@bKwWVde!PIK9k#EaIovxGUBHV(i(Cmy$bZow`xl)AYWk$cf~N=E8Oj2=W6Nv3*DpF1k2wZ`<=^&pD^xI^56)sFcx$6C>+O|w^1*`z!(*r_Hh72TXC~F*<)%2O~xy)SwCOAUjC?x<eAM_t0JWA2C1RrB5$J0L$wqevfQ1tjzBf?@2t>b^L1$xFE4H3((0;ZDV(lizfK2$zOT6@arI`<<NTiV?a~7iX6cc&(?P2)kE)olX2&c0ert6Il;H+mm~I*79UK|M?1ON{EvGfv&YfF>!eS9@GMLZr<1@6KjP)~SY-)S0y0I_Felj_k<@NR2VQMDXVvTv*0qjva7HatbdA&^i`#imf&Pp9&Z5ybG!R)-RcEHwbGkiqc@zZCClv4qKkXq@jU3+6MtPIIl30wH`wcHMB?MoHK`v)Im)Y|<cZgQqqnmy((6}dOp*;`qC%WQ2Wx7kDQ&|x<Y811izi|jU<G3|`X?58iEJfx04#XjHfl#gTdR4yCMU3Y5(-CZyHof{<h4ae$v*hi{;NxjRJ&6~7PVu6viZc&-ncKQ^TrPtc!wKAF=A+^i3`y|Hsv_n5^xh!rL_SEcbIpA<4zz)OE$4-0B%{tRZ_`^nFC$&4Jm30~a_A6yLgA+%6my6ChQP4)%q!@Qh4i^&RSJYWPj=H-Y*4<FUle7h-U1iV<r$(#hmqyJpVsshyav5twTtb?qt}Z1r$xxuQ@%pZ#Z`bpzo9xY`#fGw%BXo%3v9wZNI#5j>bMlMW-`6YP=Rswy&kVQ3t$Iy|k6j8&$D-W?ji&t4dE_V7er@}cj>_93zDO^;XN63e#AVL#PU~`9XO7q!nn5t_9!Yz?0`})L8XnB^CCk6qlx4R|BYp#YVLelZvb=1R-TFCm)q&~j4S*lJywI?#9nwvPsJ5z45u|Zqim78XHD=R`@IjwJJ61g@SR6rn>*`0r7w?}#t#=Fm*bm*o*o^u8UJ5{yEauTJUvd*1UH7v0dj&2ZQAy7Zeb{YRranw&Mp_FEN`9ijE{BDZRi|0+(u;{?jZMFs>7IwBTlYK6%BHKouj~5ja;!?`LuR`zt2OQZ#%Dl_7dkmc$^77O%kQKQowGM=V>$qi$95Cy_H5%<Oo#crH)<4NtK($D`QcrvVb#QLJh*0W>h>Sc+ZRwwqaNI5-mR%U<C!NkDWvgRe9mpiC?TENSQs%+7Z%EuePxRjJNQ;ggQ^|LF*T<q`eD-_x8|AEy$(7Lkl)`9@iRPP8KvIJI5^0^(^f=n4#E;cnemeMyl%Wi*9!MGmFh38N8*jb_cJMShrOzfBgxqA3hf8f4C0lteoiON5F3@5@lSZk53*4MV!b!44~3f`yb4H2cS6s&y8EC5R2FS8i{6uuY4w^xYE9l;32xWzS5iAyNIPzh_S*YB|KwmE(<Sy+)*`HO^>2%Ys_YQfa+)10GVEI;f~-V?_n`FR?Vcdnir-!Yk~loU01G{Rr2RygZ^+uz72X5STYMfsm-NX8<MHb9wxC?HcA)^d(1zIz4J$|2&Cf3^@#;l*eM)G5_c??s@|z;}N3RDNgVIv!!+N*1F+aLsPp4gkYipI+Gy>y8HbpAuL%?gpWB8W4H=aA3fKw@D@z7sV*Y!>q<Fian;e~IheO$8p0Z^oqN=sEK&e89D-knAwS-V$&*K6^Uo`R{2!qUC2mM_NQVYU}bwM_Om4sfhjsw6#TFPx=&Dl%iUZpEIy+0j_(`$FMrW5<vQ_SFCrXf4#ovcHc>tqD<0M7utt?F>wjZB^?YVKWs!-*KqwgPPOc1f66Yk3KTK!JOAD?zWBhj2(oJV1vJTy_(a50XLskmeYJmZEIaMIss008DW!=iMd$E3h2$neBDR-GRXmLu$<qP@#K0#7@X03&E|{-q<U&+t@n-LqEQ~z=~bDwx4bqd=C@xnrVbM1r1E&FcMdP{i+m?->e>96oxxnYh<qL6rXPBbMf1aogexqNje2x_o-C&Eh3&rhhAEsd;x~9xTfKTe4#ugjap09ZUkPcCiBI1u-|BhO6Y(K3s;%5EG2@uZwhm1$FlN~qj^r!$;;F)~M3-OZ-D@|jnl1GU3~p0$6VV$e*4OoGJ!|hKV-_Oh@&MlsZL`|rc*+1ax9{|wJ=s1OP>E(H-3Bu2k9>bCy5qptK7BC1992Y9VU`Arm^~TFPh4ab--SGM*(tI(&Q8Mv=a(OM9*JHo6tNyRY=?|t>E>*3nit$WnxE@8aCG>l%cCJAFDMZv_lWe)W`DuPc)v3ADop6~r+LGbKt{Ej7>L|Ui@6B?YWcP@{`A=HLZhDW@!07%Fzsz-=3>;ccx|%_xcVEdQ{d>Oq!5n0zuFDEzhASbahN{%`t&$FkdYHL`_t;WGR<q>=L(SDrx8{PlQcPHT@jw+1NrcNZ>aq@7TSKZ(~^#Z_)W4!wx7bX@IW1{6-3+tu67C<J%Q=&Rp_G1kbok_QLYK%o2?#=;Uu9%_xtj7?}0ztcR|;b!S;1}-}vMgFK0rFD`|umY_)p=qm=?e7HtpYVvqFEu+nb&z{nwe@l2<+mB1b`u40!rASf-e+Jf*!;niyVY(ic4(@S~P;3^Z6U^3^y>iyAd&yzxQwx-Z6>F(FnXCK4l{TycBS7f+^S3BHHcBuVQMBq_5e-09HbDMFuSp_c+Si#;vuUsz5<RzUwg^$6I;jX72{$kqGizKFV1}D_(vcj!bv>I0EJC$RT+E6mvtIxf%?~upGW4c^L3u)du+0uGnNx@R3|E+pMq*?AMbiREsK%^toW{Pswys899{ye{w-HYwiXr=KY?g>(@kfy9d_vXeeN36YmmY!{ZkKPDX9kC~C(x{#)u18JS!MKYvb85%Rj579nQb@WPo@cjqvtpl?E?!JP>Z<?BM|34^hp<6^{RcICcUb9Ktxe<#ka+e5pHarIz?yPv-#{N($td_-J9|(DDb$>~tsOhH8gFpwYB`BQ^7IOJ$J*^)dl(a4iL6Ua^60)e9G5@CpvyUGug6tCyJx9Uf2y%F>YtnDtA9aG=dG`FDpgP3hLgMW=(Rl!Jco-#3`L9dv#vKtdEs<#qEADU?e%J&dv%vM`RH-C&XZ3Kk@D9W`UZWJ!>=I@o9w|&x}!0auL|oq#T$9zhfN@{=LcOIuBgWOhhKoFwqJRkKVSJNw9R&Y=U(TIcpvFK7YY{jw)8kHkL%&B9peq1ySl4Lk}frj9QE^QM9+i<Ex4b`yL&&e)rZsEHwL$HjQ|ig+2^<6PD5~lm$~o@2Kk6ghNZmyu_~)$3%l9bHZ@YZR?t{(b>F|?1fov|vNfh3S{-|LL;3csc41DhdBfvKe(yI>rJsYf{*=?MuiJ~eoh$4xYs)uGrB3FsBQ3VfEvb<C8LsA~TbQ)bfZXA_7P7oHx(y?uozgEk`khqGoEm53Jj)goJzTAcCQ$PQ|HCzh{pE_9hdA;mm%EYpdS8A|?le83WED%s%yg!aJlp~7RyIfJ@Zuo;?e`?~hi6!JxttRfHnZ;KX`_ALEpL<U8VX7p1I=gEx;~Q>w|#F>;R&?KSnQk?qHc_?<fE>K``efhTK$nU8`R!lvRpACosA({UoWuBatqf<>D|lun;!?YX&!wCfwUD@ntU|JVhAq$NNY1q=zOPoHfzJB(_I~4@AFwbfcDj>$t)4?C-mUB?9g@#A9a#Oxi!!xGUGv`?TY@TOb-Bazb;Oy-BUT%H|<1<`*L@_2Bc|C(S*tX-A2YP8r5{KrJfIU=2pYfE05`Tt*6M<tgg7oiNllqu=+OP#@kRbVGhy!;8d$juFuCo`dM1_2HJNFi(qqg?L(g<WE_FDmAATw8-~xS!+!gLIa(c_@n|gNX+*e_<K_cyX8m%%)_zF!rn{e3wylPrI=^iWc=~H+0iToqt(KkEVZ5ZKzpLgc!L|c#q7~xJfS2PpKm_~g>T((Q3${KVe${?!xA3sDI=s=tL+8;!ACVG!lUGb;y~=JQ+;5@b0h7zH(O~*jSZb#mBcBJ&b8Q$;TI;AizG9D6=I_!e@>-G13S#mh+32+v%Udcz;g7>HCJkFYQZF0lxHMBT%s+fSW2#<Vf!CJD>Uy6ixu?(|JTQGVE1lXQRh^UQP#64Fi#ng=zN~~B_Dv3>OTG6{D$`T%w#3NO#ax0nsMfwxN_*U|uJ|)UBFXx294+*NC^jWPYykEy>_R2u&Euf;Y?OF}lwILy@b0d=v9W4dkMYY9=?q$fb=0%4yTwt<)ErE=(PRj2KrWif4V|*l6p3XbI+WOee#YeFKI{$q@~^gw7W#UkeS$ZWH`NcrO|H9Av{OB8HBh$hQ|?;OTj5I6R+2K6??b!CkEb!s=8C1=1_GMtly(>(ppeg+WALkO-dj?8=5=bsPGun$HY=fBX$hNF^=Hg#&t>Rj^6=5(hMEol<8-k-^}>GV*xv)4TzFO^qbV{+impB)O4P=KWL=t{tcn5D;99o+60IlvUgwNAQTxw&Y^_t-o?W};%VYhd%+<v=wwu=hpik;kS~<+uT@6_{9W-H|Tb52}U!IxdU?u9pU|fu!D3$gKmNBL}!#>J=-W^Qs<{oZ-(pq#^tH{d~xL=Fo{AVd>G2JUDbHbbd-6K@`cBIbkEmH5ReB2_Rr8X<_+m!hu!!2uuCf``(?ydENJuk&t9)*jy*GJ8`R;<1zT|)a=r`F~fTXm%>xKizBZBaLq`jvI)Ag|h$C{cRWon6mM6muM)cP29czhUyEwNlqED?3kP^EO!Q3vHV9*`zMg6A@{&g)vY+qRK4(ZAX=;v)Vr4WngzEppso<M;e9s0KfcPhDM6|4a#UYof74E@H*7UqKVe#a4Nrh)R39#(6~8nlP_&GqsF|AO|7}8%^CCCJGHYB6ri_aYETcpuO0ay^D7ODJMq)+@UzSKYcF2Phjw>ppBCFbvJ5i>I6@RKyz`vQ=bCdZow_RiLfvt*PEvHosm^B6OJ1MiyCs8qO^V?0f*;L+!B&3I{a$a~!AXjEAyBrOGF@fL-WPSixWcQ3^r-%99ATI6Yeu1XiC%ZgUcEW1Fh=Xs){@2k>wzp7lcV)@kiwhCq%6LneVdY<?K;}R&8{Z*jGHF2rQvQT)wM-~Xpr<0kmo{$q)T{1dQO{mJcYak^I3EI<}vK|WX@~#V_&V5t=#}voSv_dUWVcMqAe}ZmfX7pcuT&%_F{&RVh7zt{`}V2(I9&|cWbo?Yh@k;jGBjNJ+H@y>GL}(?<|gJ9T(WMxutg>Z#Oi*a1J(%Y>(B>(V+?VxQh~^Pz_He(NKQQ@cMyI$J2rKGb`J7l!|IUc?ZbxSZOjpvA6U5-OS;>ac4LWTbBsP>ywE_o9CwO%%ah0Adi3Goa(a|qEp6+9}U{{{m}1kN8-N5nB{wf9BzwEDbV*CM9r@`1eA{5%5eIWM6zVhb#~idkdWVhLGwocdY!#bJT{-G#=1B3_fZ)WIsiGcs+a26s6~CLR63(f1AGX*o4d-*eE1N><L5HbCXIz*Z7Y)oU~Ou{X^%5H`%wjsBf54f#wx&c+)KTE{L1^}chP2@W7^xciE~A$FJv&|^p14yRBfQzLV(50Z!F<7Vn1AY`T&<@?7o-*Wyg}X4!f`})9oNDhrFZrPg1y)My-1<K#}jjDN%5!cksrS?Dc{$E2175s`K%BQ}4>$Wif}><QOJ&pnEB`YRYlfHTp5MJuH*KI_TC~>Xn?8Pd(9*VIcLPk&QfV_#%nR(vjMmf%L#bM`c?HW>h{^`gbT{3DSH}w!Ce?5U-ZQ0ef|8#K6(=L#DmGnR~o5n%+3Q8Ll0S76oNYkYIimddMIjM5a7h_B?7~zAt`Mi^}<{zU>pgpK;*`wW?Pi>+}M!HJFvP3VtAW3J|aPJ&JERA3Mh$qt|`B6MCHE=nb%GtLugutjEq;7?8?J#iv{B`3neSp{A3Ys?7|2Gy6G!S0qsRUH+m=`Fp$(c?Y@-2F()Rs61aV*BJMn5v$$XIR%Y^=LMFr7CD-h6k&_h7VX4xyIj}lz+i8(0sPA237F=q-VaCifFtPAJ>C!!GQ=eU_*O<oT-cO{<pizxBY?VdRFk3aZ(I!!!kx0xSp%WfM*og|L~DOGOj{|>tDuh2!@j2l1HtUI2ET@0G3)rUGAhPkOR3PW9R6@>SDl8fCXuXXr*`|mEzjG-VL9KZ^S#}eeuZXNE(OalNqXA0Zf+ZKs{>=ba}~BNBaCN93?z0&$JCCKO5!y3rPZ%BVDxabP#^CFwjT?esj-1F84kC{YDti`Z!T!vI^<>zJrD7r6@DSZ%97@03d)`F^$ZgkwGem_eg@a=t9!R#c^k3Bb`ph@!ISi>e|JE_QR8ppMBF2g{7kCr>3Zn#0SG{d{mdU}K76%VoA+1Ht}7$&j=ObqYD-j<$~UU%^T%}5GViu^Y*&uPN0Mu(v*{zJ#`ptUp<ixww!_+`Xw%K|<3DPLLk;)MDt@m-(-B*fHlJtYGK<Cax|lYd*Sb2^8~wEZ!Ukk#yz~!SSgPvLh(6|LQHk5CU%q7<$sgE9yae6w?(tHi)k*cewuux~La2u-KXha-!)c)`Bsk*Ad@Nam!S$mcmX4qFiVyiPGWG4E>%!4xRht&w;)z&)w_(c1(M?Nhck8RF2s$5H%`)3=B$w4`vagk<%i7Hn%YO2xo6fhB9b(|<*2A5Ff*<6%HigNq)TDdj`09k>c!P(~mC+2abNx94ypeV{@IG(J@A#Jv22^#7Zru-b{$zL{JlR!6EbryER?3LRu(<}NmENjC{$g|!?)RILRHuY}pBP^4Y+ufXY9&z@HwZAI%J~h=*3zj=+RgfKjvjWKd(ybQ>E}FI%Y%<UKxMMK=W7XrYi22$o}jA(pVamUE%&Z;n-KY2e@Ug|LoQolR=Q-(kz1;W^Ho<kbFSvb*UQjTk4;IN0^sEx8zAX}^ZsstiO{S+7&b5Ct6anQ?nFqxw0>;}<<)-ufszbao`b>1jmBA7YD%|XURpS3K;(AAJbNHHJZ&r>&3DWFXW3lV-)J|RK&_kcpiK8>XnyVfe#PA=+;v_l+&H1f{h~Lv4&5vf^MKmy!GO5ygHhI-F1$3%)CZT(B{a|)!@Ix-+WT^icw^n=dU!BpN1FV{|G~xl@!Jw1WDIJwDuWJ!rp*dMEcgKFB-_%eK4yPQZo&5@rPoXgP_o)mwY8Z2@s)7wevMxHW8t&pCYWOjx!s+YN=uPU-^OGiD(6}EDAw7$H!Ia9yrf$qZ)_Lm*|wnX@V;I??V)~GB=F&XFsuLFnLs_t?{8&Lg^o=Pa_6|WT8dvbucG9DEf8^RoHs{Yu4J&~%p1=7a-cMXIt18oDM#muXzf_9SC>i~dWV1dPL(4?IUt&2zTY<Qa_@K%oLeU>ZFY!SU>hs1bu(_|^)~T~ckv6HOwk>ZCp9G^TUKOHS;cMXaw09Ri#>3{SiHB2p4H=#mW90DpBOuDZ!N?MoYz{XRy#Z(c%w<?r|hxc1r@Jldc0rDckivfX!+24*IsImm3O;8H+WuizEv-@g7Ho}^xO31opoj`Le<km!rj~&<$bq5A?BPTm}EESvFU4+@9jsEe>Gp@M)J(R{v+=8(4-f1)8y$%9H*|f-U*zv4qLXW8r7Zbk(pv4*P5*=yL`R=j*WT|1ahls57%PU`H|cUL`caDmkh}PvjK&eaq<-}YWjMR6+8f-e7wBjp}Q%eUP^U6bG<0CX{WIoPa#<XcRz`Ue*Qs1&{x+z-_RsRX;s{2on@7+w+gUTl6AA)`sS&y#`lYO&kn0we#wi0K&lz94d9=uO<8XiHiMezwJ~}oXMF{$N5jdQP5W?=8FPa5>(_S4-ktavCU+BVwStdG?Qpq0JN}1+tbvNR3Tp(rsU!OXp=y!5XlBTCJ-%;tqiYwO&0iUiIXw)x1>6qdhx+(Zy)!fM)mprP>S5!LFWg|~#IN<Ly67J2foXpEF_@K4wbgfjY?#k%d?*raq?Zp5PR;Opx3&4gU{fYb=Tf-K=WkQG_k=FL)U2e16Dgb$sa)9x28@8wYuJ`XA`*P_B<r@P!y~t8GzUTJ<&mV&+Q{ssqJP&#7h~_6?l%_F7`RV<Tj<?gv$NCwa{@<ux18~}^_NdBQ~&yy&9?adXmsncba~BS2D2U)S(<F51<sYroL_s+;_miMnYLRVv@iQ)tK?F>G{2v=o9FDE+@#Hz-9$#EF-<UHGzj9vAE$!b<6(^d1!ej19QDNcV(fYzGhH4&Ik~**Z&%SaCKNVS(3jaw!10<>&O1V=k;;sIGKTc%>L|QMUddTaO19D7365oW9T$C|1~`4<DW}-#LVJ!~E!~?<4ytGixv}ya_-VhSkoZ1z<3`-&_~BjYl2WPFo4D}%mVw8X=XH)QTr<Hg;#6oa$v@R&y);#{Pl67Yqq}nC*8vbyi^!D^&$wXJ9=5*Lr^8ajqX+T;Zmg;-m4~%ue7+fD>+#8(;k{d3Ke9~#=|k(fX|Jc|W~Np-Kr*`e<AayS@UlBH#PZFNBJj}OoiLaRWbx818IR?KIMdPXN|{dPqqTgkKJ#hwICt)^vlH&!B3!Q&Sev}(hrXK5;mM^d-}XVPoUHoMUJ~1MAKR@#ja?{>M$?3Ao}Y-$(TXi9><{YSOy5@q+H0bI1=_*M$tYF$(?+SQ=Ai2xeWE_-ZJ{CuSIoid4V8t<vQMAC`>Ljk7MDQnG1)iR_@`EymkFs{CLlO@n+tPng43n?Wm&gGLkId1^*v4^kjs0S9LKE&Jnl2+kH6~N5{G|<K7TLQsuta2!e4^{>-X>j-T`3JV7|SZLTNsz0$={ns^r!}^#Q9-c#m;3>kf=|#ZcW0o%s$uYfFAcpi8~kKDg{K^UxE})AxS2w^c#k-9$e|Vt&u<EXz^#JeEiJ?5?<PLax-2W`;I2zAeT(@Tj)6OgB2dy+G~8TCaLmep=URPv`?s*Hu5C_mpguHL~X!3%=jScmp-$t99)@vgreMB)viRTl*O~8}XN1)Mm#SaJuzR!<*4PdL7)43eQtk1Lbg<jfJZuio$B=wfj3YncbV?Y<B@x#<ng3Rs$7ZYYd**Qy(Lr!o1%>)Ba;R;nVhY`|P2BK4^qN9Uoi+=XW}np0$CTP`uaA%mMk*tM0H49hl9WX)PPsEGt*yn*U%1X(r6_)}`{CNpsX`vl{sBCh<OKj-qhVJ&gi(uWeaJetnmpS-lh8fi7mNwfv~`tf@-(v}{mGvI<nTGH`q*Mm888<toI9dIu?Y#^SD8j1^?kpjxftwhfdlbTj|JZ(=CK>Gb_*bQ{aj&#!j3{OEBM;imCebbF=6BND1TX+zc@b-35ruG|Hg&srTbs&eIk8ICpOJ~^#-Xyw}d?F8$>;@cRQv@^c0T#FfZHqH##U(DZ<RD23}ySLi=b`QhtcaOVSWckG+8aZ)b&@cl*W}cH>mh3C|A{;va)|D^0U7E3NuF>*yg9vB!rVh^A^#Lgz2I}@)VOhA542kp&Ea{U{evs9bpMj?VU5i^FJS5r5NSN+!IdPeA=k<mh4$fAtf~!)=JuB7ia@JZv%T3)MH4yfGTQx&}DV(pA?DSR}{(@FEN|HMsKh~3EFfO;NUMBlW(^+WxR53Z@Uj3Emjr}ZH;Sl1q$g)Ez8Wf-ve~r3KzIxz!MDBq%9u>0z8z`l-&cut)g*$S6!P?n}Cs3Mrp9zGv@lqwVlf+xL$mYIgFaIxg?qx?oc1r{BwHTGCgaqWE!~>!rC<v&C$^ca4q@bvv9Mo&?`X@W-^rVwcr?WfGYE&tKZ>{&W!gHx!RARG#y*8iQ?K)~{5@cWgs`#Z1BO>9|&r7g9$+~Q)Kqe=yDkIsB&bQ;o?%7I%zI8W5kBbeyJN1_EYLZ-gi{$q0_E&FhVf61MxYOOwrt!%z&Ym{<+ny0f3)?0WsoTZNu(08+w{K)4D{-H#zsQDnqwC#-C1vOx?e4ArO^6RR$sOs@r3cpERZ{fmMoeEof#jE%T@vr+uHt2z%eH4O9^R$M)LTdK`cZVF>t$W$e63DSc6E@xD=GSF`__q$7g>yZB4q_*aP!))ai#q}1A`^c9>mU7X!&M*n~Z0<oym{+aHdQe$5VBEG98}Jfzo2L1FU(K#<k{~C*aXzD<x{wCx{c(@2aU1f?4fQ62IdFKYSm8IWk4RuzR)l8HA?1lD4TygAh=CvN?3>D1AQ|RP)KH)TU*Rrkna*S~*Z|KMq4@+MKTPl}OY-&uH>jf4p`%BH(r^y4zJ=B=x(28MCojo4*NG&#JwpPvP_3fO5QURdQR<qrK~)N-eU%z2+Hf`7*qf-hpyfjW4->U++?nR6(&K*uuMAswa|Nert&=v%>2_ZWbl;?v?bVrYnurm#=RTe-;ZTNeZ|osi!K@7_~+Tn8@&X6oG7p>~Ldx_`qSMa$b#bY`-wQ1;Hmnb`iQL`GlhJx|M0;DBbuc864h7W@WpW6I7Oc!VI;^g3D0ruz&Y$>e`*D`T;in4nf#c&DEp@i_7!9c253U<(8Jm)mpp{-u$`k^kB|gFMD0YF|C?*acm&NTey|e!j)IrR^*n0tzBc>2S$oTuezAF`GV}7c%PsWWGmBbhaBtBoW5-GxodASX*`3CK~=+F{Q_Ip5_k~0$I5p$Um?dzaDA2msjKX_b3LAY%;nmgox5)NN{;1abC<dzVAvLFAIui0=4E<1<>A|A)T=D!pW$SrmMzIUOtu}NXYL#|+0CGgN(+*4cLdE<f*K_(8iF3D!z=U-v_jf%+@m!tw+yCQW@~su^(ffgdfe6)Riit3a^&%$afz#ke>>;(_mIsDWY?K07rLuVnkHyiOT0R2o<(Ahs%5RpewS-im&O*>ozF1uFN!pUx{t)py|-H|5J8{aW)k(8$bfrTSxSFur;5Ft79^ECNYUc9AjX1MHNLJHd56p%si2XVj1NcMNx6ByUOv@+>9O2q0*5-*EaJgSWj#-3&UCC~`cO>2lQ(X7>{o+fM!Ib(A@jxAk;N>}hq+u?Wg}@S7ydvh4O+d^=8}zb7vf;|I^B|YR=+=OGuyYk=}x1>`uNfWJ6dP|dh!RA@_PQ9EI4FJa#R#6@H6??%ArfOzp6h!HZNO}rCuOd%U{(_WhReW$1xP~b$LOTs>=Fh>d&#mJ9nt|w*tDoI1j;@bgnSa+rp)G9;OQ2LQbR0fYSG>cB0FK8XtZ3pml71*#cw<<kqL0ht73E4IbLuN_)!z{&go+FuJ+9Mc!^_bG;CHm~vp(?|!hMG{Wl8t3vIC_3TXy27imnb{e9V&JBPZ9J6f-d_Y&QODyG6)|%XG*LP1~2?<7o92kltg=@bE*-Fb%-fvs4UR)B==m9nfu3Ib3!@pV)ByFc%aFfF2OTxNqy&w1O6gcAOh2O@|-x3TZsVRaWQb`eQ+Id{rnK!E1s$JbHDhQoosF%W9E)H%Q>=bfworW9O<@YCqgzFeGx(7>EImqo!q0@n|l=IVcbh|A3sE+*w!0HWIKMA*oo_6JNxr&`H<hepk!QJ-}+CbbcNlIggE*iT}vo&@rXHjwClC`19<~jsR^aXwJ)B6{%tp1j5Pd(i1W2M7iyNe<H@zIB>uxhLvJSSxe;|W`Eoj`U<>!Qs#x&HW@F7Dc^FO=;djK3Rm-|r1xDXH9R3NB7C{f47+KL#naCLO9W_i!!v9+j2TCq2bo$a}@#B090XqZM%ps%+p(UCh(Gyos59+Utwe@xbO@;E7+I_8-4}w2Mao6@|e6CF%WcNx^RkTJ}GORYpB<*jhKj%l@`*c88raFK3FGmpNYAoyZo<VYJAk@|f$$hs#rY(KrLIcGD+y9M%u??tJ}-PRW3_D~p(fr|PpluLW!EwMQW*_Rh2<8=y?L2B`AfbS7h=(A)PqUo+)tC|4>@>XK(a$oi$`wRSv>+T$@&BJ|t5-YS;9jF5WsjD?dCf;C6rVFFkx;M;@l&bicHefbzMwesIJTEdQSkPlS1G+Sp}K4w&gVF@^b)^eX;$HE;1cRhMCn2h9C*7yoxuVN@A*5>W=H60Q&z9J0Df9nM~gS`c@VqL`bs>~G&<syL6L_I#h`SE#|zJOWouUgW)VqTUzhvWWA%dzYq%NI5nj}T#T`imj8t8`8;YS;}7xT7SOC&jU0m%4op<imod(RiNCCIg_?z4pE<H!p-5@6D=zNkan}3s%XdoKKs9QjT8dWY=fHC+CdQ^<~wsGmEl~9;D8<<n?DyKNcovc!vfDJvY@;uldH5!F$`+p~KZl9_x0ksB~XzaUi=RF)-{=E1w_l_poox`0rnf;%7Zh@5~15nn{KZ_dec<-SlO;mhj}WB!(ZoGAxuCyX2v(c2|vO2aB|fa@IWzo{L+rCYznZx_s;ati4&yf-33MvL&pZ@qE(?VB9xfShuRA<JT@|Dser&HLnYlM#1KL6ZrTNX!o4<pi?v3!-ZV`>&oMPWdJAr9d#hB#HdlqeS7+%AL9wSeh_KXifa#E%TxD6UU-^o8AhyJV(1~zw?zs*XCV+Hg*pwS_Fs~n0LSJ;Aj6<+9?e=c1_q_}liRY2MHf4lKXi&sJMgHB8AHakN#FYJ;0XTD@DyQS@TG_!{qU3@p7O&}et60cPx;{~KRo4!r~L4gAD;5VQ+{~L4^R2wDL*{rho}7Tlpmh*!&Cm3@sxjk8TZ3eet60cPx;{~KRo4!r~Dt`DZzQ{atZmvQ+{~L4^R2wDL*{rho}7Tlpmh*!&82E$`4QZ;VC~n<=+-h8F9l_y!zoOKRo4!r~L4gAD;5VQ+{~L4^R2wDgQk@g&Qj8%@0rc;VC~n<%g&I@RT2(^21Ypc*+k?`Qa%)JmrU{{P2_?p7O&}et60cPx;{~KRo6CJ)W{ccH{ahBz}0x4^R2wDL*{rho}7Tlpmh*!&82E$`4QZ;VC~n<%g&I@RT2(^21Ypc*+k?`Qa)5%XrGazKr|fDL*{rho}7Tlpmh*!&Cl`@RVyfb^-zY;VC~n<%g&I@RT2(^21Ypc*+k?`Qa%)JmrU{{P2_?p7L*tr!btgJu5#v<%g&I@RT2(^21Ypc*+k?`Qa%)JmtTMr&xKe{_vC^p7O&}et60cPx;{~KRo4!r~L4gAD;5VQ+{~L4^R2wDL*{rho}7Tlpmh*!&Ckp@sx94qigH0{Lg<?K^TT39)_`2s`YNkU2!@3p*V}p?a&V1+A`Njy$q~;ERh%Iise-=)O=Zv{c=m#en7vU!>wKktU-Ze&lKjiwYE=d4<7UU=u}uBI-xb%8ViQUckB7<<@XMME7&LwpQbO|B&AN~acrzM?&D2s{@)Iyhf(;qY>F;W8L0(FA8PkXt#8NWza|Cj=c@SH^v$+<-cHh<+I?NX^;p>_8*76b^D?!M;Wk~}0kfFWFXsa8)-K(r-o%~*-iD8=9~s=@^^kJ)+WgpgH~$1@Rl$U8zYfJqJi&!K-L87T_Aj5<+6=E-(TEth6<ybxCu>Xpb&=IReEH^co^7=#(;4j4JR$gcFh=(JVXl4Kh?Y1T?4+#*qyigTUB?RL$Zt!g!?o_~W_%2nN(wuBqNVifQMZ<Sx(a_*#Ibfh&#7KUE4^u0lg3y5TITwJZ{m?t2}U7v3*7hqED$JHjrM47AFHp1$R19&t<BBP)hhyx(EUi{WwThEi7dW64!#VQ*tZwB%=!8)pbrbq(}_;M))4_trpP^8tXi|@bke9cXs9(=9{%<u_pEiEx3g?EY5@jPtd9t9M!8QPR(VnA_qS;e#L=kj3=e3-b*7lQUsB>y#cJ(*Pnr_U+@rj`M25Q*y3p})J$a8h%Xg+#45Ca`Vx?j4+*Kx@Xgwk8bKTiFBlYyW&DHzB-uFK(No`M2BJe{))^e9n+D&-4h669#UC#D>W|U&J4lS0aVB^VAPYm)@KMn+&X-E;;2`1vGW4LEvk5_<spZIJNP!M97FwjT;#CV+e?7Uugn^SIogYL6f$Bik+JW%6xuV3?T>!@yE2Osxlcwsc>(9S_~zJfgFdvshbj{0Hg?JD$;^gnS#?OGD;5GO4;&+UEtGnfu{H^a9L^!ACbR7GEJ#pQ#z9$L?}*dljw{p{<__JfAgGkbRovNNa`oVIh<(?o){r!CEe+wZLZSc2H)xxP%EI&f~Hq>f!$vNKAS%8Qa~n+1&6_ZxrVwN*I1Uv-ifuw|Xm3Npx!Xu4@Oa6lyG^7X3|K?*`8biCNni%I2DEP$&g-Fkv~kN4_Wq_C&_vF|u#@zB$S&>-2_7S*l9rGrV;YI52cr!HllX46yKoZd}sLRL;a#rs~j#fVppY*=0FdFeYmkpEC6C}*cP=QtY8C0yPmn<sYVYNOIpl{#^K{19hMQGWuDUT^qp!ZV3;I8XSz`mGv@4p<Z`GZbE3wc7pzoR!e^_YQL7=9PThYY^nwy{kDYpUruRUw&3D%bnACaOGxyTO1LYO>ewTiuJUU;AS%4GsgbC%9VOj?wuZcuGy8%*zKz5rYS_Z)MvV!FBxUO`D#St>1}?nW;A)Z!H+IqlHOpwwrFK&u3Xsi?chi&Z$D&|&m?-Ai->zb(tNz0iz9cn+OTY;mnqF-MDN+xuzEfk^~;E#`<FGdXz_zjiP@y!6fMwf=-lDH$zpDYl?9*A`_||notx4@UOp!JY%9FkXGbF-xi_drcwbttb<COM$yDkv{C?@o3E@1hCT8t{jt}+gQ{V0M7;EQ@UQ(m`boKyB8t9_jh0OX$xL7<PtH;D}>50ypqiDOAE*s)}zU)L(73LTFSd^s+mW|h?nrFZcsb}Qbd+xs~ZRN{x#i8HpCl+?*<uOp+vwI|RhvmNrxeRL?`=wBmgw6Kps8uKXc*;~Ti%R6nds3>{noylRM&tO^>(~P?`INTv&o(aZr8U{$I^y9CM_eQQFh#Eiy@+U=G~Jqr)YsI(tZx!^fm5M2yZ_y4bk{eS+XHK?Oz7b~X|t2}Krl2maBUj3%Jg$pJ@UY*P+|xfVNAX8tVOkTP3MMoJNvretIdBlyI5@bhn4pru`Q^vf7Pz&OU4rel5W+FmO(blYR_d^FVu+3^c_f!S3L$R!mH_lB;A?}Lq_mM(c{!XO!M0w!rfLCR{m;QOJnxcD>^<71!_5i-?aB0fts_qdfwKVd7VwOgY_-q5(g4_C+GKOv}!u0X(Yk%lMoHR6DbmF9o3U{_K7*zvu-CYTerTM#?<Z_wa=2pe*2mCn**J+w-rqnANj)!+2wAF+@%#%dXRf_nx#)Y#Rd00s&tWeR6Vx`T_|dmaGL+v^#wFIBkK0~;dWEzV(Z5WKlqy|t)+Z=MNO>4CE!b^6l)YTaY7+i9$4BF!`URn`QvEXW}6(@ci?et?o6VHD!lKTMZvp2RkrKgrzf7cHv220T{GT;TWR{9B3DC@2j4OW(Q)l|!1=@7^pd`=x5dpCVQ`(lBo+L?tCfX1X*6q2!;}9WJk@VS)Anloz6-s-U)o#j;q2A+tIimIGYHc8UOh~`_uAnSUAv^wT0cV2J@z&$h2-~*b@w5*8v7~i9sg=uL2qVwy5o};o|FB@c{>b~^S%TXF9g}WJI~AU)Bj7cjD#(&n@jtl%0q}7i><O#*9MzjcTZ%a#b}tfYPD~4SJa_?jqcc)IL)qVLcMaSu5~^Q;J8CJnZINkY2xF9wODPi<8>!VGr*ek8?Vdb?a;zGRT~kLntULs!mPyAyx#D(5W$L}ZFuAT_cwp5hqp!3>8X4n<F`Tqjmlk8a|>Ewd=I{cqdGcET3PUD&9<ip9OezFv`p2>Ur;~KE{mlYcJCPS40mMY?*XgKZV05ty~XvL9}{VDRUmWsp7QtZq%$Y8Y5i~EWEoO*Myuw$9aI8?QDHmA&_kyLn+V<XJ%(CgA-_#KrR+FgE!IU^WX*u9ycq65>(AYArMxOm%}<%5Q|-KEZ5(o_RR62t-9>adR@92u8TU^0vRbDO0#f+PF!pv^!z~{J?dH;Drc^c4<@O@51GT)at|sQ{L;25c^TCOUM>9{PTg|x^I|L}YCEivX5ipbG;?=yO+GX;V6gVDce6_p+rozF7VO9>no!1l@6dfkpNaE{QmFjWVklPvLeeFpMye$bNGI`?qXg2PSOMRTW?2-=IbFk{H`|3^5f@Z`aS*DG1sc4c?qo?Xe@i~6az(J*K>i#J<g7p?}jsbUYDkc_r@sjz~HrE8*{&1Hau=1|P!mRng@p6Ca^xn5ZIW94c*v**!rFdzFqW^-TFm0#MEEiwqyc#$BSBNaHYmwO@hxv~31G_$oil^I>w`a4*tIVth3=iEVe!abxz@ysP092)PdbT8+Jy+bt_Sizou0^R4lFX|w*q`h3_^}Um#kvFutbluPLe)n`%pKlOa-8AYV;rfY_ca-A9_gu`^neJWCRP>U8`re53$&9-6Ep0k0yk^k<GeLutQt~3g6^QWv747h^(gIwyIOH>C8~;RW7BcB!&*u*`9^bRo`&}aD-AD!m1Y(sule99b|kruCSw=1JS#)g^U9z_b1|;R`z>c*S>Rqd3hDzGEw~#p$9GuJe}Z+Xo0B2&dDwT666$$>jWCfy9mm(8<5bQIrpmPM=H^}(A1$VHZhC-nUwAKd<duuMFxo*p(n!C>rIB@^GCE<{_eJabj@(nu?SiWi4fFIC(tcEum*yQvTqSZX#_OvYfeZ7sHoeepdFF*RDv-0QB&dC%^fyK6;k2A@Kj?0bU4<q!((A)$S8naLQ(@SQCsZ#mjPK$8bg;>nZEkvc_IJT&YoNAWbx*79_`BmBA>Ad*w!+pp^PQatp=oZPn$oGip`_m%3Z)1u%&6zq;swUo;bSwe=duzro9Y2RJ{+VqcCK-=-+mCl0Jjg?y;_|o=6U2sEf;L}>_@%**xfpDfNQ`N<i4w;;LU}r<IXw+q-OH5|7P1G&Yh*TdT{`b>>g9Jzevn2U3dD5<8pyKff@rilhzl?*!0nZwuM#>Kb6tC*OFGpV%e<UDI@9O@fV0TCT!3O{}y)rVtQ1v{&b9r>FFwk7dPc|W#?*L4A$@^haZ#rbiCi`-k02u51b~ec{yGO{CpNiNB077;oBeP@gv)>YT9Q_bMMVzSx#hI^4eC%oXlIoc>kScV$xrIN5FWKD#!k@GnnGE`Z4Bam3e|E9RPK+u61pUDsL}ndm>x-_CWb?ba0MG*b1acwk5)V#&n=feGXkMpNw8`;|4M4Qm-y*^@b5+@UeC3R7$ro6m2&pjG>d|%48=`n3pZLgAJFk@KGt$YTVX1GAc*<z)yFIt&V_UHY;BSyIsO>qO-fLk<F-HHS}_oOKK)j=kjL*x1`46Ik%gC$z$1WD&rPd>UM=-cMD5jqX~6qT~wFI0)W48-W&J74Y>a9bD)__=*~dBQ#ibJOs%yQSIB)9F%!cN4$SS89mn_Ux4ItO9{m)Et??FnC3<aAJ!AXP@p@c4G|JyW*Cu9<#-}b35OBat+!=mus5iR*J9K-ZB(am*66e~RqijZ~nI>a#=iU~KZInc#Wai~Ne?L`w=33`1KBCPXv^i4}EDdLA7Rjt_Aa%8coo26{j}wfW>#c4f3{KuRCC&YF+1F&bcG&lxbt=DQpULdR#?1V%&Ty-(Q<Z0BIS*#Cqitz6X$Ib^Z`(d`tyIIHk917_aTE9w%|FX`ArQ**_josh+*C22L-qt3<h0Ju7%Zz5VHl3?jTtk%e~BRjov$LQeydfhLam*Lc;jZ<0htk1k(I(qKR++0<9763bV6L}<f5?E3wwf}?w>|(DKR^i^1oO!eIlE^MxXp`5`EvTX|Y=l5LoZ)z5n#ev1)7RD14$FP`-~QbTj|wmE+YvFPp9PMpR7n`g=sLlDAfDLToSYM`_1Y*FC#O45q-MBf9>=CvMQXHnubP9QYCrm%3N42Bm!x!>gFwsSWvJSQPv9tYKHvj!mj?c6gj$+`KxofQBu!$qaIR9Hz<rdh?xp8ijg8@@D`DCyhql>-(X!!RSmLwApFndb|$+cXMjByxa8)9XzaiF^NZVGg|R%R^c{jVh}cPaL1|L`7+BZI_x;mF$zAf#F^=zT9M#?&%E4(;P!Hzs>)b#h7ac8IK^SfqTfOGP1)D9IX<#tJs%CBVMTlRNl*vtv;3`($l-fNu9tRW@j}lVIAg2)y!D_P*`_LWLfUu6;WJ&;&rzZsM}G--+4)<zS4&;`lkPY8=SBPev*Wm7ZJy4alVz>BsE7RON=qre=&hh`Qw!q73yUVZ(hi$;wX}AbPsHKK;LGd@`g@9R_;4e;GVrbQtwZmz!Pn=+Kdq+s7)uEBpW$_A9g9<)*efp^?cMw{L_04E4TjITf#2rao0fEU$TKixbaB~kce35tj<j0po~+aJb|KN(R5;b2aNahn;Yo(-<yvP^J3q-Y0qqAPrL3Cv&DR%)24_dredo4TCg~fr7BrX?<1NZxrQXXPLg%maUW98ds_nfzX57l5yvv8xJGI`~wO%ME4|`XyOq&+^`CCU;QZOw~Uuow@t@f&%bmng#s!u_m#NC!i<u-Y_uUhK<GBhOSD?Gv3It|d{lztix)y9gM1=j|omUg-Nm)fh?xSn)~A_ptIdp!$89v{bukPz26GB$jph*H<KN`>bwPumWxMaZh@?{ZbzU2ekb);N$8xcXRbjf9}|NB26sQvTU&U3({_xKf@ygT>AfXS+8wzIR^T*@{#J3|(B!^MjmT7vF-{@fv2A0G{Be<bF?k4AfG~Z1}meHLZH6ym&2(J#+_x8a{3{@3(Xa!rtdNBT<PR58~PzTMlvdA&jbd+z?7*xHvh8ZZ5|QzK3Dnf=W(k!#d#=6tKZD;>e&MuV!+iG}+`W+zsBMis9jScs+F={o6NT)h4mXDT{FWt0!p6uemmMo6%sjO3m5lHVgFFT#(IgE%ccCcnU&QVsIEHPU1UuI*v;tW_!Nd-9fX|Q8Hrh45J1QWJay{FbG|L9Nkm)G@dtrzTUH^lI@<_)zF8QXbG*BFCMj#PMHGtt=>9QxM|LCy!$pQ;kK5bP)HFf|LF#Hts#T?)hyZ|bh(niN`B3DCdDDmF(Qf0WwrB6NNKbhreXWC*p`EA<JfP{qNisskQ)4T={Do#RTq(CFDTas`^w&j8nZE_bo&)=|9AL(ihCp1B&vLi{)Ohi<>9KV2B%k1>zO$@o$VZZ!#vUTqd1)Vc&!GETP1mik|r<n&>HbO*KFiYm+)e>*=F8oFnSt+CU^2|m*%=V+lR;u$P%tr6h<~>8MJj7a6ws~?KkPz+%G5AA}g<^^H6%Y$0j~4DMOLNyXV^T@Q@+Vvgn)EdsVv^)=6)d7hamG=-w*dk2kt0vs?!c7~*O9M<0+6^Aee4Ba3_sdKGN1(=5lw^)Vx~$9OItYD7~awqFGu)$L-5^pgf0Dgo3l7Y=qW)COCP`PZVd+|-myJQZ$v+1?&zVpX{K?Lk%BB8KsagN`1A*<l9EHd_iGrmWXN?Wx|0>omZRXGM>0RA$3_81JRaeu{r-3YMHzyOLuQH%=FA_WW%uz}`k^a7%gF_sBvUESl6LZG`An@@1;`JfAuzO1i__N)0jwCj91h?3>(daZO4(=>^cvo10p0jL-qUoYUi!nM|e$b7oq3g~3jLC6A;~d`%7UiWA5{Eq#_$zS@<z()W0s@6aA`j;?6Y3R|$)?GVewF1%d|WWWi^csi|&T2Pyl{eyG&3Wje$GNEt}V7`KnuJ*8Y2W^+)f+euZB;S<*cgGpTkjvTavwi}h&a&ST_g3RC1o-J1y#fBE3xfV~<2%F=NUehL9jNDC1~r1O&gw9_tT#cVI)Gqnx)nB({g_;b`wd7nz$Ne(;VamzJ7hnum4ZS9k~0Jp^L(R+?Ql;#l@HY3kSk)VsqJID9>}_Mv!1ZfT}b`SOpac}yvttR*V9@w&WP5B+44dqJJ9^m$bHx!Am4Fe5fAWvn&^f)JzVdfL9v6oB45QpHxi**y6}fUm!`g5)oK~ea}<K~uyT`j;E3_W_xgGKqT@J2{*Ky|T4_%RhqzK!stBaW5X@x#US88j_0+xY*@NBRwQw<zjiax8JLSr=9JQ~D8!tEK%gg)%O^d_j(*%R|O<KU}c+=vZz4qvYP5NVEuzi5qVMbFRIYP00HcWE0sSbszx?dXZ#cI}WD^WG;khyWYugf}Ol2kC5JzmRu;`KG7R%@|ys7D4fnq<doP2BdtchjD=s3G`eFJ&Urq|O5ww<{g;MsL3`bpdM=ckq<|*0;7O@AdiDLUZ9M!CkFAqn8JvyIg69vB2h8I6BqqdfDqaGCO3G3AYSR90qx7+}Mc$r%OthD(Au;bqqQP%|k4p#Vg4lr(WRu^`|y%;xbQnf~b*4`v@AVv@sJnvZK^L)TUgLn@Kw5zs(99#;w}$8MvkPP=<oa%{obTG#r&DheI0XXJYO8!u6;>r;vzE7nL=}H%6KW0>Dc_m#ERbGE7(>OM%XfIZ8n)*H~OLdK57HSBvoK>$@zF)A^~$mi|RCOFxDO{S&W_{9w?1kmpa8d~XKmvcLHr%Q$w)%WnMW`1}$J=cMRf$l*RTswmxRDLwHE^w3!u@=_hbRzSbe>)F<RTQoC{zITs}7t#W-xE-9bbg(*g0w(XyFP!*NM84Ty{3W?#*@8%j@3;J@fp(d*9_~KU1#BSc=CWM>T{sgt%N??4Ar533P?UX2xo8Dn(Lx3Puen#KKzFL0hoO{Wdw|Q&bxKSdSOdJ~$^>|^Pwz9yr#FAnLvK25ZC{N!czM<yeua9!N~L-kEaqc9T2EHz1%|+<ziIwPYRk`~)1V@`dMvtK$G{sCZgW|kyFqc|Q-x{k+i&?OlY{kn;Y5qvXD6>=$opQGd_yIhZ#kqG>&$GrzC7;xN_P4hgJrv7GG_Af6%!OJvVxxiwzSD7#f~R8@lp+s3s~s4?hFI()bZ0hzk&-(a2=s8^^MuLVXTP?5E>P5$s_Y+Y4n|JFqPUw)9rS?6}FRBAh1vZD2w-Iw7Ba)+35B#h#8U4{5<gGMvg6T4gke{%!}K;JDH97`>R4cU0sb&P8pdt{QeHXRP{&>P1wJdmuXaJHfz#D?{!gZ8Qy)7W(i<=QVRm}IR=Bdw#D&tqY2r1w5_kshyB*=Bv-$3!Txy{V?Mesy-I5uF3=n39Te=vaoKX*45Kxig3?4w_g#~%3ZSuSuZxdDQpp5g%$o=`xE@0$jbEF4wXQjtQ%=(6-tB%pE!yk1$G7?A?^1A;Q;#jh_tjA|V%z42YxAF1Ms7f_bbC4Eu=4mjL!Dal%*oybS>A&{$7qTpP|{x`niuOBej*y{>xOuRr4$3^gTCCGIW+C=Vd;b#N3r8A^{0il11{7WrB)sGS~jz49-;Tz>*M1}$<=!toko?7Fr)3Q(*8K*;<(I#d~4k+eG%t`^Y;0<*2Ni6FJMi2ZEnSRk3AsPnn=?Vp(34*ZEJAzMwc<W*G!EHhg+}VY{pUyn;ay5($qv1zw0A`FygHgIL>rjE)HU_bS-ne=~VCPz`mH?p+wlhr!lB=UPig__U~*_#dwNKtOLE5`Li>8B%yQ8%o5$f{H}^2B6}-~qP2)K6obZ{W~q96PRqozpj-yF7s*II2h}Rx;)~p21yv&#!^N}i7<|x%MOaY9-D@LBd1-7y-0H7*ut|=2)CfkK>(&Y<hR?$B8+U)Nvz_Kb-1i&9JG!24d)I9puD;N2xINrAd!QnYL9o=%DuCh3E8ud6Cp(VZ?WL0y+zwCgMHR=lPn0rbCRIarJ5NeLf2mgQCU?7?a9X55eA58uv@cmNL27I9f$5IsN~c;<>EvjN={~~etLpHtSl0Ebo2^cA^X{6TVIm$13aJ)HB<d(6Zcn%)(QgA>usa}-3tw)P@rZG^5I{6z+&m1}1jb%w90ksIGFQth@4pgWT2p(IQ@FKRS~X?Et)+kU>FuH13YmSS{6aSUS=ikVBVf5UbPv%>EBG2eqsj=hsMs$OQCH?8<GH&ATmhZ<GniMrdc^pn$6sS(YV~AJ*z!=0{*s;%Er!9){Nkar>)nJYIiO$U7(SG0!i}pGdH>0Fxr@9T2o-Pwcn@ke&4M5dB&{Lwrn9+*d!R~H9`!DIP+Jvc5q)1+Z)lHJrTLNX#6o72ZL3^JQY<G;zcX|Q<|UQxt@P{7Z%%EG%spX8AN$l_#P!8>b$|P8w!udW3hqVKdM(p)Cu#4xY3yXY%+ZYkobaN)W{%c<U)RlrMq8C}^HjqBrhn?&KsLMZuCV!3H?ET^A9isVZHvtZyzkbo1qoAh$Q%jX(rPoB?=YA5=JHqlRHNAS3fmr(H}^|wS?}czc~F)RO#3gOQAsJF^OtsO0-ukpZUIINQ8bPf*DO8kV_O{**;_uw8^2a<QQjJ|rmqn_=kGkKfAoj5$kEHit$kl<nNp7vG4W&Q0pjFtp&XHy6Oc2mja~b@`zP(_B@Ahex?`l!ui<&zJUlozn)Ak9u3AMh5^?x7-65o~+WwUYNK~$ZEsz=Fx#LQCN{gd@v`~QwmK{5F>$19eWqb7kII)aa&Vg(1o4gzy^xI<kMG2@K&ujU^&DdJU52lLYeTeFJ*nnM_6lZ2BK_(ea4el#U=&_%yO<c((bF1=!*UW6C(m56jTShuVD!mLpmkcR-h#z)z2r+Rzp-Ny)-*<~8+EXg)c~~Cb%C)k{Rv$X)E=KH2ZYPQ69P~3!ws*6qu__mQsN8alcP<pstuc>COspr<s5L>B@vn|IvO2Tx$ZcTylC2n|vOR+EX>(()k0fU#MT`OZz4~;E`AlpzBcMy@t;07ow#z^fE#-#IFYUKq>(Gxx$+Vj^IJCpj_ttJMw49hIJky)vVq<C2>hb0C0mvZYL}WJio$l7AOmB98`|3i(jLFoBK5Hm0&BGk0p!;b!Hj`OpIb{W<_zv^)hW#GTx9x0KxkO{Fy(o+$wQ{eQd%d(uCXMo~@?@>7PF+WbSAu&-da>Rx7BxI&Y*0dpn%_x-BH=3~^Dh_~;TzG`Y6YB5BrElR6uGlkLmVfmWCoS)3EHj3^`?woS3`Y-#$46B^$8h6#v$F2sm^?U0;|~*dA@G_C72J%&NpNi%s_Azxzjv6-&3{;Y`s%Ds1?imr>nN%*Cc1)_OLt$!fz*?bKuCWC{QJz)!Sva*E>Jr#n&ySmrp)9DOIa-7U%w2;?>M?S<?C1RGZaaXZFxa6SsNU*sNtu{Nf?mz+pmGflk+)kiveYjB((Yb+o|J>)~u>uO`BDx;14c-fhTpY__~k(|BCgN)NaRyJ@vQvMa0_dNlu?_FGN>#@ZTbc6#D|Xd0!rqa9;R;_&KwPfTU4{yGL_Y8{Ah{hXEXw)gmC&k=pZ*ZXs^0+y>c`%Q0;=iuG8g)>ZYz-F)*jrf)PS`RKme@bgBNg{6R3fD=I#^xzl6YS1Cgy^>0!sQ+#_Djq6up90iNMO(8QkZG$jN4`65r0DYj3bu$nPLw?7?Rd5W;bdV4Aj|Zvpz)lT0~H5GabTEtr&vknah5H&T1dT5&(Y^L%I#mt5eiym3h@l;V1iA5$)R**OA*_oqQaaEqfCDZCEpXu+TV1eL$tsoh(C@xxDSZ;do0u=%eoJ>Z>VqnZN=wN9x-T7Gn_A(UNFGG}l2Z<XjqmgkUSa5uFlJ1Y1&HeC`ggo78~6eAUx-a|FIk%3!z4yhqW<ESyC=j^EBs+x;Cqf;XjsL9zC={N$yxSdjr`ZNtNkj(U74IKSJ1Rv}bM`kY23jGP=h-^Qhepb&=i(~)KOfj*A_9O?CYUj*uJ<?PXaCpLNNYlKk#!d^I~-#uCJdmYnt!U@T*!D!oI(M3C)W`I2hr3Y5d@gA1fHc$Futv$cc-{bNq3@-a>J#i7T=1z)uzz>>-Z{&@L!)GWR$X)qFC&i*l5emI3#h6#A_OKVeu3_WrLF=XCZq7G@CbBLk#JR?gWVs%l`b0Qv?Gcup5!U65>3e?nyxg;Dh2105?wPH|hjn`D0Cbudq$S;<uca={Q#NS)Wy8N3nYND$Ue?g1opn{Sd1u_y(C!2?;pFWZfQ5m+FBgX2A2jX;w|?N+F2>+aiqgO!LychIa88YQpRhIB9M!<+K7KNfnRPw3F8Hn02P=f&h?GusVf3&2VAbX#ZuB)|&e06~@It}y(@(FvNKSi`nomrtbb$fZz8?mQd!SJDu*gDtw0m3!!H}GEdY(WBugTifOWVzaY2T8(nCE=0%V@b+F-FA2?A0EFW8_TO@s5=y!KC_<gYv6a%|LN*qpMs}Dp!E12^cQALQL|q2rKMPQrQ)1TZr}bCV$JY9+ZGO;S=}W{&u66gK*z&oIf{?xD$C9ov|XHt;Q6O@q+EoJ>|Wqd3G5(&LbCPuS~j!8FUrs27LXh?5H-UuuZcol)B}b?dL#^*i+nQAI+1~-*zhXW_7DM2LYMx(?`Dp_KruqNtIB*;<i=ZKWW%~tTGI!-xU<-e?9W{ZXwJrpEYnMUF+=hyU1$P>O}`k`NNjRpGPsd5aEI^I>)I-E~QGebxdc))y~bu>ol(oc1`Kt*w!y6$4vRahN>QG?F_!-_l!`Hhk_t=fu{9(igSuxnwbmY(B%oT9fqqx=Dtlg7BU*Em!d)L60{fNcL>f)gK<ePXOC{L$5+Ml<kTBIw&r{J2ENgouE4Gb4hhWn%D8kJOg8m5@QLfl<S!`+$65XwDcra9R}b#o-5?yvI6ED6v(i9o<ZY1Mvav}bn4=GMJ{Rg!S<vM4!!bMGd5oR9YqIlYL(cOHQwF?S*m5Zs^{WGVy@a&v)PWj(#<AX^$o-97i^uAx85H=)u5_#-$AkV?)=u$oVMdpTR*m$WUESkBXjHI+6}65EkXB6%Em$E<zTHKRZK8A7Jj!b$?kTVERYmIVjUT>%wM;aW^%gXw&zS{}#1NAD!q)2XoILlc%HwK~m`MSppv&st&*fOTF2)x!0VQh&wZiSQS>CdZi+Se)+Ep@(o6TReN5As%d#r@>_NYF-AJLVeeXgKmuKn_@eQj6R2VocRiIuGK5+x=x@t#?5dt}F_Gk@r`N4*nsYglcsOXsh#-=0I`i-ngdr2kme?UA^=|D~S&`G7uCmes^wyNlEpgQQF8F;=fgd*<dIyZv+?zy8Kb8<t)QtnIQ!U7}Zh<<M7LiVy-KJTMSx-0$DF^1$%CHqek}*9#uU1h!MHK64~oAUrdE>zl{3(GdcsIb1t}Lb*?P#f=-_n(u73))VYh55~IPT>8|`q)2{+ed_t}@psW@<(j`=H0i0a-CZVsNk$BJgUr|#e;@ZA(Y4t<>ImCqpV~R%akcz5xV{G$br{OBexveF^xW`(DkrWF_pYlw*N02J&a>55ml0mg#L@9BowQBWNS<7NCu{NUMD)qvxoNzMVcaI5bb6{4cC$6@J(Bg|>DW0ATX;pT)-Q|pbE`eB?T03Onbfvt=C#Mn2jr1k1>k)yTJ`j7M>&5Bfm+k4ILUGDSrE^a-=Eq*0gaWYjFDrl;p@5t!QXEEv<>TWuPH^>^RtAncMWQ*_K48C9l7**B>OW((ENAT97oWDY+tdbQ99tmCxFeD{e6h&eA&j&&CBvV=PLlQxp?2K9>v7~onr#iqK^7_?o$@eK=>2UUgVO+t{1clUpT-POLJw5w@AaYO>8+nO~FZpK1feq5fVvRcnDNnjrZ6E7b!_BThAQi-$kcWRt=v=>B=T<8Eg|B`d=Yx$@2VTdC_95K1Tpif06)ZGS>@?QHuw7SEWJktjFI&GLbc+9q~crF@2|VzB3x$6mQE7|5}VF3|UB4`y0{aq&m?5c1Zj2!IJekW!=>Ar2BWg0V0CiumQ(yy#2|>s>R5*cY+)+Q~CIn*Ztn*x(DABId2_qE(+?$Wv%VbiI_6H2EF{wv6YYVe=|o2vsPYbU-0~e>QLq%JVx}+chovlNr~iI-3zA)b)d(a>$TQ)(U;a{tHsUrgR3%mp$#3Qd--`jU+`9AxAL0fCutDlbW*ejI#U>n_1eD<s&KH|y!!|M6WgNcFRxyIPu4;ctnUVm4uro7rMieV!NH-#`D<DqEV+5Fe;QHyxn;LYw}OUA#{MiS$(uNt_QOgzdsXW`uUU?f#`boSlai-M_iS-FahJYK9N^(9-6W!!-HXs41>6yA!hb)NI$Rw-%{(s}mZ>I=xJA2uN)&+DS+DG1y*2KfVCBAMtFNa;&&Z-PItl>abm&}bo;3Jgzg6&FvmDYN{J3{J<H6zco?6eQbIQN_XS%>H9}aWsCIpr1RJEkVD{+ERR|wx-dw7Z5dGLHZgBHHpC?>7$YX&9eEFdH3+^*i<-DkFZ%s%G3O7Lr%Lr7k44a<ag3cgC#dw`I*?zb>~gq$lU?g`&7v(?Llme<f3?X>L!0KfizUVO@VzPR4GdcN&KXf0}$Kc)Q`bBG9BiDb64pbQ^MPNKhQez4EcGF2h!TY}8jjRo03-h2h577;o#5<UO4PWbh25G~XVOHKU6?eCUqBbyyK5EGrA%Lu?9tqfu{vUKcc56>&XT8~2Wcv$_OhU<lIHmrERq&)gFKGw|TVYDa44w5$FdH$&#5^ok`1*o=U`hYy<lyC^NN$gIbym8{r(KQ${AzY<98_-6VfmqcAb*up>cSsaGDAWF$O`W$UN*Fdcj;4jb;YO#+tX#cLJqtIwuXJiFy|C$A+hrx(9YLuL!c~J-S`g6~%valBH>f-3=bV3y(DOp+$QIKIJVC=2pGkMoIG;lg2GQ6&7H*Q&zUrldxK03brHvF3WVNj}g=BMspw_g)Z4BaD8V(m?#^DgyiSHN**lO>jzk^bl(qG2#J(Jnvg_;lilu`0qPlq82D95`k-PqoU_;{SkoZ<-wR;*0dz#8TT?Zcs}#CLN)Iaps9U(f@w7uKgZvRI<#u=zyygT<P9VHI>#(?=Bh>a7AQ%)nHxy4`G3+JW7Q#YF0-za#yLNsZ=Hqym(ljJxSywp@~oN~6C?G(wYc8LqUv#o%?<zL^G$4f+hI7~&IGaxXh-f4d%$5_*LO)AF!U7Uh#ro*qk)Oe%HcHL49K>iSjw%VKHCAL0BRUED_WV7=5JY-Yy<l1kmn!a`vYxSm6GGgRen7=*HLJzj5jy8{O}KV7!i?<pVAUh_Lg2FaB_S@)p4#f#xM2Y~ND{Vv|K^2;R~DcKq=lW?}BQ)BbDP{I8tuBwuF?W4>2gk)RQ)ongLiL^VaO%49j#*1e<<R-ntHwPJYKEkem&(({{rU+L}Ywu9=c-`LNG`_%0v9s8P;5FJ_%xyxXhi+g#eS*R42IS%-GIYr1)>SC~bZMFZlU#G%x$G1sP{l9QCxURdJ<Fki0=4sKjTPeH?M_X(ihfTc4lw0ols8KAE+hC%Tpzl8Y)padY=&KYu9ypkE7pAm*go-bUyzO0_0UN6Wwcygk=U6E#vpkK(z`N7H?Q_(_L%$)$usflI<$;|?@N<KxMO@6eA7{8J$mhG>sF!KZeCzW@7<~X-Gl;(PjBKTjF#(@4etNyea+ll{cARFF^`@ur#o%AUUtys)1nTmiK`w1b|EijeiO~ua;LJD$p&_VeWs&HRlRt=`@{Tr?d=cjrkfl7`)^qtdO(!#hjfG(A=E4*vlRP&Pm96kc{>fxz+thgoDRn$^&jnB3sWM=mi{Y43xvQhov*6Oyb6j6h{{6*K{i&%$_MW^_yF;@@4?x=P4`ZBJ9qDH$BjEibTlee`JI#JeBb%1=_>!Sew#}V6SszxdV82<5?K(9UjFE;J!?nyYB9eUOtH~8*bmIEW<_LjPt`if&JQkmFw^q(n=S}Kt<;@WFUtME@oD%u=H0i`VSK&ZOk1xLamA|vXVp{AWB5F}KS1$_Ns-h|`e=F(7kl|Y{k00sXI_@NJ-lh0bvvkXa#l%`Mm(0eVNZJ1;UXAS%~7U3?8n>%njJ1X@n`RTzfw4?@1aDnl&l;q+tFcjGYz#5;)6vi+|C^=N@|oJG&AKW?(E(2%;I!hK`;8cc$=w~hle-f<oWtOqr)pX-0PoCLs>5|zMc=)<HM^~ma41rar*vcQF<uuUoMVc_lj!SJQ}cZJ^64vdrI(ewt45)ns<xUDbne9&Fnq((l^zI`zfkbQ!N@A<PY#BGQQ5R{btVh{Kvvf6r;t!Xn(y(ZuWZpq<G$&A8lS%)Ad2^Jio`+`|*3--mBECKf*^|Gg7IN4vEnhQpR51yL!&0a)n0W(7lTcgAT9u+h*387SiJte!e;GO-8q8dyPQmr9m>`Y$q@Yo6-3l`17-~K>)9x-Lk&w<VKObh-l}>lScir7n?s{g*UDBDu`Z>9)_1uCp;Eo9WLI6_6Ha1(-aSjO(UC4Jw+<l!*u>Ix+y2pM0(Q;y{XB@ey7;*#Qt?)w9ctnuvE}76Gmt2;%FL0iJT5!rcS!O+*2#>IBaU355~^2KS}hDQ}ubUl@GNS#bo-Rz2ecjn^PrJ(N_;4ls#&++1VmHj5y4p^|Pl93thA8Zg6@Y4arVS?llgUuSr#{dW%Hrc9BfI#5%rfv!UV5P5!KT5lZIHZG`v4VYyoLVIl}!A0M9Y6%WkaYw?Ji^67APGbx`YkNS6qt3snS3lHuOkGx_cklAO~F)}*NCxQiy)$Mc6OiQt+01Y1DK;dF|eM4uRAbSzBWWPL1zg!iDN0n;waX-6v<<|9i__91bD)c**#nW@4bX~q~wG-4|Bu=g(*)uQQ%my+(4nE!{bSuvNSTQdLZnjI*2=!y($#PyBFE)jIdoj0#=c`q-Qmh5$`ANEd@zNSby;Ky2kgFvhBp&0J>2=`h^mu(5@&bFS-c385&2KJMJpTOjG><RpYBMV2uMVGw^T=R&K0GW|JCW7cJe?L7Cjl~@R~N-`d*lVW=XDhAb`B1Tkz%`c_hg>q<gj>un|YDZ+HEGc9$%CWV>R5`&-(4x=-!i8YgfI8K+T)*M0lu&7mA8T9X(|CLdW69>Pxp=zE9PYfwbrpUu)IF;^UbuWzT55bk?NBb?tsU(D{C{-(BHpzl(cWapS}vhlPpq&Ff$~c$#0@$cB>G&3e#&yk6|NB{tKIgmqEomeR>;h|oO3)bv%HoLq#&ELscgC;Q`ehMmQtjl`;yIk?+YHre#WCX<Zc+-FIl8tENhq*`~Y!s9yiayIu~7G5SeZ!%RSJ)up=@K&iQ@4z_b2m87jXq1&5#Fa||BA`O`tJtlIcg8kRzs*1Swz3M<Py7h-i`Ncvy{q-17kO=<q#H%0K{sMw#EpA1jh&;5R25~<%W*^YLQSW9DtV)j8s9w}S0d9^z{{6XM}doz;J{;H_aQYaU#wb(kydSS;zWX#crF&M+zwt+d5Leco*efoh09He+Vm+piG&09g;9Ofn9Iq{dC=Vp97Uu*Jln`=ir%Sw?+#K_Z$$>xnEzO}>uI`O7vxOtPg}ie;Ak&?N^0?Bs&cG*%kv<O-CU;j8wr`Qsd@9oStOe4z4k@vB$B9)lPSDvx6TKxn^8u~PB~t>4WHfL&CjD|_8_ix;_5zhVlLL9vuRmZZ%;=3OyVYOs^Of!DzVTBY8Bgqs=dEh45Fpc`tdYdY}Fqxy3Tc=mUk|fOFloZuJKW!vshJg;rwO(bW^;$t3IF1buUO>!WFfbeQh^z@}!m<jVH6~LGds*h?O#v!ezU9lYU+tr>;BG5MHmZ>8WAsLY~Gqg~nBFf!nKj<@lg`aa0h?Qs<y`*j&e(jb`(V9ZZ)8n6roOad=kPPf<4LA712!<>BRhXuTf`JmzzIcJ^}M<`!fXZ*Cs>3(e$mmnc$wPN(hj`Q2UZC0o%_r&A<2J3d%0UZ?S!GMVNR<T#o2;<uwvugz;tuiym3#pmY9eq*_O@X4r^yIS5v3a7bzMmJnCOg|Wp`HiqIs#r9u6KKR|Ry0Dy<ke+ogjfBEP0D<~<0rjz{J>c+H^Jt(HecVIS4#EZ!sONC1=$>y(y6P+{cz2X4uf~(#c#Be^K|m@H6zcny}4<$jGo=m3AvG%`6~2C+KzQ^RT$+vhnMvBb^r9LeRL9N^`82*c&NUAa(sI}#+}z`H<pMW&092Z{}4_-CFXUrmdoX^cbyK5h-eNoBD)Mx`gD3Vo!r>fRp+*FIOwF$@0NCY-X@Q|+jWEY6X=}E@Oj28i;WkSti;hW6zJ{TiIUd#>*EoRouE?bC5u=-X3*!av!&Pl-ZPuJ-HZ*@oUFPYIbZx|_0~~Q5PpVUy+GmbPlLKxjeE@yE*9j9Wln2TwEKlSs2jUXee*V$nMmTc{B|46+LVRY{$8L`Y&6Kxs1)f$4_*08JD=}PzCWJhNjMkm_nX4CrL&A%v7eW+r+9kzou?w6M2@nmynVV$MOGT^_Lb9!2-!;CKk$n`2<tv%HxW&)E`n)ZEe4}shcz2b3hxL@hB8vf@G^>S%cu1h)#^LXe-zv4q9j$|R?jp`USz{x$9A$#u=m7v)wsN?C-cRlMr0w*zY*I_@ab@Uy<ySt^kw@1uf*4}DV&Ob`_82&rGEV_wo<g@#Y*P(zMsA)S~b*sbMkd1W>+ziyDm>>!0tAN*jZ42S&7qpblykbsKh}()6Omh#8wX0M$rTZEXkTYT^5F@+*@Do-g05miso()YAaZJRe~^--HnR%y7_{5eE!zm>`${N-lDp_oBiHf>Z;3^RkAkTdo8Qiv(x<7VHJqXr`EAp6all;5gWhl<>#>YsJ!00%>FQ}@S|etxlkL`68kb3yi|W2TQAwXt0I02=kA67D7IC*c~t#zY=>_j?5Hjmo#RH^bh>{S+mFaYBpOxsLI3E1Z~qkXP)FyXcicnwe@`AKuM75`N2>mF$YZb=-oGQPe-?Q(kDlHW+q=l4lBu=#uglxr>YpU{@8@5~R`a+;r{&CH=6o=ym-%I4UbI<{Hlpde{2!G)2u=Fo6@G*&)=fA;wD47B<5(o0@p&TD*!d{Z{-_FZoJ`zrfc&G+H+=!}F1YXg4)W^!d{}*0m0uw8g;T#E)3pqT?sIqX$7uDf8}amFeFBHgb51ypU*LF4-p=#k*AHquGtHqH`eru&@V7O5KNuLb=#EG8k2Bhw8>2Bs6kdNUm5Y_)Y4Pf}-h4dTzSn<V7&wRvhJXDq??~dfAO7~i6Wn(-GuX#iD=smCKiKgUrmpgZBbhHL_Ar->dD3H8fFs1N6i6~Gx&LAF>-SKYC!?0z-~2Xt-T^@=cXmLynovYsB^)7@AXG3!x$8LEwbDh7b(!Zn)><MRrZ~lb!$;T<i4^jr6+Zyc8+S*G=5Vad;7b@>IA{k36D|`<N+b~WJ?2^BBBg!89j=H}u0x6Aa|-o_eWDzXGpdbHj56wCE$|Ou%*+F9n`z3~Og?`J#Pt~80b;GdU|}F=>?;8~hKzEt<7)|<M?GzP?iq<ZLyZd<HMYWXql|*x!7lkxJ{B|C9W~#w@+AyRk+)kMRzg|$#1Ss?J)cS_2M-~i3!$*pL;(=raOxxBat|vbw8V~diNlRiTFP(WAOv|ozeGQw_^BoO3B*q>(N8dbdWn7l^0P~nQiOkgiGD)yQ%m#{h@V`dpJ4p-68!|^|FuNtGxg0{g!J#00rDuE)b*`ngfAqL)`y6QYaNGZ#5Hmi!PId*&({_ff^uaRa}7UWMl$Eqa+C3FVaJ2+7zU0-XRN;rQgDauZaT+^2$x_8OkhHcG}H>MEyI{#ZmqlhUI?j`1C>C9#u7tt$Uu20&wN^Rwj4Fz65AcMn}0{}<<bOEhwiSeC}#$07{Y;#)f6KPTF0q`{iTkD^boET^MxhMy3$uv5o)=ssKhR2A2yr+o~-_U%54L|25s5M3g&TNyHLu?Lt1za@ePI-61LEl+FFdvwxE#fb9e#G?F$&yx}(Vw+C`4K*31`w4Qqc5YyX<V+V42bd^uQrJWUnOa%ZVZx_OgM{f}a0gp(aS()A=G7E|n6Bb6n>Ck9!hAyq&|(shjQLD_mff!t`9Y0q(i7OW?<11<UvJU|nRt{gPyW4rimG+FKPljpg+*)axtQeZ=ULWu<ycPTZ%Nj{O>1)8*6Ap|81D;Ng!DPfZ+!O-y>5pJA6iRLqj4dmlj(5MUKy8{gp<YOa*r<9@yXbQT^fgKU9>jK$0P)gPn$iYZDF0iaGwNEt^yif)<+P(wY?@eW%Ch#7kn<Mjex-cWub9X?It$Il08V^>o!iTmt(m~j<ObINg3)wLY66kQBGI#4wsVjgL1!IDWe+<<3vqt%D){MZ~I>7tZN3bNYKXjSvQoP+j?fVi~QTp6*IOm>)Yzl*1kGcTW<xqL=1~?oK&FByFwabcxxOA&&1QfvmGNb~kNm#)-Qx2C}Fa_cZhk3w~uz_z<%ap4<C@!wWpM>-MOfj;n&6rT>X`m%(JP#=e1B}=X1)d9(>^nkJq&VYHc@81I?{F%B5`f4Z&NMLAUoP%17x%B};(o{RPVL%dKVUjZr2}QB86nWmOluG;P%WmQi(Lo7OCz8^6tV{Xf>D#ej~Vq~40O~x@O)RhK)rTb2l`dH)&=6?K(T~5o~tboo`W4EEQR4+a_PX(3xhX&Z-9fSR33+sUMph%B$^*^3)|%u=oZa<k1OFZ=>g9un8t~ttpXx3umblnVp}Ri3^oj=07D7P<G_GIdlJ0^+IzH%i7y0|a|aV-7?YeK;9r>aEk(Wqj>Cc!fb&3}LJD3|C@{^mu^hG&h?pwo{9~ZLpS3SXBcJ*P2nQsB0@*1G73G70@~9;m{0jmlF-Q<VNPMBF&tL@ceB*AX5<;1HH^6Uc7jt&IkARZG_8_167AQy??fKFo!oVz2vz0U;2CJ>KL|GWptmknGqlfTa7rNH|NjN`Hc`SCd3%dqNTEjFap`5TUw-!@Svn@DBFb<IbH#wkKOgnHa$O-}n#(l0NvHY*gJAYl?`4_mn^GzJ@)UMsjA+7>a(TX}y64E0UehtP)``~0OW?;#vm6{S@JK+QCIm*-9ftA4)TH|`oJMetpchOy{L$2UJwoEh2VNZa-tWw~s00L|qh=Bxy2!aQmk8Up-dCUlcG4P%wt|fmK%@4He3*RMx%|I!bi=l>~OQd5x@TrVBP^eN;<v7L_uy07YRB2Cv+wc$&lJvLArrrVVUA~L#5}wwQARj4=Fb3!8TPq1?J`;TFk_~~g`@qb2n^#7mrd<uD5DPGBLb}HNhd}*6yPVyu0VeRJ46<X4PaTexbrgr%0%ZU%V?b1)52)fuF*w5afiPVpA+6ha$>;9|_)XtMcUi!5!BjC}n5E3I3V<Q0kkKx~p!=RRN=eL#2Hn)IMn2%Cj!+7mD&?5tKMChYnc8Jaz`_leE{2K6-?kk$QaTzu*BeOyWSG|&FoQPO7z2YO#-PK<N+1T|=q<F-ayWVZBUZ-9;o=Jxg5glZ&;!xIX+bN18o{hH3o_t(hDjK6U;|v~I?9E4#8bio{W!{ip(psSi_HJm7ny(k@V4exMFU)iyxkxnFe8u$1EI&150ix@&{bH#rZHkHO#53eFJKBY+<_*v3^>5i8ipjk#qoAEdt@G)=0OgYa$D6+Ef=ym16%OnZ&nWG=GPB12k3G+Q>LlL!(n&P)J6^D%;>H8fw=|7b?!hlNripbP8Smfh3jY-0XcNL2G6s-$UQRyBSEdZBW<2OUp@y!*hsE4xBv|)fChzf10jTBbBvNyZ^;VI<Uq{}N`(RG*-kZZRtm%E+nMK!G2m%V<ZJ<X`j5|Y_x8D=FD4T3Lf|t%=(d;VE%z<RpN|FTFt;25!vjsZ;5G=`Y8;p%4|xK5+=Y?O)3DldHh>d#7K_RJZy!I-ptalGMQ7<R=VqqHqs5kpAW<JHv+e*&Wi;w8hnewmq~G%Uv129+8K2C$4{~ARs{7G3z}=8X-@{NeFux<{L=N*Z5VfFNFa(rG=q<$<Ia8gFBfb1wicJE89u&Cy(L8ju8NoKarQxHUjaLTtvkUO%O+YmpPr9nPEok7Ya{8uHET_+!xk9O0x%q9?o&2^ve9>LNC<Q0jeu!lA>$fv$p`H*}AaDQ}I2%z0mV;2xI|<dMh$|@pM#Bz+V#8wF&W-{H>LZUBN0Wc2Oyciml5T080lm8vX%DmsfuI0CF)&Y3fTNSj;U0N&SrCY_{#KB-^W&RgaQ>Y#Np>>{3jmDWOj6&aP<I3dYEZB36^?CNgO3Ns7h9o(N(G{KVX~(VOx}=BVCk({*j~>3x9V>CVe_9m)cN-uZha|%(L%c53>_d#tG3q~I0xYdYvyzC_zH8i{pT40;>k60sP-9HEG2!9Lk{PvyIslxp6OB!wl99ymd}d_pm*b03og(1!LTc&-K|U!MkVkw0V(mp##<No9%eBO$}NHWfxIcq|8l#??~>$$oPadLInzVmfY|6?%#&1$UvAD*2fs{~{-8VWzz;uT`sH^O`(?hIOa@)}m9z^p`vtNBZ}<f~W!F4@+zOyCRUa059MAe@_N_=TafNk!-@*_Bwv{SnDa_jrSR1_kFdobpa=XdU+%VUATro>PaKPjl&Oy{ZZ2k*mhZVE')))


LOG_TRIGGER = 65536


LOG_COLLECTED_BOUND = 163840


PIPE_BOUND = 65536


def artifact_budget():
    terms = {"solutions_and_incremental_solutions": 2 * 156 * 8192,
             "complete_audit_traces": 2496 * 8192,
             "audit_npz_raw_arrays": 2496 * 76 * 8,
             "audit_npz_headers_and_deflate_expansion": 13 * 3072,
             "incremental_image_stream": 2496 * 64 * 8,
             "other_json_sources_provenance_and_exceptions": 2097152,
             "complete_child_logs": 2 * LOG_COLLECTED_BOUND,
             "outer_stored_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["profile_artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["profile_artifact_limit_bytes"]:
        raise ValueError("Complete-artifact bound exceeds the resource profile")
    return terms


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
        for name, old_name in (("train.npz", "old_bundle/data/train.npz"),
                               ("numpy_model.py", "source/numpy_model.py")):
            write_member(work, name, checked(archive.read(old_name), CONFIG["input_manifest"][name]))
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)


def qualify_coefficient_domain(work):
    """Only a resource-bound precondition; never change coefficients or retry a model."""
    import numpy as np
    protocol = json.loads((work / "src/PROTOCOL.json").read_text())
    with np.load(work / "train.npz", allow_pickle=False) as train:
        ids = train["id"]
    for item in protocol["candidates"]:
        path = work / ("collections/r3_seed" + str(item["seed"])) / "result" / (item["model"] + "_training_law.npz")
        with np.load(path, allow_pickle=False) as law:
            moment, cost = law["moment"], law["macs"]
            if (not np.array_equal(law["id"], ids) or moment.shape != (1078,) or cost.shape != (1078,)
                    or moment.dtype != np.float64 or cost.dtype != np.float64
                    or not np.isfinite(moment).all() or not np.isfinite(cost).all()
                    or not ((moment >= 0.1) & (moment <= 1.3)).all()
                    or not ((cost >= 5990) & (cost <= 14222)).all()):
                raise ValueError("Frozen-law coefficient range/layout violates declared artifact-size domain")
    return {"law_files": 9, "rows_per_law": 1078, "moment_range_checked": [0.1, 1.3],
            "expected_mac_range_checked": [5990, 14222], "coefficient_values_changed": False}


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
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-finite-portfolio"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return checked(response.read(contract["bytes"] + 1), contract)


def write_member(work, name, blob):
    path = work / safe_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(blob)


def checkpoint(work, state, started):
    artifact, pending = Path("portfolio_artifacts.zip"), Path("portfolio_artifacts.pending.zip")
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
    receipt = Path("portfolio_receipt.pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    receipt.write_text(payload)
    receipt.replace("portfolio_receipt.json")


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


def fraction(value):
    result = Fraction(int(value["numerator"]), int(value["denominator"]))
    if not math.isfinite(value["float"]) or float(result) != value["float"]:
        raise ValueError("Invalid exact-rational output pack")
    return result


def verify_output(work):
    """Independent archive, exact-linear-residual and execution-alignment checks."""
    import numpy as np
    result = work / "result"
    manifest = json.loads((result / "FILE_MANIFEST.json").read_text())
    files = {path.name for path in result.iterdir() if path.is_file() and path.name != "FILE_MANIFEST.json"}
    if set(manifest) != files or "FAILED_RUN.json" in files:
        raise ValueError("Scientific result manifest is incomplete or contains failure")
    for name, expected in manifest.items():
        checked((result / safe_name(name)).read_bytes(), expected)
    protocol = json.loads((work / "src/PROTOCOL.json").read_text())
    summary = json.loads((result / "STUDY_SUMMARY.json").read_text())
    sources = {name: CONFIG["input_manifest"]["src/" + name]["sha256"]
               for name in ("portfolio_method.py", "run_training_portfolio.py", "PROTOCOL.json")}
    bindings = {str(work / name): entry["sha256"] for name, entry in CONFIG["input_manifest"].items()
                if not name.startswith("src/")}
    if (summary["source_sha256"] != sources or summary["frozen_input_sha256"] != bindings
            or [summary[key] for key in ("candidate_count", "pool_count", "budget_count", "completed_solutions")] != [9, 4, 39, 156]
            or any(summary[key] is not False for key in
                   ("new_evaluation_data_read", "candidate_weights_changed", "frozen_21_family_changed"))
            or summary["all_finite_coefficient_primal_dual_gaps_zero"] is not True
            or summary["resident_pool"]["raw_parameter_bytes"] != 1311840
            or summary["resident_pool"]["all_candidates_preloaded_before_dispatch"] is not True):
        raise ValueError("Scientific output source/population/scope differs from the fixed design")
    coefficient_doc = json.loads((result / "COEFFICIENTS.json").read_text())
    coefficients = coefficient_doc["coefficients"]
    candidate_names = [entry["id"] for entry in protocol["candidates"]]
    if set(coefficients) != set(candidate_names):
        raise ValueError("All nine archived candidates must be retained")
    for item in protocol["candidates"]:
        path = work / ("collections/r3_seed" + str(item["seed"])) / "result" / (item["model"] + "_training_law.npz")
        with np.load(path, allow_pickle=False) as law:
            for output_key, input_key in (("moment", "moment"), ("expected_compute", "macs")):
                independently_aggregated = sum((Fraction.from_float(float(x)) for x in law[input_key]), Fraction(0)) / 1078
                if fraction(coefficients[item["id"]][output_key]) != independently_aggregated:
                    raise ValueError("Coefficient differs from the exact stored-row mean")
    plans = json.loads((result / "SOLUTIONS.json").read_text())
    progress = [json.loads(line) for line in (result / "solutions.progress.jsonl").read_text().splitlines()]
    if plans != progress or len(plans) != 156:
        raise ValueError("All156 ordered solutions must agree with the incremental journal")
    feasible, expected_audits = [], []
    for index, plan in enumerate(plans):
        group, budget_index = divmod(index, 39)
        pool, budget = protocol["pools"][group], Fraction(protocol["budget_grid"][budget_index])
        if (plan["pool_index"] != group or plan["budget_index"] != budget_index or plan["pool"] != pool["name"]
                or fraction(plan["budget"]) != budget or len(json.dumps(plan, indent=2, sort_keys=True).encode()) + 256 > 8192):
            raise ValueError("Solution grid identity/order/registered size changed")
        costs = {name: fraction(coefficients[name]["expected_compute"]) for name in pool["candidate_ids"]}
        moments = {name: fraction(coefficients[name]["moment"]) for name in pool["candidate_ids"]}
        if plan["status"] == "infeasible":
            if budget >= min(costs.values()) or plan["weights"] or plan["support_size"] != 0:
                raise ValueError("Incorrectly discarded a feasible budget")
            continue
        if plan["status"] != "optimal" or budget < min(costs.values()):
            raise ValueError("Invalid finite-budget solution status")
        weights = {item["name"]: fraction(item["weight"]) for item in plan["weights"]}
        if (len(weights) != plan["support_size"] or not 1 <= len(weights) <= 2 or not set(weights) <= set(costs)
                or min(weights.values()) <= 0 or sum(weights.values(), Fraction(0)) != 1):
            raise ValueError("Invalid whole-policy portfolio weights")
        value = sum((weights[k] * moments[k] for k in weights), Fraction(0))
        cost = sum((weights[k] * costs[k] for k in weights), Fraction(0))
        multiplier = fraction(plan["dual_multiplier"])
        intercept = min(moments[k] + multiplier * costs[k] for k in costs)
        proof = plan["optimality_proof"]
        if (value != fraction(plan["objective_moment"]) or cost != fraction(plan["expected_compute"])
                or cost > budget or multiplier < 0 or value != intercept - multiplier * budget
                or multiplier * (cost - budget) != 0 or fraction(proof["primal_dual_gap"]) != 0
                or fraction(proof["complementarity_residual"]) != 0
                or set(proof["reduced_costs"]) != set(costs)
                or any(fraction(proof["reduced_costs"][k]) != moments[k] + multiplier * costs[k] - intercept for k in costs)
                or any(fraction(proof["reduced_costs"][k]) != 0 for k in weights)
                or abs(plan["root_ce"] + math.log(float(value)) / 2) > 2e-12
                or plan["CE_gain_vs_budget_feasible_pure"] < -2e-12
                or plan["CE_change_vs_best_unconstrained_pure"] > 2e-12):
            raise ValueError("Independent exact primal/dual residual or comparison failed")
        feasible.append(plan)
        expected_audits.extend((group, budget_index, row, weights) for row in range(16))
    if (summary["infeasible_solutions"] != 156 - len(feasible)
            or summary["two_policy_solutions"] != sum(p["support_size"] == 2 for p in feasible)
            or summary["nonbinding_solutions"] != sum(not p["budget_is_active"] for p in feasible)):
        raise ValueError("Summary omitted infeasible/two-policy/nonbinding outcomes")
    lines = (result / "AUDIT_TRACES.jsonl").read_bytes().splitlines()
    traces = [json.loads(line) for line in lines]
    count = len(expected_audits)
    if len(traces) != count or any(len(line) + 1 > 8192 for line in lines):
        raise ValueError("Actual trace coverage or resource bound changed")
    keys = {"input_id", "pool_index", "budget_index", "candidate_index", "token", "macs", "quality", "net", "moment",
            "selector_bits", "selector_rejections", "model_choice_calls", "image"}
    with np.load(result / "AUDIT_OUTPUTS.npz", allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    if (set(arrays) != keys or arrays["image"].shape != (count, 64)
            or any(arrays[key].shape != (count,) for key in keys - {"image"})
            or any(not np.isfinite(value).all() for value in arrays.values())
            or np.ascontiguousarray(arrays["image"], dtype="<f8").tobytes() != (result / "AUDIT_IMAGES.f64le").read_bytes()):
        raise ValueError("Full sampled-image archive differs from the incremental stream")
    with np.load(work / "train.npz", allow_pickle=False) as train:
        ids, target, labels = train["id"], train["target"], train["label"]
    route_costs = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    for j, (trace, expected) in enumerate(zip(traces, expected_audits)):
        group, budget_index, row, weights = expected
        selection = trace["selection"]
        selected = selection["selected_policy"]
        if (trace["audit_index"] != j or trace["pool_index"] != group or trace["budget_index"] != budget_index
                or trace["input_id"] != int(ids[row]) or selected not in weights
                or fraction(trace["selected_policy_weight"]) != weights[selected]
                or selection["whole_policy_selected_before_generation"] is not True
                or selection["candidate_forward_calls"] != 1 or selection["selector_dense_linear_macs"] != 0
                or trace["targets_used_only_for_offline_score_after_rollout"] is not True
                or trace["macs"] != route_costs[trace["route"]]):
            raise ValueError("Fixed-input exactly-one-policy dispatch audit is incomplete")
        mapping = {"input_id": int(ids[row]), "pool_index": group, "budget_index": budget_index,
                   "candidate_index": candidate_names.index(selected), "token": trace["token"], "macs": trace["macs"],
                   "quality": trace["quality"], "net": trace["net"], "moment": trace["moment"],
                   "selector_bits": selection["selector_random_bit_requests"],
                   "selector_rejections": selection["selector_integer_rejections"], "model_choice_calls": trace["model_choice_calls"]}
        if any(arrays[key][j] != value for key, value in mapping.items()):
            raise ValueError("Audit arrays disagree with their row trace")
        image = arrays["image"][j]
        header = json.dumps({"shape": [64], "dtype": image.dtype.str}, sort_keys=True).encode()
        if digest(header + b"\0" + np.ascontiguousarray(image).tobytes()) != trace["image_identity"]:
            raise ValueError("Actual image identity differs from its trace")
        truth = target[row].astype(np.float64)
        importance = 1 + 3 * truth
        importance /= importance.sum()
        quality = float((trace["token"] == int(labels[row])) * (1 - np.sum(importance * (image - truth) ** 2)))
        if (abs(quality - trace["quality"]) > 2e-12
                or abs(trace["net"] - (quality - 5e-6 * trace["macs"])) > 2e-12
                or abs(trace["moment"] - math.exp(-2 * trace["net"])) > 2e-12):
            raise ValueError("Offline target-dependent score differs from the retained actual output")
    if summary["execution_audit"]["rows"] != count or summary["selector_and_dispatch_work"]["audit_rows"] != count:
        raise ValueError("Completed audit count differs from the full trace coverage")
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)
    return summary


def main():
    started = time.monotonic()
    work = Path("portfolio_work").resolve()
    work.mkdir(exist_ok=False)
    (work / "evidence").mkdir()
    state = {"schema": "hepta.ndu.finite-portfolio.worker.v1", "status": "started", "exit_code": 1,
             "scientific_execution_started": False, "new_evaluation_data_read": False,
             "r5_source_commit_declared": CONFIG["r5_source_commit_declared"],
             "builder_sha256": CONFIG["builder_sha256"],
             "scientific_qualification_sha256": CONFIG["scientific_qualification_sha256"],
             "worker_qualification_sha256": CONFIG["worker_qualification_sha256"],
             "complete_artifact_budget": artifact_budget()}
    phase = "materialize_and_verify_all_frozen_inputs"
    try:
        (work / "evidence/INPUT_MANIFEST.json").write_text(json.dumps(CONFIG["input_manifest"], indent=2, sort_keys=True) + "\n")
        materialize(work)
        phase = "qualify_coefficient_resource_domain"
        state["coefficient_domain_check"] = qualify_coefficient_domain(work)
        phase = "run_original_training_fixed_portfolio_study"
        command = [sys.executable, str(work / "src/run_training_portfolio.py"),
                   "--collections", str(work / "collections"), "--train", str(work / "train.npz"),
                   "--numpy-model", str(work / "numpy_model.py"), "--output", str(work / "result")]
        state["scientific_execution_started"] = True
        child = run_child(command, work / "logs/child", max(0.01, 540 - (time.monotonic() - started)))
        state["child_run"] = child
        state["scientific_exit_code"] = child["exit_code"]
        if child["exit_code"] != 0 or (work / "result/FAILED_RUN.json").exists():
            raise RuntimeError("Scientific portfolio study did not complete successfully")
        phase = "verify_full_output_and_immutable_inputs"
        summary = verify_output(work)
        state.update(status="complete", exit_code=0, completed_solutions=summary["completed_solutions"],
                     infeasible_solutions=summary["infeasible_solutions"],
                     two_policy_solutions=summary["two_policy_solutions"],
                     audit_rows=summary["execution_audit"]["rows"],
                     study_summary_sha256=digest((work / "result/STUDY_SUMMARY.json").read_bytes()))
    except BaseException as error:
        state.update(status="failed", exit_code=1, failed_phase=phase, error_type=type(error).__name__,
                     error=str(error), partial_files_retained=True)
        (work / "evidence/FAILED_RUN.json").write_text(json.dumps({"phase": phase, "type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "partial_files_retained": True,
            "new_evaluation_data_read": False}, indent=2) + "\n")
    checkpoint(work, state, started)
    print(json.dumps({"status": state["status"], "artifact": state["artifact"]}), flush=True)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())


