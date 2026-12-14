
/workspace/scratch/0a09960735c7/hia-performance-investigation/run-02/baseline-probe.so:     file format elf64-x86-64


Disassembly of section .text:

0000000000001000 <word>:
    1000:	push   rbp
    1001:	mov    rbp,rsp
    1004:	sub    rsp,0x3e0
    100b:	mov    rax,QWORD PTR [rsp]
    100f:	mov    QWORD PTR [rbp-0x8],rsi
    1016:	mov    rax,QWORD PTR [rdi+0x0]
    101d:	mov    QWORD PTR [rbp-0x20],rax
    1024:	mov    rax,QWORD PTR [rdi+0x8]
    102b:	mov    QWORD PTR [rbp-0x18],rax
    1032:	mov    rax,QWORD PTR [rdi+0x10]
    1039:	mov    QWORD PTR [rbp-0x30],rax
    1040:	movabs rax,0x0
    104a:	mov    QWORD PTR [rbp-0x40],rax
    1051:	movabs rax,0x0
    105b:	mov    QWORD PTR [rbp-0x50],rax
    1062:	mov    rax,QWORD PTR [rbp-0x20]
    1069:	mov    QWORD PTR [rbp-0x3e0],rax
    1070:	mov    rax,QWORD PTR [rbp-0x18]
    1077:	mov    QWORD PTR [rbp-0x3d8],rax
    107e:	mov    rax,QWORD PTR [rbp-0x30]
    1085:	mov    QWORD PTR [rbp-0x3d0],rax
    108c:	mov    rax,QWORD PTR [rbp-0x40]
    1093:	mov    QWORD PTR [rbp-0x3c0],rax
    109a:	mov    rax,QWORD PTR [rbp-0x50]
    10a1:	mov    QWORD PTR [rbp-0x3b0],rax
    10a8:	mov    rax,QWORD PTR [rbp-0x3e0]
    10af:	mov    QWORD PTR [rbp-0x60],rax
    10b6:	mov    rax,QWORD PTR [rbp-0x3d8]
    10bd:	mov    QWORD PTR [rbp-0x58],rax
    10c4:	mov    rax,QWORD PTR [rbp-0x3d0]
    10cb:	mov    QWORD PTR [rbp-0x70],rax
    10d2:	mov    rax,QWORD PTR [rbp-0x3c0]
    10d9:	mov    QWORD PTR [rbp-0x80],rax
    10e0:	mov    rax,QWORD PTR [rbp-0x3b0]
    10e7:	mov    QWORD PTR [rbp-0x90],rax
    10ee:	jmp    10f3 <word+0xf3>
    10f3:	movabs rax,0x8
    10fd:	mov    QWORD PTR [rbp-0xa0],rax
    1104:	mov    rax,QWORD PTR [rbp-0x80]
    110b:	mov    rcx,QWORD PTR [rbp-0xa0]
    1112:	cmp    rax,rcx
    1115:	setb   al
    1118:	movzx  eax,al
    111b:	mov    QWORD PTR [rbp-0xb0],rax
    1122:	mov    rax,QWORD PTR [rbp-0xb0]
    1129:	test   rax,rax
    112c:	je     11c3 <word+0x1c3>
    1132:	mov    rax,QWORD PTR [rbp-0x60]
    1139:	mov    QWORD PTR [rbp-0x3e0],rax
    1140:	mov    rax,QWORD PTR [rbp-0x58]
    1147:	mov    QWORD PTR [rbp-0x3d8],rax
    114e:	mov    rax,QWORD PTR [rbp-0x70]
    1155:	mov    QWORD PTR [rbp-0x3d0],rax
    115c:	mov    rax,QWORD PTR [rbp-0x80]
    1163:	mov    QWORD PTR [rbp-0x3c0],rax
    116a:	mov    rax,QWORD PTR [rbp-0x90]
    1171:	mov    QWORD PTR [rbp-0x3b0],rax
    1178:	mov    rax,QWORD PTR [rbp-0x3e0]
    117f:	mov    QWORD PTR [rbp-0xc0],rax
    1186:	mov    rax,QWORD PTR [rbp-0x3d8]
    118d:	mov    QWORD PTR [rbp-0xb8],rax
    1194:	mov    rax,QWORD PTR [rbp-0x3d0]
    119b:	mov    QWORD PTR [rbp-0xd0],rax
    11a2:	mov    rax,QWORD PTR [rbp-0x3c0]
    11a9:	mov    QWORD PTR [rbp-0xe0],rax
    11b0:	mov    rax,QWORD PTR [rbp-0x3b0]
    11b7:	mov    QWORD PTR [rbp-0xf0],rax
    11be:	jmp    11e4 <word+0x1e4>
    11c3:	mov    rax,QWORD PTR [rbp-0x90]
    11ca:	mov    QWORD PTR [rbp-0x3e0],rax
    11d1:	mov    rax,QWORD PTR [rbp-0x3e0]
    11d8:	mov    QWORD PTR [rbp-0x1a0],rax
    11df:	jmp    1368 <word+0x368>
    11e4:	mov    rax,QWORD PTR [rbp-0xd0]
    11eb:	mov    rcx,QWORD PTR [rbp-0xe0]
    11f2:	add    rax,rcx
    11f5:	jae    11f9 <word+0x1f9>
    11f7:	ud2
    11f9:	mov    QWORD PTR [rbp-0x100],rax
    1200:	mov    rax,QWORD PTR [rbp-0x100]
    1207:	mov    QWORD PTR [rbp-0x110],rax
    120e:	mov    rcx,QWORD PTR [rbp-0x110]
    1215:	mov    rdx,QWORD PTR [rbp-0xb8]
    121c:	cmp    rcx,rdx
    121f:	jb     1223 <word+0x223>
    1221:	ud2
    1223:	mov    rax,QWORD PTR [rbp-0xc0]
    122a:	add    rax,rcx
    122d:	movzx  eax,BYTE PTR [rax]
    1230:	mov    QWORD PTR [rbp-0x120],rax
    1237:	mov    rax,QWORD PTR [rbp-0x120]
    123e:	mov    QWORD PTR [rbp-0x130],rax
    1245:	movabs rax,0x8
    124f:	mov    QWORD PTR [rbp-0x140],rax
    1256:	mov    rax,QWORD PTR [rbp-0xe0]
    125d:	mov    rcx,QWORD PTR [rbp-0x140]
    1264:	mul    rcx
    1267:	jae    126b <word+0x26b>
    1269:	ud2
    126b:	mov    QWORD PTR [rbp-0x150],rax
    1272:	mov    rax,QWORD PTR [rbp-0x130]
    1279:	mov    rcx,QWORD PTR [rbp-0x150]
    1280:	cmp    rcx,0x40
    1284:	jb     1288 <word+0x288>
    1286:	ud2
    1288:	shl    rax,cl
    128b:	mov    QWORD PTR [rbp-0x160],rax
    1292:	mov    rax,QWORD PTR [rbp-0xf0]
    1299:	mov    rcx,QWORD PTR [rbp-0x160]
    12a0:	or     rax,rcx
    12a3:	mov    QWORD PTR [rbp-0x170],rax
    12aa:	movabs rax,0x1
    12b4:	mov    QWORD PTR [rbp-0x180],rax
    12bb:	mov    rax,QWORD PTR [rbp-0xe0]
    12c2:	mov    rcx,QWORD PTR [rbp-0x180]
    12c9:	add    rax,rcx
    12cc:	jae    12d0 <word+0x2d0>
    12ce:	ud2
    12d0:	mov    QWORD PTR [rbp-0x190],rax
    12d7:	mov    rax,QWORD PTR [rbp-0xc0]
    12de:	mov    QWORD PTR [rbp-0x3e0],rax
    12e5:	mov    rax,QWORD PTR [rbp-0xb8]
    12ec:	mov    QWORD PTR [rbp-0x3d8],rax
    12f3:	mov    rax,QWORD PTR [rbp-0xd0]
    12fa:	mov    QWORD PTR [rbp-0x3d0],rax
    1301:	mov    rax,QWORD PTR [rbp-0x190]
    1308:	mov    QWORD PTR [rbp-0x3c0],rax
    130f:	mov    rax,QWORD PTR [rbp-0x170]
    1316:	mov    QWORD PTR [rbp-0x3b0],rax
    131d:	mov    rax,QWORD PTR [rbp-0x3e0]
    1324:	mov    QWORD PTR [rbp-0x60],rax
    132b:	mov    rax,QWORD PTR [rbp-0x3d8]
    1332:	mov    QWORD PTR [rbp-0x58],rax
    1339:	mov    rax,QWORD PTR [rbp-0x3d0]
    1340:	mov    QWORD PTR [rbp-0x70],rax
    1347:	mov    rax,QWORD PTR [rbp-0x3c0]
    134e:	mov    QWORD PTR [rbp-0x80],rax
    1355:	mov    rax,QWORD PTR [rbp-0x3b0]
    135c:	mov    QWORD PTR [rbp-0x90],rax
    1363:	jmp    10f3 <word+0xf3>
    1368:	mov    rax,QWORD PTR [rbp-0x1a0]
    136f:	mov    rdx,QWORD PTR [rbp-0x8]
    1376:	mov    QWORD PTR [rdx+0x0],rax
    137d:	leave
    137e:	ret
