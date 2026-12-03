#include "TravelSystem.h"

#include "Algorithms.h"

namespace travel {
TravelSystem::TravelSystem() : currentPlan(nullptr), hasTourist(false) {}
TravelSystem::~TravelSystem() {
    for (TouristDestination* dest : catalog)
        delete dest;
    delete currentPlan;
}
void TravelSystem::clearData() {
    cities.clear();
    routes.clear();
    for (TouristDestination* dest : catalog)
        delete dest;
    catalog.clear();
    delete currentPlan;
    currentPlan = nullptr;
}
void TravelSystem::addCity(const City& city) { cities.push_back(city); }
void TravelSystem::addDestination(TouristDestination* dest) {
    if (dest)
        catalog.push_back(dest);
}
size_t TravelSystem::addRoute(const Route& route) {
    routes.push_back(route);
    return routes.size() - 1;
}
void TravelSystem::addLane(size_t routeIndex, const Lane& lane) {
    if (routeIndex >= routes.size())
        return;
    std::vector<Lane> lanes = routes[routeIndex].getLanes();
    lanes.push_back(lane);
    routes[routeIndex].setLanes(lanes);
}
const std::vector<City>& TravelSystem::getCities() const { return cities; }
void TravelSystem::setTouristProfile(const Tourist& t) {
    currentTourist = t;
    hasTourist = true;
}
const Tourist& TravelSystem::getTourist() const { return currentTourist; }
bool TravelSystem::hasProfile() const { return hasTourist; }
int TravelSystem::activeCityId() const {
    return hasTourist ? currentTourist.getTargetCityId() : -1;
}
std::vector<TouristDestination*> TravelSystem::catalogForCity(int cityId) const {
    std::vector<TouristDestination*> result;
    for (TouristDestination* dest : catalog) {
        if (cityId < 0 || dest->getCityId() == cityId)
            result.push_back(dest);
    }
    return result;
}
std::vector<Route> TravelSystem::routesForCity(int cityId) const {
    std::vector<Route> result;
    for (const Route& route : routes) {
        if (cityId < 0 || route.getCityId() == cityId)
            result.push_back(route);
    }
    return result;
}
std::vector<PathStep> TravelSystem::collapseCarPath(const std::vector<PathStep>& path, int startId,
                                                    int endId, int cityId) {
    if (path.empty())
        return path;
    for (const PathStep& s : path) {
        if (s.lane.type != LaneType::CarLane)
            return path; // шлях не повністю автомобільний — деталізацію лишаємо
    }
    // Власна машина: турист їде напряму від об'єкта до об'єкта, без ланцюжка перегонів
    double totalKm = 0.0;
    for (const PathStep& s : path)
        totalKm += s.route.getDistance();
    Lane car(LaneType::CarLane, "Direct drive", 1.0, 30.0, 0.0, 0.0);
    Route direct(cityId, startId, endId, totalKm, {car});
    std::vector<PathStep> out;
    out.push_back(PathStep(direct, car));
    return out;
}
std::vector<TouristDestination*> TravelSystem::getCatalog(int cityId) const {
    return catalogForCity(cityId);
}
std::vector<Route> TravelSystem::getRoutes(int cityId) const { return routesForCity(cityId); }
std::vector<TouristDestination*> TravelSystem::filterDestinations() {
    if (!hasTourist)
        return {};
    // Каталог лише обраного міста — локації різних міст не змішуються.
    // Первинна фільтрація на повний денний бюджет/час і стартову годину дня.
    return algorithms::linearFilter(catalogForCity(activeCityId()), currentTourist, DAY_START_HOUR,
                                    currentTourist.getDailyBudget(),
                                    currentTourist.getDailyTimeLimit());
}
void TravelSystem::sortDestinations(std::vector<TouristDestination*>& list) {
    if (hasTourist) {
        for (TouristDestination* dest : list) {
            dest->calculateRelevance(currentTourist, weightRating, weightTags, weightCost);
        }
    }
    algorithms::sortByRelevance(list);
}
TravelPlan TravelSystem::generatePersonalizedPlan() {
    TravelPlan plan(hasTourist ? currentTourist : Tourist());
    if (!hasTourist)
        return plan;

    const int cityId = activeCityId();
    const std::vector<Route> cityRoutes = routesForCity(cityId);

    // 1. Фільтрація каталогу обраного міста (лінійний пошук)
    std::vector<TouristDestination*> candidates = filterDestinations();
    // 2. Розрахунок релевантності та 3. сортування за нею
    sortDestinations(candidates);

    // Жадібний розподіл об'єктів по днях з динамічним перерахунком залишків
    std::vector<bool> visited(catalog.size(), false);
    auto indexOf = [&](const TouristDestination* d) -> size_t {
        for (size_t i = 0; i < catalog.size(); ++i)
            if (catalog[i] == d)
                return i;
        return catalog.size();
    };

    for (int day = 1; day <= currentTourist.getTripDays(); ++day) {
        double budgetLeft = currentTourist.getDailyBudget();
        double timeLeft = currentTourist.getDailyTimeLimit();
        double currentHour = DAY_START_HOUR;
        double ticketValidUntil = -1.0; // час закінчення чинного квитка (-1 — квитка ще не купувався)
        int currentId = -1; // вершина, у якій перебуває турист на початку кроку

        for (TouristDestination* dest : candidates) {
            size_t idx = indexOf(dest);
            if (idx < visited.size() && visited[idx])
                continue;
            if (dest->getCost() > budgetLeft)
                continue;
            if (dest->getVisitDuration() > timeLeft)
                continue;
            if (!dest->isOpen(currentHour))
                continue;

            std::vector<PathStep> path;
            double travelTime = 0.0;
            double travelCost = 0.0;
            if (currentId != -1) {
                // Дейкстра лише по ребрах обраного міста, з поточним залишком бюджету:
                // на кожному ребрі автоматично обирається найшвидша доступна лінія.
                // Без власної машини car_lane недоступна.
                const bool allowCar = currentTourist.getHasCar();
                path = algorithms::dijkstra(cityRoutes, currentId, dest->getId(), budgetLeft,
                                            allowCar);
                if (allowCar)
                    path = collapseCarPath(path, currentId, dest->getId(), cityId);
                if (path.empty())
                    continue; // вершина недосяжна — пропускаємо
                // Облік вартості шляху з квитком на 1 годину: перша платна лінія
                // (ціна > 0) купує квиток (ticketValidUntil = поточний_час + 1 год),
                // наступні платні лінії до закінчення квитка — безкоштовна пересадка.
                double stepHour = currentHour; // поточний час на старті кроку шляху
                for (PathStep& step : path) {
                    travelTime += step.timeHours;
                    double charged = step.cost; // повна ціна лінії до знижки за квиток
                    if (charged > 0.0) {
                        if (stepHour <= ticketValidUntil) {
                            charged = 0.0; // пересадка протягом години — безкоштовно
                        } else {
                            ticketValidUntil = stepHour + TICKET_VALID_HOURS; // новий квиток
                        }
                    }
                    step.cost = charged; // зберігаємо реально стягнуту ціну
                    travelCost += charged;
                    stepHour += step.timeHours;
                }
                if (travelTime + dest->getVisitDuration() > timeLeft)
                    continue;
                if (travelCost + dest->getCost() > budgetLeft)
                    continue;
            }

            // Пункт дня: об'єкт + деталізований шлях, яким до нього дійшли
            plan.addDayStep(day, *dest, path);

            budgetLeft -= dest->getCost() + travelCost;
            timeLeft -= dest->getVisitDuration() + travelTime;
            currentHour += dest->getVisitDuration() + travelTime;
            currentId = dest->getId();
            if (idx < visited.size())
                visited[idx] = true;
        }
    }

    plan.calculateTotalMetrics();
    delete currentPlan;
    currentPlan = new TravelPlan(plan);
    return plan;
}
const TravelPlan* TravelSystem::getCurrentPlan() const { return currentPlan; }
size_t TravelSystem::getCatalogSize() const { return catalog.size(); }
size_t TravelSystem::getRoutesCount() const { return routes.size(); }
size_t TravelSystem::getCitiesCount() const { return cities.size(); }

} // namespace travel
