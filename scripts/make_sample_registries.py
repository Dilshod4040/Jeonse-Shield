"""Generate the 20 SYNTHETIC test cases used for the demo and the evaluation.

Outputs
  data/synthetic/cases.json        ground truth (expected entries, value, label)
  data/synthetic/comparables.json  simulated real-transaction data per address
  data/synthetic/pdf/S01.pdf ...   registry-style PDFs (등기사항전부증명서 layout)

All names, addresses and numbers are invented. Run (needs playwright):
  python scripts/make_sample_registries.py
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "synthetic"
M = 1_000_000
ANALYSIS_DATE = "2026-12-01"

# Each case: entries are (section, type, date, amount_krw, holder, cancels_rank)
# Labels follow the HUG/MOLIT checklist logic documented in docs/risk_rules_table.md.
CASES = [
    dict(id="S01", district="강서구 화곡동", bld="다세대", area=38.5, deposit=150, value=280, label="safe",
         flags=[], note="No debt, low ratio", owner_since="2018-04-12", entries=[]),
    dict(id="S02", district="마포구 망원동", bld="오피스텔", area=29.8, deposit=120, value=300, label="safe",
         flags=[], note="Small mortgage", owner_since="2017-09-01",
         entries=[("을구", "근저당권설정", "2021-06-15", 60, "주식회사신한은행", None)]),
    dict(id="S03", district="은평구 불광동", bld="다세대", area=45.1, deposit=140, value=300, label="caution",
         flags=[], note="Ratio ~75%", owner_since="2016-02-20",
         entries=[("을구", "근저당권설정", "2022-03-03", 84, "주식회사국민은행", None)]),
    dict(id="S04", district="강서구 등촌동", bld="다세대", area=41.0, deposit=200, value=250, label="danger",
         flags=[], note="Proposal worked example (116%)", owner_since="2020-11-30",
         entries=[("을구", "근저당권설정", "2023-01-10", 90, "OO새마을금고", None)]),
    dict(id="S05", district="관악구 신림동", bld="오피스텔", area=26.4, deposit=110, value=260, label="danger",
         flags=["신탁"], note="Trust registration", owner_since="2019-07-07",
         entries=[("갑구", "신탁", "2024-08-19", None, "수탁자 주식회사한국토지신탁", None)]),
    dict(id="S06", district="양천구 신월동", bld="다세대", area=48.2, deposit=150, value=310, label="danger",
         flags=["압류"], note="Tax seizure", owner_since="2015-05-05",
         entries=[("갑구", "압류", "2026-06-02", None, "권리자 국 처분청 양천세무서", None)]),
    dict(id="S07", district="구로구 개봉동", bld="다세대", area=52.0, deposit=160, value=330, label="danger",
         flags=["가압류"], note="Provisional seizure by creditor", owner_since="2018-10-10",
         entries=[("갑구", "가압류", "2026-09-14", 45, "채권자 박OO", None)]),
    dict(id="S08", district="동작구 상도동", bld="다세대", area=44.7, deposit=160, value=300, label="safe",
         flags=[], note="Old mortgage cancelled (말소)", owner_since="2014-03-03",
         entries=[("을구", "근저당권설정", "2019-02-11", 150, "주식회사우리은행", None),
                  ("을구", "근저당권설정등기말소", "2025-12-20", None, "", 1)]),
    dict(id="S09", district="강북구 수유동", bld="다세대", area=39.9, deposit=170, value=280, label="caution",
         flags=["RECENT_OWNER_CHANGE"], note="Owner changed 30 days ago", owner_since="2026-11-01",
         entries=[]),
    dict(id="S10", district="금천구 독산동", bld="다세대", area=47.3, deposit=130, value=290, label="danger",
         flags=["경매개시결정"], note="Auction started", owner_since="2012-12-12",
         entries=[("갑구", "임의경매개시결정", "2026-10-05", None, "채권자 OO저축은행", None)]),
    dict(id="S11", district="광진구 자양동", bld="다세대", area=50.6, deposit=255, value=300, label="danger",
         flags=[], note="깡통전세: deposit alone 85%", owner_since="2021-01-25", entries=[]),
    dict(id="S12", district="성북구 길음동", bld="오피스텔", area=33.0, deposit=165, value=290, label="caution",
         flags=[], note="Ratio ~77%", owner_since="2017-06-30",
         entries=[("을구", "근저당권설정", "2022-09-09", 58, "주식회사하나은행", None)]),
    dict(id="S13", district="도봉구 창동", bld="다세대", area=46.0, deposit=130, value=300, label="safe",
         flags=[], note="Ratio ~67%", owner_since="2013-04-04",
         entries=[("을구", "근저당권설정", "2020-05-05", 70, "OO신용협동조합", None)]),
    dict(id="S14", district="강서구 화곡동", bld="다세대", area=55.2, deposit=150, value=330, label="danger",
         flags=[], note="Two mortgages, 100%", owner_since="2019-03-15",
         entries=[("을구", "근저당권설정", "2021-04-01", 120, "주식회사국민은행", None),
                  ("을구", "근저당권설정", "2024-07-22", 60, "OO캐피탈주식회사", None)]),
    dict(id="S15", district="중랑구 면목동", bld="다세대", area=43.3, deposit=140, value=290, label="danger",
         flags=["가처분"], note="Injunction", owner_since="2016-08-08",
         entries=[("갑구", "가처분", "2026-07-17", None, "채권자 최OO", None)]),
    dict(id="S16", district="노원구 상계동", bld="다세대", area=40.8, deposit=110, value=270, label="caution",
         flags=["RECENT_OWNER_CHANGE"], note="Owner changed 60 days ago", owner_since="2026-10-02",
         entries=[("을구", "근저당권설정", "2026-10-02", 65, "주식회사신한은행", None)]),
    dict(id="S17", district="송파구 잠실동", bld="아파트", area=84.9, deposit=300, value=900, label="safe",
         flags=[], note="Apartment, 60%", owner_since="2011-11-11",
         entries=[("을구", "근저당권설정", "2020-01-20", 240, "주식회사국민은행", None)]),
    dict(id="S18", district="강서구 내발산동", bld="다세대", area=42.5, deposit=190, value=260, label="danger",
         flags=["RECENT_OWNER_CHANGE"], note="New owner + new mortgage, 92%", owner_since="2026-11-10",
         entries=[("을구", "근저당권설정", "2026-11-10", 50, "OO대부주식회사", None)]),
    dict(id="S19", district="서대문구 홍은동", bld="다세대", area=47.9, deposit=150, value=300, label="caution",
         flags=[], note="Ratio ~73%; old seizure cancelled", owner_since="2015-09-09",
         entries=[("갑구", "압류", "2023-02-02", None, "권리자 서울특별시 서대문구", None),
                  ("갑구", "압류등기말소", "2023-11-30", None, "", 1),
                  ("을구", "근저당권설정", "2021-03-03", 70, "주식회사우리은행", None)]),
    dict(id="S20", district="관악구 봉천동", bld="오피스텔", area=27.7, deposit=120, value=270, label="danger",
         flags=["신탁", "RECENT_OWNER_CHANGE"], note="Trust + new owner", owner_since="2026-11-20",
         entries=[("갑구", "신탁", "2026-11-20", None, "수탁자 OO자산신탁주식회사", None)]),
]

FAMILY = ["김", "이", "박", "최", "정", "강", "조", "윤", "장", "임"]


def ko_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(y)}년{int(m)}월{int(d)}일"


def won(m: int) -> str:
    return f"금{m * M:,}원"


def build(case: dict, rnd: random.Random):
    jibun = f"{rnd.randint(10, 999)}-{rnd.randint(1, 60)}"
    unit = f"제{rnd.randint(1, 5)}층 제{rnd.randint(1, 5)}0{rnd.randint(1, 4)}호"
    name = {"다세대": "OO빌라", "오피스텔": "OO오피스텔", "아파트": "OO아파트"}[case["bld"]]
    address = f"서울특별시 {case['district']} {jibun} {name} {unit}"
    owner = f"{rnd.choice(FAMILY)}OO"
    prev_owner = f"{rnd.choice(FAMILY)}OO"
    rrn = f"{rnd.randint(60, 99)}{rnd.randint(1, 12):02d}{rnd.randint(1, 28):02d}-{rnd.choice('12')}******"

    gap = [dict(rank="1", type="소유권보존", date="2010-06-01", cause="", holder=f"소유자 {prev_owner}", amount=None)]
    gap.append(dict(rank="2", type="소유권이전", date=case["owner_since"], cause=f"{ko_date(case['owner_since'])} 매매",
                    holder=f"소유자 {owner} {rrn}", amount=None))
    eul = []
    truth_entries = [dict(section="갑구", rank="2", entry_type="소유권이전", registered_on=case["owner_since"],
                          amount_krw=None, holder=f"소유자 {owner}", cancelled=False)]
    for sec, typ, dt, amt, holder, cancels in case["entries"]:
        rows = gap if sec == "갑구" else eul
        rank = str(len(rows) + 1)
        if cancels is not None:
            # cancellation entry refers to the earlier rank in the same section
            target = [r for r in rows if r["type"] not in ("소유권보존", "소유권이전")][cancels - 1]
            typ = f"{target['rank']}번{typ}"
            for t in truth_entries:
                if t["section"] == sec and t["rank"] == target["rank"]:
                    t["cancelled"] = True
            rows.append(dict(rank=rank, type=typ, date=dt, cause=f"{ko_date(dt)} 해제", holder="", amount=None))
            continue
        detail = holder
        if amt is not None and "근저당" in typ:
            detail = f"채권최고액 {won(amt)} 채무자 {owner} 근저당권자 {holder}"
        elif amt is not None:
            detail = f"청구금액 {won(amt)} {holder}"
        rows.append(dict(rank=rank, type=typ, date=dt, cause=f"{ko_date(dt)} 결정" if sec == "갑구" else f"{ko_date(dt)} 설정계약",
                         holder=detail, amount=amt))
        truth_entries.append(dict(section=sec, rank=rank, entry_type=typ, registered_on=dt,
                                  amount_krw=amt * M if (amt and "근저당" in typ) else None,
                                  holder=holder, cancelled=False))
    truth = dict(
        case_id=case["id"], address=address, building_type=case["bld"], area_m2=case["area"],
        current_owner=owner, deposit_krw=case["deposit"] * M, market_value_krw=case["value"] * M,
        expected_label=case["label"], expected_flags=case["flags"], note=case["note"],
        analysis_date=ANALYSIS_DATE, entries=truth_entries,
        senior_debt_krw=sum(e["amount_krw"] or 0 for e in truth_entries
                            if e["section"] == "을구" and not e["cancelled"] and "근저당" in e["entry_type"] and "말소" not in e["entry_type"]),
    )
    # simulated comparable sales: price per m2 around value/area, +-3%
    ppm = case["value"] * M / case["area"]
    comps = []
    for i in range(rnd.randint(5, 9)):
        a = round(case["area"] * rnd.uniform(0.85, 1.15), 1)
        p = int(ppm * a * rnd.uniform(0.98, 1.02) / 10_000) * 10_000
        comps.append(dict(deal_date=f"2026-{rnd.randint(1, 11):02d}-{rnd.randint(1, 28):02d}", area_m2=a, price_krw=p))
    return truth, comps, gap, eul, address


def html(case_id, address, bld, area, gap, eul):
    def rows(rs):
        out = []
        for r in rs:
            out.append(f"<tr><td>{r['rank']}</td><td>{r['type']}</td><td>{ko_date(r['date'])}<br>제{sum(map(ord, r['type'] + r['date'])) * 37 % 90000 + 10000}호</td>"
                       f"<td>{r['cause']}</td><td>{r['holder']}</td></tr>")
        return "".join(out) or "<tr><td colspan=5>기록사항 없음</td></tr>"
    head = "<tr><th>순위번호</th><th>등기목적</th><th>접수</th><th>등기원인</th><th>권리자 및 기타사항</th></tr>"
    return f"""<html><head><meta charset="utf-8"><style>
