
/workspace/scratch/0a09960735c7/hia-performance-investigation/run-02/baseline-probe.so:     file format elf64-x86-64


Disassembly of section .text:

000000000000137f <put>:
    137f:	push   rbp
    1380:	mov    rbp,rsp
    1383:	sub    rsp,0x3c0
    138a:	mov    rax,QWORD PTR [rsp]
    138e:	mov    QWORD PTR [rbp-0x8],rsi
    1395:	mov    rax,QWORD PTR [rdi+0x0]
    139c:	mov    QWORD PTR [rbp-0x20],rax
    13a3:	mov    rax,QWORD PTR [rdi+0x8]
    13aa:	mov    QWORD PTR [rbp-0x18],rax
    13b1:	mov    rax,QWORD PTR [rdi+0x10]
    13b8:	mov    QWORD PTR [rbp-0x30],rax
    13bf:	mov    rax,QWORD PTR [rdi+0x20]
    13c6:	mov    QWORD PTR [rbp-0x40],rax
    13cd:	movabs rax,0x0
    13d7:	mov    QWORD PTR [rbp-0x50],rax
    13de:	mov    rax,QWORD PTR [rbp-0x20]
    13e5:	mov    QWORD PTR [rbp-0x3c0],rax
    13ec:	mov    rax,QWORD PTR [rbp-0x18]
    13f3:	mov    QWORD PTR [rbp-0x3b8],rax
    13fa:	mov    rax,QWORD PTR [rbp-0x30]
    1401:	mov    QWORD PTR [rbp-0x3b0],rax
    1408:	mov    rax,QWORD PTR [rbp-0x40]
    140f:	mov    QWORD PTR [rbp-0x3a0],rax
    1416:	mov    rax,QWORD PTR [rbp-0x50]
    141d:	mov    QWORD PTR [rbp-0x390],rax
    1424:	mov    rax,QWORD PTR [rbp-0x3c0]
    142b:	mov    QWORD PTR [rbp-0x60],rax
    1432:	mov    rax,QWORD PTR [rbp-0x3b8]
    1439:	mov    QWORD PTR [rbp-0x58],rax
    1440:	mov    rax,QWORD PTR [rbp-0x3b0]
    1447:	mov    QWORD PTR [rbp-0x70],rax
    144e:	mov    rax,QWORD PTR [rbp-0x3a0]
    1455:	mov    QWORD PTR [rbp-0x80],rax
    145c:	mov    rax,QWORD PTR [rbp-0x390]
    1463:	mov    QWORD PTR [rbp-0x90],rax
    146a:	jmp    146f <put+0xf0>
    146f:	movabs rax,0x8
    1479:	mov    QWORD PTR [rbp-0xa0],rax
    1480:	mov    rax,QWORD PTR [rbp-0x90]
    1487:	mov    rcx,QWORD PTR [rbp-0xa0]
    148e:	cmp    rax,rcx
    1491:	setb   al
    1494:	movzx  eax,al
    1497:	mov    QWORD PTR [rbp-0xb0],rax
    149e:	mov    rax,QWORD PTR [rbp-0xb0]
    14a5:	test   rax,rax
    14a8:	je     153f <put+0x1c0>
    14ae:	mov    rax,QWORD PTR [rbp-0x60]
    14b5:	mov    QWORD PTR [rbp-0x3c0],rax
    14bc:	mov    rax,QWORD PTR [rbp-0x58]
    14c3:	mov    QWORD PTR [rbp-0x3b8],rax
    14ca:	mov    rax,QWORD PTR [rbp-0x70]
    14d1:	mov    QWORD PTR [rbp-0x3b0],rax
    14d8:	mov    rax,QWORD PTR [rbp-0x80]
    14df:	mov    QWORD PTR [rbp-0x3a0],rax
    14e6:	mov    rax,QWORD PTR [rbp-0x90]
    14ed:	mov    QWORD PTR [rbp-0x390],rax
    14f4:	mov    rax,QWORD PTR [rbp-0x3c0]
    14fb:	mov    QWORD PTR [rbp-0xc0],rax
    1502:	mov    rax,QWORD PTR [rbp-0x3b8]
    1509:	mov    QWORD PTR [rbp-0xb8],rax
    1510:	mov    rax,QWORD PTR [rbp-0x3b0]
    1517:	mov    QWORD PTR [rbp-0xd0],rax
    151e:	mov    rax,QWORD PTR [rbp-0x3a0]
    1525:	mov    QWORD PTR [rbp-0xe0],rax
    152c:	mov    rax,QWORD PTR [rbp-0x390]
    1533:	mov    QWORD PTR [rbp-0xf0],rax
    153a:	jmp    1544 <put+0x1c5>
    153f:	jmp    16b5 <put+0x336>
    1544:	mov    rax,QWORD PTR [rbp-0xd0]
    154b:	mov    rcx,QWORD PTR [rbp-0xf0]
    1552:	add    rax,rcx
    1555:	jae    1559 <put+0x1da>
    1557:	ud2
    1559:	mov    QWORD PTR [rbp-0x100],rax
    1560:	mov    rax,QWORD PTR [rbp-0x100]
    1567:	mov    QWORD PTR [rbp-0x110],rax
    156e:	movabs rax,0x8
    1578:	mov    QWORD PTR [rbp-0x120],rax
    157f:	mov    rax,QWORD PTR [rbp-0xf0]
    1586:	mov    rcx,QWORD PTR [rbp-0x120]
    158d:	mul    rcx
    1590:	jae    1594 <put+0x215>
    1592:	ud2
    1594:	mov    QWORD PTR [rbp-0x130],rax
    159b:	mov    rax,QWORD PTR [rbp-0xe0]
    15a2:	mov    rcx,QWORD PTR [rbp-0x130]
    15a9:	cmp    rcx,0x40
    15ad:	jb     15b1 <put+0x232>
    15af:	ud2
    15b1:	shr    rax,cl
    15b4:	mov    QWORD PTR [rbp-0x140],rax
    15bb:	mov    rax,QWORD PTR [rbp-0x140]
    15c2:	and    rax,0xff
    15c8:	mov    QWORD PTR [rbp-0x150],rax
    15cf:	mov    rcx,QWORD PTR [rbp-0x110]
    15d6:	mov    rdx,QWORD PTR [rbp-0xb8]
    15dd:	cmp    rcx,rdx
    15e0:	jb     15e4 <put+0x265>
    15e2:	ud2
    15e4:	mov    rax,QWORD PTR [rbp-0xc0]
    15eb:	add    rax,rcx
    15ee:	mov    rdx,QWORD PTR [rbp-0x150]
    15f5:	mov    BYTE PTR [rax],dl
    15f7:	movabs rax,0x1
    1601:	mov    QWORD PTR [rbp-0x160],rax
    1608:	mov    rax,QWORD PTR [rbp-0xf0]
    160f:	mov    rcx,QWORD PTR [rbp-0x160]
    1616:	add    rax,rcx
    1619:	jae    161d <put+0x29e>
    161b:	ud2
    161d:	mov    QWORD PTR [rbp-0x170],rax
    1624:	mov    rax,QWORD PTR [rbp-0xc0]
    162b:	mov    QWORD PTR [rbp-0x3c0],rax
    1632:	mov    rax,QWORD PTR [rbp-0xb8]
    1639:	mov    QWORD PTR [rbp-0x3b8],rax
    1640:	mov    rax,QWORD PTR [rbp-0xd0]
    1647:	mov    QWORD PTR [rbp-0x3b0],rax
    164e:	mov    rax,QWORD PTR [rbp-0xe0]
    1655:	mov    QWORD PTR [rbp-0x3a0],rax
    165c:	mov    rax,QWORD PTR [rbp-0x170]
    1663:	mov    QWORD PTR [rbp-0x390],rax
    166a:	mov    rax,QWORD PTR [rbp-0x3c0]
    1671:	mov    QWORD PTR [rbp-0x60],rax
    1678:	mov    rax,QWORD PTR [rbp-0x3b8]
    167f:	mov    QWORD PTR [rbp-0x58],rax
    1686:	mov    rax,QWORD PTR [rbp-0x3b0]
    168d:	mov    QWORD PTR [rbp-0x70],rax
    1694:	mov    rax,QWORD PTR [rbp-0x3a0]
    169b:	mov    QWORD PTR [rbp-0x80],rax
    16a2:	mov    rax,QWORD PTR [rbp-0x390]
    16a9:	mov    QWORD PTR [rbp-0x90],rax
    16b0:	jmp    146f <put+0xf0>
    16b5:	movabs rax,0x0
    16bf:	mov    QWORD PTR [rbp-0x180],rax
    16c6:	mov    rax,QWORD PTR [rbp-0x180]
    16cd:	mov    rdx,QWORD PTR [rbp-0x8]
    16d4:	mov    QWORD PTR [rdx+0x0],rax
    16db:	leave
    16dc:	ret
