"""Допоміжні функції форматування: комірки таблиць, назви транспорту, збагачення
lane-об'єктів рядковими полями та текстовий підсумок плану.

Функції публічні (без нижнього підкреслення); унизу — сумісні alias-и зі старими
приватними іменами (_item, _fmtTransport, _enrichLanes, _fmtPlanSummary).
"""

from lane_types import enrich_lane


def item(value, text=None, numeric=False):
    # PyQt6 імпортуємо лениво: модуль використовується і з консолі (без GUI)
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QTableWidgetItem
    t = text if text is not None else (f"{value:g}" if numeric else str(value))
    it = QTableWidgetItem(t)
    it.setData(Qt.ItemDataRole.EditRole, float(value) if numeric else str(value))
    return it


def fmt_transport(lane):
    t = lane.get("transport") or lane.get("description") or lane.get("type", "")
    rn = lane.get("routeName", "")
    return f'{t} "{rn}"' if rn else t


def enrich_lanes(obj):
    """Рекурсивно збагатити всі lane-об'єкти в структурі рядковими/укр. полями."""
    if isinstance(obj, dict):
        if "type" in obj and isinstance(obj.get("type"), int) and "routeName" in obj:
            enrich_lane(obj)
        for v in obj.values():
            enrich_lanes(v)
    elif isinstance(obj, list):
        for item in obj:
            enrich_lanes(item)
    return obj


def fmt_plan_summary(plan):
    """Текстовий підсумок плану."""
    lines = [
        f"=== Personalized travel plan for {plan.get('tourist', '')} "
        f"(city: {plan.get('targetCityName') or 'Unknown city'}, "
        f"hotel: {plan.get('targetHotelName') or 'Not selected'}) ===",
        f"Total: cost {plan.get('totalCost', 0):g} EUR "
        f"(remaining budget {plan.get('remainingBudget', 0):g} EUR), "
        f"time on site {plan.get('totalVisitTime', 0):g} h, "
        f"travel time {plan.get('totalTravelTime', 0):g} h, "
        f"total {plan.get('totalDuration', 0):g} h.",
        "",
    ]
    for day in plan.get("days", []):
        lines.append(f"Day {day['day']}:")
        items = day.get("items", [])
        if not items:
            lines.append("  (free day)")
            lines.append("")
            continue
        for i, item in enumerate(items):
            dest = item.get("destination")
            for t in item.get("transfers", []):
                lane = t.get("lane", {})
                desc = lane.get("description", lane.get("type", ""))
                action = "transfer" if dest else "return"
                lines.append(
                    f"  -> {action} {t.get('fromName') or 'Unknown destination'} -> "
                    f"{t.get('toName') or 'Unknown destination'}: {t['distanceKm']:g} km, "
                    f"{t['timeHours']:g} h, {t['cost']:g} EUR — {desc}"
                )
            if dest:
                lines.append(
                    f"  {i + 1}. {dest['name']} ({dest['type']}, {dest['cost']:g} EUR, "
                    f"{dest['visitDuration']:g} h, rating {dest['rating']:g})"
                )
        lines.append("")
    return "\n".join(lines)


# Сумісні alias-и зі старими приватними іменами (на випадок зовнішніх імпортів)
_item = item
_fmtTransport = fmt_transport
_enrichLanes = enrich_lanes
_fmtPlanSummary = fmt_plan_summary
