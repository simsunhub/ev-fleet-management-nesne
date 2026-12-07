from collections import Counter

from app.modules.module_3.base import TripBase
from app.modules.module_3.exceptions import TripError, InvalidServiceAreaError, InvalidTripTypeError
from app.modules.module_3.exceptions import InvalidTripStatusError, VehicleNotReadyError
from app.modules.module_3.repository import TripRepository

MAX_DELIVERIES = 500
MAX_PASSENGERS = 60
DEFAULT_RESERVE_PERCENT = 10.0
VEHICLE_AVAILABLE = "available"


# Yük taşıyan teslimat seferi; her teslimat durağı ek enerji tüketir
class DeliveryTrip(TripBase):
    KWH_PER_KM = 0.25
    KWH_PER_STOP = 0.15
    REQUIRED_FIELDS = TripBase.REQUIRED_FIELDS + ("delivery_count",)

    # Teslimat seferini ortak alanlar ve teslimat sayısıyla oluşturur
    def __init__(self, trip_id, vehicle_id, driver_name, distance_km, trip_date, delivery_count, status=TripBase.STATUS_PLANNED):
        super().__init__(trip_id, vehicle_id, driver_name, distance_km, trip_date, status)
        self._delivery_count = self.validate_count(delivery_count, "delivery_count", MAX_DELIVERIES)

    # Seferde yapılacak teslimat sayısını döndürür
    @property
    def delivery_count(self):
        return self._delivery_count

    # Teslimat sayısını doğrular; biten seferde değişikliğe izin vermez
    @delivery_count.setter
    def delivery_count(self, value):
        self.ensure_editable()
        self._delivery_count = self.validate_count(value, "delivery_count", MAX_DELIVERIES)

    # Tüketim: mesafe x km başına kWh + teslimat sayısı x durak başına kWh
    def calculate_battery_consumption(self):
        return round(self.distance_km * self.KWH_PER_KM + self._delivery_count * self.KWH_PER_STOP, 2)

    # Teslimat seferinin tek satırlık özetini üretir
    def get_trip_summary(self):
        return f"Teslimat seferi | {self.describe_common()} | {self._delivery_count} teslimat | {self.calculate_battery_consumption()} kWh"

    # Teslimat başına düşen ortalama kilometreyi döndürür
    def average_km_per_delivery(self):
        return round(self.distance_km / self._delivery_count, 2)


# Yolcu taşıyan sefer; yolcu sayısı arttıkça tüketim artar
class PassengerTrip(TripBase):
    KWH_PER_KM = 0.18
    LOAD_FACTOR_PER_PASSENGER = 0.01
    REQUIRED_FIELDS = TripBase.REQUIRED_FIELDS + ("passenger_count",)

    # Yolcu seferini ortak alanlar ve yolcu sayısıyla oluşturur
    def __init__(self, trip_id, vehicle_id, driver_name, distance_km, trip_date, passenger_count, status=TripBase.STATUS_PLANNED):
        super().__init__(trip_id, vehicle_id, driver_name, distance_km, trip_date, status)
        self._passenger_count = self.validate_count(passenger_count, "passenger_count", MAX_PASSENGERS)

    # Seferdeki yolcu sayısını döndürür
    @property
    def passenger_count(self):
        return self._passenger_count

    # Yolcu sayısını doğrular; biten seferde değişikliğe izin vermez
    @passenger_count.setter
    def passenger_count(self, value):
        self.ensure_editable()
        self._passenger_count = self.validate_count(value, "passenger_count", MAX_PASSENGERS)

    # Tüketim: mesafe x km başına kWh x (1 + yolcu sayısı x yolcu başına yük katsayısı)
    def calculate_battery_consumption(self):
        load_factor = 1 + self._passenger_count * self.LOAD_FACTOR_PER_PASSENGER
        return round(self.distance_km * self.KWH_PER_KM * load_factor, 2)

    # Yolcu seferinin tek satırlık özetini üretir
    def get_trip_summary(self):
        return f"Yolcu seferi | {self.describe_common()} | {self._passenger_count} yolcu | {self.calculate_battery_consumption()} kWh"

    # Yolcu başına düşen enerji tüketimini kWh olarak döndürür
    def consumption_per_passenger(self):
        return round(self.calculate_battery_consumption() / self._passenger_count, 2)


