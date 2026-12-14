
/workspace/scratch/0a09960735c7/hia-performance-investigation/run-02/candidate-probe.so:     file format elf64-x86-64


Disassembly of section .text:

0000000000001640 <put>:
    1640:	push   rbp
    1641:	mov    rbp,rsp
    1644:	sub    rsp,0x590
    164b:	mov    rax,QWORD PTR [rsp]
    164f:	mov    QWORD PTR [rbp-0x8],rsi
    1656:	mov    rax,QWORD PTR [rdi+0x0]
    165d:	mov    QWORD PTR [rbp-0x20],rax
    1664:	mov    rax,QWORD PTR [rdi+0x8]
    166b:	mov    QWORD PTR [rbp-0x18],rax
    1672:	mov    rax,QWORD PTR [rdi+0x10]
    1679:	mov    QWORD PTR [rbp-0x30],rax
    1680:	mov    rax,QWORD PTR [rdi+0x20]
    1687:	mov    QWORD PTR [rbp-0x40],rax
    168e:	movabs rax,0x0
    1698:	mov    QWORD PTR [rbp-0x50],rax
    169f:	mov    rax,QWORD PTR [rbp-0x30]
    16a6:	mov    rcx,QWORD PTR [rbp-0x50]
    16ad:	add    rax,rcx
    16b0:	jae    16b4 <put+0x74>
    16b2:	ud2
    16b4:	mov    QWORD PTR [rbp-0x60],rax
    16bb:	mov    rax,QWORD PTR [rbp-0x60]
    16c2:	mov    QWORD PTR [rbp-0x70],rax
    16c9:	movabs rax,0x0
    16d3:	mov    QWORD PTR [rbp-0x80],rax
    16da:	mov    rax,QWORD PTR [rbp-0x40]
    16e1:	mov    rcx,QWORD PTR [rbp-0x80]
    16e8:	cmp    rcx,0x40
    16ec:	jb     16f0 <put+0xb0>
    16ee:	ud2
    16f0:	shr    rax,cl
    16f3:	mov    QWORD PTR [rbp-0x90],rax
    16fa:	mov    rax,QWORD PTR [rbp-0x90]
    1701:	and    rax,0xff
    1707:	mov    QWORD PTR [rbp-0xa0],rax
    170e:	mov    rcx,QWORD PTR [rbp-0x70]
    1715:	mov    rdx,QWORD PTR [rbp-0x18]
    171c:	cmp    rcx,rdx
    171f:	jb     1723 <put+0xe3>
    1721:	ud2
    1723:	mov    rax,QWORD PTR [rbp-0x20]
    172a:	add    rax,rcx
    172d:	mov    rdx,QWORD PTR [rbp-0xa0]
    1734:	mov    BYTE PTR [rax],dl
    1736:	movabs rax,0x1
    1740:	mov    QWORD PTR [rbp-0xb0],rax
    1747:	mov    rax,QWORD PTR [rbp-0x30]
    174e:	mov    rcx,QWORD PTR [rbp-0xb0]
    1755:	add    rax,rcx
    1758:	jae    175c <put+0x11c>
    175a:	ud2
    175c:	mov    QWORD PTR [rbp-0xc0],rax
    1763:	mov    rax,QWORD PTR [rbp-0xc0]
    176a:	mov    QWORD PTR [rbp-0xd0],rax
    1771:	movabs rax,0x8
    177b:	mov    QWORD PTR [rbp-0xe0],rax
    1782:	mov    rax,QWORD PTR [rbp-0x40]
    1789:	mov    rcx,QWORD PTR [rbp-0xe0]
    1790:	cmp    rcx,0x40
    1794:	jb     1798 <put+0x158>
    1796:	ud2
    1798:	shr    rax,cl
    179b:	mov    QWORD PTR [rbp-0xf0],rax
    17a2:	mov    rax,QWORD PTR [rbp-0xf0]
    17a9:	and    rax,0xff
    17af:	mov    QWORD PTR [rbp-0x100],rax
    17b6:	mov    rcx,QWORD PTR [rbp-0xd0]
    17bd:	mov    rdx,QWORD PTR [rbp-0x18]
    17c4:	cmp    rcx,rdx
    17c7:	jb     17cb <put+0x18b>
    17c9:	ud2
    17cb:	mov    rax,QWORD PTR [rbp-0x20]
    17d2:	add    rax,rcx
    17d5:	mov    rdx,QWORD PTR [rbp-0x100]
    17dc:	mov    BYTE PTR [rax],dl
    17de:	movabs rax,0x2
    17e8:	mov    QWORD PTR [rbp-0x110],rax
    17ef:	mov    rax,QWORD PTR [rbp-0x30]
    17f6:	mov    rcx,QWORD PTR [rbp-0x110]
    17fd:	add    rax,rcx
    1800:	jae    1804 <put+0x1c4>
    1802:	ud2
    1804:	mov    QWORD PTR [rbp-0x120],rax
    180b:	mov    rax,QWORD PTR [rbp-0x120]
    1812:	mov    QWORD PTR [rbp-0x130],rax
    1819:	movabs rax,0x10
    1823:	mov    QWORD PTR [rbp-0x140],rax
    182a:	mov    rax,QWORD PTR [rbp-0x40]
    1831:	mov    rcx,QWORD PTR [rbp-0x140]
    1838:	cmp    rcx,0x40
    183c:	jb     1840 <put+0x200>
    183e:	ud2
    1840:	shr    rax,cl
    1843:	mov    QWORD PTR [rbp-0x150],rax
    184a:	mov    rax,QWORD PTR [rbp-0x150]
    1851:	and    rax,0xff
    1857:	mov    QWORD PTR [rbp-0x160],rax
    185e:	mov    rcx,QWORD PTR [rbp-0x130]
    1865:	mov    rdx,QWORD PTR [rbp-0x18]
    186c:	cmp    rcx,rdx
    186f:	jb     1873 <put+0x233>
    1871:	ud2
    1873:	mov    rax,QWORD PTR [rbp-0x20]
    187a:	add    rax,rcx
    187d:	mov    rdx,QWORD PTR [rbp-0x160]
    1884:	mov    BYTE PTR [rax],dl
    1886:	movabs rax,0x3
    1890:	mov    QWORD PTR [rbp-0x170],rax
    1897:	mov    rax,QWORD PTR [rbp-0x30]
    189e:	mov    rcx,QWORD PTR [rbp-0x170]
    18a5:	add    rax,rcx
    18a8:	jae    18ac <put+0x26c>
    18aa:	ud2
    18ac:	mov    QWORD PTR [rbp-0x180],rax
    18b3:	mov    rax,QWORD PTR [rbp-0x180]
    18ba:	mov    QWORD PTR [rbp-0x190],rax
    18c1:	movabs rax,0x18
    18cb:	mov    QWORD PTR [rbp-0x1a0],rax
    18d2:	mov    rax,QWORD PTR [rbp-0x40]
    18d9:	mov    rcx,QWORD PTR [rbp-0x1a0]
    18e0:	cmp    rcx,0x40
    18e4:	jb     18e8 <put+0x2a8>
    18e6:	ud2
    18e8:	shr    rax,cl
    18eb:	mov    QWORD PTR [rbp-0x1b0],rax
    18f2:	mov    rax,QWORD PTR [rbp-0x1b0]
    18f9:	and    rax,0xff
    18ff:	mov    QWORD PTR [rbp-0x1c0],rax
    1906:	mov    rcx,QWORD PTR [rbp-0x190]
    190d:	mov    rdx,QWORD PTR [rbp-0x18]
    1914:	cmp    rcx,rdx
    1917:	jb     191b <put+0x2db>
    1919:	ud2
    191b:	mov    rax,QWORD PTR [rbp-0x20]
    1922:	add    rax,rcx
    1925:	mov    rdx,QWORD PTR [rbp-0x1c0]
    192c:	mov    BYTE PTR [rax],dl
    192e:	movabs rax,0x4
    1938:	mov    QWORD PTR [rbp-0x1d0],rax
    193f:	mov    rax,QWORD PTR [rbp-0x30]
    1946:	mov    rcx,QWORD PTR [rbp-0x1d0]
    194d:	add    rax,rcx
    1950:	jae    1954 <put+0x314>
    1952:	ud2
    1954:	mov    QWORD PTR [rbp-0x1e0],rax
    195b:	mov    rax,QWORD PTR [rbp-0x1e0]
    1962:	mov    QWORD PTR [rbp-0x1f0],rax
    1969:	movabs rax,0x20
    1973:	mov    QWORD PTR [rbp-0x200],rax
    197a:	mov    rax,QWORD PTR [rbp-0x40]
    1981:	mov    rcx,QWORD PTR [rbp-0x200]
    1988:	cmp    rcx,0x40
    198c:	jb     1990 <put+0x350>
    198e:	ud2
    1990:	shr    rax,cl
    1993:	mov    QWORD PTR [rbp-0x210],rax
    199a:	mov    rax,QWORD PTR [rbp-0x210]
    19a1:	and    rax,0xff
    19a7:	mov    QWORD PTR [rbp-0x220],rax
    19ae:	mov    rcx,QWORD PTR [rbp-0x1f0]
    19b5:	mov    rdx,QWORD PTR [rbp-0x18]
    19bc:	cmp    rcx,rdx
    19bf:	jb     19c3 <put+0x383>
    19c1:	ud2
    19c3:	mov    rax,QWORD PTR [rbp-0x20]
    19ca:	add    rax,rcx
    19cd:	mov    rdx,QWORD PTR [rbp-0x220]
    19d4:	mov    BYTE PTR [rax],dl
    19d6:	movabs rax,0x5
    19e0:	mov    QWORD PTR [rbp-0x230],rax
    19e7:	mov    rax,QWORD PTR [rbp-0x30]
    19ee:	mov    rcx,QWORD PTR [rbp-0x230]
    19f5:	add    rax,rcx
    19f8:	jae    19fc <put+0x3bc>
    19fa:	ud2
    19fc:	mov    QWORD PTR [rbp-0x240],rax
    1a03:	mov    rax,QWORD PTR [rbp-0x240]
    1a0a:	mov    QWORD PTR [rbp-0x250],rax
    1a11:	movabs rax,0x28
    1a1b:	mov    QWORD PTR [rbp-0x260],rax
    1a22:	mov    rax,QWORD PTR [rbp-0x40]
    1a29:	mov    rcx,QWORD PTR [rbp-0x260]
    1a30:	cmp    rcx,0x40
    1a34:	jb     1a38 <put+0x3f8>
    1a36:	ud2
    1a38:	shr    rax,cl
    1a3b:	mov    QWORD PTR [rbp-0x270],rax
    1a42:	mov    rax,QWORD PTR [rbp-0x270]
    1a49:	and    rax,0xff
    1a4f:	mov    QWORD PTR [rbp-0x280],rax
    1a56:	mov    rcx,QWORD PTR [rbp-0x250]
    1a5d:	mov    rdx,QWORD PTR [rbp-0x18]
    1a64:	cmp    rcx,rdx
    1a67:	jb     1a6b <put+0x42b>
    1a69:	ud2
    1a6b:	mov    rax,QWORD PTR [rbp-0x20]
    1a72:	add    rax,rcx
    1a75:	mov    rdx,QWORD PTR [rbp-0x280]
    1a7c:	mov    BYTE PTR [rax],dl
    1a7e:	movabs rax,0x6
    1a88:	mov    QWORD PTR [rbp-0x290],rax
    1a8f:	mov    rax,QWORD PTR [rbp-0x30]
    1a96:	mov    rcx,QWORD PTR [rbp-0x290]
    1a9d:	add    rax,rcx
    1aa0:	jae    1aa4 <put+0x464>
    1aa2:	ud2
    1aa4:	mov    QWORD PTR [rbp-0x2a0],rax
    1aab:	mov    rax,QWORD PTR [rbp-0x2a0]
    1ab2:	mov    QWORD PTR [rbp-0x2b0],rax
    1ab9:	movabs rax,0x30
    1ac3:	mov    QWORD PTR [rbp-0x2c0],rax
    1aca:	mov    rax,QWORD PTR [rbp-0x40]
    1ad1:	mov    rcx,QWORD PTR [rbp-0x2c0]
    1ad8:	cmp    rcx,0x40
    1adc:	jb     1ae0 <put+0x4a0>
    1ade:	ud2
    1ae0:	shr    rax,cl
    1ae3:	mov    QWORD PTR [rbp-0x2d0],rax
    1aea:	mov    rax,QWORD PTR [rbp-0x2d0]
    1af1:	and    rax,0xff
    1af7:	mov    QWORD PTR [rbp-0x2e0],rax
    1afe:	mov    rcx,QWORD PTR [rbp-0x2b0]
    1b05:	mov    rdx,QWORD PTR [rbp-0x18]
    1b0c:	cmp    rcx,rdx
    1b0f:	jb     1b13 <put+0x4d3>
    1b11:	ud2
    1b13:	mov    rax,QWORD PTR [rbp-0x20]
    1b1a:	add    rax,rcx
    1b1d:	mov    rdx,QWORD PTR [rbp-0x2e0]
    1b24:	mov    BYTE PTR [rax],dl
    1b26:	movabs rax,0x7
    1b30:	mov    QWORD PTR [rbp-0x2f0],rax
    1b37:	mov    rax,QWORD PTR [rbp-0x30]
    1b3e:	mov    rcx,QWORD PTR [rbp-0x2f0]
    1b45:	add    rax,rcx
    1b48:	jae    1b4c <put+0x50c>
    1b4a:	ud2
    1b4c:	mov    QWORD PTR [rbp-0x300],rax
    1b53:	mov    rax,QWORD PTR [rbp-0x300]
    1b5a:	mov    QWORD PTR [rbp-0x310],rax
    1b61:	movabs rax,0x38
    1b6b:	mov    QWORD PTR [rbp-0x320],rax
    1b72:	mov    rax,QWORD PTR [rbp-0x40]
    1b79:	mov    rcx,QWORD PTR [rbp-0x320]
    1b80:	cmp    rcx,0x40
    1b84:	jb     1b88 <put+0x548>
    1b86:	ud2
    1b88:	shr    rax,cl
    1b8b:	mov    QWORD PTR [rbp-0x330],rax
    1b92:	mov    rax,QWORD PTR [rbp-0x330]
    1b99:	and    rax,0xff
    1b9f:	mov    QWORD PTR [rbp-0x340],rax
    1ba6:	mov    rcx,QWORD PTR [rbp-0x310]
    1bad:	mov    rdx,QWORD PTR [rbp-0x18]
    1bb4:	cmp    rcx,rdx
    1bb7:	jb     1bbb <put+0x57b>
    1bb9:	ud2
    1bbb:	mov    rax,QWORD PTR [rbp-0x20]
    1bc2:	add    rax,rcx
    1bc5:	mov    rdx,QWORD PTR [rbp-0x340]
    1bcc:	mov    BYTE PTR [rax],dl
    1bce:	movabs rax,0x0
    1bd8:	mov    QWORD PTR [rbp-0x350],rax
    1bdf:	mov    rax,QWORD PTR [rbp-0x350]
    1be6:	mov    rdx,QWORD PTR [rbp-0x8]
    1bed:	mov    QWORD PTR [rdx+0x0],rax
    1bf4:	leave
    1bf5:	ret
