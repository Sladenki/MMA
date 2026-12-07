from __future__ import annotations

import base64
import mimetypes
from contextvars import ContextVar
from html import escape
from pathlib import Path

from mma_secretary.core.labels import category_caption, round_ru
from mma_secretary.core.normalize import format_kg
from mma_secretary.paths import photos_dir, static_dir
from mma_secretary.services.engine import TournamentService

PHOTOS = photos_dir()
_APP_IMAGES = {"icon.png", "favicon.ico"}
_PHOTO_DATA = None
_for_word: ContextVar[bool] = ContextVar("for_word", default=False)
_word_logo: ContextVar[str] = ContextVar("word_logo", default="")
_word_logo_wh: ContextVar[tuple[int, int]] = ContextVar("word_logo_wh", default=(0, 0))


def word_mode() -> bool:
    return _for_word.get()


def _tbl() -> str:
    if word_mode():
        return '<table class="data-tbl" width="100%" border="1" cellspacing="0" cellpadding="3">'
    return "<table>"


def _page_break() -> str:
    if word_mode():
        return '<br clear="all" style="page-break-before:always">'
    return "<div class='page-break'></div>"


def _photo_file() -> Path | None:
    roots = [
        PHOTOS,
        static_dir(),
    ]
    preferred = ("logo.png", "logo.jpg", "logo.jpeg", "logo.webp")
    for root in roots:
        if not root.exists():
            continue
        names = {
            f.name.lower(): f
            for f in root.iterdir()
            if f.is_file() and f.name.lower() not in _APP_IMAGES
        }
        for key in preferred:
            if key in names:
                return names[key]
        for f in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if f.name.lower() in _APP_IMAGES:
                continue
            if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
                return f
    return None


def _photo_src() -> str:
    """URL картинки, чтобы протокол не раздувался копиями base64 на каждую сетку."""
    global _PHOTO_DATA
    if _PHOTO_DATA is not None:
        return _PHOTO_DATA
    path = _photo_file()
    if not path:
        _PHOTO_DATA = ""
        return ""
    resolved = path.resolve()
    for root, prefix in ((PHOTOS.resolve(), "/photos/"), (static_dir().resolve(), "/static/")):
        try:
            resolved.relative_to(root)
            _PHOTO_DATA = prefix + path.name
            return _PHOTO_DATA
        except ValueError:
            continue
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    raw = base64.b64encode(path.read_bytes()).decode("ascii")
    _PHOTO_DATA = f"data:{mime};base64,{raw}"
    return _PHOTO_DATA


def _logo_tag(*, style: str = "") -> str:
    if word_mode():
        src = _word_logo.get()
        w, h = _word_logo_wh.get()
        if not src or not w or not h:
            return ""
        extra = f";{style}" if style else ""
        return (
            f'<img src="{escape(src)}" width="{w}" height="{h}" '
            f'style="width:{w}px;height:{h}px;border:0{extra}" alt="">'
        )
    src = _photo_src()
    if not src:
        return ""
    extra = f' style="{style}"' if style else ""
    return f'<img class="doc-logo" src="{escape(src)}" alt=""{extra}>'


def _header(t: dict) -> str:
    name = escape(t.get("name") or "Турнир")
    kind = escape(t.get("kind") or "")
    meta = f'{escape(str(t.get("date") or ""))} · {escape(t.get("city") or "")}'
    if word_mode():
        w, h = _word_logo_wh.get()
        photo = _logo_tag()
        return f"""
        <table class="doc-head-tbl" align="center" border="0" cellpadding="4" cellspacing="0">
          <tr>
            <td valign="middle" width="{max(w + 8, 1)}">{photo}</td>
            <td valign="middle" align="center">
              <p class="doc-title">{name}</p>
              <p class="doc-sub">{kind}</p>
              <p class="doc-meta">{meta}</p>
            </td>
          </tr>
        </table>
        """
    photo = _logo_tag()
    return f"""
    <header class="doc-head">
      <div class="doc-head-row">
        {photo}
        <div class="doc-head-text">
          <div class="doc-title">{name}</div>
          <div class="doc-sub">{kind}</div>
          <div class="doc-meta">{meta}</div>
        </div>
      </div>
    </header>
    """