# Bakım ve destek gibi hizmet seferi; hizmet bölgesi ve sabit ekipman enerjisi içerir
class ServiceTrip(TripBase):
    KWH_PER_KM = 0.22
    EQUIPMENT_KWH = 1.5
    REQUIRED_FIELDS = TripBase.REQUIRED_FIELDS + ("service_area",)

    # Hizmet seferini ortak alanlar ve hizmet bölgesiyle oluşturur
    def __init__(self, trip_id, vehicle_id, driver_name, distance_km, trip_date, service_area, status=TripBase.STATUS_PLANNED):
        super().__init__(trip_id, vehicle_id, driver_name, distance_km, trip_date, status)
        self._service_area = self.validate_area(service_area)

    # Seferin hizmet verdiği bölgeyi döndürür
    @property
    def service_area(self):
        return self._service_area

    # Hizmet bölgesini doğrular; biten seferde değişikliğe izin vermez
    @service_area.setter
    def service_area(self, value):
        self.ensure_editable()
        self._service_area = self.validate_area(value)

    # Tüketim: mesafe x km başına kWh + sabit ekipman enerjisi
    def calculate_battery_consumption(self):
        return round(self.distance_km * self.KWH_PER_KM + self.EQUIPMENT_KWH, 2)

    # Hizmet seferinin tek satırlık özetini üretir
    def get_trip_summary(self):
        return f"Hizmet seferi | {self.describe_common()} | bölge: {self._service_area} | {self.calculate_battery_consumption()} kWh"

    # Seferin verilen bölgeye hizmet verip vermediğini büyük/küçük harf gözetmeden söyler
    def serves_area(self, area):
        return isinstance(area, str) and self.normalize_text(self._service_area) == self.normalize_text(area)

    # Hizmet bölgesi adının en az 2 karakterli bir metin olduğunu doğrular
    @staticmethod
    def validate_area(value):
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise InvalidServiceAreaError("Hizmet bölgesi en az 2 karakterli bir metin olmalıdır")
        return value.strip()


