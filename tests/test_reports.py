from mma_secretary.services.engine import TournamentService
from mma_secretary.storage.db import Database


def _svc(tmp_path):
    db = Database(tmp_path / "t.db")
    svc = TournamentService(db)
    svc.save_division({"code": "А", "sort_order": 0})
    return svc, db


def test_placements_keep_age_blocks_when_weights_overlap(tmp_path):
    """Сначала вся группа 2016-2017 (40, 46), потом 2018-2019 (40, 50) — не вразнобой по кг."""
    svc, db = _svc(tmp_path)
    a16 = svc.save_age_group({"label": "2016-2017", "year_from": 2016, "year_to": 2017, "sort_order": 0})
    a18 = svc.save_age_group({"label": "2018-2019", "year_from": 2018, "year_to": 2019, "sort_order": 0})
    svc.save_weight({"limit_kg": 40, "label": "40", "age_group_id": a16["id"]})
    svc.save_weight({"limit_kg": 46, "label": "46", "age_group_id": a16["id"]})
    svc.save_weight({"limit_kg": 40, "label": "40", "age_group_id": a18["id"]})
    svc.save_weight({"limit_kg": 50, "label": "50", "age_group_id": a18["id"]})
    people = [
        ("Иванов А", 2016, 39.5),
        ("Петров Б", 2017, 45.0),
        ("Сидоров В", 2018, 39.0),
        ("Козлов Г", 2019, 49.0),
    ]
    for i, (name, year, kg) in enumerate(people, start=1):
        svc.add_participant(
            {"seq": i, "name": name, "organization": "Клуб", "birth_year": year, "weight": kg, "gender": "муж"}
        )
    svc.classify()
    places = svc.placements_report()
    keys = [(r["age_label"], r["weight_label"]) for r in places]
    assert keys == [
        ("2016-2017", "40"),
        ("2016-2017", "46"),
        ("2018-2019", "40"),
        ("2018-2019", "50"),
    ]

    man = svc.mandate()
    labels = [s["age_label"] for s in man["sections"]]
    assert labels == ["2016-2017", "2018-2019"]
    assert man["sections"][0]["weights"] == ["40", "46"]
    assert man["sections"][1]["weights"] == ["40", "50"]
    db.close()


def test_mandate_does_not_merge_same_weight_across_ages(tmp_path):
    svc, db = _svc(tmp_path)
    a16 = svc.save_age_group({"label": "2016-2017", "year_from": 2016, "year_to": 2017, "sort_order": 0})
    a18 = svc.save_age_group({"label": "2018-2019", "year_from": 2018, "year_to": 2019, "sort_order": 0})
    svc.save_weight({"limit_kg": 40, "label": "40", "age_group_id": a16["id"]})
    svc.save_weight({"limit_kg": 40, "label": "40", "age_group_id": a18["id"]})
    svc.add_participant({"name": "Старший", "organization": "Атлант", "birth_year": 2016, "weight": 39, "gender": "муж"})
    svc.add_participant({"name": "Младший", "organization": "Атлант", "birth_year": 2018, "weight": 39, "gender": "муж"})
    svc.classify()
    man = svc.mandate()
    assert man["sections"][0]["rows"][0]["cells"]["40"] == 1
    assert man["sections"][1]["rows"][0]["cells"]["40"] == 1
    db.close()


def test_prize_block_fills_names_from_placements():
    from mma_secretary.services.documents import _prize_block

    html = _prize_block(
        [
            {"place": 1, "name": "Лебедев Вадим"},
            {"place": 2, "name": "Карпов Ярослав"},
            {"place": 3, "name": "Абрамов Глеб"},
            {"place": 3, "name": "Романов Матвей"},
        ]
    )
    assert "1." in html and "Лебедев Вадим" in html
    assert "Карпов Ярослав" in html
    assert "Абрамов Глеб" in html
    assert "Романов Матвей" in html
    empty = _prize_block([])
    assert "prize-line" in empty
    assert "Лебедев" not in empty
