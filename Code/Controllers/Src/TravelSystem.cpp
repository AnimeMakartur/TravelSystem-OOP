#include "TravelSystem.h"

#include "Algorithms.h"

#include <algorithm>
#include <cctype>

namespace travel {
namespace {
std::string normalized(std::string text) {
    std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return text;
}

bool isHotelDestination(const TouristDestination* dest) {
    if (!dest)
        return false;
    if (normalized(dest->getType()) == "hotel")
        return true;
    for (const std::string& tag : dest->getTags()) {
        const std::string marker = normalized(tag);
        if (marker == "hotel" || marker == "hotels" || marker == "hostel" ||
            marker == "accommodation" || marker == "lodging")
            return true;
    }
    const std::string name = normalized(dest->getName());
    return name.find("hotel") != std::string::npos ||
           name.find("hostel") != std::string::npos;
}
} // namespace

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
    // Готелі є точками початку/фінішу дня, а не об'єктами для огляду.
    std::vector<TouristDestination*> cityCatalog = catalogForCity(activeCityId());
    cityCatalog.erase(std::remove_if(cityCatalog.begin(), cityCatalog.end(), isHotelDestination),
                      cityCatalog.end());
    // Первинна фільтрація на повний денний бюджет/час і стартову годину дня.
    return algorithms::linearFilter(cityCatalog, currentTourist, DAY_START_HOUR,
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
    const int hotelId = currentTourist.getTargetHotelId();
    const bool hasHotel = hotelId >= 0;
    const bool allowCar = currentTourist.getHasCar();
    const std::vector<Route> cityRoutes = routesForCity(cityId);

    // 1. Фільтрація каталогу обраного міста (лінійний пошук)
    std::vector<TouristDestination*> candidates = filterDestinations();
    // 2. Розрахунок релевантності та 3. сортування за нею
    sortDestinations(candidates);

    auto buildPath = [&](int fromId, int toId, double budget) {
        std::vector<PathStep> path =
            algorithms::dijkstra(cityRoutes, fromId, toId, budget, allowCar);
        if (allowCar)
            path = collapseCarPath(path, fromId, toId, cityId);
        return path;
    };
    auto addPathMetrics = [](const std::vector<PathStep>& path, double& time, double& cost) {
        for (const PathStep& step : path) {
            time += step.timeHours;
            cost += step.cost;
        }
    };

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
        int currentId = hasHotel ? hotelId : -1; // кожен день починається в обраному готелі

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
                // Перший переїзд дня — з готелю; далі — від попередньої локації.
                path = buildPath(currentId, dest->getId(), budgetLeft);
                if (path.empty())
                    continue; // вершина недосяжна — пропускаємо
                addPathMetrics(path, travelTime, travelCost);
            }

            if (travelCost + dest->getCost() > budgetLeft)
                continue;
            if (travelTime + dest->getVisitDuration() > timeLeft)
                continue;
            if (!dest->isOpen(currentHour + travelTime))
                continue;

            // Резервуємо час і бюджет на повернення до готелю саме з цієї локації.
            // Якщо пізніше буде додано наступну локацію, цей резерв заміниться новим маршрутом.
            if (hasHotel) {
                const double budgetAfterVisit = budgetLeft - travelCost - dest->getCost();
                const double timeAfterVisit = timeLeft - travelTime - dest->getVisitDuration();
                const std::vector<PathStep> returnPath =
                    buildPath(dest->getId(), hotelId, budgetAfterVisit);
                if (returnPath.empty())
                    continue;
                double returnTime = 0.0;
                double returnCost = 0.0;
                addPathMetrics(returnPath, returnTime, returnCost);
                if (returnCost > budgetAfterVisit || returnTime > timeAfterVisit)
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

        // Завершуємо непорожній день маршрутом від останньої локації до того ж готелю.
        if (hasHotel && currentId != -1 && currentId != hotelId) {
            const std::vector<PathStep> returnPath = buildPath(currentId, hotelId, budgetLeft);
            double returnTime = 0.0;
            double returnCost = 0.0;
            addPathMetrics(returnPath, returnTime, returnCost);
            if (!returnPath.empty() && returnCost <= budgetLeft && returnTime <= timeLeft) {
                plan.addDayReturn(day, returnPath);
                budgetLeft -= returnCost;
                timeLeft -= returnTime;
            }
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
