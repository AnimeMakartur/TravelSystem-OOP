"""Константи інтерфейсу: теги інтересів, колонки таблиць, параметри пошуку й сортування."""

# Теги інтересів: (категорія, [(ключ_для_ядра, підпис_UI), ...])
InterestCategories = [
    (
        "Thematic interests",
        [
            ("history", "History"),
            ("architecture", "Architecture"),
            ("art", "Art"),
            ("science_tech", "Science and Technology"),
            ("nature", "Nature"),
            ("religion", "Religion and Temples"),
            ("entertainment", "Entertainment"),
            ("gastronomy", "Gastronomy"),
            ("shopping", "Shopping"),
            ("panoramic", "Panoramas"),
        ],
    ),
    (
        "Space and location format",
        [
            ("outdoor", "Outdoor"),
            ("indoor", "Indoor"),
            ("scenic_route", "Scenic pedestrian routes"),
        ],
    ),
    (
        "Pace and duration",
        [
            ("quick_visit", "Quick visit (15–45 min)"),
            ("deep_dive", "Deep dive (1.5–3+ h)"),
            ("relaxing", "Relaxing"),
            ("active", "Active leisure"),
        ],
    ),
    (
        "Budget and audience",
        [
            ("free_entry", "Free entry"),
            ("budget_friendly", "Budget friendly"),
            ("premium", "Premium / Exclusive"),
            ("family_friendly", "Family friendly"),
            ("nightlife", "Nightlife"),
            ("accessible", "Accessible"),
        ],
    ),
]
AllInterestKeys = [k for _, items in InterestCategories for k, _ in items]
DefaultInterests = {"history", "architecture"}
HotelMarkers = {"hotel", "hotels", "hostel", "accommodation", "lodging"}
CatalogColumns = ["Type", "Name", "Price, EUR", "Rating", "Opens", "Closes", "Tags", "Details"]
CatalogNumeric = {2, 3, 4, 5}
CatalogSearchColumns = (0, 1, 6, 7)
SortOptions = ["No sorting", "Relevance ↓", "Price ↑", "Price ↓", "Rating ↓"]
SortColumnMap = {2: 2, 3: 2, 4: 3}
SortAscending = {2: True, 3: False, 4: False}
PlanColumns = ["Step", "Time, h", "Cost, EUR", "Details"]
PathColumns = ["Transfer", "Distance, km", "Time, h", "Cost, EUR", "Chosen transport / line"]