CSS = """
@media screen {
  html { zoom: 1.5; }
}
@media print {
  html { zoom: 1; }
}
body { font-family: "Times New Roman", Times, serif; color: #111; }
.doc-head { text-align: center; margin-bottom: 14px; }
.doc-head-row { display: inline-flex; align-items: center; justify-content: center; gap: 14px; max-width: 100%; }
.doc-logo { position: static; height: 64px; width: auto; max-width: 140px; object-fit: contain; flex-shrink: 0; }
.doc-head-text { text-align: center; }
.doc-title { font-size: 18px; font-weight: 700; text-transform: uppercase; }
.doc-sub { font-size: 13px; }
.doc-meta { font-size: 12px; margin-top: 4px; }
h2 { font-size: 15px; text-align: center; margin: 16px 0 8px; }
table { border-collapse: collapse; width: 100%; font-size: 11px; }
th, td { border: 1px solid #222; padding: 3px 5px; }
th { background: #eee; }
.sig { margin-top: 28px; display: flex; flex-direction: column; align-items: flex-start; gap: 10px; font-size: 12px; }
.bracket-foot .sig { margin-top: 0; }
.sig-row { display: flex; align-items: flex-end; gap: 10px; }
.sig-role, .sig-name { white-space: nowrap; }
.sig-line { display: inline-block; width: 110px; border-bottom: 1px solid #111; height: 14px; }
.page-break { page-break-before: always; break-before: page; }
@media screen {
  .page-break { margin-top: 40px; padding-top: 28px; }
}
svg.bracket {
  display: block; width: 100%; height: auto; max-width: 100%;
}
@media print {
  svg.bracket { max-height: 155mm; break-inside: avoid; page-break-inside: avoid; }
}
.blue { color: #123a8a; }
.red { color: #9b1c1c; }
.cert { text-align: center; padding: 40px 20px; border: 8px double #7a1d1d; min-height: 70vh; }
.cert h1 { letter-spacing: .3em; font-size: 28px; color: #7a1d1d; }
.bracket-foot { margin-top: 20px; margin-bottom: 12px; display: flex; align-items: flex-end; justify-content: space-between; gap: 32px; }
.prize-block { flex: 0 0 210px; font-size: 11px; }
.prize-block h3 { font-size: 12px; margin: 0 0 6px; text-align: left; font-weight: 700; }
.prize-row { margin-bottom: 6px; display: flex; align-items: flex-end; gap: 4px; }
.prize-place { flex: 0 0 1.2em; }
.prize-line { flex: 1; border-bottom: 1px solid #111; min-height: 14px; line-height: 14px; }
"""

WORD_CSS = """
body { font-family: "Times New Roman", Times, serif; font-size: 12pt; color: #111; }
h2 { font-size: 14pt; text-align: center; margin: 16px 0 8px; }
table { border-collapse: collapse; }
table.data-tbl th, table.data-tbl td { border: 1px solid #222; padding: 3px 5px; font-size: 10pt; }
table.data-tbl th { background: #eee; }
.doc-title { font-size: 16pt; font-weight: 700; text-transform: uppercase; margin: 0; }
.doc-sub, .doc-meta { margin: 4px 0 0; font-size: 11pt; }
table.bracket-slot td { border: 1px solid #333; padding: 3px 5px; font-size: 10pt; }
.blue { color: #123a8a; }
.red { color: #9b1c1c; }
.cert { text-align: center; padding: 24px 16px; border: 6px double #7a1d1d; }
.cert h1 { letter-spacing: .2em; font-size: 22pt; color: #7a1d1d; }
"""


