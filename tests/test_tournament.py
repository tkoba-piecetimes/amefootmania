import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import fetch_playoff
import tournament

JST = tournament.JST


def match(no, home, away, date="2026-12-05", time="12:05", hs=None, as_=None, **kw):
    m = {"no": no, "stage": None, "group": None, "date": date, "time": time, "venue": "競技場",
         "home": home, "home_label": None, "away": away, "away_label": None,
         "home_score": hs, "away_score": as_, "extra_time": False, "pk": None}
    m.update(kw)
    return m


def sample():
    return {
        "id": "x-2026", "name": "全国大会", "nickname": "全国", "full_name": "2026年度 全国大会", "edition": "2026年度",
        "year": 2026, "sport": "American football", "as_of": "2026-12-04T02:21:48+09:00",
        "sources": [{"label": "連盟", "url": "https://example.com/"}],
        "rounds": [
            {"id": "r1", "name": "準決勝", "note": "", "groups": [], "knockout": [
                match(1, "A大学", "B大学", hs=21, as_=13, stage="第1ボウル", date="2026-11-28")]},
            {"id": "r2", "name": "決勝", "note": "", "groups": [], "knockout": [
                match(2, None, None, date="2026-12-20", time="13:45", home_label="【第1ボウル勝者】", away_label="【第2ボウル勝者】")]},
        ],
        "entrants": [{"team": "A大学", "region": "関東", "slot": "関東1位", "qualification": "x", "start_round": "準決勝"}],
    }


