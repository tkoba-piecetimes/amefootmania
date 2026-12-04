import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
import fetch_amefoot_kanto as f

ABBREV = {"A大": ("A大学", "big8", "Aブロック"), "B大": ("B大学", "big8", "Aブロック"),
          "C大": ("C大学", "big8", "Aブロック"), "D大": ("D大学", "big8", "Aブロック")}


def row(day, *cells):
    tds = "".join(f"<td>{c}</td>" for c in cells)
    return f"<tr><td>{day}</td><td>土</td><td>球場</td>{tds}</tr>"


def month_html(rows):
    return f'<h3><span>12月</span></h3><table class="scheduletable">{"".join(rows)}</table>'


def cell(t1, score, t2):
    # 公式の月別日程：消化済みはスコアと勝者の表示が入り、未消化は「－」だけ
    if any(c.isdigit() for c in score):
        return f'{t1} <span class="score">{score}</span> <span class="winner">{t1}</span>'
    return f'{t1} <span class="score">{score}</span> {t2}'


class UpcomingScheduleTest(unittest.TestCase):
    def test_scored_cell_is_skipped(self):
        html = month_html([row("12/5", cell("A大", "20－33", "B大"), cell("C大", "－", "D大"))])
        got = f.parse_upcoming_schedule(html, ABBREV, 2026)
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["home"], got[0]["away"]), ("C大学", "D大学"))
        self.assertEqual(got[0]["status"], "scheduled")

    def test_empty_cell_is_skipped(self):
        html = month_html([row("12/5", '<span class="score">－</span>')])
        self.assertEqual(f.parse_upcoming_schedule(html, ABBREV, 2026), [])


class RedirectsTest(unittest.TestCase):
    def m(self, mid, date, home, away, status):
        return {"id": mid, "date": date, "home": home, "away": away, "status": status}

    def test_removed_scheduled_points_to_same_day_pair(self):
        old = [self.m("old", "2026-10-03", "青山学院大学（A3位）", "専修大学（A1位）", "scheduled")]
        new = [self.m("new", "2026-10-03", "青山学院大学", "専修大学", "played")]
        self.assertEqual(f.build_redirects(old, new, {}), {"old": "new"})

    def test_kept_and_played_are_not_redirected(self):
        old = [self.m("a", "2026-12-05", "X", "Y", "scheduled"),
               self.m("b", "2026-10-03", "P", "Q", "played")]
        new = [self.m("a", "2026-12-05", "X", "Y", "scheduled")]
        self.assertEqual(f.build_redirects(old, new, {"k": "v"}), {"k": "v"})


if __name__ == "__main__":
    unittest.main()
