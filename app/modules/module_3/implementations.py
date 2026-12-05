from collections import Counter

from app.modules.module_3.base import TripBase
from app.modules.module_3.exceptions import TripError, InvalidServiceAreaError, InvalidTripTypeError
from app.modules.module_3.repository import TripRepository

MAX_DELIVERIES = 500
MAX_PASSENGERS = 60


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
        return isinstance(area, str) and self._service_area.casefold() == area.strip().casefold()

    # Hizmet bölgesi adının en az 2 karakterli bir metin olduğunu doğrular
    @staticmethod
    def validate_area(value):
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise InvalidServiceAreaError("Hizmet bölgesi en az 2 karakterli bir metin olmalıdır")
        return value.strip()


# Sefer iş kurallarını yöneten servis; seferler dışarıdan verilen depoda tutulur
class TripService:
    TRIP_TYPES = {"delivery": DeliveryTrip, "passenger": PassengerTrip, "service": ServiceTrip}

    # Servisi verilen sefer deposuyla kurar
    def __init__(self, repository):
        if not isinstance(repository, TripRepository):
            raise TripError("Servis bir TripRepository nesnesiyle oluşturulmalıdır")
        self._repository = repository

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

    # Verilen türde yeni sefer oluşturur ve depoya ekler
    def create_trip(self, trip_type, **fields):
        trip = self.get_trip_class(trip_type).from_dict(fields)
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

    # Seferi bulup verilen işlemi (start, complete, cancel) uygular
    def _run_action(self, trip_id, action):
        trip = self.get_trip(trip_id)
        getattr(trip, action)()
        return trip