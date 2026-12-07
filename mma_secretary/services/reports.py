"""Личные места, командный зачёт и мандатная комиссия."""

from __future__ import annotations

from mma_secretary.core.normalize import normalize_rank
from mma_secretary.core.team import team_standings
from mma_secretary.services.common import CATEGORY_ORDER_SQL

_TITLES = ("ЗМС", "МСМК", "МС", "КМС")


class ReportsMixin:
    conn: object

    def placements_report(self) -> list[dict]:
        rows = self.conn.execute(
            f"""SELECT pl.*, p.name, p.organization, p.rank, p.birth_year, p.coach,
                      c.gender, ag.label AS age_label, d.code AS division_code, w.label AS weight_label
               FROM placement pl
               JOIN participant p ON p.id=pl.participant_id
               JOIN category c ON c.id=pl.category_id
               JOIN age_group ag ON ag.id=c.age_group_id
               JOIN division d ON d.id=c.division_id
               JOIN weight_class w ON w.id=c.weight_class_id
               ORDER BY {CATEGORY_ORDER_SQL}, pl.place""",
            (),
        ).fetchall()
        return [dict(r) for r in rows]

    def team_report(self) -> list[dict]:
        raw = []
        for r in self.placements_report():
            cat = f"{r['age_label']} / {r['division_code']} / {r['weight_label']}"
            raw.append((r["organization"], r["points"], cat, r["place"]))
        standings = team_standings(raw)
        return [
            {
                "organization": s.organization,
                "points": s.points,
                "place": s.place,
                "category_places": s.category_places,
                "representative": self._rep(s.organization),
            }
            for s in standings
        ]

    def _rep(self, org: str) -> str:
        r = self.conn.execute(
            "SELECT representative FROM team_rep WHERE tournament_id=? AND organization=?",
            (self.tid(), org),
        ).fetchone()
        return r["representative"] if r else ""

    def set_representative(self, organization: str, name: str) -> None:
        self.conn.execute(
            """INSERT INTO team_rep (tournament_id, organization, representative) VALUES (?,?,?)
               ON CONFLICT(tournament_id, organization) DO UPDATE SET representative=excluded.representative""",
            (self.tid(), organization, name),
        )
        self.conn.commit()

    def mandate(self) -> dict:
        """Мандат: отдельная таблица на возраст, колонки — веса этой группы.

        Иначе 40 кг из 2016-2017 и 40 кг из 2018-2019 сливаются в одну шапку,
        а возраста идут вразнобой.
        """
        groups = self.list_age_groups()
        weights = self.list_weights()
        titles = {t: 0 for t in _TITLES}
        titles["1–3 разряд"] = 0

        counts: dict[tuple[int | None, int], dict[str, int]] = {}
        for r in self.conn.execute(
            """SELECT p.organization, p.rank, c.age_group_id, w.id AS weight_id
               FROM category_entry e
               JOIN category c ON c.id=e.category_id
               JOIN weight_class w ON w.id=c.weight_class_id
               JOIN participant p ON p.id=e.participant_id
               WHERE c.tournament_id=?""",
            (self.tid(),),
        ):
            org = r["organization"] or "—"
            bucket = counts.setdefault((r["age_group_id"], r["weight_id"]), {})
            bucket[org] = bucket.get(org, 0) + 1
            rank = normalize_rank(r["rank"])
            if rank in titles:
                titles[rank] += 1
            elif rank in {"1", "2", "3", "1 РАЗРЯД", "2 РАЗРЯД", "3 РАЗРЯД"}:
                titles["1–3 разряд"] += 1

        def weights_for(age_id: int | None) -> list:
            if age_id is None:
                return list(weights)
            scoped = [w for w in weights if w.age_group_id in (None, age_id)]
            return scoped

        sections_src: list[tuple[str, int | None, list]] = []
        if groups:
            for g in groups:
                ws = weights_for(g.id)
                if ws:
                    sections_src.append((g.label, g.id, ws))
        elif weights:
            sections_src.append(("", None, list(weights)))

        sections = []
        for age_label, age_id, ws in sections_src:
            labels = [w.label for w in ws]
            orgs = sorted(
                {
                    org
                    for (gid, wid), by_org in counts.items()
                    if age_id is None or gid == age_id
                    for org in by_org
                }
            )
            if not orgs and age_id is not None:
                continue
            rows = []
            for org in orgs:
                cells = {}
                for w in ws:
                    gid = age_id if age_id is not None else w.age_group_id
                    cells[w.label] = counts.get((gid, w.id), {}).get(org, 0)
                rows.append(
                    {
                        "organization": org,
                        "cells": cells,
                        "total": sum(cells.values()),
                        "representative": self._rep(org),
                    }
                )
            col_totals = {w.label: sum(r["cells"].get(w.label, 0) for r in rows) for w in ws}
            sections.append(
                {
                    "age_label": age_label,
                    "age_group_id": age_id,
                    "weights": labels,
                    "rows": rows,
                    "col_totals": col_totals,
                    "total": sum(r["total"] for r in rows),
                }
            )

        # Совместимость со старым UI: одна плоская таблица, если возраст один.
        first = sections[0] if len(sections) == 1 else None
        return {
            "sections": sections,
            "weights": first["weights"] if first else [],
            "rows": first["rows"] if first else [],
            "col_totals": first["col_totals"] if first else {},
            "grand_total": sum(s["total"] for s in sections),
            "titles": titles,
        }

    def medalists(self) -> list[dict]:
        return [r for r in self.placements_report() if r["place"] <= 3]
