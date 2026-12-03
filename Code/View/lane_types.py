"""Довідник типів смуг/ліній транспорту (перенесено з C++ Lane.cpp).

C++ ядро оперує типом смуги як int (enum LaneType), а всі рядкові
представлення, українські назви та дефолтні параметри — тут, у Python.
Порядок записів відповідає enum class LaneType у Lane.h.
"""

# Індекс = int-значення enum LaneType у C++ (має збігатися з Lane.h)
LANE_KEYS = [
    "sidewalk",
    "bike_lane",
    "car_lane",
    "bus_lane",
    "metrobus",
    "tram_line",
    "suburban_rail",
    "railway",
]

# Коротка назва (typeUkr)
LANE_NAMES_UKR = [
    "sidewalk",
    "bike lane",
    "car lane",
    "dedicated bus lane",
    "metrobus line",
    "express tram",
    "suburban train",
    "city railway",
]

# Опис виду транспорту (transportUkr)
LANE_TRANSPORT_UKR = [
    "On foot (sidewalk)",
    "Bicycle (bike lane)",
    "Car (general lane)",
    "Bus (dedicated bus lane)",
    "Metrobus (BRT)",
    "Express tram",
    "Suburban train",
    "City railway",
]

# Лінії, дозволені у пішохідній зоні (на ребрах, де є sidewalk):
# ходьба пішки і велосипед — bike_lane дозволена скрізь, де дозволено ходити пішки.
PEDESTRIAN_ZONE_LANES = ("sidewalk", "bike_lane")

# Дефолтні параметри: (baseSpeedKmh, speedMultiplier, cost, waitTimeHours, costPerKm).
# costPerKm — ціна за кілометр (bike_lane: у БД задається 1.0 EUR/км, за замовчуванням 0);
# для всіх інших ліній 0, тому їхня ціна лишається фіксованою за ребро (cost).
LANE_DEFAULTS = [
    (5.0, 1.0, 0.0, 0.0, 0.0),      # sidewalk
    (15.0, 1.0, 0.0, 0.0, 0.0),     # bike_lane (costPerKm задається в БД, напр. 1.0)
    (30.0, 1.0, 0.0, 0.0, 0.0),     # car_lane
    (30.0, 1.3, 0.30, 0.15, 0.0),   # bus_lane
    (40.0, 1.5, 0.40, 0.10, 0.0),   # metrobus
    (35.0, 1.6, 0.30, 0.12, 0.0),   # tram_line
    (70.0, 1.4, 0.60, 0.25, 0.0),   # suburban_rail
    (90.0, 1.6, 0.90, 0.30, 0.0),   # railway
]

# Типова назва маршруту, якщо routeName у БД не заданий (щоб у плані не було порожньої
# назви лінії). Для sidewalk/car_lane — порожній рядок: там достатньо самого виду транспорту.
LANE_DEFAULT_NAMES = [
    "",                # sidewalk
    "Bike rental",     # bike_lane
    "",                # car_lane
    "Bus",             # bus_lane
    "Metrobus",        # metrobus
    "Tram",            # tram_line
    "Suburban train",  # suburban_rail
    "Railway",         # railway
]

# Альтернативні рядкові ключі (українські синоніми) -> canonical key
LANE_ALIASES = {
    "тротуар": "sidewalk",
    "велодоріжка": "bike_lane",
    "велосипедна доріжка": "bike_lane",
    "автомобільна смуга": "car_lane",
    "автомобільна дорога": "car_lane",
    "автобусна смуга": "bus_lane",
    "виділена автобусна смуга": "bus_lane",
    "метробус": "metrobus",
    "brt": "metrobus",
    "лінія метробуса": "metrobus",
    "трамвайна лінія": "tram_line",
    "швидкісний трамвай": "tram_line",
    "відокремлена лінія трамвая": "tram_line",
    "приміська електричка": "suburban_rail",
    "електричка": "suburban_rail",
    "залізниця": "railway",
    "залізнична колія": "railway",
    "міська залізниця": "railway",
}


def lane_type_to_int(key):
    """Canonical рядковий ключ (або синонім) -> int enum для C++ API."""
    key = LANE_ALIASES.get(key, key)
    try:
        return LANE_KEYS.index(key)
    except ValueError:
        return 0  # sidewalk за замовчуванням


def lane_type_from_int(value):
    """int enum з C++ -> canonical рядковий ключ."""
    idx = int(value)
    if 0 <= idx < len(LANE_KEYS):
        return LANE_KEYS[idx]
    return "sidewalk"


def lane_type_ukr(value):
    idx = int(value)
    return LANE_NAMES_UKR[idx] if 0 <= idx < len(LANE_NAMES_UKR) else "sidewalk"


def lane_transport_ukr(value):
    idx = int(value)
    return LANE_TRANSPORT_UKR[idx] if 0 <= idx < len(LANE_TRANSPORT_UKR) else "On foot (sidewalk)"


def lane_defaults(key):
    """Дефолтні параметри смуги.

    Повертає (baseSpeedKmh, speedMultiplier, cost, waitTimeHours, costPerKm).
    """
    idx = lane_type_to_int(key)
    return LANE_DEFAULTS[idx]


def lane_default_name(key):
    """Типова назва маршруту смуги, якщо ``routeName`` у БД не заданий."""
    idx = lane_type_to_int(key)
    return LANE_DEFAULT_NAMES[idx]


def lane_describe(lane):
    """Людиночитний опис смуги: «Вид транспорту „Назва маршруту“»."""
    transport = lane_transport_ukr(lane["typeInt"])
    name = lane.get("routeName", "")
    return f"{transport} «{name}»" if name else transport


def lane_effective_cost(lane, distanceKm):
    """Повна ціна лінії за ребро: cost + costPerKm * distanceKm (як Lane::effectiveCost у C++)."""
    return float(lane.get("cost", 0.0)) + float(lane.get("costPerKm", 0.0)) * float(distanceKm)


def is_ticket_transfer(step):
    """Чи крок шляху є безкоштовною пересадкою за квитком на 1 годину.

    Так, якщо лінія платна (lane_effective_cost > 0), а стягнута за крок ціна
    (step["cost"]) дорівнює 0: квиток, куплений раніше протягом години, покриває цю лінію.
    """
    lane = step.get("lane", {})
    return step.get("cost", 0.0) == 0.0 and lane_effective_cost(lane, step.get("distanceKm", 0.0)) > 0.0


def enrich_lane(lane):
    """Додати до dict смуги (що прийшов з C++ JSON) рядкові/українські поля."""
    t = lane.get("type", 0)
    if isinstance(t, str):
        t = lane_type_to_int(t)
    lane["typeInt"] = t
    lane["type"] = lane_type_from_int(t)
    lane["typeUkr"] = lane_type_ukr(t)
    lane["transportUkr"] = lane_transport_ukr(t)
    lane["description"] = lane_describe(lane)
    return lane
