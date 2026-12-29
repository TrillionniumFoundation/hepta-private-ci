# 跨作品英语留出集登记

登记了 21 位作者的 21 部作品，原始镜像文件共 6,903,947 字节。按下面的固定顺序使用。登记时只看书目、版本、文件尺寸和机器校验结果，未展示或抽查正文，未运行预测器、拟合或计算损失。本目录不含作品原文、切片、词频或任何模型。

`SOURCES.json` 的 SHA-256 为 `dc05281c6ef3c33aded5e420e4027f2815df407b7ca57a3190a49f26cc5b26cf`。最终顺序按三批完成登记的顺序锁定，分界是第 11 和 15 项。未按表现选择或替换书目。此便利样本包括小说、短篇集、戏剧、散文等，不能代表全部英语文本。登记只约束外部评测输入，无法证明模型设计者从未接触过这些名作。

## 登记规则

- 选取 1920 年前已公开发表的英文作品，每名作者一部。排除 Project Gutenberg 第 11 号及 Lewis Carroll 的其他作品。
- 对照各条目的 Project Gutenberg 目录和同一 GITenberg 提交下的 `metadata.yaml`，两处均标注英文、美国公版。范围限于美国目录标注。使用者仍需留意所在地区适用规则与 [Project Gutenberg 许可和商标说明](https://www.gutenberg.org/policy/license.html)。
- 原始文件大小为 40,000 至 499,999 字节。优先查找 `N-0.txt`，再查 `N.txt` 等镜像文件。仅保留通过严格 UTF-8 解码检查、Git 对象摘要相符的原始字节。长度、权利字段或下载对象不符均不登记。检查通过不保证版本无排印错误。
- `year` 标注作品早期公开发表或出版年份，不重建具体镜像底本。[PG 121](https://jasna.org/austen/works/northanger-abbey/) 按书名页年份 1818 记录，实际于 1817 年末问世。[PG 123](https://sf-encyclopedia.com/entry/at_the_earths_core) 记录 1914 年连载，单行本在 1922 年出版。[PG 1524](https://shakespearedocumented.folger.edu/resource/document/hamlet-first-edition) 记录 1603 年第一四开本。
- 保留整个镜像文件，包括可能的 BOM、换行差异和公用声明。这里不做正文起止推断、数据清洗、切窗或评分。不同文件的公用声明可能重复。评测须另行登记采样和计分协议。

## 固定来源

每行均为英语。PG 编号链接到在线目录，文件和元数据链接到不可变提交。Git 对象摘要、原始字节 SHA-256 和完整提交编号见 `SOURCES.json`。

| 序 | PG | 作品 | 作者 | 年 | 字节 | 语言 | 固定提交 |
|---:|---:|---|---|---:|---:|---|---|
| 1 | [46](https://www.gutenberg.org/ebooks/46) | A Christmas Carol | Charles Dickens | 1843 | 182,057 | en | [文件](https://github.com/GITenberg/A-Christmas-Carol_46/blob/b173bd3787848ecbded8d036ed9f5326c738da19/46-0.txt) · [元数据](https://github.com/GITenberg/A-Christmas-Carol_46/blob/b173bd3787848ecbded8d036ed9f5326c738da19/metadata.yaml) |
| 2 | [74](https://www.gutenberg.org/ebooks/74) | The Adventures of Tom Sawyer | Mark Twain | 1876 | 428,104 | en | [文件](https://github.com/GITenberg/The-Adventures-of-Tom-Sawyer_74/blob/9b4174649064f197ca27895d98806b4a8659722b/74-0.txt) · [元数据](https://github.com/GITenberg/The-Adventures-of-Tom-Sawyer_74/blob/9b4174649064f197ca27895d98806b4a8659722b/metadata.yaml) |
| 3 | [113](https://www.gutenberg.org/ebooks/113) | The Secret Garden | Frances Hodgson Burnett | 1911 | 475,383 | en | [文件](https://github.com/GITenberg/The-Secret-Garden_113/blob/0031c0badd0d3fc83860c941d2f39d4aa345c51b/113-0.txt) · [元数据](https://github.com/GITenberg/The-Secret-Garden_113/blob/0031c0badd0d3fc83860c941d2f39d4aa345c51b/metadata.yaml) |
| 4 | [120](https://www.gutenberg.org/ebooks/120) | Treasure Island | Robert Louis Stevenson | 1883 | 396,596 | en | [文件](https://github.com/GITenberg/Treasure-Island_120/blob/46f38f7b63dbda34415ce29ef5548023a8ba8dda/120-0.txt) · [元数据](https://github.com/GITenberg/Treasure-Island_120/blob/46f38f7b63dbda34415ce29ef5548023a8ba8dda/metadata.yaml) |
| 5 | [121](https://www.gutenberg.org/ebooks/121) | Northanger Abbey | Jane Austen | 1818 | 465,393 | en | [文件](https://github.com/GITenberg/Northanger-Abbey_121/blob/c1b554e6d17c67d26b4fbd4bcc92d7eb4f27b2e7/121-0.txt) · [元数据](https://github.com/GITenberg/Northanger-Abbey_121/blob/c1b554e6d17c67d26b4fbd4bcc92d7eb4f27b2e7/metadata.yaml) |
| 6 | [123](https://www.gutenberg.org/ebooks/123) | At the Earth's Core | Edgar Rice Burroughs | 1914 | 294,801 | en | [文件](https://github.com/GITenberg/At-the-Earth-s-Core_123/blob/b9df087c532a4ab9a5afa72fd2011e38eb2c7623/123.txt) · [元数据](https://github.com/GITenberg/At-the-Earth-s-Core_123/blob/b9df087c532a4ab9a5afa72fd2011e38eb2c7623/metadata.yaml) |
| 7 | [209](https://www.gutenberg.org/ebooks/209) | The Turn of the Screw | Henry James | 1898 | 258,212 | en | [文件](https://github.com/GITenberg/The-Turn-of-the-Screw_209/blob/087b9285d37eda14edb0e2d73795b5d30e137f03/209-0.txt) · [元数据](https://github.com/GITenberg/The-Turn-of-the-Screw_209/blob/087b9285d37eda14edb0e2d73795b5d30e137f03/metadata.yaml) |
| 8 | [244](https://www.gutenberg.org/ebooks/244) | A Study in Scarlet | Arthur Conan Doyle | 1887 | 272,277 | en | [文件](https://github.com/GITenberg/A-Study-in-Scarlet_244/blob/28ff9b2f49dad721efd60c4d5ba9645fad84f936/244-0.txt) · [元数据](https://github.com/GITenberg/A-Study-in-Scarlet_244/blob/28ff9b2f49dad721efd60c4d5ba9645fad84f936/metadata.yaml) |
| 9 | [352](https://www.gutenberg.org/ebooks/352) | Buttered Side Down | Edna Ferber | 1912 | 275,552 | en | [文件](https://github.com/GITenberg/Buttered-Side-Down--Stories_352/blob/6a95e9232271a357037c84550c98f102be132e9c/352.txt) · [元数据](https://github.com/GITenberg/Buttered-Side-Down--Stories_352/blob/6a95e9232271a357037c84550c98f102be132e9c/metadata.yaml) |
| 10 | [408](https://www.gutenberg.org/ebooks/408) | The Souls of Black Folk | W. E. B. Du Bois | 1903 | 428,531 | en | [文件](https://github.com/GITenberg/The-Souls-of-Black-Folk_408/blob/3cea9665d80cf2b395bb7ed79e76d06459628aa0/408.txt) · [元数据](https://github.com/GITenberg/The-Souls-of-Black-Folk_408/blob/3cea9665d80cf2b395bb7ed79e76d06459628aa0/metadata.yaml) |
| 11 | [767](https://www.gutenberg.org/ebooks/767) | Agnes Grey | Anne Brontë | 1847 | 409,326 | en | [文件](https://github.com/GITenberg/Agnes-Grey_767/blob/c430a115b32b4c3cc6e72315bf21a9618bc464a1/767-0.txt) · [元数据](https://github.com/GITenberg/Agnes-Grey_767/blob/c430a115b32b4c3cc6e72315bf21a9618bc464a1/metadata.yaml) |
| 12 | [289](https://www.gutenberg.org/ebooks/289) | The Wind in the Willows | Kenneth Grahame | 1908 | 358,153 | en | [文件](https://github.com/GITenberg/The-Wind-in-the-Willows_289/blob/9032846214f647204585df2572cd19dd7fbc3c73/289-0.txt) · [元数据](https://github.com/GITenberg/The-Wind-in-the-Willows_289/blob/9032846214f647204585df2572cd19dd7fbc3c73/metadata.yaml) |
| 13 | [2781](https://www.gutenberg.org/ebooks/2781) | Just So Stories | Rudyard Kipling | 1902 | 186,086 | en | [文件](https://github.com/GITenberg/Just-So-Stories_2781/blob/7bac330e58eb319627c16b125f0f9f05957b57b4/2781-0.txt) · [元数据](https://github.com/GITenberg/Just-So-Stories_2781/blob/7bac330e58eb319627c16b125f0f9f05957b57b4/metadata.yaml) |
| 14 | [558](https://www.gutenberg.org/ebooks/558) | The Thirty-Nine Steps | John Buchan | 1915 | 240,567 | en | [文件](https://github.com/GITenberg/The-Thirty-Nine-Steps_558/blob/9df1735568a61ce35d33dbd43cc07269c74aa859/558.txt) · [元数据](https://github.com/GITenberg/The-Thirty-Nine-Steps_558/blob/9df1735568a61ce35d33dbd43cc07269c74aa859/metadata.yaml) |
| 15 | [1524](https://www.gutenberg.org/ebooks/1524) | Hamlet | William Shakespeare | 1603 | 204,885 | en | [文件](https://github.com/GITenberg/Hamlet-Prince-of-Denmark_1524/blob/a22cf334eff1f3d8920cd11a0979a649a38a02d1/1524-0.txt) · [元数据](https://github.com/GITenberg/Hamlet-Prince-of-Denmark_1524/blob/a22cf334eff1f3d8920cd11a0979a649a38a02d1/metadata.yaml) |
| 16 | [95](https://www.gutenberg.org/ebooks/95) | The Prisoner of Zenda | Anthony Hope | 1894 | 322,914 | en | [文件](https://github.com/GITenberg/The-Prisoner-of-Zenda_95/blob/120cf933151c28afe1c7ff9e0fe55bc899368265/95-0.txt) · [元数据](https://github.com/GITenberg/The-Prisoner-of-Zenda_95/blob/120cf933151c28afe1c7ff9e0fe55bc899368265/metadata.yaml) |
| 17 | [434](https://www.gutenberg.org/ebooks/434) | The Circular Staircase | Mary Roberts Rinehart | 1908 | 413,435 | en | [文件](https://github.com/GITenberg/The-Circular-Staircase_434/blob/3400eacc9169ee9289060f560810684cbca0e68e/434.txt) · [元数据](https://github.com/GITenberg/The-Circular-Staircase_434/blob/3400eacc9169ee9289060f560810684cbca0e68e/metadata.yaml) |
| 18 | [770](https://www.gutenberg.org/ebooks/770) | The Story of the Treasure Seekers | E. Nesbit | 1899 | 307,870 | en | [文件](https://github.com/GITenberg/The-Story-of-the-Treasure-Seekers--13-Being-the-Adventures-of-the-Bastable-Children-in-Search-o__770/blob/a03ef14017fd18726cfff9e20df46ca7c7ab814a/770-0.txt) · [元数据](https://github.com/GITenberg/The-Story-of-the-Treasure-Seekers--13-Being-the-Adventures-of-the-Bastable-Children-in-Search-o__770/blob/a03ef14017fd18726cfff9e20df46ca7c7ab814a/metadata.yaml) |
| 19 | [1695](https://www.gutenberg.org/ebooks/1695) | The Man Who Was Thursday | G. K. Chesterton | 1908 | 354,490 | en | [文件](https://github.com/GITenberg/The-Man-Who-Was-Thursday--A-Nightmare_1695/blob/a0c86662d42ad7d598fb7b75ad7c371efcce5ad4/1695-0.txt) · [元数据](https://github.com/GITenberg/The-Man-Who-Was-Thursday--A-Nightmare_1695/blob/a0c86662d42ad7d598fb7b75ad7c371efcce5ad4/metadata.yaml) |
| 20 | [2641](https://www.gutenberg.org/ebooks/2641) | A Room with a View | E. M. Forster | 1908 | 414,822 | en | [文件](https://github.com/GITenberg/A-Room-with-a-View_2641/blob/90bad31bed449399805e2362384131a48cf52826/2641-0.txt) · [元数据](https://github.com/GITenberg/A-Room-with-a-View_2641/blob/90bad31bed449399805e2362384131a48cf52826/metadata.yaml) |
| 21 | [4517](https://www.gutenberg.org/ebooks/4517) | Ethan Frome | Edith Wharton | 1911 | 214,493 | en | [文件](https://github.com/GITenberg/Ethan-Frome_4517/blob/f3f78efb77a67a7a31c3568d2312f7a65ea5ef85/4517-0.txt) · [元数据](https://github.com/GITenberg/Ethan-Frome_4517/blob/f3f78efb77a67a7a31c3568d2312f7a65ea5ef85/metadata.yaml) |

## 本地核验

使用 Python 3 标准库。从 GitHub 对应仓库的 `commit` 和 `path` 读取原始 blob，按登记表 `file` 字段在本地目录中保存。不要保存网页，也不要改写编码或换行。将相同提交的 `metadata.yaml` 原样保存为元数据目录下的 `pg<ID>.yaml`。以下命令从本目录运行，本地目录应位于公开仓库之外。

```sh
python3 -B verify.py /path/to/private_books --metadata-root /path/to/private_books/metadata
```

省略 `--metadata-root` 时只验登记表和文本文件，回执中已验元数据计数为零。程序不联网，处理登记表指定的文件，忽略其他文件。验证步骤包括固定登记表摘要和顺序、唯一性、字段限制、每项字节数、完整 SHA-256、Git blob SHA-1 与严格 UTF-8 可解码性。Git blob 摘要的输入依次是 ASCII 的 `blob `、十进制字节数、一个零字节、全部原始字节。元数据以固定摘要和既有 YAML 的三个精确字段行核验。程序不会复查在线目录、文学史年份或上下游采样程序。

`VERIFIED.json` 保存本次文本和元数据均完整到位的本地核验回执。复验失败时程序以非零状态退出。应先排查文件截断、换行转换、版本和下载来源，保留原登记表及顺序。
