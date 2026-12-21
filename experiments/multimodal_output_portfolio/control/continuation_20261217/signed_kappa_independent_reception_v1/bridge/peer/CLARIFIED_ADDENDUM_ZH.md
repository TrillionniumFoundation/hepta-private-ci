# 桥接理论修订的独立补审

本补审只核 ROOT 对原稿的四处文本澄清，不修改原稿，不运行模型、求解器、codec 或数值案例。原独立完整 peer 保留：REPORT Git 4f37ca9e972d8c6df1c0b458e9d6939ec26e2157；DEL Git e09fada8d75901f2bf472877ff19e5f5a19a73a5。

## 身份与范围

原理论：Git 297bd3e5c1148aaaeedc7b5b3daceedd9ff2aba0，19756 B，SHA256 438a144ebdca18c4cf08501af0eb8c228a0fba4850a4aefaa83d95acab50083e。

修订理论：Git b44eddbc398815977d7982dbfabc92d84d91efd3，20293 B，SHA256 0440ac8066087fc149d57ae90d06f9355ca87a88423a05e5f4ab3063d61f6273。已正常 Git 全文读取；逐行比较仅四处替换，其余正文逐字保持。

## 四处核对

1. 第70行明确根值线性组合系数固定，并把零 raw weight 的导数限定为概率可行单侧方向或已声明的光滑延拓。该限定补全原公式的参数域，不准许负概率，也不暗示所有边界点存在双侧可行导数。W>0 的既有条件保留。
2. 第115行明确：若根组合系数、running reward 或 profile 依赖参数，必须补各自导数项。它不把当前 terminal/raw-weight 两路公式扩张成尚未实现的 learned-profile 或有奖励桥。
3. 第185行将分区反例显式绑定 F(u)=u 和 0<alpha<=1/2，不再可能被读作原 implicit cubic profile 的实例。这个区间同时保证本文所用 [0,1] 上 mean-variance 节点单调性的充分条件。
4. 第191行限定正差结论的 alpha 范围并明确 alpha=0 时差为0；差 alpha^2(4-alpha)/64 沿用原纸面代数，未产生实验数据或对实际 catalog 的分区断言。

结论：四处修改准确落实原 peer 的三个条件性澄清，未引入新的数学阻断；旧伴随、TV 界、STOP 两层界及有条件实际验收结论不变。这里仍没有共同可行 thetaF 的存在证明、实际 proxy 误差常数或全参数全局最优证明。

## 执行与保存边界

本补审只有静态阅读、文本比较和不可变 Git 元数据。author H/science/LP/模型/测试/ref 调用为0。由于本地 exec-server 不可用，仅声明正常 Git 完整保存与回读，不声称已在 Library 路径物化。意向目录为 /workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_restoration_to_ndu_bridge_peer_v1，文件名 CLARIFIED_ADDENDUM_ZH.md。
