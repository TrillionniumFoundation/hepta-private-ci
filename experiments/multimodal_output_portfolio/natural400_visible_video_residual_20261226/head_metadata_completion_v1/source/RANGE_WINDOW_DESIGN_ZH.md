# 有界 MP4 随机访问的一秒窗口：下一 profile 设计，尚未执行

## 本轮边界

当前补全程序只发后15条HEAD；本方案没有可执行媒体GET入口，也没有下载任何MP4。原16个源及顺序不变。首源P25_05整文件5,614,967,064B，超旧512MiB准入；不能通过放宽旧文件界把旧失败改为成功。

HEAD用于表示元数据，不能靠它验证媒体内容；Accept-Ranges仅是服务器声明，之后仍须核实际206/Content-Range。条件Range使用强ETag与If-Match，变化应得到失败而非悄悄接收新对象。依据：RFC9110 §9.3.2、§13.1.1、§14.2–14.4。
https://www.rfc-editor.org/rfc/rfc9110.html

## 明确的新首个范围

建议先固定原index0 P25_05验证一个窗口，不另挑较小/较容易的视频；其余15继续保留原选择，不能把一个窗口成功称作16源全部完成。

时间必须绑定原冻结的媒体适配器窗口约定。若该约定尚未确定t0，应在任何媒体读取前另行冻结一个确定规则（例如首个[0,1)秒），不能先看内容/目标再选。当前文档不伪称已经核对旧适配器的完整取窗规则。窗口确定、parser/decoder依赖与完整源码发表是实际Range运行的先决条件。

建议新首个窗口上限：64个单Range GET、累计index原字16MiB、累计sample原字64MiB、总接收80MiB、单Range最多4MiB、同一时间只一个请求。初步正常墙钟600s/1CPU/1GiB，原字/归档预算另随实际decoder闭包固定。这是新候选的有限资源建议，不是已经执行的预算或保证成功的证明；超界保留前缀后停止，不回退整文件下载。

## HTTP完整性

1. 使用新HEAD表中同一源的确切URL、总长度和强ETag。强ETag缺失或只有W/弱标签时，首版拒绝建立跨请求一致对象，不自动改用较弱日期规则。
2. 所有请求明确Accept-Encoding: identity、Range: bytes=a-b、If-Match: <原强ETag>；禁redirect和重试。区间由已绑定索引计算，满足0≤a≤b<HEAD长度。
3. 每个返回先保存status、URL、完整解析headers和已返回原字。仅接受206、完全匹配的Content-Range及总长、所需字节数、同ETag和identity编码。200、412、416、重定向、冲突重复长度、截短或多余字节都终止该版本。
4. 对返回200不读取完整body；保留headers后关闭。服务器可能仍发送网络字节，这不等于应用读取了整文件。每次read的实际返回立即写入.part前缀，随后才检查界限；失败prefix有实际长度/SHA和完成标记。
5. 保存每段的a/b、实际长度、SHA256、ETag、原HEAD身份、请求/返回时序。重复/重叠区间若出现须逐字一致；累计预算按实际收到字节计，不能用去重后的量抵消网络费用。

ETag是HTTP对象版本验证器，不是publisher MD5，也不保证是内容哈希。逐段SHA只认证接收的这些字节。完整MP4 SHA256与publisher MD5仍为未验证/null，不能把fragment或重封装clip的SHA写入原media_sha256。首HEAD的ETag "\"59e0dc51-14ead9918\"" 尤其不能冒称32位MD5。

## 有界索引与样本计划

首版只接受预先声明的非fragmented、未加密、内嵌数据引用的MP4子集。先按top-level box的声明大小做稀疏header读取；严格校验32/64位size、offset加法、EOF和box数，跳过mdat而不读取其全部内容。moov必须完整落在16MiB索引预算内；不从文件里盲搜字符串moov作为可信边界。fragmented moof/mvex、外部dref、加密或未支持edit/codec立即停在保存的明确不支持结果，不假装普通moov计划可覆盖。

完整读取实际track的stsd/stts/ctts/stss/stsc/stsz或stz2/stco或co64，以及mdhd/elst/tkhd所需字段；逐项检长度、单调/范围、sample/chunk对应、总字节边界。视频metadata中的duration×fps不是实际frame_count，不能用它制造帧索引。

按实际时间基和composition timestamp选定[t0,t0+1s)的presentation samples。必须包含该窗口所需的前置随机访问点和全部decode-order依赖；不能把任意字节区间叫可解码一秒片段。对于初版AVC子集，可要求入口sample实际含IDR且SPS/PPS可用，再从该入口按解码顺序供入到最后目标sample所需位置；B-frame的PTS/DTS与edit必须明确处理。所需lead-in或数据超过预算则停止，不在同次任务调上限。

W3C的ISO BMFF流格式将初始化信息和媒体片段分开，并以符合规范的随机访问点定义可随机进入的位置；它不是非fragmented全ISO规范的替代。首版parser必须按自己的明确受限格式逐字段验证。
https://www.w3.org/TR/mse-byte-stream-format-isobmff/

## 解码与派生物身份

取回的range是原对象的带偏移片段集合，不能仅拼接后称为原始完整MP4。后续decoder需锁定实际版本/binary、时间选择和尺寸转换；使用受控本地已取字节或明确的有限AVIO，不给ffmpeg/ffprobe直接原URL，以免工具隐式GET/seek绕过预算。

若重封装成一个可播放clip，它是派生文件：保存原sample字节SHA、sample号、PTS/DTS、映射表与新container SHA；不把新SHA当publisher对象身份。解码输出、裁剪/缩放/采样属于另一级派生原件，必须独立留存。当前只做元数据，不声明这些步骤已实现或合格。

## 下一步资格条件

真正Range源冻结前，先给纯合成box/时间表/短读/200忽略Range/ETag变化/跨界/不可支持fragment/写入中断等有限固定case和完整失败保全计划；不沿用本轮HEAD观察作为Range或decoder资格。随后实际仅首个固定源/一个固定窗口，不读取annotations或targets、不训练、不重选。只有根审阅发布后才运行媒体GET。
