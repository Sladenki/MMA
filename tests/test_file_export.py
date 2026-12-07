from mma_secretary.services.documents import document_kinds
from mma_secretary.services.engine import TournamentService
from mma_secretary.services.file_export import content_disposition, export_document, find_browser
from mma_secretary.storage.db import Database


def _svc(tmp_path):
    db = Database(tmp_path / "t.db")
    svc = TournamentService(db)
    svc.save_division({"code": "А", "sort_order": 0})
    ag = svc.save_age_group({"label": "2010-2011", "year_from": 2010, "year_to": 2011, "sort_order": 0})
    svc.save_weight({"limit_kg": 50, "label": "50", "age_group_id": ag["id"]})
    for i, name in enumerate(["Иванов Иван", "Петров Пётр", "Сидоров Сидор", "Козлов Олег"], start=1):
        svc.add_participant(
            {"seq": i, "name": name, "organization": "Клуб", "birth_year": 2010, "weight": 49, "gender": "муж"}
        )
    svc.classify()
    return svc, db


def test_word_download_keeps_names_and_does_not_look_like_html_file(tmp_path):
    svc, db = _svc(tmp_path)
    body, filename, media = export_document(svc, "weigh-in", "doc")
    assert filename.endswith(".doc")
    assert "html" not in filename.lower()
    assert media == "application/msword"
    text = body.decode("utf-8-sig")
    assert "Протокол взвешивания" in text
    assert "Иванов Иван" in text
    assert "<svg" not in text
    assert "inline-flex" not in text
    assert "AllowPNG" in text
    assert "data-tbl" in text
    assert "width: 100%" not in text
    assert len(body) < 500_000
    disp = content_disposition(filename)
    assert "filename*=UTF-8" in disp
    assert 'filename="document.doc"' in disp
    db.close()


def test_unknown_kind_and_format_are_rejected(tmp_path):
    svc, db = _svc(tmp_path)
    try:
        export_document(svc, "nope", "pdf")
        assert False, "должен быть ValueError"
    except ValueError:
        pass
    try:
        export_document(svc, "weigh-in", "xlsx")
        assert False, "должен быть ValueError"
    except ValueError:
        pass
    db.close()


def test_every_print_kind_builds_word(tmp_path):
    svc, db = _svc(tmp_path)
    for kind in document_kinds():
        body, filename, media = export_document(svc, kind, "word")
        text = body.decode("utf-8-sig")
        assert filename.endswith(".doc")
        assert media == "application/msword"
        assert len(body) > 100
        assert "<svg" not in text
        assert "inline-flex" not in text
        if kind in {"brackets", "report"}:
            assert "bracket-outer" in text or "bracket-slot" in text
            assert "Иванов Иван" in text
            assert "rowspan=" in text
            assert 'width="170"' in text or "bracket-slot" in text
    db.close()


def test_pdf_download_if_browser_exists(tmp_path):
    if not find_browser():
        return
    svc, db = _svc(tmp_path)
    body, filename, media = export_document(svc, "weigh-in", "pdf")
    assert filename.endswith(".pdf")
    assert media == "application/pdf"
    assert body[:4] == b"%PDF"
    db.close()
