from app.modules.module_3.base import TripBase
from app.modules.module_3.exceptions import InvalidServiceAreaError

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