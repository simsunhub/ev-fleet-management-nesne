# Sefer modelleri için ortak soyut sınıfı, alan doğrulamalarını ve durum geçişlerini tanımlar.
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime
import math
from typing import Any, ClassVar

from .exceptions import InvalidTripDataError, InvalidTripStatusError, TripOperationError


class TripBase(ABC):
    # Her sefer için izin verilen durumları tanımlar.
    VALID_STATUSES: ClassVar[frozenset[str]] = frozenset({"planned", "active", "completed", "cancelled"})
    # Seferlerin durum değiştirebileceği geçişleri tanımlar.
    STATUS_TRANSITIONS: ClassVar[dict[str, frozenset[str]]] = {
        "planned": frozenset({"active", "cancelled"}),
        "active": frozenset({"completed", "cancelled"}),
        "completed": frozenset(),
        "cancelled": frozenset(),
    }

    # Seferin ortak alanlarını doğrulayarak başlatır.
    def __init__(
        self,
        trip_id: str,
        vehicle_id: str,
        driver_name: str,
        distance_km: float,
        trip_date: date | datetime | str,
        status: str = "planned",
    ) -> None:
        self._trip_id = trip_id
        self._vehicle_id = vehicle_id
        self._driver_name = driver_name
        self._distance_km = distance_km
        self._trip_date = trip_date
        self._status = status

    # Sefer kimliğini döndürür.
    @property
    def trip_id(self) -> str:
        return self._trip_id

    # Sefer kimliğinin boş olmayan metin olmasını sağlar.
    @trip_id.setter
    def trip_id(self, value: str) -> None:
        self._trip_id = self.validate_identifier(value, "trip_id")

    # Araç kimliğini döndürür.
    @property
    def vehicle_id(self) -> str:
        return self._vehicle_id

    # Araç kimliğinin boş olmayan metin olmasını sağlar.
    @vehicle_id.setter
    def vehicle_id(self, value: str) -> None:
        self._vehicle_id = self.validate_identifier(value, "vehicle_id")

    # Sürücü adını döndürür.
    @property
    def driver_name(self) -> str:
        return self._driver_name

    # Sürücü adının boş olmayan metin olmasını sağlar.
    @driver_name.setter
    def driver_name(self, value: str) -> None:
        self._driver_name = self.validate_identifier(value, "driver_name")

    # Sefer mesafesini kilometre cinsinden döndürür.
    @property
    def distance_km(self) -> float:
        return self._distance_km

    # Mesafenin sonlu ve negatif olmayan sayı olmasını sağlar.
    @distance_km.setter
    def distance_km(self, value: float) -> None:
        if isinstance(value, bool):
            raise InvalidTripDataError("distance_km sayısal bir değer olmalıdır.")
        try:
            normalized = float(value)
        except (TypeError, ValueError) as exc:
            raise InvalidTripDataError("distance_km sayısal bir değer olmalıdır.") from exc
        if not math.isfinite(normalized) or normalized < 0:
            raise InvalidTripDataError("distance_km sonlu ve negatif olmayan bir değer olmalıdır.")
        self._distance_km = normalized

    # Sefer tarihini date nesnesi olarak döndürür.
    @property
    def trip_date(self) -> date:
        return self._trip_date

    # Tarihi date, datetime veya ISO-8601 metni olarak kabul eder.
    @trip_date.setter
    def trip_date(self, value: date | datetime | str) -> None:
        if isinstance(value, datetime):
            self._trip_date = value.date()
        elif isinstance(value, date):
            self._trip_date = value
        elif isinstance(value, str):
            try:
                self._trip_date = date.fromisoformat(value)
            except ValueError as exc:
                raise InvalidTripDataError("trip_date YYYY-AA-GG biçiminde olmalıdır.") from exc
        else:
            raise InvalidTripDataError("trip_date date, datetime veya ISO tarih metni olmalıdır.")

    # Seferin geçerli durumunu döndürür.
    @property
    def status(self) -> str:
        return self._status

    # Durumun izin verilen değerlerden biri olmasını sağlar.
    @status.setter
    def status(self, value: str) -> None:
        if not isinstance(value, str) or value not in self.VALID_STATUSES:
            allowed = ", ".join(sorted(self.VALID_STATUSES))
            raise InvalidTripStatusError(f"Geçersiz sefer durumu; izin verilenler: {allowed}.")
        self._status = value

    # Sefer için batarya tüketimini alt sınıf kurallarıyla hesaplar.
    @abstractmethod
    def calculate_battery_consumption(self) -> float:
        raise NotImplementedError

    # Sefer türünü alt sınıfın adından bağımsız biçimde belirtir.
    @abstractmethod
    def get_trip_type(self) -> str:
        raise NotImplementedError

    # Seferi insan tarafından okunabilir kısa bir özete dönüştürür.
    @abstractmethod
    def get_trip_summary(self) -> str:
        raise NotImplementedError

    # Planlanan bir seferi başlatır ve iptal edilmiş seferi reddeder.
    def start(self) -> None:
        if self._status == "cancelled":
            raise TripOperationError("İptal edilmiş sefer yeniden başlatılamaz.")
        self._transition_to("active")

    # Aktif seferi tamamlandı durumuna geçirir.
    def complete(self) -> None:
        self._transition_to("completed")

    # Henüz tamamlanmamış seferi iptal eder.
    def cancel(self) -> None:
        self._transition_to("cancelled")

    # Verilen durum geçişinin izinli olmasını denetler.
    def _transition_to(self, new_status: str) -> None:
        if new_status not in self.VALID_STATUSES:
            raise InvalidTripStatusError(f"Bilinmeyen sefer durumu: {new_status!r}.")
        if new_status not in self.STATUS_TRANSITIONS[self._status]:
            raise TripOperationError(
                f"Sefer {self._status!r} durumundan {new_status!r} durumuna geçirilemez."
            )
        self._status = new_status

    # Seferin aktif duruma geçmeye uygun olup olmadığını döndürür.
    def can_start(self) -> bool:
        return self._status == "planned"

    # Seferin tamamlanma durumuna gelip gelmediğini döndürür.
    def is_finished(self) -> bool:
        return self._status in {"completed", "cancelled"}

    # Temel ve alt sınıf verilerini JSON uyumlu sözlüğe dönüştürür.
    def to_dict(self) -> dict[str, Any]:
        return {
            "trip_id": self.trip_id,
            "vehicle_id": self.vehicle_id,
            "driver_name": self.driver_name,
            "distance_km": self.distance_km,
            "trip_date": self.trip_date.isoformat(),
            "status": self.status,
            "trip_type": self.get_trip_type(),
        }

    # Alt sınıf tipi için sözlükten sefer nesnesi oluşturur.
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TripBase:
        if not isinstance(data, dict):
            raise InvalidTripDataError("Sefer verisi bir sözlük olmalıdır.")
        try:
            return cls(
                trip_id=data["trip_id"],
                vehicle_id=data["vehicle_id"],
                driver_name=data["driver_name"],
                distance_km=data["distance_km"],
                trip_date=data["trip_date"],
                status=data.get("status", "planned"),
            )
        except KeyError as exc:
            raise InvalidTripDataError(f"Zorunlu sefer alanı eksik: {exc.args[0]}.") from exc

    # Desteklenen sefer durumlarını sıralı ve değiştirilemez biçimde döndürür.
    @classmethod
    def get_valid_statuses(cls) -> tuple[str, ...]:
        return tuple(sorted(cls.VALID_STATUSES))

    # Metinsel kimlik değerini doğrulayıp normalleştirir.
    @staticmethod
    def validate_identifier(value: str, field_name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise InvalidTripDataError(f"{field_name} boş olmayan bir metin olmalıdır.")
        return value.strip()

    # İki tarih değerini karşılaştırmaya uygun date nesnelerine çevirir.
    @staticmethod
    def normalize_date(value: date | datetime | str) -> date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError as exc:
                raise InvalidTripDataError("Tarih YYYY-AA-GG biçiminde olmalıdır.") from exc
        raise InvalidTripDataError("Tarih date, datetime veya ISO tarih metni olmalıdır.")
