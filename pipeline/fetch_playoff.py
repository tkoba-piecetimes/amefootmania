# -*- coding: utf-8 -*-
"""関東学生アメリカンフットボール連盟（kcfa.jp）の「ポストシーズンゲーム」ページから、
全日本大学選手権（全ラウンド・甲子園ボウルまで）と、TOP8・BIG8などの入替戦の日程・結果を取得し、
data/tournaments/national-2026.json と data/tournaments/irekae-2026.json に保存する。

データ出典: https://www.kcfa.jp/playoff/?season=2026
（関東開催分に限らず、全国の全ラウンドが1つの表に載る。入替戦は「順位決定戦・チャレンジマッチ・入れ替え戦」の表）

失敗したとき（接続できない・形式が変わった）は、既存のJSONを書き換えずに非0で終了する。
GitHub Actions では注意（::error::）とジョブの要約にも出す。ワークフローはサイトの公開まで進めてから
ジョブを失敗にする。ページには最後に取得できた内容と、その確認日時（as_of）が表示される。
"""
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

from common import fetch

JST = timezone(timedelta(hours=9))
SEASON = 2026
URL = f"https://www.kcfa.jp/playoff/?season={SEASON}"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "tournaments"
SOURCES = [{"label": "関東学生アメリカンフットボール連盟 ポストシーズンゲーム（全日本大学選手権・入替戦の日程と結果）", "url": URL}]

ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
CELL_RE = re.compile(r"<td>(.*?)</td>", re.S)
SCORE_RE = re.compile(r'<span class="score">(.*?)</span>', re.S)
SIDE_RE = re.compile(r"^(.+?)（(.+)）$")
DASH = r"\s*[-‐‑–—−]\s*"
# 「21－13」「20－20(タイブレーク0-3)」。全角の数字・記号は NFKC で半角にそろえてから当てる
SCORE_TEXT_RE = re.compile(rf"^(\d+){DASH}(\d+)(?:\s*\(\s*タイブレ[ーイ]ク\s*:?\s*(\d+){DASH}(\d+)\s*\))?$")
ROUND_RE = re.compile(r"^(1回戦|2回戦|準々決勝|準決勝|決勝)\s*(.*)$")
CIRCLED = {"①": "第1試合", "②": "第2試合", "③": "第3試合", "④": "第4試合"}
REGION_ORDER = ["北海道", "東北", "関東", "北陸", "東海", "関西", "中四国", "九州"]
ROUND_ORDER = ["1回戦", "2回戦", "準々決勝", "準決勝", "決勝"]
NATIONAL_NOTE = {
    "1回戦": "地区代表どうしが対戦する最初のラウンド。",
    "2回戦": "1回戦の勝者と、2回戦から出場する地区の代表が対戦する。",
    "準々決勝": "関東・関西の上位校が加わり、8校で行う。",
    "準決勝": "長居ボウル（関西）と Tokyo Bowl in Kawasaki（関東）の2試合。",
    "決勝": "準決勝の勝者2校が、阪神甲子園球場の甲子園ボウルで対戦する。",
}


def text(html):
    return unescape(re.sub(r"<[^>]+>", "", html)).replace(" ", " ").replace("　", " ").strip()


def parse_side(s):
    """「法政大学（関東1位）」→ (校名, 枠の説明)。「BIG8・1位」「【長居ボウル勝者】」のような未確定の枠は (None, 文字列)。"""
    s = s.strip()
    m = SIDE_RE.match(s)
    if m and "・" not in m.group(1) and not re.search(r"勝者|\d位", m.group(1)):
        return m.group(1), m.group(2)
    return None, s


def parse_score(s):
    """スコア欄 → (home, away, タイブレークの [home, away] または None)。読めない形は ValueError。"""
    m = SCORE_TEXT_RE.match(unicodedata.normalize("NFKC", s).strip())
    if not m:
        raise ValueError(f"スコアを読めません: {s}")
    hs, as_ = int(m.group(1)), int(m.group(2))
    if m.group(3) is None:
        return hs, as_, None
    if hs != as_:
        raise ValueError(f"同点でないのにタイブレークの点があります: {s}")
    return hs, as_, [int(m.group(3)), int(m.group(4))]


