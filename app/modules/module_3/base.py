import math
from abc import ABC, abstractmethod
from datetime import date, datetime

from app.modules.module_3.exceptions import TripError, InvalidTripStatusError, InvalidIdentifierError
from app.modules.module_3.exceptions import InvalidDistanceError, InvalidDriverError, InvalidTripDateError, InvalidCountError

MAX_DISTANCE_KM = 1500


# Değerin gerçek ve sonlu bir sayı olup olmadığını kontrol eder (bool sayılmaz)
def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# Tüm sefer türlerinin ortak soyut taban sınıfı
class TripBase(ABC):
    STATUS_PLANNED = "planned"
    STATUS_ACTIVE = "active"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"
    TRANSITIONS = {
        STATUS_PLANNED: (STATUS_ACTIVE, STATUS_CANCELLED),
        STATUS_ACTIVE: (STATUS_COMPLETED, STATUS_CANCELLED),
        STATUS_COMPLETED: (),
        STATUS_CANCELLED: (),
    }
    REQUIRED_FIELDS = ("trip_id", "vehicle_id", "driver_name", "distance_km", "trip_date")

    # Yeni bir sefer oluşturur ve tüm alanları doğrular
    def __init__(self, trip_id, vehicle_id, driver_name, distance_km, trip_date, status=STATUS_PLANNED):
        self._trip_id = self.validate_identifier(trip_id, "trip_id")
        self._vehicle_id = self.validate_identifier(vehicle_id, "vehicle_id")
        self.driver_name = driver_name
        self.distance_km = distance_km
        self.trip_date = trip_date
        self._status = self.validate_status(status)

    # Sefer numarasını döndürür (değiştirilemez)
    @property
    def trip_id(self):
        return self._trip_id

    # Seferin atandığı araç numarasını döndürür
    @property
    def vehicle_id(self):
        return self._vehicle_id

    # Aracı değiştirir; yalnızca planlanmış seferlerde izin verilir
    @vehicle_id.setter
    def vehicle_id(self, value):
        if self._status != self.STATUS_PLANNED:
            raise InvalidTripStatusError("Araç yalnızca planlanmış seferde değiştirilebilir")
        self._vehicle_id = self.validate_identifier(value, "vehicle_id")

    # Sürücü adını döndürür
    @property
    def driver_name(self):
        return self._driver_name

    # Sürücü adını en az 2 karakterli metin olarak doğrulayıp kaydeder
    @driver_name.setter
    def driver_name(self, value):
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise InvalidDriverError("Sürücü adı en az 2 karakterli bir metin olmalıdır")
        self._driver_name = value.strip()

    # Seferin kilometre cinsinden mesafesini döndürür
    @property
    def distance_km(self):
        return self._distance_km

    # Mesafeyi doğrulayıp ondalıklı sayı olarak kaydeder
    @distance_km.setter
    def distance_km(self, value):
        self._distance_km = self.validate_distance(value)

    # Sefer tarihini date nesnesi olarak döndürür
    @property
    def trip_date(self):
        return self._trip_date

    # Tarihi date, datetime veya YYYY-AA-GG metninden çevirip kaydeder
    @trip_date.setter
    def trip_date(self, value):
        self._trip_date = self.parse_date(value)

    # Sefer durumunu döndürür
    @property
    def status(self):
        return self._status

    # Durumu doğrular ve yalnızca izinli geçişlerde değiştirir
    @status.setter
    def status(self, value):
        new_status = self.validate_status(value)
        if new_status not in self.get_allowed_transitions(self._status):
            raise InvalidTripStatusError(f"'{self._status}' durumundan '{new_status}' durumuna geçilemez")
        self._status = new_status

    # Mesafeye ve sefer türüne göre tüketilen enerjiyi kWh olarak hesaplar
    @abstractmethod
    def calculate_battery_consumption(self):
        pass

    # Seferin türüne özgü kısa bir özet metni üretir
    @abstractmethod
    def get_trip_summary(self):
        pass

    # Tüketimi aracın batarya kapasitesine göre yüzde olarak hesaplar
    def calculate_battery_percent(self, battery_capacity_kwh):
        return self.consumption_to_percent(self.calculate_battery_consumption(), battery_capacity_kwh)

    # Seferi başlatır (planned -> active)
    def start(self):
        self.status = self.STATUS_ACTIVE

    # Seferi tamamlar (active -> completed)
    def complete(self):
        self.status = self.STATUS_COMPLETED

    # Seferi iptal eder (planned veya active -> cancelled)
    def cancel(self):
        self.status = self.STATUS_CANCELLED

    # Verilen duruma geçişin mümkün olup olmadığını söyler
    def can_transition_to(self, new_status):
        return self.validate_status(new_status) in self.get_allowed_transitions(self._status)

    # Sefer tamamlandıysa veya iptal edildiyse True döndürür
    def is_finished(self):
        return self._status in (self.STATUS_COMPLETED, self.STATUS_CANCELLED)

    # Biten seferde değişiklik yapılmasını engeller
    def ensure_editable(self):
        if self.is_finished():
            raise InvalidTripStatusError(f"'{self._status}' durumundaki sefer değiştirilemez")

    # Tüm sefer türlerinde ortak olan özet parçasını üretir
    def describe_common(self):
        return f"{self._trip_id} | {self._driver_name} | {self._vehicle_id} | {self._distance_km} km | {self._status}"

    # Seferi sözlüğe çevirir (tarih metin olarak yazılır)
    def to_dict(self):
        data = {name: getattr(self, name) for name in self.REQUIRED_FIELDS}
        data["trip_date"] = self._trip_date.isoformat()
        data["status"] = self._status
        return data

    # Sefer özetini metin olarak döndürür
    def __str__(self):
        return self.get_trip_summary()

    # Geliştirici için kısa bir gösterim üretir
    def __repr__(self):
        return f"{type(self).__name__}(trip_id={self._trip_id!r}, status={self._status!r})"

    # Geçerli durum adlarını sırasıyla döndürür
    @classmethod
    def get_valid_statuses(cls):
        return tuple(cls.TRANSITIONS)

    # Verilen durumdan geçilebilecek durumları döndürür
    @classmethod
    def get_allowed_transitions(cls, status):
        return cls.TRANSITIONS[cls.validate_status(status)]

    # Durum metnini sadeleştirip geçerliyse döndürür, değilse hata fırlatır
    @classmethod
    def validate_status(cls, value):
        normalized = value.strip().lower() if isinstance(value, str) else None
        if normalized not in cls.TRANSITIONS:
            raise InvalidTripStatusError(f"Geçersiz sefer durumu: {value!r}")
        return normalized

    # Sözlükten (örneğin JSON verisinden) çağrıldığı sınıfın nesnesini üretir
    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise TripError("Sefer verisi sözlük olmalıdır")
        missing = [name for name in cls.REQUIRED_FIELDS if name not in data]
        if missing:
            raise TripError(f"Eksik alanlar: {', '.join(missing)}")
        try:
            return cls(**data)
        except TypeError as error:
            raise TripError(f"Sefer oluşturulamadı: {error}") from error

    # Mesafeyi doğrular ve ondalıklı sayı olarak döndürür
    @staticmethod
    def validate_distance(distance):
        if not _is_number(distance):
            raise InvalidDistanceError("Mesafe sonlu bir sayı olmalıdır")
        if distance <= 0:
            raise InvalidDistanceError("Mesafe sıfırdan büyük olmalıdır")
        if distance > MAX_DISTANCE_KM:
            raise InvalidDistanceError(f"Mesafe en fazla {MAX_DISTANCE_KM} km olabilir")
        return float(distance)

    # date, datetime veya YYYY-AA-GG metnini date nesnesine çevirir
    @staticmethod
    def parse_date(value):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if not isinstance(value, str):
            raise InvalidTripDateError("Tarih date nesnesi veya YYYY-AA-GG metni olmalıdır")
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except ValueError:
            raise InvalidTripDateError(f"Tarih YYYY-AA-GG biçiminde olmalıdır: {value!r}") from None

    # Sefer veya araç numarasını (pozitif tam sayı ya da dolu metin) doğrular
    @staticmethod
    def validate_identifier(value, field_name):
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise InvalidIdentifierError(f"{field_name} tam sayı veya metin olmalıdır")
        if isinstance(value, str) and not value.strip():
            raise InvalidIdentifierError(f"{field_name} boş olamaz")
        if isinstance(value, int) and value <= 0:
            raise InvalidIdentifierError(f"{field_name} pozitif olmalıdır")
        return value.strip() if isinstance(value, str) else value

    # kWh cinsinden tüketimi batarya kapasitesine bölüp yüzdeye çevirir
    @staticmethod
    def consumption_to_percent(consumption_kwh, battery_capacity_kwh):
        if not _is_number(consumption_kwh) or consumption_kwh < 0:
            raise TripError("Tüketim negatif olmayan bir sayı olmalıdır")
        if not _is_number(battery_capacity_kwh) or battery_capacity_kwh <= 0:
            raise TripError("Batarya kapasitesi pozitif bir sayı olmalıdır")
        return round(consumption_kwh / battery_capacity_kwh * 100, 2)

    # Adedin 1 ile verilen üst sınır arasında bir tam sayı olduğunu doğrular
    @staticmethod
    def validate_count(value, field_name, maximum):
        if isinstance(value, bool) or not isinstance(value, int):
            raise InvalidCountError(f"{field_name} tam sayı olmalıdır")
        if not 1 <= value <= maximum:
            raise InvalidCountError(f"{field_name} 1 ile {maximum} arasında olmalıdır")
        return value

    # Metni karşılaştırma için sadeleştirir: boşlukları atar, büyük/küçük harf ve Türkçe i, ı, İ, I farkını yok sayar
    @staticmethod
    def normalize_text(value):
        if not isinstance(value, str):
            raise TripError("Karşılaştırılacak değer metin olmalıdır")
        return value.strip().replace("ı", "i").replace("İ", "i").replace("I", "i").casefold()