# Sefer iş kurallarını yöneten servis; seferler dışarıdan verilen depoda tutulur
class TripService:
    TRIP_TYPES = {"delivery": DeliveryTrip, "passenger": PassengerTrip, "service": ServiceTrip}

    # Servisi verilen sefer deposu ve isteğe bağlı araç servisiyle (Modül 1) kurar
    def __init__(self, repository, vehicle_service=None):
        if not isinstance(repository, TripRepository):
            raise TripError("Servis bir TripRepository nesnesiyle oluşturulmalıdır")
        self._repository = repository
        self._vehicle_service = vehicle_service

    # Desteklenen sefer türü adlarını sıralı olarak döndürür
    @classmethod
    def available_types(cls):
        return tuple(sorted(cls.TRIP_TYPES))

    # Tür adına karşılık gelen sefer sınıfını döndürür; bilinmeyen türde hata verir
    @classmethod
    def get_trip_class(cls, trip_type):
        key = trip_type.strip().lower() if isinstance(trip_type, str) else None
        if key not in cls.TRIP_TYPES:
            raise InvalidTripTypeError(f"Geçersiz sefer türü: {trip_type!r}. Geçerli türler: {', '.join(cls.available_types())}")
        return cls.TRIP_TYPES[key]

    # Sefer nesnesinin tür adını döndürür (en özel kayıtlı sınıf seçilir); kayıtlı sınıf yoksa hata verir
    @classmethod
    def get_type_name(cls, trip):
        matches = [(name, trip_class) for name, trip_class in cls.TRIP_TYPES.items() if isinstance(trip, trip_class)]
        if not matches:
            raise InvalidTripTypeError(f"Kayıtlı olmayan sefer sınıfı: {type(trip).__name__}")
        return max(matches, key=lambda match: len(match[1].__mro__))[0]

    # Verilen türde yeni sefer oluşturur ve depoya ekler
    def create_trip(self, trip_type, **fields):
        trip = self._build_trip({"type": trip_type, "fields": fields})
        self._repository.add(trip)
        return trip

    # Numarasına göre seferi getirir
    def get_trip(self, trip_id):
        return self._repository.find_by_id(trip_id)

    # Seferi başlatır (planned -> active)
    def start_trip(self, trip_id):
        return self._run_action(trip_id, "start")

    # Seferi tamamlar (active -> completed)
    def complete_trip(self, trip_id):
        return self._run_action(trip_id, "complete")

    # Seferi iptal eder (planned veya active -> cancelled)
    def cancel_trip(self, trip_id):
        return self._run_action(trip_id, "cancel")

    # Seferi simüle eder: planlıysa başlatır, ardından tamamlar
    def simulate_trip(self, trip_id):
        trip = self.get_trip(trip_id)
        if trip.status == TripBase.STATUS_PLANNED:
            trip.start()
        trip.complete()
        return trip

    # Seferin batarya tüketimini kWh olarak hesaplar
    def calculate_consumption(self, trip_id):
        return self.get_trip(trip_id).calculate_battery_consumption()

    # Seferin tüketimini verilen batarya kapasitesine göre yüzde olarak hesaplar
    def calculate_battery_percent(self, trip_id, battery_capacity_kwh):
        return self.get_trip(trip_id).calculate_battery_percent(battery_capacity_kwh)

    # Seferi değiştirmeden, farklı bir mesafe için tüketimi tahmin eder
    def estimate_consumption(self, trip_id, distance_km):
        trip = self.get_trip(trip_id)
        what_if = type(trip).from_dict({**trip.to_dict(), "distance_km": distance_km})
        return what_if.calculate_battery_consumption()

    # Sürücünün seferlerini tarihe göre sıralı döndürür
    def list_trips_by_driver(self, driver_name):
        return self._repository.find_by_driver(driver_name)

    # Sürücünün seferlerinin toplam kilometresini verir; varsayılan olarak yalnızca tamamlananlar, status=None ise hepsi
    def total_distance_by_driver(self, driver_name, status=TripBase.STATUS_COMPLETED):
        trips = self.list_trips_by_driver(driver_name)
        if status is not None:
            key = TripBase.validate_status(status)
            trips = [trip for trip in trips if trip.status == key]
        return round(sum(trip.distance_km for trip in trips), 2)

    # Tarih aralığındaki seferlerden rapor üretir; toplam km ve tüketimde iptal edilenler hariçtir
    def generate_report(self, start_date, end_date):
        trips = self._repository.find_by_date_range(start_date, end_date)
        counted = [trip for trip in trips if trip.status != TripBase.STATUS_CANCELLED]
        return {
            "start_date": TripBase.parse_date(start_date).isoformat(),
            "end_date": TripBase.parse_date(end_date).isoformat(),
            "trip_count": len(trips),
            "by_status": dict(Counter(trip.status for trip in trips)),
            "by_type": dict(Counter(type(trip).__name__ for trip in trips)),
            "total_distance_km": round(sum(trip.distance_km for trip in counted), 2),
            "total_consumption_kwh": round(sum(trip.calculate_battery_consumption() for trip in counted), 2),
            "summaries": [trip.get_trip_summary() for trip in trips],
        }

    # Rapor sözlüğünü okunabilir, çok satırlı metne çevirir
    @staticmethod
    def format_report(report):
        lines = [f"Sefer raporu: {report['start_date']} - {report['end_date']}", f"Sefer sayısı: {report['trip_count']}"]
        lines += [f"Durumlar: {report['by_status']}", f"Türler: {report['by_type']}"]
        lines += [f"Toplam mesafe (iptal hariç): {report['total_distance_km']} km"]
        lines += [f"Toplam tüketim (iptal hariç): {report['total_consumption_kwh']} kWh"]
        return "\n".join(lines + [f"  - {summary}" for summary in report["summaries"]])

    # Depodaki seferleri [{"type", "fields"}] planları olarak tarih sırasıyla dışa aktarır
    def export_trips(self):
        return [{"type": self.get_type_name(trip), "fields": trip.to_dict()} for trip in self._repository.list_all()]

    # Planları depoya yükler; hepsi önce doğrulanır, biri eklenemezse eklenenler geri alınır (ya hepsi ya hiçbiri)
    def import_trips(self, plans):
        if not isinstance(plans, (list, tuple)):
            raise TripError("Sefer planları bir liste olmalıdır")
        trips = [self._build_trip(plan) for plan in plans]
        added = []
        try:
            for trip in trips:
                self._repository.add(trip)
                added.append(trip)
        except TripError:
            for trip in added:
                self._repository.remove(trip.trip_id)
            raise
        return trips

    # Seferi bulup verilen işlemi (start, complete, cancel) uygular
    def _run_action(self, trip_id, action):
        trip = self.get_trip(trip_id)
        getattr(trip, action)()
        return trip

    # {"type", "fields"} biçimindeki planı doğrulayıp sefer nesnesine çevirir
    @classmethod
    def _build_trip(cls, plan):
        if not isinstance(plan, dict) or "type" not in plan or "fields" not in plan:
            raise TripError("Sefer planı 'type' ve 'fields' anahtarlarını içermelidir")
        return cls.get_trip_class(plan["type"]).from_dict(plan["fields"])

    # Araç servisini döndürür; servis verilmemişse hata verir
    def _require_vehicle_service(self):
        if self._vehicle_service is None:
            raise TripError("Bu işlem için servis bir araç servisiyle (Modül 1) oluşturulmalıdır")
        return self._vehicle_service

    # Seferin verilen duruma geçebildiğini doğrular; geçemiyorsa araca dokunmadan hata verir
    def _ensure_transition(self, trip, target_status):
        if not trip.can_transition_to(target_status):
            raise InvalidTripStatusError(f"'{trip.status}' durumundan '{target_status}' durumuna geçilemez")

    # Tahmini tüketime yedek payını ekleyerek aracın sefer için gereken batarya yüzdesini hesaplar
    def _required_battery_percent(self, trip_id, reserve_percent):
        if isinstance(reserve_percent, bool) or not isinstance(reserve_percent, (int, float)) or not 0 <= reserve_percent <= 100:
            raise TripError("Yedek payı 0 ile 100 arasında bir sayı olmalıdır")
        return round(self.estimate_battery_percent(trip_id) + reserve_percent, 2)

    # Seferin tahmini tüketimini, aracın batarya kapasitesine göre yüzde olarak hesaplar
    def estimate_battery_percent(self, trip_id):
        trip = self.get_trip(trip_id)
        vehicle = self._require_vehicle_service().get_vehicle(trip.vehicle_id)
        return trip.calculate_battery_percent(vehicle.battery_capacity_kwh)

    # Aracın uygunluğunu ve bataryasını (tahmini tüketim + yedek pay) araç servisinde denetler
    def check_vehicle_ready(self, trip_id, reserve_percent=DEFAULT_RESERVE_PERCENT):
        required = self._required_battery_percent(trip_id, reserve_percent)
        if required > 100:
            return {"is_ready": False, "reason": "trip_exceeds_battery_capacity"}
        return self._vehicle_service.check_trip_readiness(self.get_trip(trip_id).vehicle_id, required_battery=required)

    # Aracı denetler; hazırsa aracı sefere atar ve seferi başlatır, değilse VehicleNotReadyError verir
    def start_trip_with_vehicle(self, trip_id, reserve_percent=DEFAULT_RESERVE_PERCENT):
        vehicle_service = self._require_vehicle_service()
        trip = self.get_trip(trip_id)
        self._ensure_transition(trip, TripBase.STATUS_ACTIVE)
        readiness = self.check_vehicle_ready(trip_id, reserve_percent)
        if not readiness["is_ready"]:
            raise VehicleNotReadyError(f"Araç sefere hazır değil: {readiness['reason']}")
        vehicle_service.assign_vehicle_to_trip(trip.vehicle_id, min_battery=self._required_battery_percent(trip_id, reserve_percent))
        trip.start()
        return trip

    # Seferi tamamlar ve aracın bataryasını düşürür; araç servisinin sonuç sözlüğünü döndürür
    def complete_trip_with_vehicle(self, trip_id):
        vehicle_service = self._require_vehicle_service()
        trip = self.get_trip(trip_id)
        self._ensure_transition(trip, TripBase.STATUS_COMPLETED)
        result = vehicle_service.complete_trip_for_vehicle(trip.vehicle_id, distance_km=trip.distance_km)
        trip.complete()
        return result

    # Seferi iptal eder; sefer başlamışsa aracı tekrar müsait yapar
    def cancel_trip_with_vehicle(self, trip_id):
        vehicle_service = self._require_vehicle_service()
        trip = self.get_trip(trip_id)
        self._ensure_transition(trip, TripBase.STATUS_CANCELLED)
        if trip.status == TripBase.STATUS_ACTIVE:
            vehicle_service.change_vehicle_status(trip.vehicle_id, VEHICLE_AVAILABLE)
        trip.cancel()
        return trip


