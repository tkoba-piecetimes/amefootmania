import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import fetch_amefoot_kanto as f

TEAMS = ["A大学", "B大学", "C大学", "D大学"]
DATE_HTML = '<h3><span>12月</span></h3><table class="scheduletable"></table>'


def league_html(games=6):
    """TOP8・BIG8の総当たり表。games は各リーグで結果の入っている試合数。"""
    sections = []
    for i, name in enumerate(("TOP8", "BIG8")):
        row = lambda cells: "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
        rows = [row([""] + TEAMS + ["勝敗", "勝点", "順位", "順列"])]
        left = games
        for a, team in enumerate(TEAMS):
            cells = []
            for b in range(len(TEAMS)):
                if b > a and left:
                    cells.append("21○0")
                    left -= 1
                else:
                    cells.append("")
            rows.append(row([team] + cells + ["0-0", "0", "1", str(a + 1)]))
        sections.append(f'<section class="result_list" id="result_team_{i}"><h3><span>{name}</span></h3>'
                        f'<table class="scheduletable">{"".join(rows)}</table></section>')
    return "".join(sections)


class LeagueFetchTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for p in (mock.patch.object(f, "DATA_DIR", self.dir),
                  mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "", "GITHUB_STEP_SUMMARY": ""})):
            p.start()
            self.addCleanup(p.stop)

    def run_main(self, current=None, history=None, date_html=DATE_HTML):
        """None はふつうの内容、例外は取得の失敗。"""
        def fake(url):
            if url.endswith("result_date/"):
                got = date_html
            elif url.endswith(f"season={f.CURRENT_SEASON}"):
                got = league_html() if current is None else current
            else:
                got = league_html() if history is None else history
            if isinstance(got, Exception):
                raise got
            return got
        err = io.StringIO()
        with mock.patch.object(f, "fetch", fake), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(err):
            return f.main(), err.getvalue()

    def snapshot(self, pattern="*/*.json"):
        return {p.relative_to(self.dir).as_posix(): p.read_bytes() for p in self.dir.glob(pattern)}

    def test_success_writes_all_files(self):
        self.assertIsNone(self.run_main()[0])
        self.assertEqual(len(self.snapshot()), 8)
        self.assertEqual(len(self.snapshot("*/history/*.json")), 6)
        m = json.loads((self.dir / "top8/matches.json").read_text(encoding="utf-8"))
        self.assertEqual((len(m), m[0]["home"], m[0]["home_score"], m[0]["status"]), (6, "A大学", 21, "played"))

    def assert_current_kept(self, message, **kw):
        self.run_main()
        before = self.snapshot()
        code, err = self.run_main(**kw)
        self.assertEqual(code, 1)
        self.assertIn(message, err)
        self.assertEqual(self.snapshot(), before)

    def test_current_fetch_failure_keeps_files(self):
        self.assert_current_kept("当季の取得に失敗", current=OSError("down"))

    def test_result_date_failure_keeps_files(self):
        self.assert_current_kept("result_date/ の取得に失敗", date_html=OSError("down"))

    def test_result_date_format_change_keeps_files(self):
        self.assert_current_kept("月別の表がありません", date_html="<html></html>")

    def test_no_blocks_keeps_files(self):
        self.assert_current_kept("6件から0件", current="<html></html>")

    def test_big_drop_keeps_files(self):
        self.assert_current_kept("6件から2件", current=league_html(2))

    def test_half_is_still_written(self):
        self.run_main()
        self.assertIsNone(self.run_main(current=league_html(3))[0])

    def test_empty_is_written_when_previous_is_empty_or_old_season(self):
        self.assertIsNone(self.run_main(current="<html></html>")[0])
        self.assertIsNone(self.run_main(current="<html></html>")[0])
        self.run_main()
        with mock.patch.object(f, "CURRENT_SEASON", f.CURRENT_SEASON + 1):
            self.assertIsNone(self.run_main(current="<html></html>")[0])
        self.assertEqual(json.loads((self.dir / "top8/matches.json").read_text(encoding="utf-8")), [])

    def test_all_history_failures_are_nonzero_and_keep_files(self):
        self.run_main()
        before = self.snapshot("*/history/*.json")
        for bad in (OSError("down"), "<html></html>", league_html(1)):
            self.assertEqual(self.run_main(history=bad)[0], 1)
            self.assertEqual(self.snapshot("*/history/*.json"), before)


if __name__ == "__main__":
    unittest.main()
