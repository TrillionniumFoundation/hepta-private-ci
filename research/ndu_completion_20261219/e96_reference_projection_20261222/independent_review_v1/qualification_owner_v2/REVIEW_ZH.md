# E96 小资格 owner v2 差分独审

结论：v1 的 F1 发布接口阻断已在本次固定差分中闭合；没有发现新的确定阻断。实际资格尚未由本审阅执行。Root 仍须根据真实 connector 更新/正常 ref 全内容与 blob 回读填写授权，再唯一派发并核真实 H 终态。

固定目录：/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_review_v2
SOURCE_MANIFEST.json：2058 B，SHA256 0ef695486668ca859cb876f4be3726063f6b94e0aa701d2baeaa95cb192c256f。
V1_TO_V2.patch：9407 B，SHA256 33d73e16a75b00e4f0e12318d141c996f2e6e395b331f744a23d55b22c7847c5。
REQUESTS.json：981 B，SHA256 3c566af0a82a70e36aaea3f6b8957d8c40e48b53fe9f5225ee4995ff0f62effc。

完整读取16个小文本文件并与本manifest逐件大小/SHA核同；第17件190225 B RETAINED_RUNTIME_EXTRA 经 file_info 整件SHA确认与v1已完整读取字节相同。四执行源均全文可读；额外以文本等式核 v1→v2 的实现范围，没有 import、AST、资格、模型、LP、HIA、Native 或进程派发。

## F1 修复核对

publication() 现在消费 observed_commit、source_manifest_sha256、normal_ref_full_content_and_blob_equal is True 和 verified_ref_update_succeeded is True。40位小写commit格式、三个旧包固定commit、四包manifest身份及原own-source完整字节检查保留。删掉了没有真实Git子进程来源的actual_ref.exit_code，不再用connector成功冒充进程退出0；实际H exit0/完整/持久/确认/双EOF门没有删除。

AUTHORIZATION_TEMPLATE 明确保持待填写槽位；两个布尔值必须由Root的真实connector结果投影，不能由作者source-only或本静审推出。schema同步为authorization.v2，原三源实际commit仍完全相同；新增owner commit必须用其实际发布值。

## 实现差量核对

- qualification_owner.py 与v1的完整文本差异严格只有 SOURCE 路径 review_v1→review_v2、AUTH 路径 authorization_v1→authorization_v2；调用、限额、finally、最终inventory和stdout后期限均逐字未动。
- gate 除 publication() 和授权schema以外全部文本逐字相同。
- e96_qual_owner_io.py、e96_qual_owner_saved.py、SOURCE_BUNDLES、RETAINED_RUNTIME、BUDGET_PROPOSAL 与v1逐字相同；EXTRA完整SHA相同。原core/driver/60例均未修改。
- REQUESTS仅同步新source/auth路径与请求描述schema；仍同一个尚未执行的原key/输出根，180s、512MiB、CPU100、nice10不变。不会自动进入science或重放旧任务。
- v2增加REVISION及差分两件，因此完整源码首末门实际为owner17+core11+driver17+qualification12=57个文件；710项运行库/遍、24成功输出文件和16MiB/64文件上限均未变。

本结论继承已封存v1的限定静审范围，包括五个4MiB cap、I17纯时间回调、读首错/关闭错误分列、源码运行库前后核、完整60保存行/17fixture和最终H外部职责。它不是60例实际通过，也不证明真实E96梯度或五项科学验收。
