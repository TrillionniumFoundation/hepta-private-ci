const P0:Proposal=Proposal{episode:"router_fit-python_interval-00",state:"eeaabbddc304c5dcafe043abee8e0bc81500e11141131807e370e2d18c9f2429",decision:"81990467cf76d45cd3a3b3b69638afe65d308169a847d0a164cbe81811ce3dd7",output:"b034783b0a8568e742165042bb54d674afa10291f035d6d87b064fbc3b14299a",selected:2,support:15,committed_pre_action:0,observed:1};
const R0:FixedRow=FixedRow{claim:P0,probes:&[PublicLabel{origin:P0,revision:1,after:2,choice:2,checks:[true, true]}]};
const P1:Proposal=Proposal{episode:"router_fit-python_interval-01",state:"bdbae59a61bcef40b1543fb3a51f4b26123fc28bc4192308695586537278a05c",decision:"c646766227e9657f6d7aab736729905484b14d2273a40988c05624461d5e82e3",output:"58195ae343076c5107ae9e87a74d413bc168a13683a5dc5e0ffe869f90517aa3",selected:0,support:15,committed_pre_action:0,observed:1};
const R1:FixedRow=FixedRow{claim:P1,probes:&[PublicLabel{origin:P1,revision:1,after:2,choice:0,checks:[true, true]}]};
const P2:Proposal=Proposal{episode:"router_fit-python_unique-00",state:"4a1852fa2fdead0b6e0e1a72b96b0187f863ec03a136861b6273cb6342c5c03c",decision:"4a145ca83c9cd7a015771d9ff43aceadda6bca487de305567777775e030d1497",output:"58a3791b081f06ebe2600a8e275a10f997342f6dccee5951f728988532641b73",selected:0,support:15,committed_pre_action:0,observed:1};
const R2:FixedRow=FixedRow{claim:P2,probes:&[PublicLabel{origin:P2,revision:1,after:2,choice:0,checks:[false, false]},PublicLabel{origin:P2,revision:2,after:4,choice:1,checks:[false, false]},PublicLabel{origin:P2,revision:3,after:6,choice:3,checks:[true, true]}]};
const P3:Proposal=Proposal{episode:"router_fit-python_unique-01",state:"f148e06c88eac0215d27c272794afa9a17b4d41cb823fbd49885dab17af93dc8",decision:"39e8502a6226c9e4ff30f149ef504c2bb80bd0d73806b9d69a2ea2df225ab5d0",output:"ec7949646abd9489ca577d23fe933b450f689ae2cc2dac54e871e459fb55aa95",selected:0,support:15,committed_pre_action:0,observed:1};
const R3:FixedRow=FixedRow{claim:P3,probes:&[PublicLabel{origin:P3,revision:1,after:2,choice:0,checks:[false, false]},PublicLabel{origin:P3,revision:2,after:4,choice:3,checks:[true, true]}]};
const P4:Proposal=Proposal{episode:"router_fit-sql_counts-00",state:"d58bcc7415cbb8bd79348687022edbe1896f911018bc3a639d8c823d5c8468d4",decision:"1a4ac19f29d9031f8f1c80ad591f79cc7e310b19d7bc4bde1ba3584f73c68e83",output:"bd025f08b7879c7bff382d681e81bf748ee64f88fddf37b4fb493abd2ece0f2e",selected:3,support:15,committed_pre_action:0,observed:1};
const R4:FixedRow=FixedRow{claim:P4,probes:&[PublicLabel{origin:P4,revision:1,after:2,choice:3,checks:[true, true]}]};
const P5:Proposal=Proposal{episode:"router_fit-sql_counts-01",state:"79bceff3af170dc37b39108289791d100235b3ae084530f2bdbe3e63224cc26f",decision:"ca836ef1d835ff6c3eb646fa23020525f11de9522dc0e0bf705c6c38f6215d57",output:"ae2d3d7a638f9adeb0206c7e0a87bf17227b410373c26c983fc369b1844c6976",selected:3,support:15,committed_pre_action:0,observed:1};
const R5:FixedRow=FixedRow{claim:P5,probes:&[PublicLabel{origin:P5,revision:1,after:2,choice:3,checks:[false, false]},PublicLabel{origin:P5,revision:2,after:4,choice:1,checks:[true, true]}]};
const P6:Proposal=Proposal{episode:"router_fit-sql_missing-00",state:"f6da06d838a3743f92d49a3f1edb4d6eb0a02b9332a9eb22196733b7d01e3285",decision:"5b8f263a3d8e33eed4c5ecf45dfdba2a9de69e83a45d860108d110a34cf44825",output:"6535484ed20b1109d8393f9522d254efdee95fd8e719c0ff147e4cfcf155b99e",selected:2,support:15,committed_pre_action:0,observed:1};
const R6:FixedRow=FixedRow{claim:P6,probes:&[PublicLabel{origin:P6,revision:1,after:2,choice:2,checks:[true, true]}]};
const P7:Proposal=Proposal{episode:"router_fit-sql_missing-01",state:"2534f3303deb6220eef25e137cfa2b0eec1f921ab91df9be087f78856a476fd3",decision:"801ec077b84f46c34c3be7dbbe6fccf0710396e8ca8fe9d91f4518360bd23489",output:"bc281400bbded1e20e93f7f638b8e1cac49ac48595f6044fb2551cae8ecb4fe8",selected:2,support:15,committed_pre_action:0,observed:1};
const R7:FixedRow=FixedRow{claim:P7,probes:&[PublicLabel{origin:P7,revision:1,after:2,choice:2,checks:[false, false]},PublicLabel{origin:P7,revision:2,after:4,choice:1,checks:[true, true]}]};
const FIXED:[FixedRow;8]=[R0,R1,R2,R3,R4,R5,R6,R7];
const ATOMS:[&[&str];32]=[
&["1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d", "1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d"],
&["1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d", "ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c"],
&["ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c", "ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c"],
&["ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c", "1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d"],
&["6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52", "ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c"],
&["2c8a94175ac7f7a043784252b979e2dc535167076b296b6c745d86e97c5a074c", "1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d"],
&["6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52", "1908cf68aad30ebd27acd5e7dc56149309ce9121b52bbd4718a1144d7a73f59d"],
&["2c8a94175ac7f7a043784252b979e2dc535167076b296b6c745d86e97c5a074c", "ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c"],
&["ca7173b1826e09ae66b337b259ac1ec1fffc736ad3baa599330460ab8029fd4e", "ac8da9797c1a6cc2b47c72cec88cdedac127d99988f70804ed724dd99e225f5a"],
&["ca7173b1826e09ae66b337b259ac1ec1fffc736ad3baa599330460ab8029fd4e", "eaa9ae38601555a6990ae81e30569eee09b048a88bb926c8c9497ee633d9b5c9"],
&["c5eeeb39dbe03d483059dc8a09e95143fd79254eab222ca24e4aa02d010fd12e", "eaa9ae38601555a6990ae81e30569eee09b048a88bb926c8c9497ee633d9b5c9"],
&["c5eeeb39dbe03d483059dc8a09e95143fd79254eab222ca24e4aa02d010fd12e", "ac8da9797c1a6cc2b47c72cec88cdedac127d99988f70804ed724dd99e225f5a"],
&["948e9acaf928f8a1f546bb06f4aa42223ef97bcb36f231980f4f2f93c522a4e4", "0d86630b646d1574c2138c25df4bb82c58703ba9e5c614338a48742f77a1d179"],
&["73a6a5ca2b9451147b3648afaf88e80ad36d0f941dc0a01d0b51df914bb95b54", "eb8864d4dc928fb0eb230311512f6bdf4e071338a89e172a680d8e89ba42214c"],
&["73a6a5ca2b9451147b3648afaf88e80ad36d0f941dc0a01d0b51df914bb95b54", "0d86630b646d1574c2138c25df4bb82c58703ba9e5c614338a48742f77a1d179"],
&["948e9acaf928f8a1f546bb06f4aa42223ef97bcb36f231980f4f2f93c522a4e4", "eb8864d4dc928fb0eb230311512f6bdf4e071338a89e172a680d8e89ba42214c"],
&["2748272deaf73076b22b2c8a7470267128e6fb411855ac45f03aa38c32957182"],
&["4ecc608ca30f23a44c69a350e9a34818d7576eab4287d544f3fc7567729931b7"],
&["64f8588fcb52bb630922b909c9b97ffc22fe2521d8c7880ed6cac8c6ddcabcb8"],
&["14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819"],
&["4ecc608ca30f23a44c69a350e9a34818d7576eab4287d544f3fc7567729931b7"],
&["14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819"],
&["64f8588fcb52bb630922b909c9b97ffc22fe2521d8c7880ed6cac8c6ddcabcb8"],
&["2748272deaf73076b22b2c8a7470267128e6fb411855ac45f03aa38c32957182"],
&["44fb72138d29356ed46969c56d2304e8740411ce239de4ebfd454c62fa5b62e9"],
&["968092d1a26d810a66688b1894e94097b2b4f25c90ce93edfd1bbbc2159f8dc7"],
&["b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5"],
&["fef76d1068da265dd49b7a5d9b8c7ac7f9ca4f5cfbebac0fec32b4d87ecafaf8"],
&["44fb72138d29356ed46969c56d2304e8740411ce239de4ebfd454c62fa5b62e9"],
&["b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5"],
&["968092d1a26d810a66688b1894e94097b2b4f25c90ce93edfd1bbbc2159f8dc7"],
&["fef76d1068da265dd49b7a5d9b8c7ac7f9ca4f5cfbebac0fec32b4d87ecafaf8"]];
const EXPECTED:[&[(&str,u32)];4]=[
&[("0d86630b646d1574c2138c25df4bb82c58703ba9e5c614338a48742f77a1d179",1),("14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819",1),("2748272deaf73076b22b2c8a7470267128e6fb411855ac45f03aa38c32957182",1),("6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52",1),("948e9acaf928f8a1f546bb06f4aa42223ef97bcb36f231980f4f2f93c522a4e4",1),("968092d1a26d810a66688b1894e94097b2b4f25c90ce93edfd1bbbc2159f8dc7",1),("ac8da9797c1a6cc2b47c72cec88cdedac127d99988f70804ed724dd99e225f5a",1),("b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5",1),("ca7173b1826e09ae66b337b259ac1ec1fffc736ad3baa599330460ab8029fd4e",1),("ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c",3)],
&[("14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819",1),("6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52",1),("b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5",1),("ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c",3)],
&[("14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819",2),("6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52",1),("948e9acaf928f8a1f546bb06f4aa42223ef97bcb36f231980f4f2f93c522a4e4",1),("b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5",2),("eb8864d4dc928fb0eb230311512f6bdf4e071338a89e172a680d8e89ba42214c",1),("ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c",3)],
&[("14c46e2e38833b5c7285e2377ed9f2426ebe72177e5413d4bd59a4190f55f819",2),("6db4a58f1c665540261b54db3d1fdc9d144d438c3f850b13f4d22a3abd8eea52",1),("948e9acaf928f8a1f546bb06f4aa42223ef97bcb36f231980f4f2f93c522a4e4",1),("ac8da9797c1a6cc2b47c72cec88cdedac127d99988f70804ed724dd99e225f5a",1),("b52fc6320a9e6579e55708e8f1d114ffefb501996893006d36ba7fa34c21a3d5",2),("c5eeeb39dbe03d483059dc8a09e95143fd79254eab222ca24e4aa02d010fd12e",1),("eb8864d4dc928fb0eb230311512f6bdf4e071338a89e172a680d8e89ba42214c",1),("ef23475cd2f2ea9bf8c7878764f504202ed775fbd3c14f88438e2248056f9d5c",3)],
];
