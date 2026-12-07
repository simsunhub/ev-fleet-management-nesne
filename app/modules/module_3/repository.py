from app.modules.module_3.base import TripBase
from app.modules.module_3.exceptions import TripError, TripNotFoundError, DuplicateTripError, InvalidTripDateError, InvalidDriverError


# Seferleri önce tarihe, sonra numaraya göre sıralamak için anahtar üretir
def _order(trip):
    return (trip.trip_date, str(trip.trip_id))


# Sürücü adını aramada karşılaştırmak için sadeleştirir (boşluk ve büyük/küçük harf farkı yok sayılır)
def _driver_key(name):
    if not isinstance(name, str) or not name.strip():
        raise InvalidDriverError("Sürücü adı boş olmayan bir metin olmalıdır")
    return TripBase.normalize_text(name)


# Sefer kayıtlarını bellekte sözlük olarak tutan ve filtreleyen depo
class TripRepository:
    # Boş bir depo oluşturur; seferler dışarıdan eklenir
    def __init__(self):
        self._trips = {}

    # Depodaki sefer sayısını döndürür
    def __len__(self):
        return len(self._trips)

    # Seferi depoya ekler; aynı numaralı sefer varsa hata verir
    def add(self, trip):
        if not isinstance(trip, TripBase):
            raise TripError("Depoya yalnızca TripBase türünden sefer eklenebilir")
        if trip.trip_id in self._trips:
            raise DuplicateTripError(f"Bu numaralı sefer zaten kayıtlı: {trip.trip_id!r}")
        self._trips[trip.trip_id] = trip

    # Seferi depodan siler ve silinen seferi döndürür
    def remove(self, trip_id):
        trip = self.find_by_id(trip_id)
        del self._trips[trip.trip_id]
        return trip

    # Numarasına göre seferi bulur; yoksa hata verir
    def find_by_id(self, trip_id):
        key = TripBase.validate_identifier(trip_id, "trip_id")
        if key not in self._trips:
            raise TripNotFoundError(f"Sefer bulunamadı: {key!r}")
        return self._trips[key]

    # Tüm seferleri tarihe göre sıralı, yeni bir liste olarak döndürür
    def list_all(self):
        return sorted(self._trips.values(), key=_order)

    # Verilen araca ait seferleri döndürür
    def find_by_vehicle(self, vehicle_id):
        key = TripBase.validate_identifier(vehicle_id, "vehicle_id")
        return [trip for trip in self.list_all() if trip.vehicle_id == key]

    # Sürücü adına göre seferleri döndürür (büyük/küçük harf farkı yok sayılır)
    def find_by_driver(self, driver_name):
        key = _driver_key(driver_name)
        return [trip for trip in self.list_all() if _driver_key(trip.driver_name) == key]

    # Verilen durumdaki seferleri döndürür
    def find_by_status(self, status):
        key = TripBase.validate_status(status)
        return [trip for trip in self.list_all() if trip.status == key]

    # İki tarih arasındaki (sınırlar dahil) seferleri döndürür
    def find_by_date_range(self, start_date, end_date):
        start = TripBase.parse_date(start_date)
        end = TripBase.parse_date(end_date)
        if start > end:
            raise InvalidTripDateError("Başlangıç tarihi bitiş tarihinden sonra olamaz")
        return [trip for trip in self.list_all() if start <= trip.trip_date <= end]