# 独立作者英文留出集

按本次筛选前固定的书目顺序，前 27 部作品中有 **21 部通过，来自 21 位新作者**。和 [第一批登记](../causal_books_20261229/SOURCES.json) 交叉核对，作者、作品名、PG 编号与原始文件摘要均无重合。排除 Lewis Carroll（Charles Lutwidge Dodgson）及 PG 11。原始文件共 7,069,333 字节，标记之间共 6,653,556 字节。取样范围每部为 111,310 至 471,560 字节。

本目录只登记来源与机械边界。没有展示或人工阅读正文，不计算词频、拟合、损失或模型表现，不保存原文片段。只凭作者分离不能保证名作从未出现在其他训练资料中，也不能保证每部书中的前言、编辑者或固定格式文字均不同。

## 登记步骤

1. 固定 [ORDER.json](ORDER.json) 的 86 个候选及顺序，SHA-256 为 `6ba966cbe578bd9471e703a13afea09317a270a293147ed8a45d21e017fa5de7`。从 GITenberg 查找匹配作者及书名的完整英文作品，多个对应版本优先较小 PG 编号。固定仓库提交，先找 `N-0.txt`，再找 `N.txt`、`N-8.txt`。每个候选只按第一个对应的镜像版本判定。
2. 选用 1920 年前已公开的英语原创作品，按作者去重。逐一交叉核对选中作品的在线 Project Gutenberg 目录和同一提交的 `metadata.yaml`，均标示英文、美国公版。目录标注不保证其他地区权利相同。作品年份为可核对的早期公开或出版年份，连载、首演和单行本可能不同。例如 [An Ideal Husband](https://www.britishlibrary.cn/en/works/oscar-wildes-an-ideal-husband/) 记录 1895 年首演，1899 年出版。年份不表示电子书版本日期。
3. 原始大小含两端界限 100,000 至 500,000 字节。严格 UTF-8 解码，不转码、不改换行。按 Git blob 身份和原始 SHA-256 复核。大小写不敏感地检测行首三个星号和 `START OF THIS PROJECT GUTENBERG` 或 `START OF THE PROJECT GUTENBERG`，END 同理。星号后可有空格。标记行须有结尾三星号，开始、结束标记各唯一。
4. `body_start` 是 START 行末 LF 后第一个字节位置，`body_end` 是 END 标记行首位置。两者均从原始文件开头按零计数，正文取半开区间 `[body_start, body_end)`，保留其间全部空白。要求 `body_bytes = body_end - body_start ≥ 80,000`。这是可复现的字节边界，可能含书名、序言、目录和注释。
5. 按顺序取前 21 个合格独立作者。并发预取曾到第 28 部，超出名额的文件未纳入，后续候选不参与最终判定。入选后未按任何表现调整。最终 [SOURCES.json](SOURCES.json) SHA-256 为 `8d5b508dede99432bfcb7d464df2ca7247bafe4a8cc9cdc1b24d9555e71cc72e`。

## 入选作品与边界

PG 编号链接在线目录，年份链接出版史或书目记录。两列偏移量的单位均为字节。镜像提交、路径、Git blob、原始文件 SHA-256 及语言字段保存在登记表。

| 候选序 | PG | 作者 | 英文作品 | 年份 | 文件大小 | 起点 | 终点 | 正文大小 |
|---:|---:|---|---|---:|---:|---:|---:|---:|
| 1 | [24](https://www.gutenberg.org/ebooks/24) | Willa Cather | O Pioneers! | [1913](https://www.nebraskapress.unl.edu/nebraska/9780803214576/o-pioneers/) | 327,745 | 582 | 308,667 | 308,085 |
| 3 | [19](https://www.gutenberg.org/ebooks/19) | Henry Wadsworth Longfellow | The Song of Hiawatha | [1855](https://books.google.com/books/about/The_Song_of_Hiawatha.html?id=p5kCAAAAYAAJ) | 214,325 | 611 | 195,310 | 194,699 |
| 4 | [54](https://www.gutenberg.org/ebooks/54) | L. Frank Baum | The Marvelous Land of Oz | [1904](https://openlibrary.org/books/OL18079868M/The_Marvelous_Land_of_Oz) | 269,641 | 600 | 250,607 | 250,007 |
| 5 | [172](https://www.gutenberg.org/ebooks/172) | Christopher Morley | The Haunted Bookshop | [1919](https://openlibrary.org/books/OL7238735M/The_Haunted_Bookshop) | 375,241 | 561 | 356,210 | 355,649 |
| 6 | [173](https://www.gutenberg.org/ebooks/173) | Sax Rohmer | The Insidious Dr. Fu-Manchu | [1913](https://sf-encyclopedia.com/entry/rohmer_sax) | 445,268 | 600 | 426,230 | 425,630 |
| 8 | [271](https://www.gutenberg.org/ebooks/271) | Anna Sewell | Black Beauty | [1877](https://www.penguinrandomhouse.com/books/287682/black-beauty-by-anna-sewell/) | 333,282 | 560 | 314,169 | 313,609 |
| 9 | [11438](https://www.gutenberg.org/ebooks/11438) | Algernon Blackwood | The Willows | [1907](https://en.wikipedia.org/wiki/The_Willows_%28story%29) | 132,458 | 537 | 111,847 | 111,310 |
| 11 | [393](https://www.gutenberg.org/ebooks/393) | Henry De Vere Stacpoole | The Blue Lagoon | [1908](https://sf-encyclopedia.com/entry/stacpoole_h_de_vere) | 389,050 | 828 | 369,818 | 368,990 |
| 12 | [885](https://www.gutenberg.org/ebooks/885) | Oscar Wilde | An Ideal Husband | [1895](https://searcharchives.bl.uk/catalog/040-002054408) | 203,814 | 569 | 184,764 | 184,195 |
| 13 | [550](https://www.gutenberg.org/ebooks/550) | George Eliot | Silas Marner | [1861](https://www.cambridge.org/core/books/silas-marner/177AFCB34430686CC5DEA636E7759BDA) | 420,906 | 585 | 401,883 | 401,298 |
| 14 | [619](https://www.gutenberg.org/ebooks/619) | Anthony Trollope | The Warden | [1855](https://www.penguin.co.uk/books/372833/the-warden-by-trollopeanthony/9781857150148) | 426,942 | 594 | 407,895 | 407,301 |
| 15 | [708](https://www.gutenberg.org/ebooks/708) | George MacDonald | The Princess and the Goblin | [1872](https://www.cambridge.org/core/journals/victorian-literature-and-culture/article/george-macdonalds-doors-suspended-telos-and-the-child-believer/2BE883E8862D7E01C47EAC281EDFA4A0) | 301,040 | 603 | 281,950 | 281,347 |
| 17 | [910](https://www.gutenberg.org/ebooks/910) | Jack London | White Fang | [1906](https://search.worldcat.org/title/288492) | 427,340 | 572 | 408,293 | 407,721 |
| 18 | [972](https://www.gutenberg.org/ebooks/972) | Ambrose Bierce | The Devil’s Dictionary | [1911](https://openlibrary.org/works/OL7973273W/The_Devil%27s_Dictionary?edition=ia%3Acollectedworks07bieriala) | 394,044 | 593 | 375,002 | 374,409 |
| 21 | [1906](https://www.gutenberg.org/ebooks/1906) | Samuel Butler | Erewhon | [1872](https://sf-encyclopedia.com/entry/butler_samuel) | 491,146 | 537 | 472,097 | 471,560 |
| 22 | [696](https://www.gutenberg.org/ebooks/696) | Horace Walpole | The Castle of Otranto | [1764](https://www.penguinrandomhouse.com/books/333487/the-castle-of-otranto-by-horace-walpole/) | 241,306 | 665 | 222,360 | 221,695 |
| 23 | [394](https://www.gutenberg.org/ebooks/394) | Elizabeth Gaskell | Cranford | [1853](https://www.cambridge.org/core/books/cranford/5C5F52F00E24ED80766CD91C633D6AD0) | 422,979 | 641 | 404,046 | 403,405 |
| 24 | [97](https://www.gutenberg.org/ebooks/97) | Edwin Abbott Abbott | Flatland | [1884](https://sf-encyclopedia.com/entry/abbott_edwin_a) | 216,630 | 579 | 197,616 | 197,037 |
| 25 | [10002](https://www.gutenberg.org/ebooks/10002) | William Hope Hodgson | The House on the Borderland | [1908](https://sf-encyclopedia.com/entry/hodgson_william_hope) | 306,892 | 614 | 286,262 | 285,648 |
| 26 | [14107](https://www.gutenberg.org/ebooks/14107) | John Meade Falkner | The Lost Stradivarius | [1895](https://shop.bl.uk/products/the-lost-stradivarius?_pos=1&_psq=lost+stradi&_ss=e&_v=1.0) | 301,845 | 593 | 282,777 | 282,184 |
| 27 | [8492](https://www.gutenberg.org/ebooks/8492) | Robert W. Chambers | The King in Yellow | [1895](https://www.loc.gov/item/24022225) | 427,439 | 617 | 408,394 | 407,777 |

## 截至第 27 项的全部排除

[EXCLUSIONS.json](EXCLUSIONS.json) 固定每项对应的提交、元数据标识和排除原因。四部镜像所列权利与严格过滤条件不一致，未继续提取正文。另两部超过文件大小上限，保留长度与哈希。筛除是镜像和规格判断，不作其他版本版权结论。

| 候选序 | PG | 作品 | 原因 |
|---:|---:|---|---|
| 2 | [36](https://github.com/GITenberg/The-War-of-the-Worlds_36/blob/8b08fa3a7cbef117c80b2b437adc46e75c37dbf0/metadata.yaml) | The War of the Worlds | 镜像元数据为 CC BY-NC |
| 7 | [33](https://github.com/GITenberg/The-Scarlet-Letter_33/blob/ab23ba5a4570fd0337e63f6b226be3cfa652ff34/metadata.yaml) | The Scarlet Letter | 镜像元数据为 CC BY-NC |
| 10 | [376](https://github.com/GITenberg/A-Journal-of-the-Plague-Year--13-Written-by-a-Citizen-Who-Continued-All-the-While-in-London_376/blob/80d0f26557592fa9923cdc995eeef425fd88cb17/metadata.yaml) | A Journal of the Plague Year | 原始文件 539,903 字节 |
| 16 | [829](https://github.com/GITenberg/Gulliver-s-Travels_829/blob/1298a0284662e9d2d66ef0b1ce30a895cbe5d1d8/metadata.yaml) | Gulliver’s Travels | 镜像元数据为 CC BY-NC |
| 19 | [77](https://github.com/GITenberg/The-House-of-the-Seven-Gables_77/blob/e15cebd7ca877c137ca39692bcb09f78e74adcbb/metadata.yaml) | The House of the Seven Gables | 原始文件 646,239 字节 |
| 20 | [73](https://github.com/GITenberg/The-Red-Badge-of-Courage_73/blob/d94cd4891b05236335ba8c1c42b723ea9e35ca6f/metadata.yaml) | The Red Badge of Courage | 镜像元数据为 CC BY-NC |

## 复验

使用 Python 3 标准库和相邻的第一批登记表。按每项的 `repo`、`commit`、`path` 获取 GitHub 原始 blob，在本地书目录中保存为 `file` 指定的文件名。按两份清单将 27 个固定提交的 `metadata.yaml` 文件原样放到单独的元数据目录，文件名为 `pg<ID>.yaml`。书目录和元数据目录均不发布。

```bash
python3 -B verify.py /path/to/private_reserve --metadata-root /path/to/private_reserve/metadata
```

运行 [verify.py](verify.py) 会核对固定清单、候选序号、作者和作品去重、文件标识、UTF-8、两端边界与长度。Git SHA-1 按 `blob`、空格、十进制字节数、零字节、原始文件的顺序计算。若提供元数据目录，再核对每个 YAML 的 Git 摘要和三个登记字段。本次完整回执见 [VERIFIED.json](VERIFIED.json)。程序离线运行，不重新联网核对目录或作品史，不重新下载被排除的两份大文件。省略 `--metadata-root` 只验固定清单和选中原文，回执中的元数据核验数为零。
