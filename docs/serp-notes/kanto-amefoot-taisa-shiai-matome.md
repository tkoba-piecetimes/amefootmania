# SERP分析メモ: 関東学生アメフト 大差の試合まとめ（K企画・公開データ集計）

- 作成日: 2026-12-25
- 類型: K（企画・公開データ集計）。KW在庫のP・H主要項目は既存記事で消化済み（content/articles の全件確認済み）のため、既存「接戦の試合まとめ」の対になる企画として採用。カニバリ確認: sessen-shiai-matome（7点差以内）、heikin-tokuten-shitten-ranking（平均得点・失点）とは検索意図が別（点差の大きい試合の一覧・完封）
- 狙いKW: 関東学生アメフト 大差 / 完封 試合 / TOP8 点差

## 確認した事実（一次情報）

- KCFA星取表 2024・2025・2026（https://www.kcfa.jp/result_team/?season=YYYY）: TOP8各28試合のスコアを突合し、21点差以上＝2024年6・2025年11・2026年9（計26）、完封＝2025年3試合を確認
- 2026年度最終順位: 法政7-0、立教6-1、早稲田・明治・中央4-3、慶應・東大・日体1-6（KCFA星取表）
- 2025年度: 早稲田7-0、2024年度: 法政7-0（KCFA星取表）
- KCFA順位順列決定方法（https://www.kcfa.jp/rankingmethod/）: 勝ち点3/1/0、順列は勝ち数→当該校間勝ち点→不戦敗→当該校間得失点差→直接対戦→抽選、タイブレーク得点は得失点差に含めない
- BIG8: 2024年度の完封4試合（青学51-0神奈川、日体44-0成蹊、青学7-0帝京、日体10-0帝京）、2026年度の最大点差は日大53-3東海（50点）・日大44-0青学・日大49-7専修（KCFA星取表で確認）。BIG8の21点差以上件数・完封件数は data/leagues/big8 の編集部集計
- 集計元: data/leagues/top8/history/2024.json・2025.json・matches.json（2026年12月25日時点で28試合消化）

## SERP所見（WebSearch「関東学生アメフト 大差 試合 点差 完封 TOP8 一覧 過去」）

1. 上位は spaia・早稲田大学競技スポーツセンターなどの個別試合レポート。試合単位の記事が中心で、シーズン横断の大差・完封の一覧や点差の分布は見当たらない
2. 「歴代の最大点差」「完封の記録」をまとめた資料は検索結果になかった（KCFA公式は星取表のみで点差の集計はない）
3. 差別化点: 公式結果PDFにひも付いた全26試合の一覧、年度別の点差の分布（4区分）、完封3試合、チーム別の大差勝ち・負け、点差が順位に影響する条件（当該校間の得失点差のみ）。サンプルが小さい点を明記し、チームの強弱の断定はしない

## 内部リンク先（一次データ）

- site/top8/standings, schedule, records, clubs/<slug>, matches/<id>（2026年分）、site/big8/standings, schedule
- 関連記事: kanto-amefoot-sessen-shiai-matome, kanto-amefoot-junihyo-guide, kanto-amefoot-tsusan-shoritsu-guide, kanto-amefoot-heikin-tokuten-shitten-ranking, top8-big8-guide, amefoot-stadium-guide, amefoot-tiebreak-rule-guide

## 備考

- 一次情報バンク（docs/primary-sources/）は本リポに存在しないため、取材由来の一次情報は使っていない（データ記事のため公式結果が一次情報）
- 2026年度は全節終了のため、リライト不要。次シーズン終了後に年度を追加して更新