def parse_row(cells, year=SEASON):
    """日付・曜・時間・会場・対戦・備考 の1行。"""
    if len(cells) != 6:
        raise ValueError(f"列数が想定と違います: {len(cells)}")
    d = re.match(r"^(\d{1,2})/(\d{1,2})$", text(cells[0]))
    t = re.match(r"^(\d{1,2}):(\d{2})$", text(cells[2]))
    if not d or not t:
        raise ValueError(f"日付・時間を読めません: {text(cells[0])} {text(cells[2])}")
    month, day = int(d.group(1)), int(d.group(2))
    iso = f"{year if month >= 4 else year + 1}-{month:02d}-{day:02d}"
    cell = cells[4]
    sm = SCORE_RE.search(cell)
    hs = as_ = tiebreak = None
    if sm:
        left, right = text(cell[:sm.start()]), text(cell[sm.end():])
        hs, as_, tiebreak = parse_score(text(sm.group(1)))
    else:
        parts = text(cell).split("－")
        if len(parts) != 2:
            raise ValueError(f"対戦カードを読めません: {text(cell)}")
        left, right = parts
    (hn, hl), (an, al) = parse_side(left), parse_side(right)
    return {"date": iso, "time": f"{int(t.group(1)):02d}:{t.group(2)}", "venue": text(cells[3]) or None,
            "home": hn, "home_label": hl, "away": an, "away_label": al,
            "home_score": hs, "away_score": as_, "extra_time": False, "pk": None, "tiebreak": tiebreak,
            "remark": text(cells[5])}


def build_national(rows, now):
    matches = []
    for no, cells in enumerate(rows, 1):
        m = parse_row(cells)
        rm = ROUND_RE.match(m.pop("remark"))
        if not rm:
            raise ValueError(f"ラウンド名を読めません: {cells[5]}")
        rest = rm.group(2).strip()
        m.update(no=no, round=rm.group(1), stage=CIRCLED.get(rest, rest) or None, group=None)
        matches.append(m)
    rounds = []
    for name in ROUND_ORDER:
        ms = [{k: v for k, v in m.items() if k != "round"} for m in matches if m["round"] == name]
        if ms:
            rounds.append({"id": f"r{ROUND_ORDER.index(name) + 1}", "name": name, "note": NATIONAL_NOTE[name],
                           "groups": [], "knockout": ms})
    if [r["name"] for r in rounds] != ROUND_ORDER:
        raise ValueError(f"ラウンドが揃っていません: {[r['name'] for r in rounds]}")
    # 出場校: 対戦カードの（地区）表記から。最初に出るラウンドも記録する
    ents, seen = [], {}
    for r in rounds:
        for m in r["knockout"]:
            for side in ("home", "away"):
                team, label = m[side], m[f"{side}_label"]
                if team and label and team not in seen:
                    region = re.sub(r"\d位$", "", label)
                    seen[team] = len(ents)
                    ents.append({"team": team, "region": region, "slot": label if label != region else "代表",
                                 "qualification": f"{label}代表", "start_round": r["name"]})
    if not 10 <= len(ents) <= 16 or any(e["region"] not in REGION_ORDER for e in ents):
        raise ValueError(f"出場校の地区表記が想定と違います: {[(e['team'], e['region']) for e in ents]}")
    ents.sort(key=lambda e: (REGION_ORDER.index(e["region"]), e["slot"]))
    return {
        "id": "national-2026", "name": "全日本大学アメリカンフットボール選手権", "nickname": "全日本大学選手権",
        "full_name": f"{SEASON}年度 全日本大学アメリカンフットボール選手権（決勝は毎日甲子園ボウル）",
        "edition": f"{SEASON}年度", "year": SEASON, "sport": "American football",
        "organizer": "日本学生アメリカンフットボール協会", "entrant_unit": "校", "start_word": "キックオフ",
        "as_of": now.isoformat(timespec="seconds"), "sources": SOURCES, "rounds": rounds, "entrants": ents,
    }


