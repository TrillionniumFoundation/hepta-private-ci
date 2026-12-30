# 可达裁剪稿的精确修订闭合

本追加审阅只覆盖 31fb7422→acefc370 的四块差分；原 peer 不改。当前正文16,721 B，SHA256 acefc3700182b4a8f6721187b41dafb3cb021b321a88e2581170d314ffc9924f。

1. 父理论文件名改为 ROOT_EXPOSURE_THEORY_ZH.md，与217ade manifest实际条目一致。
2. root前缀明确为 row.fees['root']=10P+common，flow为refine+4P；费用位置和原等式未变。
3. H(t)插值全族同cash盒归纳完整加入。child现金b'=b-d-f-i，flow下界=-gamma*b-(1-gamma)*(d+i)>=-b，末步条件b>=d+i由合法现金成立；没有引用盒外保序。
4. 初始固定mu的两项q上下界和总和约束给 (81 maxE+47 minE)/128，取min不会归一化barw；这是有效附加界。

四项准确闭合先前澄清；未发现新数学问题。没有更改217ade/e322或任何实现，未执行函数/H/科学/Git；当前只为精确理论修订同行审阅，不是实际资格。