def wrap(title: str, body: str, landscape: bool = False) -> str:
    if word_mode():
        page = (
            "@page { size: A4 landscape; margin: 1.2cm; }"
            if landscape
            else "@page { size: A4 portrait; margin: 1.5cm; }"
        )
        return f"""<!DOCTYPE html>
<html lang="ru" xmlns:o="urn:schemas-microsoft-com:office:office"
      xmlns:w="urn:schemas-microsoft-com:office:word">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Type" content="text/html; charset=utf-8">
<title>{escape(title)}</title>
<!--[if gte mso 9]>
<xml>
<o:OfficeDocumentSettings><o:AllowPNG/></o:OfficeDocumentSettings>
</xml>
<xml>
<w:WordDocument>
<w:View>Print</w:View>
<w:Zoom>100</w:Zoom>
<w:DoNotOptimizeForBrowser/>
</w:WordDocument>
</xml>
<![endif]-->
<style>{WORD_CSS}{page}</style>
</head>
<body>{body}</body></html>"""
    orient = "landscape" if landscape else ""
    page = (
        "@page { size: A4 landscape; margin: 10mm; }"
        if landscape
        else "@page { size: A4 portrait; margin: 12mm; }"
    )
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
    <title>{escape(title)}</title>
    <link rel="icon" href="/favicon.ico" sizes="any">
    <style>{CSS}{page}</style></head>
    <body class="{orient}">{body}</body></html>"""


def protocol_weigh_in(svc: TournamentService) -> str:
    t = svc.get_tournament()
    rows = "".join(
        f"<tr><td>{p['seq'] or ''}</td><td>{p['draw_number'] or ''}</td><td></td>"
        f"<td>{escape(p['name'])}</td><td>{escape(p['organization'] or '')}</td>"
        f"<td>{escape(p['rank'] or '')}</td><td>{p['birth_year'] or ''}</td>"
        f"<td>{escape(p['coach'] or '')}</td>"
        f"<td>{format_kg(p['declared_weight']) if p.get('declared_weight') is not None else ''}</td>"
        f"<td>{format_kg(p['weight']) if p['weight'] is not None else ''}</td></tr>"
        for p in svc.list_participants("team")
    )
    body = _header(t) + f"""
    <h2>Протокол взвешивания и жеребьёвки</h2>
    {_tbl()}
      <tr><th>№</th><th>Жребий</th><th>Контр.</th><th>Фамилия, имя</th>
      <th>Город, организация</th><th>Разряд</th><th>Год</th><th>Тренер</th>
      <th>Заявл.</th><th>Факт.</th></tr>
      {rows}
    </table>
    {_sigs(t)}
    """
    return wrap("Протокол взвешивания", body)


def protocol_mandate(svc: TournamentService) -> str:
    t = svc.get_tournament()
    man = svc.mandate()
    blocks = []
    for sec in man.get("sections") or []:
        head = "".join(f"<th>{escape(w)}</th>" for w in sec["weights"])
        rows = ""
        for r in sec["rows"]:
            cells = "".join(f"<td>{r['cells'].get(w, 0) or ''}</td>" for w in sec["weights"])
            rows += (
                f"<tr><td>{escape(r['organization'])}</td>{cells}"
                f"<td>{r['total']}</td><td>{escape(r['representative'])}</td></tr>"
            )
        totals = "".join(f"<td>{sec['col_totals'].get(w, 0)}</td>" for w in sec["weights"])
        title = f" · {escape(sec['age_label'])}" if sec.get("age_label") else ""
        blocks.append(f"""
        <h2>Протокол мандатной комиссии{title}</h2>
        {_tbl()}
          <tr><th>Организация</th>{head}<th>Итого</th><th>Представитель</th></tr>
          {rows}
          <tr><th>Итого</th>{totals}<th>{sec['total']}</th><th></th></tr>
        </table>
        """)
    if not blocks:
        blocks.append("<h2>Протокол мандатной комиссии</h2><p>Нет данных</p>")
    titles = "".join(f"<tr><td>{escape(k)}</td><td>{v}</td></tr>" for k, v in man["titles"].items())
    body = _header(t) + "".join(blocks) + f"""
    <h2>Участники по званиям</h2>
    {_tbl()}<tr><th>Звание / разряд</th><th>Число</th></tr>{titles}</table>
    {_sigs(t)}
    """
    return wrap("Мандатная комиссия", body)


def pair_list(svc: TournamentService) -> str:
    t = svc.get_tournament()
    first_rounds = {"1/32", "1/16", "1/8", "1/4", "финал", "круг"}
    rows = ""
    for b in svc.list_bouts():
        if b["is_bye"] or not b["blue"] or not b["red"]:
            continue
        if b["round_code"] not in first_rounds and b["round_code"] != "1/2":
            continue
        rows += (
            f"<tr><td>{b['bout_no'] or ''}</td>"
            f"<td class='blue'>{escape(b['blue']['name'])} ({escape(b['blue']['organization'])})</td>"
            f"<td class='red'>{escape(b['red']['name'])} ({escape(b['red']['organization'])})</td>"
            f"<td>{escape(str(b.get('weight_label') or ''))}</td><td>{escape(round_ru(b['round_code']))}</td></tr>"
        )
    body = _header(t) + f"""
    <h2>Список пар</h2>
    {_tbl()}<tr><th>№ боя</th><th>Синий угол</th><th>Красный угол</th><th>Категория</th><th>Тур</th></tr>{rows}</table>
    """
    return wrap("Список пар", body)


def corner_list(svc: TournamentService) -> str:
    t = svc.get_tournament()
    rows = ""
    for b in svc.list_bouts():
        if b["is_bye"] or not b["blue"] or not b["red"]:
            continue
        rows += (
            f"<tr><td>{b['bout_no'] or ''}</td>"
            f"<td class='blue'>{escape(b['blue']['name'])}<br><small>{escape(b['blue']['organization'])}</small></td>"
            f"<td class='red'>{escape(b['red']['name'])}<br><small>{escape(b['red']['organization'])}</small></td>"
            f"<td>{escape(str(b.get('weight_label') or ''))}</td>"
            f"<td>{escape(round_ru(b['round_code']))}</td><td>{b.get('ring') or ''}</td></tr>"
        )
    body = _header(t) + f"""
    <h2>Список боёв по углам</h2>
    {_tbl()}<tr><th>№</th><th>Синий угол</th><th>Красный угол</th><th>Вес</th><th>Тур</th><th>Ринг</th></tr>{rows}</table>
    """
    return wrap("Бои по углам", body)


def personal_results(svc: TournamentService) -> str:
    t = svc.get_tournament()
    rows = "".join(
        f"<tr><td>{escape(category_caption(r))}</td>"
        f"<td>{r['place']}</td><td>{escape(r['name'])}</td><td>{r['birth_year'] or ''}</td>"
        f"<td>{escape(r['rank'] or '')}</td><td>{escape(r['organization'])}</td>"
        f"<td>{escape(r['coach'] or '')}</td><td>{r['points']}</td></tr>"
        for r in svc.placements_report()
    )
    body = _header(t) + f"""
    <h2>Протокол результатов личного первенства</h2>
    {_tbl()}<tr><th>Категория</th><th>Место</th><th>Участник</th><th>Год</th><th>Разряд</th><th>Организация</th><th>Тренер</th><th>Очки</th></tr>
    {rows}</table>{_sigs(t)}
    """
    return wrap("Личное первенство", body)


def team_protocol(svc: TournamentService) -> str:
    t = svc.get_tournament()
    rows = "".join(
        f"<tr><td>{s['place']}</td><td>{escape(s['organization'])}</td><td>{s['points']}</td>"
        f"<td>{escape(s['representative'])}</td></tr>"
        for s in svc.team_report()
    )
    body = _header(t) + f"""
    <h2>Командный протокол</h2>
    {_tbl()}<tr><th>Место</th><th>Организация</th><th>Очки</th><th>Представитель</th></tr>{rows}</table>
    {_sigs(t)}
    """
    return wrap("Командный протокол", body)


def medalists_html(svc: TournamentService) -> str:
    t = svc.get_tournament()
    rows = "".join(
        f"<tr><td>{escape(category_caption(r))}</td>"
        f"<td>{r['place']}</td><td>{escape(r['name'])}</td><td>{escape(r['organization'])}</td>"
        f"<td>{escape(r['coach'] or '')}</td></tr>"
        for r in svc.medalists()
    )
    body = _header(t) + f"""
    <h2>Призёры</h2>
    {_tbl()}<tr><th>Категория</th><th>Место</th><th>ФИО</th><th>Организация</th><th>Тренер</th></tr>{rows}</table>
    """
    return wrap("Призёры", body)


def certificates(svc: TournamentService) -> str:
    t = svc.get_tournament()
    pages = []
    word = {1: "первое", 2: "второе", 3: "третье"}
    for r in svc.medalists():
        pages.append(f"""
        <section class="cert page-break">
          {_logo_tag(style="margin-bottom:12px")}
          <div class="doc-sub">{escape(t.get("name") or "")}</div>
          <h1>ГРАМОТА</h1>
          <p>награждается</p>
          <p style="font-size:26px;font-weight:700">{escape(r["name"])}</p>
          <p>{escape(r["organization"] or "")}</p>
          <p>за {word.get(r["place"], str(r["place"]))} место</p>
          <p>{escape(category_caption(r))}</p>
          <p style="margin-top:40px">{escape(str(t.get("date") or ""))} · {escape(t.get("city") or "")}</p>
          <p>Главный судья ________________ {escape(t.get("chief_referee") or "")}</p>
        </section>
        """)
    if pages:
        pages[0] = pages[0].replace(" page-break", "", 1)
    return wrap("Грамоты", "".join(pages) or "<p>Нет призёров</p>")


def scorecards(svc: TournamentService) -> str:
    t = svc.get_tournament()
    cards = []
    for b in svc.list_bouts():
        if b["is_bye"] or not b["blue"] or not b["red"]:
            continue
        cards.append(f"""
        <section class="page-break">
          {_header(t)}
          <h2>Судейская записка · бой № {b["bout_no"] or "—"}</h2>
          {_tbl()}
            <tr><th>Категория</th><td>{escape(str(b.get("weight_label") or ""))}</td>
                <th>Тур</th><td>{escape(round_ru(b["round_code"]))}</td><th>Ринг</th><td>{b.get("ring") or ""}</td></tr>
          </table>
          <br>
          {_tbl()}
            <tr><th style="width:50%" class="blue">Синий угол</th><th class="red">Красный угол</th></tr>
            <tr>
              <td class="blue">{escape(b["blue"]["name"])}<br>{escape(b["blue"]["organization"])}</td>
              <td class="red">{escape(b["red"]["name"])}<br>{escape(b["red"]["organization"])}</td>
            </tr>
            <tr><td>Очки: ________</td><td>Очки: ________</td></tr>
          </table>
          <p>Победитель: {escape((b["winner"] or {}).get("name") or "________________")}</p>
          <p>Рефери ________________　　Арбитр ________________</p>
        </section>
        """)
    if cards:
        cards[0] = cards[0].replace(" page-break", "", 1)
    return wrap("Судейские записки", "".join(cards) or "<p>Нет боёв</p>")


def _prize_block(placements: list[dict]) -> str:
    """1, 2 и два 3-х места справа от сетки. Пустая строка, если места ещё нет."""
    by_place: dict[int, list[str]] = {}
    for r in placements:
        place = int(r.get("place") or 0)
        if place in {1, 2, 3}:
            by_place.setdefault(place, []).append(r.get("name") or "")
    slots = [1, 2, 3, 3]
    thirds = list(by_place.get(3) or [])
    rows = []
    for place in slots:
        if place == 3:
            name = thirds.pop(0) if thirds else ""
        else:
            names = by_place.get(place) or []
            name = names[0] if names else ""
        rows.append(
            f'<div class="prize-row"><span class="prize-place">{place}.</span>'
            f'<span class="prize-line">{escape(name)}</span></div>'
        )
        if word_mode():
            rows[-1] = (
                f'<tr><td width="20" align="left">{place}.</td>'
                f'<td width="210" align="left" height="18" '
                f'style="border-bottom:1px solid #111">{escape(name)}</td></tr>'
            )
    if word_mode():
        return (
            f'<table class="prize-tbl" border="0" cellspacing="4" cellpadding="2" '
            f'width="240" align="right">'
            f'<tr><td colspan="2"><b>Призёры</b></td></tr>{"".join(rows)}</table>'
        )
    return f'<aside class="prize-block"><h3>Призёры</h3>{"".join(rows)}</aside>'


def brackets_html(svc: TournamentService) -> str:
    t = svc.get_tournament()
    parts = []
    for cat in svc.list_categories():
        if cat["n"] == 0:
            continue
        detail = svc.category_detail(cat["id"])
        tree = bracket_svg(detail)
        prize = _prize_block(detail.get("placements") or [])
        foot = (
            f"<table class='bracket-foot-tbl' border='0' cellspacing='0' cellpadding='0' "
            f"width='100%'><tr>"
            f"<td valign='bottom' align='left' width='55%'>{_sigs(t)}</td>"
            f"<td valign='bottom' align='right' width='45%'>{prize}</td>"
            f"</tr></table>"
            if word_mode()
            else f"<div class='bracket-foot'>{_sigs(t)}{prize}</div>"
        )
        block = (
            f"{_header(t)}"
            f"<h2>{escape(cat['age_label'])} · {escape(cat.get('gender_label') or '')} · "
            f"{escape(cat['division_code'])} · до {escape(cat['weight_label'])} кг ({cat['n']})</h2>"
            f"{tree}{foot}"
        )
        if word_mode():
            parts.append((_page_break() if parts else "") + block)
        else:
            parts.append(f"<section class='page-break'>{block}</section>")
    if parts and not word_mode():
        parts[0] = parts[0].replace(" page-break", "", 1)
    return wrap("Сетки", "".join(parts) or "<p>Сеток ещё нет</p>", landscape=True)


def full_report(svc: TournamentService) -> str:
    chunks = [
        protocol_mandate(svc),
        team_protocol(svc),
        medalists_html(svc),
        personal_results(svc),
        brackets_html(svc),
    ]
    bodies = []
    for i, html in enumerate(chunks):
        start = html.find("<body")
        start = html.find(">", start) + 1
        end = html.rfind("</body>")
        chunk = html[start:end]
        if i:
            chunk = f"{_page_break()}{chunk}"
        bodies.append(chunk)
    t = svc.get_tournament()
    return wrap("Итоговый отчёт", "".join(bodies), landscape=False)


def _sigs(t: dict) -> str:
    judge = escape(t.get("chief_referee") or "")
    secretary = escape(t.get("chief_secretary") or "")
    if word_mode():
        line = 'style="border-bottom:1px solid #111;width:110px"'
        return f"""
        <table class="sig-tbl" border="0" cellspacing="6" cellpadding="2">
          <tr><td>Главный судья</td><td {line}>&nbsp;</td><td>{judge}</td></tr>
          <tr><td>Главный секретарь</td><td {line}>&nbsp;</td><td>{secretary}</td></tr>
        </table>
        """
    return f"""
    <div class="sig">
      <div class="sig-row">
        <span class="sig-role">Главный судья</span>
        <span class="sig-line"></span>
        <span class="sig-name">{judge}</span>
      </div>
      <div class="sig-row">
        <span class="sig-role">Главный секретарь</span>
        <span class="sig-line"></span>
        <span class="sig-name">{secretary}</span>
      </div>
    </div>
    """


def bracket_svg(detail: dict) -> str:
    entries = {e["id"]: e for e in detail["entries"]}
    if detail["category"].get("bracket_kind") == "round_robin":
        return _rr_svg(detail, entries)
    return _elim_svg(detail, entries)


def _rr_svg(detail: dict, entries: dict) -> str:
    """Старые сохранения с круговой сеткой. Новые категории так больше не строятся."""
    rows_txt = []
    y = 40
    lines = []
    for b in detail["bouts"]:
        if b.get("is_bye"):
            continue
        blue = _label(entries, b.get("blue_entry_id"))
        red = _label(entries, b.get("red_entry_id"))
        w = f" → {_label(entries, b['winner_entry_id'])}" if b.get("winner_entry_id") else ""
        text = f"Бой {b.get('bout_no') or ''}: {blue} — {red}{w}"
        rows_txt.append(text)
        lines.append(f"<text x='20' y='{y}' font-size='14'>{escape(text)}</text>")
        y += 28
    if word_mode():
        rows = "".join(f"<tr><td>{escape(t)}</td></tr>" for t in rows_txt)
        return f'<table class="bracket-slot" width="480" border="1" cellspacing="0" cellpadding="3">{rows}</table>'
    h = y + 20
    return (
        f"<svg class='bracket' xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 {h}' "
        f"width='720' height='{h}' preserveAspectRatio='xMinYMin meet'>{''.join(lines)}</svg>"
    )


def _label(entries: dict, eid) -> str:
    if not eid:
        return "—"
    e = entries.get(eid) or {}
    return f"{e.get('control_number', '')}. {e.get('name', '')}"


def _elim_word_table(columns: list[tuple[str, list[str]]]) -> str:
    """Сетка для Word: победитель стоит напротив пары (rowspan), как в печатной SVG."""
    first_n = len(columns[0][1]) or 4
    col_w = 170
    heads = "".join(
        f'<td width="{col_w}" align="center" style="border:0;padding:0 0 4px">'
        f"<b>{escape(title)}</b></td>"
        for title, _ in columns
    )
    body_rows = []
    for r in range(first_n):
        cells = []
        for c, (_, slots) in enumerate(columns):
            span = 2**c
            if r % span:
                continue
            idx = r // span
            name = slots[idx] if idx < len(slots) else "—"
            span_attr = f' rowspan="{span}"' if span > 1 else ""
            cells.append(
                f'<td{span_attr} valign="middle" align="center" width="{col_w}" '
                f'style="border:0;padding:3px 6px">'
                f'<table class="bracket-slot" width="100%" border="0" cellspacing="0" cellpadding="4">'
                f'<tr><td nowrap height="22" valign="middle" '
                f'style="border:1px solid #333;white-space:nowrap">{escape(name)}</td></tr>'
                f"</table></td>"
            )
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    total = col_w * len(columns)
    return (
        f'<table class="bracket-outer" border="0" cellspacing="0" cellpadding="0" '
        f'width="{total}"><tr>{heads}</tr>{"".join(body_rows)}</table>'
    )


def _elim_svg(detail: dict, entries: dict) -> str:
    order = ["1/32", "1/16", "1/8", "1/4", "1/2", "финал"]
    by_round: dict[str, list] = {}
    for b in detail["bouts"]:
        if b.get("round_code") in order:
            by_round.setdefault(b["round_code"], []).append(b)
    rounds = [sorted(by_round[k], key=lambda x: x.get("slot") or 0) for k in order if k in by_round]
    if not rounds:
        return "<p>Сетка ещё не собрана</p>"
    columns: list[tuple[str, list[str]]] = []
    first = rounds[0]
    start_slots = []
    for b in first:
        start_slots.append(_label(entries, b.get("blue_entry_id")))
        start_slots.append(_label(entries, b.get("red_entry_id")))
    columns.append((str(len(start_slots)), start_slots))
    for matches in rounds:
        columns.append((str(len(matches)), [_label(entries, b.get("winner_entry_id")) for b in matches]))
    if word_mode():
        return _elim_word_table(columns)
    col_w, slot_h = 200, 36
    first_n = len(columns[0][1]) or 4
    height = 50 + first_n * slot_h
    width = 30 + len(columns) * col_w
    parts = [
        f"<svg class='bracket' xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {width} {height}' "
        f"width='{width}' height='{height}' preserveAspectRatio='xMinYMin meet' "
        f"font-family='Times New Roman, serif'>"
    ]
    for ci, (title, slots) in enumerate(columns):
        x = 16 + ci * col_w
        parts.append(f"<text x='{x}' y='18' font-size='14' font-weight='700'>{escape(title)}</text>")
        gap = (height - 28) / max(len(slots), 1)
        for i, name in enumerate(slots):
            y = int(28 + gap * i + (gap - 28) / 2)
            parts.append(f"<rect x='{x}' y='{y}' width='180' height='28' rx='3' fill='#fff' stroke='#333'/>")
            parts.append(f"<text x='{x+6}' y='{y+19}' font-size='12'>{escape(name)}</text>")
    parts.append("</svg>")
    return "".join(parts)


def document_kinds() -> dict[str, tuple[str, object]]:
    """slug → (название файла, функция HTML)."""
    return {
        "weigh-in": ("Протокол взвешивания", protocol_weigh_in),
        "mandate": ("Мандатная комиссия", protocol_mandate),
        "pairs": ("Список пар", pair_list),
        "corners": ("Бои по углам", corner_list),
        "brackets": ("Сетки", brackets_html),
        "personal": ("Личное первенство", personal_results),
        "scorecards": ("Судейские записки", scorecards),
        "teams": ("Командный протокол", team_protocol),
        "medals": ("Призёры", medalists_html),
        "certificates": ("Грамоты", certificates),
        "report": ("Итоговый отчёт", full_report),
    }


def render_print_document(
    svc: TournamentService,
    kind: str,
    *,
    for_word: bool = False,
    word_logo: str = "",
    word_logo_size: tuple[int, int] = (0, 0),
) -> tuple[str, str]:
    spec = document_kinds().get(kind)
    if not spec:
        raise ValueError("Нет такого документа")
    title, fn = spec
    t1 = _for_word.set(for_word)
    t2 = _word_logo.set(word_logo)
    t3 = _word_logo_wh.set(word_logo_size)
    try:
        return title, fn(svc)
    finally:
        _for_word.reset(t1)
        _word_logo.reset(t2)
        _word_logo_wh.reset(t3)