body{{font-family:'Noto Sans CJK KR','Nanum Gothic',sans-serif;font-size:10.5px;margin:28px}}
h1{{font-size:16px;text-align:center;margin:4px}} .wm{{color:#c00;text-align:center;font-weight:bold;font-size:11px}}
table{{width:100%;border-collapse:collapse;margin:6px 0 14px}} td,th{{border:1px solid #333;padding:4px;vertical-align:top}}
th{{background:#eee}} h2{{font-size:12.5px;margin:10px 0 2px}}</style></head><body>
<div class="wm">SAMPLE — SYNTHETIC DATA FOR TESTING ONLY (가상 데이터) · {case_id}</div>
<h1>등기사항전부증명서(말소사항 포함) - 집합건물</h1>
<p>[집합건물] {address}</p>
<h2>【 표 제 부 】 (전유부분의 건물의 표시)</h2>
<table><tr><th>소재지번 및 건물명칭</th><th>건물내역</th><th>전용면적</th></tr>
<tr><td>{address}</td><td>철근콘크리트구조 {bld}</td><td>{area}㎡</td></tr></table>
<h2>【 갑 구 】 (소유권에 관한 사항)</h2><table>{head}{rows(gap)}</table>
<h2>【 을 구 】 (소유권 이외의 권리에 관한 사항)</h2><table>{head}{rows(eul)}</table>
<p>-- 이 하 여 백 --</p><p>열람일시 : 2026년12월01일 10시00분</p></body></html>"""


VARIANTS = ["S04", "S05", "S06", "S08", "S10", "S14", "S16", "S18", "S19", "S20"]


def html_variant(case_id, address, bld, area, gap, eul):
    """Layout B: no table borders, dotted dates, amounts with spaces — like older/retyped copies."""
    def dot(iso):
        y, m, d = iso.split("-")
        return f"{y}.{m}.{d}."

    def lines(rs):
        out = []
        for r in rs:
            holder = re.sub(r"금([\d,]+)원", r"금 \1 원", r["holder"])
            out.append(f"<p>({r['rank']}) {r['type']} &nbsp; 접수 {dot(r['date'])} &nbsp; {r['cause']} &nbsp; {holder}</p>")
        return "".join(out) or "<p>(해당사항 없음)</p>"
    return f"""<html><head><meta charset="utf-8"><style>
body{{font-family:'Noto Serif CJK KR','Noto Sans CJK KR',serif;font-size:11px;margin:36px}} p{{margin:3px 0}}
.wm{{color:#c00;font-weight:bold}} h3{{font-size:12px;margin:12px 0 4px}}</style></head><body>
<p class="wm">SAMPLE — SYNTHETIC DATA (LAYOUT B) · {case_id}</p>
<h3>부동산 등기사항증명서 (집합건물)</h3><p>소재지: {address}</p><p>용도: {bld} / 전용 {area}제곱미터</p>
<h3>갑구 - 소유권에 관한 사항</h3>{lines(gap)}<h3>을구 - 소유권 외의 권리</h3>{lines(eul)}
<p>— 이하 여백 —</p></body></html>"""


def main():
    from playwright.sync_api import sync_playwright
    rnd = random.Random(42)
    (OUT / "pdf").mkdir(parents=True, exist_ok=True)
    truths, comparables = [], {}
    pages = []
    variants = []
    for c in CASES:
        truth, comps, gap, eul, address = build(c, rnd)
        truths.append(truth)
        comparables[address] = comps
        pages.append((c["id"], html(c["id"], address, c["bld"], c["area"], gap, eul)))
        if c["id"] in VARIANTS:
            vid = "V" + c["id"][1:]
            variants.append(dict(truth, case_id=vid, source_case=c["id"], layout="B"))
            pages.append((vid, html_variant(vid, address, c["bld"], c["area"], gap, eul)))
    truths += variants
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        for cid, h in pages:
            pg.set_content(h)
            pg.pdf(path=str(OUT / "pdf" / f"{cid}.pdf"), format="A4")
        b.close()
    (OUT / "cases.json").write_text(json.dumps(truths, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "comparables.json").write_text(json.dumps(comparables, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(truths)} cases ({len(variants)} in layout B)")


if __name__ == "__main__":
    main()
