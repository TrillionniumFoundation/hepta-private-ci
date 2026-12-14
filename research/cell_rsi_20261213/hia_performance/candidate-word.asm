
/workspace/scratch/0a09960735c7/hia-performance-investigation/run-02/candidate-probe.so:     file format elf64-x86-64


Disassembly of section .text:

0000000000001000 <word>:
    1000:	push   rbp
    1001:	mov    rbp,rsp
    1004:	sub    rsp,0x680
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
    1062:	mov    rax,QWORD PTR [rbp-0x30]
    1069:	mov    rcx,QWORD PTR [rbp-0x50]
    1070:	add    rax,rcx
    1073:	jae    1077 <word+0x77>
    1075:	ud2
    1077:	mov    QWORD PTR [rbp-0x60],rax
    107e:	mov    rax,QWORD PTR [rbp-0x60]
    1085:	mov    QWORD PTR [rbp-0x70],rax
    108c:	mov    rcx,QWORD PTR [rbp-0x70]
    1093:	mov    rdx,QWORD PTR [rbp-0x18]
    109a:	cmp    rcx,rdx
    109d:	jb     10a1 <word+0xa1>
    109f:	ud2
    10a1:	mov    rax,QWORD PTR [rbp-0x20]
    10a8:	add    rax,rcx
    10ab:	movzx  eax,BYTE PTR [rax]
    10ae:	mov    QWORD PTR [rbp-0x80],rax
    10b5:	mov    rax,QWORD PTR [rbp-0x80]
    10bc:	mov    QWORD PTR [rbp-0x90],rax
    10c3:	movabs rax,0x0
    10cd:	mov    QWORD PTR [rbp-0xa0],rax
    10d4:	mov    rax,QWORD PTR [rbp-0x90]
    10db:	mov    rcx,QWORD PTR [rbp-0xa0]
    10e2:	cmp    rcx,0x40
    10e6:	jb     10ea <word+0xea>
    10e8:	ud2
    10ea:	shl    rax,cl
    10ed:	mov    QWORD PTR [rbp-0xb0],rax
    10f4:	mov    rax,QWORD PTR [rbp-0x40]
    10fb:	mov    rcx,QWORD PTR [rbp-0xb0]
    1102:	or     rax,rcx
    1105:	mov    QWORD PTR [rbp-0xc0],rax
    110c:	movabs rax,0x1
    1116:	mov    QWORD PTR [rbp-0xd0],rax
    111d:	mov    rax,QWORD PTR [rbp-0x30]
    1124:	mov    rcx,QWORD PTR [rbp-0xd0]
    112b:	add    rax,rcx
    112e:	jae    1132 <word+0x132>
    1130:	ud2
    1132:	mov    QWORD PTR [rbp-0xe0],rax
    1139:	mov    rax,QWORD PTR [rbp-0xe0]
    1140:	mov    QWORD PTR [rbp-0xf0],rax
    1147:	mov    rcx,QWORD PTR [rbp-0xf0]
    114e:	mov    rdx,QWORD PTR [rbp-0x18]
    1155:	cmp    rcx,rdx
    1158:	jb     115c <word+0x15c>
    115a:	ud2
    115c:	mov    rax,QWORD PTR [rbp-0x20]
    1163:	add    rax,rcx
    1166:	movzx  eax,BYTE PTR [rax]
    1169:	mov    QWORD PTR [rbp-0x100],rax
    1170:	mov    rax,QWORD PTR [rbp-0x100]
    1177:	mov    QWORD PTR [rbp-0x110],rax
    117e:	movabs rax,0x8
    1188:	mov    QWORD PTR [rbp-0x120],rax
    118f:	mov    rax,QWORD PTR [rbp-0x110]
    1196:	mov    rcx,QWORD PTR [rbp-0x120]
    119d:	cmp    rcx,0x40
    11a1:	jb     11a5 <word+0x1a5>
    11a3:	ud2
    11a5:	shl    rax,cl
    11a8:	mov    QWORD PTR [rbp-0x130],rax
    11af:	mov    rax,QWORD PTR [rbp-0xc0]
    11b6:	mov    rcx,QWORD PTR [rbp-0x130]
    11bd:	or     rax,rcx
    11c0:	mov    QWORD PTR [rbp-0x140],rax
    11c7:	movabs rax,0x2
    11d1:	mov    QWORD PTR [rbp-0x150],rax
    11d8:	mov    rax,QWORD PTR [rbp-0x30]
    11df:	mov    rcx,QWORD PTR [rbp-0x150]
    11e6:	add    rax,rcx
    11e9:	jae    11ed <word+0x1ed>
    11eb:	ud2
    11ed:	mov    QWORD PTR [rbp-0x160],rax
    11f4:	mov    rax,QWORD PTR [rbp-0x160]
    11fb:	mov    QWORD PTR [rbp-0x170],rax
    1202:	mov    rcx,QWORD PTR [rbp-0x170]
    1209:	mov    rdx,QWORD PTR [rbp-0x18]
    1210:	cmp    rcx,rdx
    1213:	jb     1217 <word+0x217>
    1215:	ud2
    1217:	mov    rax,QWORD PTR [rbp-0x20]
    121e:	add    rax,rcx
    1221:	movzx  eax,BYTE PTR [rax]
    1224:	mov    QWORD PTR [rbp-0x180],rax
    122b:	mov    rax,QWORD PTR [rbp-0x180]
    1232:	mov    QWORD PTR [rbp-0x190],rax
    1239:	movabs rax,0x10
    1243:	mov    QWORD PTR [rbp-0x1a0],rax
    124a:	mov    rax,QWORD PTR [rbp-0x190]
    1251:	mov    rcx,QWORD PTR [rbp-0x1a0]
    1258:	cmp    rcx,0x40
    125c:	jb     1260 <word+0x260>
    125e:	ud2
    1260:	shl    rax,cl
    1263:	mov    QWORD PTR [rbp-0x1b0],rax
    126a:	mov    rax,QWORD PTR [rbp-0x140]
    1271:	mov    rcx,QWORD PTR [rbp-0x1b0]
    1278:	or     rax,rcx
    127b:	mov    QWORD PTR [rbp-0x1c0],rax
    1282:	movabs rax,0x3
    128c:	mov    QWORD PTR [rbp-0x1d0],rax
    1293:	mov    rax,QWORD PTR [rbp-0x30]
    129a:	mov    rcx,QWORD PTR [rbp-0x1d0]
    12a1:	add    rax,rcx
    12a4:	jae    12a8 <word+0x2a8>
    12a6:	ud2
    12a8:	mov    QWORD PTR [rbp-0x1e0],rax
    12af:	mov    rax,QWORD PTR [rbp-0x1e0]
    12b6:	mov    QWORD PTR [rbp-0x1f0],rax
    12bd:	mov    rcx,QWORD PTR [rbp-0x1f0]
    12c4:	mov    rdx,QWORD PTR [rbp-0x18]
    12cb:	cmp    rcx,rdx
    12ce:	jb     12d2 <word+0x2d2>
    12d0:	ud2
    12d2:	mov    rax,QWORD PTR [rbp-0x20]
    12d9:	add    rax,rcx
    12dc:	movzx  eax,BYTE PTR [rax]
    12df:	mov    QWORD PTR [rbp-0x200],rax
    12e6:	mov    rax,QWORD PTR [rbp-0x200]
    12ed:	mov    QWORD PTR [rbp-0x210],rax
    12f4:	movabs rax,0x18
    12fe:	mov    QWORD PTR [rbp-0x220],rax
    1305:	mov    rax,QWORD PTR [rbp-0x210]
    130c:	mov    rcx,QWORD PTR [rbp-0x220]
    1313:	cmp    rcx,0x40
    1317:	jb     131b <word+0x31b>
    1319:	ud2
    131b:	shl    rax,cl
    131e:	mov    QWORD PTR [rbp-0x230],rax
    1325:	mov    rax,QWORD PTR [rbp-0x1c0]
    132c:	mov    rcx,QWORD PTR [rbp-0x230]
    1333:	or     rax,rcx
    1336:	mov    QWORD PTR [rbp-0x240],rax
    133d:	movabs rax,0x4
    1347:	mov    QWORD PTR [rbp-0x250],rax
    134e:	mov    rax,QWORD PTR [rbp-0x30]
    1355:	mov    rcx,QWORD PTR [rbp-0x250]
    135c:	add    rax,rcx
    135f:	jae    1363 <word+0x363>
    1361:	ud2
    1363:	mov    QWORD PTR [rbp-0x260],rax
    136a:	mov    rax,QWORD PTR [rbp-0x260]
    1371:	mov    QWORD PTR [rbp-0x270],rax
    1378:	mov    rcx,QWORD PTR [rbp-0x270]
    137f:	mov    rdx,QWORD PTR [rbp-0x18]
    1386:	cmp    rcx,rdx
    1389:	jb     138d <word+0x38d>
    138b:	ud2
    138d:	mov    rax,QWORD PTR [rbp-0x20]
    1394:	add    rax,rcx
    1397:	movzx  eax,BYTE PTR [rax]
    139a:	mov    QWORD PTR [rbp-0x280],rax
    13a1:	mov    rax,QWORD PTR [rbp-0x280]
    13a8:	mov    QWORD PTR [rbp-0x290],rax
    13af:	movabs rax,0x20
    13b9:	mov    QWORD PTR [rbp-0x2a0],rax
    13c0:	mov    rax,QWORD PTR [rbp-0x290]
    13c7:	mov    rcx,QWORD PTR [rbp-0x2a0]
    13ce:	cmp    rcx,0x40
    13d2:	jb     13d6 <word+0x3d6>
    13d4:	ud2
    13d6:	shl    rax,cl
    13d9:	mov    QWORD PTR [rbp-0x2b0],rax
    13e0:	mov    rax,QWORD PTR [rbp-0x240]
    13e7:	mov    rcx,QWORD PTR [rbp-0x2b0]
    13ee:	or     rax,rcx
    13f1:	mov    QWORD PTR [rbp-0x2c0],rax
    13f8:	movabs rax,0x5
    1402:	mov    QWORD PTR [rbp-0x2d0],rax
    1409:	mov    rax,QWORD PTR [rbp-0x30]
    1410:	mov    rcx,QWORD PTR [rbp-0x2d0]
    1417:	add    rax,rcx
    141a:	jae    141e <word+0x41e>
    141c:	ud2
    141e:	mov    QWORD PTR [rbp-0x2e0],rax
    1425:	mov    rax,QWORD PTR [rbp-0x2e0]
    142c:	mov    QWORD PTR [rbp-0x2f0],rax
    1433:	mov    rcx,QWORD PTR [rbp-0x2f0]
    143a:	mov    rdx,QWORD PTR [rbp-0x18]
    1441:	cmp    rcx,rdx
    1444:	jb     1448 <word+0x448>
    1446:	ud2
    1448:	mov    rax,QWORD PTR [rbp-0x20]
    144f:	add    rax,rcx
    1452:	movzx  eax,BYTE PTR [rax]
    1455:	mov    QWORD PTR [rbp-0x300],rax
    145c:	mov    rax,QWORD PTR [rbp-0x300]
    1463:	mov    QWORD PTR [rbp-0x310],rax
    146a:	movabs rax,0x28
    1474:	mov    QWORD PTR [rbp-0x320],rax
    147b:	mov    rax,QWORD PTR [rbp-0x310]
    1482:	mov    rcx,QWORD PTR [rbp-0x320]
    1489:	cmp    rcx,0x40
    148d:	jb     1491 <word+0x491>
    148f:	ud2
    1491:	shl    rax,cl
    1494:	mov    QWORD PTR [rbp-0x330],rax
    149b:	mov    rax,QWORD PTR [rbp-0x2c0]
    14a2:	mov    rcx,QWORD PTR [rbp-0x330]
    14a9:	or     rax,rcx
    14ac:	mov    QWORD PTR [rbp-0x340],rax
    14b3:	movabs rax,0x6
    14bd:	mov    QWORD PTR [rbp-0x350],rax
    14c4:	mov    rax,QWORD PTR [rbp-0x30]
    14cb:	mov    rcx,QWORD PTR [rbp-0x350]
    14d2:	add    rax,rcx
    14d5:	jae    14d9 <word+0x4d9>
    14d7:	ud2
    14d9:	mov    QWORD PTR [rbp-0x360],rax
    14e0:	mov    rax,QWORD PTR [rbp-0x360]
    14e7:	mov    QWORD PTR [rbp-0x370],rax
    14ee:	mov    rcx,QWORD PTR [rbp-0x370]
    14f5:	mov    rdx,QWORD PTR [rbp-0x18]
    14fc:	cmp    rcx,rdx
    14ff:	jb     1503 <word+0x503>
    1501:	ud2
    1503:	mov    rax,QWORD PTR [rbp-0x20]
    150a:	add    rax,rcx
    150d:	movzx  eax,BYTE PTR [rax]
    1510:	mov    QWORD PTR [rbp-0x380],rax
    1517:	mov    rax,QWORD PTR [rbp-0x380]
    151e:	mov    QWORD PTR [rbp-0x390],rax
    1525:	movabs rax,0x30
    152f:	mov    QWORD PTR [rbp-0x3a0],rax
    1536:	mov    rax,QWORD PTR [rbp-0x390]
    153d:	mov    rcx,QWORD PTR [rbp-0x3a0]
    1544:	cmp    rcx,0x40
    1548:	jb     154c <word+0x54c>
    154a:	ud2
    154c:	shl    rax,cl
    154f:	mov    QWORD PTR [rbp-0x3b0],rax
    1556:	mov    rax,QWORD PTR [rbp-0x340]
    155d:	mov    rcx,QWORD PTR [rbp-0x3b0]
    1564:	or     rax,rcx
    1567:	mov    QWORD PTR [rbp-0x3c0],rax
    156e:	movabs rax,0x7
    1578:	mov    QWORD PTR [rbp-0x3d0],rax
    157f:	mov    rax,QWORD PTR [rbp-0x30]
    1586:	mov    rcx,QWORD PTR [rbp-0x3d0]
    158d:	add    rax,rcx
    1590:	jae    1594 <word+0x594>
    1592:	ud2
    1594:	mov    QWORD PTR [rbp-0x3e0],rax
    159b:	mov    rax,QWORD PTR [rbp-0x3e0]
    15a2:	mov    QWORD PTR [rbp-0x3f0],rax
    15a9:	mov    rcx,QWORD PTR [rbp-0x3f0]
    15b0:	mov    rdx,QWORD PTR [rbp-0x18]
    15b7:	cmp    rcx,rdx
    15ba:	jb     15be <word+0x5be>
    15bc:	ud2
    15be:	mov    rax,QWORD PTR [rbp-0x20]
    15c5:	add    rax,rcx
    15c8:	movzx  eax,BYTE PTR [rax]
    15cb:	mov    QWORD PTR [rbp-0x400],rax
    15d2:	mov    rax,QWORD PTR [rbp-0x400]
    15d9:	mov    QWORD PTR [rbp-0x410],rax
    15e0:	movabs rax,0x38
    15ea:	mov    QWORD PTR [rbp-0x420],rax
    15f1:	mov    rax,QWORD PTR [rbp-0x410]
    15f8:	mov    rcx,QWORD PTR [rbp-0x420]
    15ff:	cmp    rcx,0x40
    1603:	jb     1607 <word+0x607>
    1605:	ud2
    1607:	shl    rax,cl
    160a:	mov    QWORD PTR [rbp-0x430],rax
    1611:	mov    rax,QWORD PTR [rbp-0x3c0]
    1618:	mov    rcx,QWORD PTR [rbp-0x430]
    161f:	or     rax,rcx
    1622:	mov    QWORD PTR [rbp-0x440],rax
    1629:	mov    rax,QWORD PTR [rbp-0x440]
    1630:	mov    rdx,QWORD PTR [rbp-0x8]
    1637:	mov    QWORD PTR [rdx+0x0],rax
    163e:	leave
    163f:	ret