def irekae_stage(m):
    labels = " ".join(filter(None, (m["home_label"], m["away_label"])))
    if "TOP8" in labels:
        return "TOP8・BIG8入替戦"
    if "BIG8" in labels:
        return "BIG8・2部入替戦"
    return "2部・3部入替戦"


def build_irekae(rows, now):
    ms = []
    for cells in rows:
        m = parse_row(cells)
        remark = m.pop("remark")
        if "医科歯科" in remark:   # 医科歯科リーグの順位決定戦は入替戦ではない
            continue
        ms.append(dict(m, stage=irekae_stage(m), group=None))
    for no, m in enumerate(sorted(ms, key=lambda x: (x["date"], x["time"])), 1):
        m["no"] = no
    if not ms:
        raise ValueError("入替戦の試合が見つかりません")
    return {
        "id": "irekae-2026", "name": "関東学生リーグ 入替戦", "nickname": "入替戦",
        "full_name": f"関東学生アメリカンフットボールリーグ {SEASON}年度 入替戦（TOP8・BIG8・2部・3部）",
        "edition": f"{SEASON}年度", "year": SEASON, "sport": "American football",
        "organizer": "関東学生アメリカンフットボール連盟", "has_final": False,
        "next_note": "「BIG8・1位」などの枠は、リーグの順位が確定した後に連盟の発表で校名が入ります。",
        "as_of": now.isoformat(timespec="seconds"), "sources": SOURCES,
        "rounds": [{"id": "irekae", "name": "入替戦", "note": "", "groups": [], "knockout": sorted(ms, key=lambda x: (x["date"], x["time"], x["no"]))}],
        "entrants": [],
    }


def build_from_html(html, now):
    tables = re.findall(r'<table class="scheduletable">(.*?)</table>', html, re.S)
    if len(tables) != 2:
        raise ValueError(f"表の数が想定（全日本大学選手権・入替戦の2つ）と違います: {len(tables)}")
    rows = [[CELL_RE.findall(r) for r in ROW_RE.findall(t)] for t in tables]
    rows = [[c for c in t if c] for t in rows]
    return build_national(rows[0], now), build_irekae(rows[1], now)


def finished(path, final_check):
    try:
        return final_check(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return False


def report_failure(e):
    """失敗を標準エラー・Actions の注意・ジョブの要約に出す。"""
    msg = " ".join(f"全日本大学選手権・入替戦のデータ取得に失敗。前回の内容を残します: {e}".split())
    print(f"[warn] {msg}", file=sys.stderr)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error title=入替戦・全日本大学選手権の取り込み失敗::" + msg.replace("%", "%25"))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### 取り込み失敗\n\n{msg}\n")


def main(now=None):
    nat_path, irk_path = OUT_DIR / "national-2026.json", OUT_DIR / "irekae-2026.json"
    nat_done = finished(nat_path, lambda d: d["rounds"][-1]["knockout"][-1].get("home_score") is not None)
    irk_done = finished(irk_path, lambda d: all(m.get("home_score") is not None for m in d["rounds"][0]["knockout"]))
    if nat_done and irk_done:
        print("[playoff] 全日本大学選手権・入替戦とも終了済みのため取得を省略")
        return
    now = now or datetime.now(JST)
    try:
        nat, irk = build_from_html(fetch(URL), now)
    except Exception as e:  # 取得・解析の失敗時は既存のJSONを残す
        report_failure(e)
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for path, data in ((nat_path, nat), (irk_path, irk)):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = lambda d: sum(len(r["knockout"]) for r in d["rounds"])
    played = lambda d: sum(1 for r in d["rounds"] for m in r["knockout"] if m["home_score"] is not None)
    print(f"[playoff] 全日本大学選手権 {n(nat)}試合（結果あり{played(nat)}）・出場{len(nat['entrants'])}校 / "
          f"入替戦 {n(irk)}試合（結果あり{played(irk)}）を保存（確認 {nat['as_of']}）")


if __name__ == "__main__":
    sys.exit(main())
