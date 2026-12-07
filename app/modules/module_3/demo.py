from app.modules.module_3.exceptions import TripError
from app.modules.module_3.implementations import TripService
from app.modules.module_3.repository import TripRepository

BATTERY_CAPACITY_KWH = 60.0
DEMO_TRIPS = [
    ("delivery", {"trip_id": "T-1", "vehicle_id": "V-1", "driver_name": "Ali Veli", "distance_km": 100, "trip_date": "2026-12-01", "delivery_count": 5}),
    ("passenger", {"trip_id": "T-2", "vehicle_id": "V-1", "driver_name": "Ayşe Kaya", "distance_km": 80, "trip_date": "2026-12-03", "passenger_count": 20}),
    ("service", {"trip_id": "T-3", "vehicle_id": "V-2", "driver_name": "Mehmet Demir", "distance_km": 40, "trip_date": "2026-12-05", "service_area": "Merkez"}),
    ("delivery", {"trip_id": "T-4", "vehicle_id": "V-2", "driver_name": "Ali Veli", "distance_km": 60, "trip_date": "2026-12-08", "delivery_count": 8}),
    ("passenger", {"trip_id": "T-5", "vehicle_id": "V-3", "driver_name": "ali veli", "distance_km": 150, "trip_date": "2026-12-10", "passenger_count": 12}),
]


# Bölüm başlığı yazdırır
def _section(title):
    print(f"\n[{title}]")


# Bir işlemi dener; TripError fırlarsa programı durdurmadan hatanın adını ve mesajını yazdırır
def _attempt(description, action):
    try:
        action()
    except TripError as error:
        print(f"  {description} -> {type(error).__name__}: {error}")
    else:
        print(f"  {description} -> hata beklenirken işlem başarılı oldu")


# Demo verisinden seferleri oluşturur; aynı çağrı her türde farklı özet üretir (çok biçimlilik)
def _demo_create(service):
    _section("1. Sefer oluşturma")
    for trip_type, fields in DEMO_TRIPS:
        print(" ", service.create_trip(trip_type, **fields))


# Seferleri başlatma, tamamlama ve iptal etme akışını gösterir
def _demo_lifecycle(service):
    _section("2. Sefer yaşam döngüsü")
    service.simulate_trip("T-1")
    service.start_trip("T-2")
    service.complete_trip("T-2")
    service.cancel_trip("T-3")
    service.start_trip("T-4")
    for trip_id in ("T-1", "T-2", "T-3", "T-4", "T-5"):
        print(f"  {trip_id}: {service.get_trip(trip_id).status}")


# Geçersiz girişlerde programın çökmeden hata üretip yakaladığını gösterir
def _demo_errors(service):
    _section("3. Hata yönetimi")
    base = DEMO_TRIPS[0][1]
    _attempt("İptal edilmiş seferi başlatma", lambda: service.start_trip("T-3"))
    _attempt("Geçersiz mesafeli sefer oluşturma", lambda: service.create_trip("delivery", **{**base, "trip_id": "T-9", "distance_km": -5}))
    _attempt("Aynı numaralı seferi yeniden ekleme", lambda: service.create_trip("delivery", **base))
    _attempt("Bilinmeyen sefer türü", lambda: service.create_trip("night", **base))
    _attempt("Olmayan sefer numarası", lambda: service.get_trip("T-99"))


# Batarya tüketimini, yüzdesini ve mesafeye göre tahmini gösterir
def _demo_consumption(service):
    _section("4. Batarya tüketimi")
    for trip_id in ("T-1", "T-2", "T-3"):
        percent = service.calculate_battery_percent(trip_id, BATTERY_CAPACITY_KWH)
        print(f"  {trip_id}: {service.calculate_consumption(trip_id)} kWh | %{percent} ({BATTERY_CAPACITY_KWH} kWh batarya)")
    print(f"  T-1 için 200 km tahmini: {service.estimate_consumption('T-1', 200)} kWh")


# Repository filtrelerini ve sürücü sorgularını gösterir
def _demo_queries(service, repository):
    _section("5. Sorgular")
    print("  V-1 aracının seferleri:", [trip.trip_id for trip in repository.find_by_vehicle("V-1")])
    print("  Aktif seferler:", [trip.trip_id for trip in repository.find_by_status("active")])
    print("  1-5 Aralık arası seferler:", [trip.trip_id for trip in repository.find_by_date_range("2026-12-01", "2026-12-05")])
    print("  Ali Veli'nin seferleri:", [trip.trip_id for trip in service.list_trips_by_driver("Ali Veli")])
    print("  Ali Veli toplam km (tamamlanan):", service.total_distance_by_driver("Ali Veli"))
    print("  Ali Veli toplam km (hepsi):", service.total_distance_by_driver("Ali Veli", status=None))


# Tarih aralığı raporunu üretir ve yazdırır
def _demo_report(service):
    _section("6. Sefer raporu")
    print(TripService.format_report(service.generate_report("2026-12-01", "2026-12-31")))


# Seferleri dışa aktarıp yeni bir servise yükler; hatalı yüklemenin hiçbir kayıt bırakmadığını gösterir
def _demo_export(service):
    _section("7. Dışa ve içe aktarma")
    plans = service.export_trips()
    restored = TripService(TripRepository())
    restored.import_trips(plans)
    print(f"  Dışa aktarılan: {len(plans)} sefer | yeni servise yüklenen: {len(restored.export_trips())} sefer")
    print("  Yüklenen veri dışa aktarılanla aynı mı:", restored.export_trips() == plans)
    extra = {"type": "delivery", "fields": {**DEMO_TRIPS[0][1], "trip_id": "T-10"}}
    _attempt("Yeni ve zaten kayıtlı seferi birlikte yükleme", lambda: restored.import_trips([extra, plans[0]]))
    print("  Hatalı yüklemeden sonra sefer sayısı:", len(restored.export_trips()))


# Modül 3'ün (sefer yönetimi) bağımsız demo senaryosunu çalıştırır; yalnızca bu modülü kullanır
def run_trip_demo():
    repository = TripRepository()
    service = TripService(repository)
    print("=== Sefer Yönetim Modülü (Modül 3) Demo ===")
    _demo_create(service)
    _demo_lifecycle(service)
    _demo_errors(service)
    _demo_consumption(service)
    _demo_queries(service, repository)
    _demo_report(service)
    _demo_export(service)
    return service


if __name__ == "__main__":
    run_trip_demo()