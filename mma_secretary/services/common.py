"""Мелкие помощники сервисов. Без правил турнира и без HTTP."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r) -> dict[str, Any]:
    return dict(r) if r is not None else {}


# Протоколы и сетки: возраст целиком, внутри пол → дивизион → вес.
# Иначе при одинаковом sort_order строки мешаются по килограммам сквозь все возраста.
CATEGORY_ORDER_SQL = """
ag.sort_order, ag.year_from, ag.id,
CASE c.gender WHEN 'жен' THEN 1 ELSE 0 END,
d.sort_order, w.limit_kg, w.sort_order, w.id
"""
