# B2 revision_02：终态字节门窄复核

## 结论

F1在本次已读源码中闭合，未发现新增确定阻断。本结论是SOURCE ONLY独审，不是下载成功、安装准入或实际H通过。原B失败和B2 v1静态阻断保持原件。

完整读取新11件85870 B，MF1786 B / 1039e39b596a27206403de500ae87b807b799ccafb1d93377ca4dd0495046e17。首末全文、版本、SHA和EOF均一致；全部manifest pins相等。原v1九件及四依赖的完整审阅见相邻segmented_v1三件报告，未重复读取132MB partial、发HTTP或启动H。

## 精确修订

resume_common.py为16024 B / 68fb279e9857aa976eac70f3f6ea4492d1b5192cc1ed2a62d79aca678cb15efc。finish先完成原末次完整hash，保存实际MANIFEST，再仅在passed=true分支核：range恰RESULT.json和唯一torch-rangeNN.bin，后者bytes/SHA等于result.segment；complete恰RESULT.json和result.archives十二成员，每件bytes/SHA相等。MF不含自身，集合比较位置正确。

此门失败进入既有failure路径，保留已保存的实际MF，并尽可能写FINALIZATION_FAILED和返回1。先前RESULT仍可能带阶段内passed=true，但明确是provisional，不能单独准入；Root仍需真实H0/全部终态与双EOF。原正常失败路径跳过成功pin门，保留partial和首错，不将不完整段强行改成成功。

纯文本严格应用五文件六hunk、15增/5删，全文件恰等新源。common反去新增10行及source根更名后逐字等v1；entry/REQUEST只改source根，admission、原协议、AUTH模板逐字不变。其余文档新增v1保留说明；没有扩大读取、时间、内存、HTTP、输出或模型权限。

## 来源与实际前件

r03仍先读完整固定partial，再复制3735552 B原片段、请求唯一4653056 B后缀，组成原8388608 B并核原完整段SHA。新后缀未预知SHA不会绕开整段门。r04–r11和complete仍各需真实前段H/RESULT/MF，不由本次静审或空AUTH生成未来成功。

新source revision_02使用尚未执行的原新output/key，这是未派发候选的源码替换，不重放原B失败。只允许Root先单独决定r03；其余顺序、吞吐及费用待真实前件，当前没有预测成功或总完成时间。

原本地读预约、首错/close、原输入首末SHA、每段240/210/230秒、complete600/540/580秒、完整输出和stdout后deadline保持。阶段C仍不授权，原科学五门和数据均未触及。

## 审阅边界

本轮0 candidate/import/AST/H/HTTP/安装/模型/Git。现有准确差分已消除F1；实际服务器、吞吐、文件可用性和真实终态只有Root的新有界请求可以确认。完整读身份与机械差分结果见READ_IDENTITIES.json。
