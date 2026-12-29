# Root 的实际接续顺序

1. 完整独审本包与data生产者最终源。使用delivery的正式source-install请求，
   检查实际完整INSTALL_RESULT/normal；安装不等于读回运行。
2. 等data生产者自己的真实terminal。若失败，本包拒绝作为成功reader运行；
   失败前缀研究另立profile，不修改这里的全成功合取。
3. 把完整data SOURCE_ORIGINALS.zip、四actual normal原封套放到INPUT模板路径。
   用实际archive/report/receipt whole pins填充INPUT；大归档保留data原位置。
   root另核normal及原件全局关系/现场资源，并填写六true及actual_origin_records。
4. 运行已冻 `controls/BUILD_REQUEST.py --source <installed source_package>
   --source-sha <本包MF> --input <完整INPUT草稿> --review <真实review>
   --output <reader root>/finalized_metadata_v1`。此步只生成请求，不启动reader。
5. Root审生成的请求，正式启动一次。key不变；未知终态先对账，不新key重试。
6. 核reader完整normal、receipt、ARCHIVE_REPORT及完整RESULT/PROCESS。
   保留任何负结果与原始失败前缀。报告实际scopes/branches，不能预填最大矩阵已发生。

提供路径不表示远端文件已存在。`templates/INPUT.template.json`与review故意留null/false；
本源作者未运行任何以上步骤。当前实际数据为null，不预填J/H或owner接受结果。

V1R1限定：root为原data20e143 producer创建normal时，必须原样保留inner normal，
只用本版508B原wrapper包裹，并固定CPU23。reader的新key/root以
`ndu-iterative-J-saved-reader-29c21622-v1r1`结尾；生产者的data-v1 key/root不改变。
真实producer的四原normal仍必须完整读取并由root核准；本修改不生成任何成功状态。