class Render(unittest.TestCase):
    def test_placeholders_scores_and_pending(self):
        now = datetime(2026, 12, 4, 20, 0, tzinfo=JST)
        html = tournament.render_sections(sample(), now, team_link=lambda n: "../t/" if n == "A大学" else None)
        self.assertIn("21 - 13", html)
        self.assertIn("【第1ボウル勝者】", html)
        self.assertIn('<a href="../t/">A大学</a>', html)
        late = datetime(2026, 12, 21, 20, 0, tzinfo=JST)
        self.assertIn("結果反映待ち", tournament.results_html(sample(), late, None))

    def test_no_final_row_when_not_a_tournament(self):
        data = sample()
        data["has_final"] = False
        data["next_note"] = "枠は順位確定後に入ります。"
        now = datetime(2026, 12, 4, 20, 0, tzinfo=JST)
        self.assertNotIn("<th>決勝</th>", tournament.overview_html(data))
        self.assertIn("枠は順位確定後に入ります。", tournament.next_html(data, now, None))
        self.assertIn("<th>決勝</th>", tournament.overview_html(sample()))

    def test_load_requires_as_of_and_sources(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "t.json"
            data = sample()
            del data["sources"]
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                tournament.load(p)


def row(date="11/28", t="14:00", venue="競技場", cell="A大学（関東1位）<span class=\"score\">21－13</span>B大学（関西3位）", remark="準々決勝①"):
    return [f"{date}&nbsp;", "土&nbsp;", f"{t}&nbsp;", f"{venue}&nbsp;", cell, f"{remark}&nbsp;"]


class PlayoffParser(unittest.TestCase):
    def test_played_row(self):
        m = fetch_playoff.parse_row(row())
        self.assertEqual((m["date"], m["time"], m["home"], m["home_label"], m["home_score"], m["away_score"], m["away"], m["away_label"]),
                         ("2026-11-28", "14:00", "A大学", "関東1位", 21, 13, "B大学", "関西3位"))

    def test_unplayed_and_placeholder(self):
        m = fetch_playoff.parse_row(row(cell="【長居ボウル勝者】－【Tokyo Bowl勝者】", remark="決勝　大会名"))
        self.assertEqual((m["home"], m["home_label"], m["home_score"]), (None, "【長居ボウル勝者】", None))
        m = fetch_playoff.parse_row(row(cell="日本体育大学（TOP8・8位）－BIG8・1位", remark=""))
        self.assertEqual((m["home"], m["home_label"], m["away"], m["away_label"]), ("日本体育大学", "TOP8・8位", None, "BIG8・1位"))

    def test_unreadable_rows_are_rejected(self):
        with self.assertRaises(ValueError):
            fetch_playoff.parse_row(row(date="未定"))
        with self.assertRaises(ValueError):
            fetch_playoff.parse_row(row(cell="A大学とB大学"))
        with self.assertRaises(ValueError):
            fetch_playoff.parse_row(row()[:5])

    def test_irekae_stage_names_and_medical_league_excluded(self):
        rows = [row(cell="日本体育大学（TOP8・8位）－BIG8・1位", remark=""),
                row(cell="BIG8・8位－2部A/B・1位", remark=""),
                row(cell="2部A/B・7位－3部1位", remark=""),
                row(cell="獨協医科大学<span class=\"score\">8－24</span>東京大学医学部", remark="医科歯科3位決定戦")]
        data = fetch_playoff.build_irekae(rows, datetime(2026, 12, 4, tzinfo=JST))
        stages = [m["stage"] for m in data["rounds"][0]["knockout"]]
        self.assertEqual(stages, ["TOP8・BIG8入替戦", "BIG8・2部入替戦", "2部・3部入替戦"])
        self.assertFalse(data["has_final"])

    def test_wrong_table_count_is_rejected(self):
        with self.assertRaises(ValueError):
            fetch_playoff.build_from_html("<html>表なし</html>", datetime(2026, 12, 4, tzinfo=JST))

    def test_year_rolls_over_after_new_year(self):
        self.assertEqual(fetch_playoff.parse_row(row(date="1/10"))["date"], "2027-01-10")


def score_cell(score):
    return f'成蹊大学（2部B7位）<span class="score">{score}</span><span class="winner">東洋大学（3部D1位）</span>&nbsp;'


class Tiebreak(unittest.TestCase):
    def test_tiebreak_score_forms(self):
        for s in ("20－20(タイブレーク0-3)", "20-20（タイブレーク0－3）", "２０－２０　（ タイブレーク ０ − ３ ）",
                  "20－20 (タイブレイク 0–3)"):
            m = fetch_playoff.parse_row(row(cell=score_cell(s)))
            self.assertEqual((m["home_score"], m["away_score"], m["tiebreak"], m["pk"]), (20, 20, [0, 3], None), s)
            self.assertEqual(tournament.tiebreak_winner(m), "東洋大学")

    def test_normal_score_has_no_tiebreak(self):
        m = fetch_playoff.parse_row(row(cell=score_cell("31－28")))
        self.assertEqual((m["home_score"], m["away_score"], m["tiebreak"]), (31, 28, None))
        self.assertIsNone(tournament.tiebreak_winner(m))

    def test_unreadable_score_is_rejected(self):
        for s in ("20－20(抽選)", "20－20(タイブレーク)", "中止", "21－20(タイブレーク0-3)"):
            with self.assertRaises(ValueError, msg=s):
                fetch_playoff.parse_row(row(cell=score_cell(s)))

    def test_page_shows_tiebreak_and_winner(self):
        m = match(1, "成蹊大学", "東洋大学", hs=20, as_=20, tiebreak=[0, 3])
        html = tournament.match_table([m], datetime(2026, 12, 27, tzinfo=JST), None)
        self.assertIn("20 - 20（タイブレーク 0-3）", html)
        self.assertIn("東洋大学の勝ち", html)
        self.assertNotIn("PK", html)
        self.assertEqual(tournament.score_text(match(2, "A", "B", hs=1, as_=1, pk=[4, 2])), "1 - 1（PK 4-2）")


class FetchFailure(unittest.TestCase):
    def test_failure_keeps_previous_files(self):
        with TemporaryDirectory() as d:
            out = Path(d)
            (out / "national-2026.json").write_text('{"keep": true, "rounds": []}', encoding="utf-8")
            orig_dir, orig_fetch = fetch_playoff.OUT_DIR, fetch_playoff.fetch
            fetch_playoff.OUT_DIR = out
            fetch_playoff.fetch = lambda url: (_ for _ in ()).throw(OSError("接続できません"))
            try:
                self.assertEqual(fetch_playoff.main(), 1)
            finally:
                fetch_playoff.OUT_DIR, fetch_playoff.fetch = orig_dir, orig_fetch
            self.assertTrue(json.loads((out / "national-2026.json").read_text(encoding="utf-8"))["keep"])
            self.assertFalse((out / "irekae-2026.json").exists())

    def test_format_change_keeps_previous_files(self):
        with TemporaryDirectory() as d:
            out = Path(d)
            (out / "irekae-2026.json").write_text('{"keep": true, "rounds": []}', encoding="utf-8")
            orig_dir, orig_fetch = fetch_playoff.OUT_DIR, fetch_playoff.fetch
            fetch_playoff.OUT_DIR = out
            fetch_playoff.fetch = lambda url: "<html>別の形式</html>"
            try:
                self.assertEqual(fetch_playoff.main(), 1)
            finally:
                fetch_playoff.OUT_DIR, fetch_playoff.fetch = orig_dir, orig_fetch
            self.assertTrue(json.loads((out / "irekae-2026.json").read_text(encoding="utf-8"))["keep"])


class RelatedReads(unittest.TestCase):
    def test_tournament_page_has_related_reads_without_holdout_slugs(self):
        import json
        import generate_site as gs
        import related
        hold = related.holdout_slugs()
        articles = [{"slug": f"a{i}", "title": f"全国大会の見どころ{i}", "category": "観戦ガイド", "date": "2026-11-01",
                     "description": "全国大会", "tags": []} for i in range(6)]
        articles += [{"slug": s, "title": "全国大会の比較中記事", "category": "観戦ガイド", "date": "2026-11-01",
                      "description": "全国大会", "tags": []} for s in hold]
        html = gs.tournament_related(["全国"], articles, "../", "")
        self.assertIn("関連する読みもの", html)
        for s in hold:
            self.assertNotIn(f"articles/{s}/", html)


if __name__ == "__main__":
    unittest.main()