DEFAULT_TRIP_PLANS = [
    {"type": "passenger", "fields": {"trip_id": "T-001", "vehicle_id": "VH-001", "driver_name": "Ali Veli", "distance_km": 120, "trip_date": "2026-12-10", "passenger_count": 4}},
    {"type": "delivery", "fields": {"trip_id": "T-002", "vehicle_id": "VH-002", "driver_name": "Ayşe Kaya", "distance_km": 60, "trip_date": "2026-12-10", "delivery_count": 8}},
    {"type": "passenger", "fields": {"trip_id": "T-003", "vehicle_id": "VH-003", "driver_name": "Mehmet Demir", "distance_km": 50, "trip_date": "2026-12-11", "passenger_count": 12}},
]


# Modül 1 araç servisiyle bütünleşik sefer senaryosunu çalıştırır; planlar [{"type", "fields"}] biçiminde dışarıdan verilebilir
def run_integrated_trip_step(vehicle_service, trip_plans=None):
    service = TripService(TripRepository(), vehicle_service)
    created = []
    for plan in DEFAULT_TRIP_PLANS if trip_plans is None else trip_plans:
        trip = service.create_trip(plan["type"], **plan["fields"])
        created.append(trip)
        print(f"  Sefer planlandı: {trip.get_trip_summary()}")
        try:
            estimated = service.estimate_battery_percent(trip.trip_id)
            service.start_trip_with_vehicle(trip.trip_id)
            result = service.complete_trip_with_vehicle(trip.trip_id)
        except VehicleNotReadyError as error:
            service.cancel_trip_with_vehicle(trip.trip_id)
            print(f"  {trip.trip_id} iptal edildi: {error}")
        else:
            print(f"  {trip.trip_id} tamamlandı | tahmini tüketim: %{estimated} | araçtan düşen: %{result['battery_consumed']} "
                  f"| kalan: %{result['remaining_battery']} | şarj gerekli: {result['needs_charging']}")
    if created:
        dates = sorted(trip.trip_date for trip in created)
        print(TripService.format_report(service.generate_report(dates[0], dates[-1])))
    return service