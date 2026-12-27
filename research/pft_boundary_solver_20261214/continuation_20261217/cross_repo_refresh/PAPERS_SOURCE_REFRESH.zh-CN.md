# hepta-papers：PFT 当前分支与论文来源复核

## 结论

此前已读 PFT 来源仍明确绑定在 revision/pft-jmlr-adaptive-20261214-3d9c 的当前 head **eb75772c05bad353a55996588692651ffc946d01**，其 papers/LLM_theory/source/JMLR.tex 的完整 Git blob 为 **28d015126b4cceb0922cb26f63e70c53744c1346**。本次核对的是完整 blob 身份与首行，不是重新通读全部论文。

**main 不是这份论文的最新稿入口。** main=4ba80cae8f831747a7df2a07fedfd315ed1aeb5c 上该路径返回404；递归 tree 共446项、truncated=false，根目录没有 papers/。因此该 ref 下不存在可报告的 JMLR.tex blob，不能将旧稿 blob 填给 main，也不能由一次404推断研究已经消失。

main 的 README 说明其维护组合目录、场刊分支和共享研究平台。明确迁往独立仓库的是 NDU；其他论文继续使用本仓库场刊与研究分支。没有据此认定 PFT 已迁往另一仓库。[main README](https://github.com/TrillionniumFoundation/hepta-papers/blob/4ba80cae8f831747a7df2a07fedfd315ed1aeb5c/README.md)

## 两种实际稿件入口

main 的 catalog/papers.yaml 将 LLM_theory 路由 journal/jmlr，记录的 main_tex 是 main.tex。该目录卡保留原始归档时间2026-04-05，不能把它当作所有研究分支的最新修改时间。[目录卡](https://github.com/TrillionniumFoundation/hepta-papers/blob/4ba80cae8f831747a7df2a07fedfd315ed1aeb5c/catalog/papers.yaml#L1223-L1241)

| 角色 | 当前固定提交 | JMLR.tex blob | 真正入口方向 |
| --- | --- | --- | --- |
| main 目录分支 | 4ba80cae8f831747a7df2a07fedfd315ed1aeb5c | 不存在，404 | 无 papers/ 目录 |
| 此前已读 adaptive 修订稿 | eb75772c05bad353a55996588692651ffc946d01 | 28d015126b4cceb0922cb26f63e70c53744c1346 | main.tex 输入 JMLR.tex |
| catalog 路由的 journal/jmlr | b1b90c86f47a8123064e42bb8e34b4c420220a11 | 9ff66957400be724abd7475ca34e7f3e02924978 | JMLR.tex 输入 main.tex |

adaptive 的 main.tex 是入口包装文件，blob b18ec1fd31a178587ba5bd9036630a91fc4d3729；journal 的正文 main.tex blob 为5a15f7b0cabe1bf97e8c7628677f6da544598b23。两边入口方向相反，按相同文件名取文本会把包装文件误认为论文正文。[adaptive JMLR](https://github.com/TrillionniumFoundation/hepta-papers/blob/eb75772c05bad353a55996588692651ffc946d01/papers/LLM_theory/source/JMLR.tex) · [journal 正文](https://github.com/TrillionniumFoundation/hepta-papers/blob/b1b90c86f47a8123064e42bb8e34b4c420220a11/papers/LLM_theory/source/main.tex)

## 分叉事实与“最新”的边界

API 复核：

- base=adaptive、head=main：diverged；main ahead75、behind887；merge-base=79d685c734f51991031e1bbfbf216834249cc090。
- base=journal/jmlr、head=adaptive：diverged；adaptive ahead710、behind367；merge-base=8c7f9cf1ff617b45d5160511127108d428d0a297。

两次 compare 均只返回300个文件；不使用该受限文件列表证明某论文未变。main 路径不存在的依据是独立的完整 recursive tree。commit 数量或分支名称日期不能给不同研究线排出唯一科学新旧顺序。[main/adaptive 比较](https://github.com/TrillionniumFoundation/hepta-papers/compare/eb75772c05bad353a55996588692651ffc946d01...4ba80cae8f831747a7df2a07fedfd315ed1aeb5c) · [journal/adaptive 比较](https://github.com/TrillionniumFoundation/hepta-papers/compare/b1b90c86f47a8123064e42bb8e34b4c420220a11...eb75772c05bad353a55996588692651ffc946d01)

此次抓取5页分支元数据（100/100/100/100/57），共457个当前观察到的 head，其中97个名称含pft；与PFT分支查询及空的后续页交叉核对一致。分页读取不是原子快照。完整名单与SHA保存在 PAPERS_BRANCH_HEADS.json 和 PAPERS_SOURCE_REFRESH.json。

代表性不同稿件/研究线：

| 分支 | 当前 head | 同路径 JMLR.tex |
| --- | --- | --- |
| revision/pft-jmlr-width-20261214-9578 | 05e2d03871cd612af5dfff82461f20d4acd7e1dc | b6ed2ad02a671ad4461af43672a9954e6b474924 |
| revision/pft-jmlr-audit-20261214-065e | 721d27dc64d9e1d7e7e9f95e3266f2d06db981e2 | eb51c8526e704e6a5ad07b8fefb40894dcf1113f |
| research/pft-fbsde-hepta-r9-20261214-2b6f | 448f6cf2d3cc74a4515045bc22104eed4f451034 | 404 |
| research/pft-observability-noise-20261217-c98f | 5e00b37fca1947c4486ccad804a247d492f96209 | 404 |

这里的404只陈述该固定路径，不等于分支没有PFT研究材料。其他稿件存在不同blob，尚未在本次做全文科学差异审阅，因此不把任何一个替换为“全仓库唯一最新稿”。

## 证据与使用方式

本次仅对 hepta-papers 执行只读API。没有改论文、分支或ref。保存：

- PAPERS_SOURCE_REFRESH.json：结论、97个PFT head、完整blob与边界。
- PAPERS_MAIN_TREE.json：main完整446项tree。
- PAPERS_BRANCH_HEADS.json：457个分支head。
- PAPERS_SOURCE_READBACKS.json：路径读取、404、入口正文、README与catalog原始回读。
- PAPERS_COMPARE_RAW.json：两次compare原始返回，包括300文件限制下的实际列表。

继续推导时沿用“提交+正文blob+入口方向”三项身份，而不是default branch或文件名。现阶段可准确说：**此前已读 adaptive 正文身份未变；main属于目录分支；多个活跃修订/研究分支并行，尚未完成全分支内容级归并。**
