import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from types import SimpleNamespace

from app.modules.module_3 import exceptions
from app.modules.module_3.base import TripBase, MAX_DISTANCE_KM
from app.modules.module_3.exceptions import TripError, InvalidTripStatusError, InvalidIdentifierError
from app.modules.module_3.exceptions import InvalidDistanceError, InvalidDriverError, InvalidTripDateError, InvalidCountError
from app.modules.module_3.exceptions import InvalidServiceAreaError, DuplicateTripError, TripNotFoundError, InvalidTripTypeError, VehicleNotReadyError
from app.modules.module_3.implementations import DeliveryTrip, PassengerTrip, ServiceTrip, TripService
from app.modules.module_3.implementations import MAX_DELIVERIES, MAX_PASSENGERS, run_integrated_trip_step
from app.modules.module_3.repository import TripRepository
from app.modules.module_3.demo import run_trip_demo, DEMO_TRIPS


# Kilometre başına 0.2 kWh tüketen basit test seferi
class FlatTrip(TripBase):
    # Tüketimi mesafe çarpı 0.2 olarak hesaplar
    def calculate_battery_consumption(self):
        return self.distance_km * 0.2

    # Sade bir özet metni üretir
    def get_trip_summary(self):
        return f"Flat {self.trip_id}: {self.distance_km} km"


# FlatTrip tüketimini 1.5 katına çıkaran test seferi
class HeavyTrip(FlatTrip):
    # Üst sınıfın tüketimini 1.5 ile çarpar
    def calculate_battery_consumption(self):
        return super().calculate_battery_consumption() * 1.5

    # Ağır sefere özgü özet metni üretir
    def get_trip_summary(self):
        return f"Heavy {self.trip_id}: {self.distance_km} km"


# Soyut metotlardan yalnızca birini ezen eksik test sınıfı
class OnlyConsumption(TripBase):
    # Sabit tüketim döndürür
    def calculate_battery_consumption(self):
        return 1


# Her test için sabit bir sefer sözlüğü üretir; istenen alanlar değiştirilebilir
def make_data(**overrides):
    data = dict(trip_id="T-1", vehicle_id="V-1", driver_name="Ali Veli", distance_km=120, trip_date="2026-12-01")
    data.update(overrides)
    return data


# Verilen sınıftan (varsayılan FlatTrip) geçerli bir sefer üretir
def make_trip(trip_class=FlatTrip, **overrides):
    return trip_class(**make_data(**overrides))


# Soyut sınıf sözleşmesinin (ABC) doğru çalıştığını test eder
class AbstractContractTests(unittest.TestCase):
    # Soyut taban sınıftan doğrudan nesne üretilememelidir
    def test_base_cannot_be_instantiated(self):
        with self.assertRaises(TypeError):
            TripBase(**make_data())

    # Soyut metotlardan birini ezmeyen alt sınıf da örneklenememelidir
    def test_partial_subclass_cannot_be_instantiated(self):
        with self.assertRaises(TypeError):
            OnlyConsumption(**make_data())

    # Taban sınıfta tam olarak iki soyut metot bulunmalıdır
    def test_abstract_method_names(self):
        self.assertEqual(TripBase.__abstractmethods__, {"calculate_battery_consumption", "get_trip_summary"})

    # Bütün özel istisnalar TripError altında toplanmalıdır
    def test_all_exceptions_derive_from_trip_error(self):
        error_classes = [obj for obj in vars(exceptions).values() if isinstance(obj, type) and issubclass(obj, Exception)]
        self.assertGreaterEqual(len(error_classes), 8)
        for error_class in error_classes:
            self.assertTrue(issubclass(error_class, TripError))


# Sefer oluşturma ve alan doğrulama davranışlarını test eder
class CreationAndValidationTests(unittest.TestCase):
    # Verilen her geçersiz değerin beklenen hatayı fırlattığını doğrular
    def assert_all_rejected(self, error, field, bad_values):
        for value in bad_values:
            with self.subTest(field=field, value=value):
                with self.assertRaises(error):
                    make_trip(**{field: value})

    # Geçerli veriyle sefer doğru alanlarla ve planned durumuyla oluşur
    def test_valid_trip_has_expected_fields(self):
        trip = make_trip()
        self.assertEqual(trip.trip_id, "T-1")
        self.assertEqual(trip.vehicle_id, "V-1")
        self.assertEqual(trip.driver_name, "Ali Veli")
        self.assertEqual(trip.distance_km, 120.0)
        self.assertIsInstance(trip.distance_km, float)
        self.assertEqual(trip.trip_date, date(2026, 12, 1))
        self.assertEqual(trip.status, TripBase.STATUS_PLANNED)

    # Metin alanlarındaki baş ve son boşluklar temizlenir
    def test_text_fields_are_stripped(self):
        trip = make_trip(trip_id=" T-9 ", vehicle_id=" V-9 ", driver_name="  Ayşe Kaya ")
        self.assertEqual((trip.trip_id, trip.vehicle_id, trip.driver_name), ("T-9", "V-9", "Ayşe Kaya"))

    # Numaralar pozitif tam sayı olarak da kabul edilir
    def test_numeric_ids_are_accepted(self):
        trip = make_trip(trip_id=7, vehicle_id=3)
        self.assertEqual((trip.trip_id, trip.vehicle_id), (7, 3))

    # Tarih date, datetime ve metin olarak verilebilir
    def test_date_accepts_several_types(self):
        for value in ("2026-12-01", date(2026, 12, 1), datetime(2026, 12, 1, 14, 30)):
            with self.subTest(value=value):
                self.assertEqual(make_trip(trip_date=value).trip_date, date(2026, 12, 1))

    # Oluştururken verilen durum metni sadeleştirilir
    def test_status_given_at_creation_is_normalized(self):
        self.assertEqual(make_trip(status=" ACTIVE ").status, TripBase.STATUS_ACTIVE)

    # Sefer numarası oluşturulduktan sonra değiştirilemez
    def test_trip_id_is_read_only(self):
        with self.assertRaises(AttributeError):
            make_trip().trip_id = "T-2"

    # Geçersiz sefer numaraları reddedilir
    def test_invalid_trip_id(self):
        self.assert_all_rejected(InvalidIdentifierError, "trip_id", ["", "   ", 0, -3, None, True, 1.5, []])

    # Geçersiz araç numaraları reddedilir
    def test_invalid_vehicle_id(self):
        self.assert_all_rejected(InvalidIdentifierError, "vehicle_id", ["", "   ", 0, -3, None, True, 1.5, []])

    # Geçersiz mesafeler reddedilir
    def test_invalid_distance(self):
        bad_values = [0, -5, "100", None, True, float("nan"), float("inf"), MAX_DISTANCE_KM + 1]
        self.assert_all_rejected(InvalidDistanceError, "distance_km", bad_values)

    # Üst sınırdaki mesafe kabul edilir
    def test_distance_upper_limit_is_accepted(self):
        self.assertEqual(make_trip(distance_km=MAX_DISTANCE_KM).distance_km, float(MAX_DISTANCE_KM))

    # Geçersiz sürücü adları reddedilir
    def test_invalid_driver_name(self):
        self.assert_all_rejected(InvalidDriverError, "driver_name", ["", "   ", "A", None, 5])

    # Geçersiz tarihler reddedilir
    def test_invalid_date(self):
        self.assert_all_rejected(InvalidTripDateError, "trip_date", ["2026-13-01", "01.12.2026", "", 20261201, None])

    # Geçersiz durumlar oluşturma sırasında reddedilir
    def test_invalid_status_at_creation(self):
        self.assert_all_rejected(InvalidTripStatusError, "status", ["finished", "", None, 3])

    # Setter'lar geçerli değeri kaydeder
    def test_setters_store_valid_values(self):
        trip = make_trip()
        trip.distance_km = 50
        trip.driver_name = " Mehmet Demir "
        trip.trip_date = "2026-12-05"
        self.assertEqual((trip.distance_km, trip.driver_name, trip.trip_date), (50.0, "Mehmet Demir", date(2026, 12, 5)))

    # Hatalı değer atanınca eski değer korunur
    def test_failed_setter_keeps_old_value(self):
        trip = make_trip()
        with self.assertRaises(InvalidDistanceError):
            trip.distance_km = -1
        with self.assertRaises(InvalidDriverError):
            trip.driver_name = ""
        with self.assertRaises(InvalidTripDateError):
            trip.trip_date = "yarın"
        self.assertEqual((trip.distance_km, trip.driver_name, trip.trip_date), (120.0, "Ali Veli", date(2026, 12, 1)))


# Durum geçişi kurallarını test eder
class StatusTransitionTests(unittest.TestCase):
    # planned -> active -> completed yolu çalışır
    def test_full_happy_path(self):
        trip = make_trip()
        trip.start()
        self.assertEqual(trip.status, TripBase.STATUS_ACTIVE)
        trip.complete()
        self.assertEqual(trip.status, TripBase.STATUS_COMPLETED)

    # Sefer hem planned hem active durumdayken iptal edilebilir
    def test_cancel_from_planned_and_active(self):
        for start_first in (False, True):
            with self.subTest(start_first=start_first):
                trip = make_trip()
                if start_first:
                    trip.start()
                trip.cancel()
                self.assertEqual(trip.status, TripBase.STATUS_CANCELLED)

    # İptal edilmiş sefer yeniden başlatılamaz
    def test_cancelled_trip_cannot_restart(self):
        trip = make_trip()
        trip.cancel()
        with self.assertRaises(InvalidTripStatusError):
            trip.start()
        self.assertEqual(trip.status, TripBase.STATUS_CANCELLED)

    # Biten seferlerde hiçbir işlem yapılamaz
    def test_finished_trips_reject_all_actions(self):
        for status in (TripBase.STATUS_COMPLETED, TripBase.STATUS_CANCELLED):
            for action in ("start", "complete", "cancel"):
                with self.subTest(status=status, action=action):
                    trip = make_trip(status=status)
                    with self.assertRaises(InvalidTripStatusError):
                        getattr(trip, action)()
                    self.assertEqual(trip.status, status)

    # Başlamamış sefer doğrudan tamamlanamaz
    def test_planned_trip_cannot_complete(self):
        with self.assertRaises(InvalidTripStatusError):
            make_trip().complete()

    # Aktif sefer ikinci kez başlatılamaz
    def test_active_trip_cannot_start_again(self):
        trip = make_trip(status=TripBase.STATUS_ACTIVE)
        with self.assertRaises(InvalidTripStatusError):
            trip.start()

    # Status setter bilinmeyen durumu reddeder ve durumu korur
    def test_status_setter_rejects_unknown_value(self):
        trip = make_trip()
        for value in ("finished", "", None, 3):
            with self.subTest(value=value):
                with self.assertRaises(InvalidTripStatusError):
                    trip.status = value
        self.assertEqual(trip.status, TripBase.STATUS_PLANNED)

    # Status setter büyük harf ve boşlukları düzeltir
    def test_status_setter_normalizes_text(self):
        trip = make_trip()
        trip.status = " ACTIVE "
        self.assertEqual(trip.status, TripBase.STATUS_ACTIVE)

    # is_finished yalnızca completed ve cancelled için True döner
    def test_is_finished(self):
        expected = {"planned": False, "active": False, "completed": True, "cancelled": True}
        for status, finished in expected.items():
            with self.subTest(status=status):
                self.assertEqual(make_trip(status=status).is_finished(), finished)

    # can_transition_to izinli ve yasak geçişleri ayırt eder
    def test_can_transition_to(self):
        trip = make_trip()
        self.assertTrue(trip.can_transition_to("active"))
        self.assertTrue(trip.can_transition_to("cancelled"))
        self.assertFalse(trip.can_transition_to("completed"))
        self.assertFalse(trip.can_transition_to("planned"))

    # can_transition_to bilinmeyen durumda hata fırlatır
    def test_can_transition_to_rejects_unknown_status(self):
        with self.assertRaises(InvalidTripStatusError):
            make_trip().can_transition_to("flying")

    # Araç yalnızca planned durumundayken değiştirilebilir
    def test_vehicle_change_only_when_planned(self):
        trip = make_trip()
        trip.vehicle_id = "V-2"
        self.assertEqual(trip.vehicle_id, "V-2")
        trip.start()
        with self.assertRaises(InvalidTripStatusError):
            trip.vehicle_id = "V-3"
        self.assertEqual(trip.vehicle_id, "V-2")


# Sınıf ve statik metotların davranışını test eder
class ClassAndStaticMethodTests(unittest.TestCase):
    # Geçerli durumlar tanımlı sırayla döner
    def test_get_valid_statuses(self):
        self.assertEqual(TripBase.get_valid_statuses(), ("planned", "active", "completed", "cancelled"))

    # Her durumun izinli geçişleri doğru döner
    def test_get_allowed_transitions(self):
        self.assertEqual(TripBase.get_allowed_transitions("planned"), ("active", "cancelled"))
        self.assertEqual(TripBase.get_allowed_transitions("active"), ("completed", "cancelled"))
        self.assertEqual(TripBase.get_allowed_transitions("completed"), ())
        self.assertEqual(TripBase.get_allowed_transitions("cancelled"), ())

    # Bilinmeyen durum için izinli geçiş sorulamaz
    def test_get_allowed_transitions_rejects_unknown(self):
        with self.assertRaises(InvalidTripStatusError):
            TripBase.get_allowed_transitions("flying")

    # validate_status metni sadeleştirir
    def test_validate_status_normalizes(self):
        self.assertEqual(HeavyTrip.validate_status("  Completed "), "completed")

    # from_dict çağrıldığı alt sınıftan nesne üretir
    def test_from_dict_builds_calling_subclass(self):
        trip = HeavyTrip.from_dict(make_data())
        self.assertIsInstance(trip, HeavyTrip)
        self.assertEqual(trip.driver_name, "Ali Veli")

    # from_dict eksik alanları adıyla bildirir
    def test_from_dict_reports_missing_fields(self):
        data = {key: value for key, value in make_data().items() if key not in ("vehicle_id", "distance_km")}
        with self.assertRaises(TripError) as context:
            FlatTrip.from_dict(data)
        self.assertIn("vehicle_id", str(context.exception))
        self.assertIn("distance_km", str(context.exception))

    # from_dict sözlük olmayan veriyi ve bilinmeyen alanı reddeder
    def test_from_dict_rejects_bad_input(self):
        for bad in (None, [], "T-1", make_data(color="red")):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    FlatTrip.from_dict(bad)

    # Soyut taban sınıftan from_dict ile nesne üretilemez
    def test_from_dict_on_abstract_base_fails(self):
        with self.assertRaises(TripError):
            TripBase.from_dict(make_data())

    # to_dict bütün alanları ve durumu içerir
    def test_to_dict_contains_all_fields(self):
        self.assertEqual(make_trip().to_dict(), make_data(distance_km=120.0, status="planned"))

    # to_dict sonucu from_dict ile aynı sefere geri çevrilebilir
    def test_to_dict_round_trip(self):
        trip = make_trip(HeavyTrip, status="active")
        restored = HeavyTrip.from_dict(trip.to_dict())
        self.assertEqual(restored.to_dict(), trip.to_dict())

    # parse_date örnek olmadan sınıf üzerinden çağrılabilir ve hatalı metni reddeder
    def test_parse_date(self):
        self.assertEqual(TripBase.parse_date(" 2026-12-10 "), date(2026, 12, 10))
        for bad in ("2026-02-30", "10/12/2026", 5, None):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidTripDateError):
                    TripBase.parse_date(bad)

    # validate_distance sayıyı ondalıklı döndürür ve sınırları uygular
    def test_validate_distance(self):
        self.assertEqual(TripBase.validate_distance(10), 10.0)
        self.assertIsInstance(TripBase.validate_distance(10), float)
        for bad in (0, -1, "5", MAX_DISTANCE_KM + 0.5):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidDistanceError):
                    TripBase.validate_distance(bad)

    # validate_identifier geçerli numaraları döndürür, geçersizleri reddeder
    def test_validate_identifier(self):
        self.assertEqual(TripBase.validate_identifier(" A1 ", "trip_id"), "A1")
        self.assertEqual(TripBase.validate_identifier(4, "trip_id"), 4)
        for bad in ("", 0, True, None):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidIdentifierError):
                    TripBase.validate_identifier(bad, "trip_id")

    # consumption_to_percent yüzdeyi hesaplar ve hatalı girişleri reddeder
    def test_consumption_to_percent(self):
        self.assertEqual(TripBase.consumption_to_percent(24, 60), 40.0)
        self.assertEqual(TripBase.consumption_to_percent(0, 60), 0.0)
        for consumption, capacity in ((-1, 60), (10, 0), (10, -5), ("10", 60), (10, None)):
            with self.subTest(consumption=consumption, capacity=capacity):
                with self.assertRaises(TripError):
                    TripBase.consumption_to_percent(consumption, capacity)


# Aynı çağrının alt sınıfa göre farklı sonuç verdiğini (çok biçimlilik) test eder
class PolymorphismTests(unittest.TestCase):
    # Aynı metot çağrısı alt sınıfa göre farklı tüketim verir
    def test_consumption_differs_by_subclass(self):
        trips = [make_trip(FlatTrip, distance_km=100), make_trip(HeavyTrip, distance_km=100)]
        results = [trip.calculate_battery_consumption() for trip in trips]
        self.assertAlmostEqual(results[0], 20.0)
        self.assertAlmostEqual(results[1], 30.0)

    # Taban sınıftaki yüzde hesabı alt sınıfın ezdiği tüketimi kullanır
    def test_percent_uses_overridden_consumption(self):
        self.assertAlmostEqual(make_trip(FlatTrip, distance_km=100).calculate_battery_percent(60), 33.33)
        self.assertAlmostEqual(make_trip(HeavyTrip, distance_km=100).calculate_battery_percent(60), 50.0)

    # str() her alt sınıfın kendi özetini verir
    def test_str_uses_subclass_summary(self):
        self.assertEqual(str(make_trip(FlatTrip)), "Flat T-1: 120.0 km")
        self.assertEqual(str(make_trip(HeavyTrip)), "Heavy T-1: 120.0 km")

    # repr sınıf adını ve durumu içerir
    def test_repr_contains_class_name_and_status(self):
        self.assertEqual(repr(make_trip(HeavyTrip)), "HeavyTrip(trip_id='T-1', status='planned')")


# Teslimat seferi için geçerli veri üretir; istenen alanlar değiştirilebilir
def delivery_data(**overrides):
    return {**make_data(), "delivery_count": 10, **overrides}


# Yolcu seferi için geçerli veri üretir; istenen alanlar değiştirilebilir
def passenger_data(**overrides):
    return {**make_data(), "passenger_count": 20, **overrides}


# Aynı mesafeli (100 km) bir teslimat ve bir yolcu seferi içeren karışık liste üretir
def mixed_trips():
    delivery = DeliveryTrip(**delivery_data(distance_km=100, delivery_count=5))
    passenger = PassengerTrip(**passenger_data(distance_km=100, passenger_count=10))
    return [delivery, passenger]


# Gün 2'de tabana eklenen yardımcı metotları test eder
class BaseHelperTests(unittest.TestCase):
    # validate_count sınırları uygular ve değeri döndürür
    def test_validate_count(self):
        self.assertEqual(TripBase.validate_count(1, "adet", 5), 1)
        self.assertEqual(TripBase.validate_count(5, "adet", 5), 5)
        for bad in (0, 6, -2, 2.0, "3", None, True):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidCountError):
                    TripBase.validate_count(bad, "adet", 5)

    # ensure_editable yalnızca biten seferlerde hata fırlatır
    def test_ensure_editable(self):
        for status, editable in (("planned", True), ("active", True), ("completed", False), ("cancelled", False)):
            with self.subTest(status=status):
                trip = make_trip(status=status)
                if editable:
                    trip.ensure_editable()
                else:
                    with self.assertRaises(InvalidTripStatusError):
                        trip.ensure_editable()

    # describe_common ortak alanları tek satırda birleştirir
    def test_describe_common(self):
        self.assertEqual(make_trip().describe_common(), "T-1 | Ali Veli | V-1 | 120.0 km | planned")


# DeliveryTrip sınıfının davranışlarını test eder
class DeliveryTripTests(unittest.TestCase):
    # Teslimat seferi ortak alanları ve teslimat sayısını doğru saklar
    def test_creation(self):
        trip = DeliveryTrip(**delivery_data())
        self.assertIsInstance(trip, TripBase)
        self.assertEqual((trip.delivery_count, trip.status, trip.driver_name), (10, TripBase.STATUS_PLANNED, "Ali Veli"))

    # Tüketim mesafe ve teslimat sayısına göre hesaplanır
    def test_consumption_formula(self):
        trip = DeliveryTrip(**delivery_data(distance_km=100, delivery_count=5))
        self.assertEqual(trip.calculate_battery_consumption(), 25.75)

    # Teslimat sayısı arttıkça tüketim artar
    def test_more_deliveries_consume_more(self):
        few = DeliveryTrip(**delivery_data(delivery_count=2))
        many = DeliveryTrip(**delivery_data(delivery_count=40))
        self.assertGreater(many.calculate_battery_consumption(), few.calculate_battery_consumption())

    # Özet seferin türünü, ortak alanları ve teslimat sayısını içerir
    def test_summary(self):
        summary = DeliveryTrip(**delivery_data()).get_trip_summary()
        for part in ("Teslimat seferi", "T-1", "Ali Veli", "V-1", "10 teslimat", "kWh"):
            self.assertIn(part, summary)

    # Teslimat başına ortalama kilometre hesaplanır
    def test_average_km_per_delivery(self):
        self.assertEqual(DeliveryTrip(**delivery_data(distance_km=120, delivery_count=8)).average_km_per_delivery(), 15.0)

    # Geçersiz teslimat sayıları reddedilir
    def test_invalid_delivery_count(self):
        for bad in (0, -1, 1.5, "5", None, True, MAX_DELIVERIES + 1):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidCountError):
                    DeliveryTrip(**delivery_data(delivery_count=bad))

    # Teslimat sayısı üst sınırda kabul edilir
    def test_delivery_count_upper_limit(self):
        self.assertEqual(DeliveryTrip(**delivery_data(delivery_count=MAX_DELIVERIES)).delivery_count, MAX_DELIVERIES)

    # Setter geçerli değeri kaydeder, hatalı değerde eskisini korur
    def test_setter_validates(self):
        trip = DeliveryTrip(**delivery_data())
        trip.delivery_count = 3
        self.assertEqual(trip.delivery_count, 3)
        with self.assertRaises(InvalidCountError):
            trip.delivery_count = 0
        self.assertEqual(trip.delivery_count, 3)

    # Biten seferin teslimat sayısı değiştirilemez
    def test_setter_blocked_when_finished(self):
        for status in (TripBase.STATUS_COMPLETED, TripBase.STATUS_CANCELLED):
            with self.subTest(status=status):
                trip = DeliveryTrip(**delivery_data(status=status))
                with self.assertRaises(InvalidTripStatusError):
                    trip.delivery_count = 3
                self.assertEqual(trip.delivery_count, 10)

    # Miras alınan durum geçişi teslimat seferinde de çalışır
    def test_inherited_status_flow(self):
        trip = DeliveryTrip(**delivery_data())
        trip.start()
        trip.complete()
        self.assertEqual(trip.status, TripBase.STATUS_COMPLETED)

    # to_dict teslimat sayısını içerir ve from_dict ile geri çevrilir
    def test_dict_round_trip(self):
        data = DeliveryTrip(**delivery_data(status="active")).to_dict()
        self.assertEqual(data["delivery_count"], 10)
        self.assertEqual(DeliveryTrip.from_dict(data).to_dict(), data)

    # from_dict teslimat sayısı eksikse hata verir
    def test_from_dict_requires_delivery_count(self):
        with self.assertRaises(TripError) as context:
            DeliveryTrip.from_dict(make_data())
        self.assertIn("delivery_count", str(context.exception))


# PassengerTrip sınıfının davranışlarını test eder
class PassengerTripTests(unittest.TestCase):
    # Yolcu seferi ortak alanları ve yolcu sayısını doğru saklar
    def test_creation(self):
        trip = PassengerTrip(**passenger_data())
        self.assertIsInstance(trip, TripBase)
        self.assertEqual((trip.passenger_count, trip.status, trip.driver_name), (20, TripBase.STATUS_PLANNED, "Ali Veli"))

    # Tüketim mesafe ve yolcu yüküne göre hesaplanır
    def test_consumption_formula(self):
        trip = PassengerTrip(**passenger_data(distance_km=100, passenger_count=10))
        self.assertEqual(trip.calculate_battery_consumption(), 19.8)

    # Yolcu sayısı arttıkça tüketim artar
    def test_more_passengers_consume_more(self):
        few = PassengerTrip(**passenger_data(passenger_count=2))
        many = PassengerTrip(**passenger_data(passenger_count=50))
        self.assertGreater(many.calculate_battery_consumption(), few.calculate_battery_consumption())

    # Özet seferin türünü, ortak alanları ve yolcu sayısını içerir
    def test_summary(self):
        summary = PassengerTrip(**passenger_data()).get_trip_summary()
        for part in ("Yolcu seferi", "T-1", "Ali Veli", "V-1", "20 yolcu", "kWh"):
            self.assertIn(part, summary)

    # Yolcu başına tüketim hesaplanır
    def test_consumption_per_passenger(self):
        trip = PassengerTrip(**passenger_data(distance_km=100, passenger_count=10))
        self.assertEqual(trip.consumption_per_passenger(), 1.98)

    # Geçersiz yolcu sayıları reddedilir
    def test_invalid_passenger_count(self):
        for bad in (0, -1, 2.5, "5", None, True, MAX_PASSENGERS + 1):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidCountError):
                    PassengerTrip(**passenger_data(passenger_count=bad))

    # Yolcu sayısı üst sınırda kabul edilir
    def test_passenger_count_upper_limit(self):
        self.assertEqual(PassengerTrip(**passenger_data(passenger_count=MAX_PASSENGERS)).passenger_count, MAX_PASSENGERS)

    # Setter geçerli değeri kaydeder, hatalı değerde eskisini korur
    def test_setter_validates(self):
        trip = PassengerTrip(**passenger_data())
        trip.passenger_count = 5
        self.assertEqual(trip.passenger_count, 5)
        with self.assertRaises(InvalidCountError):
            trip.passenger_count = MAX_PASSENGERS + 1
        self.assertEqual(trip.passenger_count, 5)

    # Biten seferin yolcu sayısı değiştirilemez
    def test_setter_blocked_when_finished(self):
        for status in (TripBase.STATUS_COMPLETED, TripBase.STATUS_CANCELLED):
            with self.subTest(status=status):
                trip = PassengerTrip(**passenger_data(status=status))
                with self.assertRaises(InvalidTripStatusError):
                    trip.passenger_count = 5
                self.assertEqual(trip.passenger_count, 20)

    # İptal edilmiş yolcu seferi yeniden başlatılamaz
    def test_cancelled_trip_cannot_restart(self):
        trip = PassengerTrip(**passenger_data())
        trip.cancel()
        with self.assertRaises(InvalidTripStatusError):
            trip.start()

    # to_dict yolcu sayısını içerir ve from_dict ile geri çevrilir
    def test_dict_round_trip(self):
        data = PassengerTrip(**passenger_data(status="active")).to_dict()
        self.assertEqual(data["passenger_count"], 20)
        self.assertEqual(PassengerTrip.from_dict(data).to_dict(), data)

    # from_dict yolcu sayısı eksikse hata verir
    def test_from_dict_requires_passenger_count(self):
        with self.assertRaises(TripError) as context:
            PassengerTrip.from_dict(make_data())
        self.assertIn("passenger_count", str(context.exception))


# Teslimat tüketimini %20 artıran, testte yazılan yeni sefer türü
class NightDelivery(DeliveryTrip):
    # Üst sınıfın tüketimini 1.2 ile çarpar
    def calculate_battery_consumption(self):
        return round(super().calculate_battery_consumption() * 1.2, 2)


# Yalnızca km başına tüketim katsayısını değiştiren, testte yazılan yeni sefer türü
class EfficientDelivery(DeliveryTrip):
    KWH_PER_KM = 0.2


# Gerçek alt sınıflar üzerinde çok biçimliliği test eder
class ImplementationPolymorphismTests(unittest.TestCase):
    # Aynı metot çağrısı türe göre farklı tüketim verir
    def test_same_call_different_consumption(self):
        self.assertEqual([trip.calculate_battery_consumption() for trip in mixed_trips()], [25.75, 19.8])

    # Aynı çağrı türe göre farklı özet metni verir
    def test_same_call_different_summary(self):
        summaries = [trip.get_trip_summary() for trip in mixed_trips()]
        self.assertTrue(summaries[0].startswith("Teslimat seferi"))
        self.assertTrue(summaries[1].startswith("Yolcu seferi"))

    # Taban sınıftaki yüzde hesabı her türün kendi tüketimini kullanır
    def test_percent_uses_each_subclass_consumption(self):
        self.assertEqual([trip.calculate_battery_percent(60) for trip in mixed_trips()], [42.92, 33.0])

    # Karışık listedeki toplam tüketim tek döngüyle hesaplanır
    def test_total_consumption_over_mixed_list(self):
        self.assertAlmostEqual(sum(trip.calculate_battery_consumption() for trip in mixed_trips()), 45.55, places=2)

    # str() ve to_dict her türe özgü bilgiyi taşır
    def test_str_and_dict_are_type_specific(self):
        delivery, passenger = mixed_trips()
        self.assertEqual(str(delivery), delivery.get_trip_summary())
        self.assertIn("delivery_count", delivery.to_dict())
        self.assertIn("passenger_count", passenger.to_dict())
        self.assertNotIn("passenger_count", delivery.to_dict())

    # Yeni yazılan alt sınıf tüketimi ezer, özet ve yüzde bunu otomatik kullanır
    def test_new_subclass_override_is_used_by_inherited_methods(self):
        trip = NightDelivery(**delivery_data(distance_km=100, delivery_count=5))
        self.assertEqual(trip.calculate_battery_consumption(), 30.9)
        self.assertIn("30.9 kWh", trip.get_trip_summary())
        self.assertEqual(trip.calculate_battery_percent(60), 51.5)

    # Alt sınıf yalnızca sınıf sabitini değiştirerek hesabı değiştirebilir
    def test_class_constant_override(self):
        trip = EfficientDelivery(**delivery_data(distance_km=100, delivery_count=5))
        self.assertEqual(trip.calculate_battery_consumption(), 20.75)

    # from_dict çağrıldığı yeni alt sınıfın nesnesini üretir
    def test_from_dict_returns_new_subclass(self):
        trip = NightDelivery.from_dict(delivery_data())
        self.assertIsInstance(trip, NightDelivery)
        self.assertIsInstance(trip, DeliveryTrip)
        self.assertIsInstance(trip, TripBase)


# Hizmet seferi için geçerli veri üretir; istenen alanlar değiştirilebilir
def service_data(**overrides):
    return {**make_data(), "service_area": "Merkez", **overrides}


# Üç türden birer sefer üretir; farklı araç ve tarih verir (T-1: V-1, T-2: V-1, T-3: V-2)
def repo_trips():
    delivery = DeliveryTrip(**delivery_data(trip_id="T-1", vehicle_id="V-1", trip_date="2026-12-01", distance_km=100, delivery_count=5))
    passenger = PassengerTrip(**passenger_data(trip_id="T-2", vehicle_id="V-1", trip_date="2026-12-05", distance_km=100, passenger_count=10))
    service = ServiceTrip(**service_data(trip_id="T-3", vehicle_id="V-2", trip_date="2026-12-10", distance_km=100))
    return [delivery, passenger, service]


# Üç sefer eklenmiş bir depo üretir
def filled_repository():
    repository = TripRepository()
    for trip in repo_trips():
        repository.add(trip)
    return repository


# Depodan dönen seferlerin numaralarını liste olarak verir
def ids_of(trips):
    return [trip.trip_id for trip in trips]


# ServiceTrip sınıfının davranışlarını test eder
class ServiceTripTests(unittest.TestCase):
    # Hizmet seferi ortak alanları ve hizmet bölgesini doğru saklar
    def test_creation(self):
        trip = ServiceTrip(**service_data())
        self.assertIsInstance(trip, TripBase)
        self.assertEqual((trip.service_area, trip.status, trip.driver_name), ("Merkez", TripBase.STATUS_PLANNED, "Ali Veli"))

    # Tüketim mesafe ve sabit ekipman enerjisine göre hesaplanır
    def test_consumption_formula(self):
        self.assertEqual(ServiceTrip(**service_data(distance_km=100)).calculate_battery_consumption(), 23.5)

    # Çok kısa seferde bile ekipman enerjisi tüketime eklenir
    def test_equipment_energy_always_added(self):
        self.assertGreater(ServiceTrip(**service_data(distance_km=1)).calculate_battery_consumption(), ServiceTrip.EQUIPMENT_KWH)

    # Özet seferin türünü ve bölgesini içerir
    def test_summary(self):
        summary = ServiceTrip(**service_data()).get_trip_summary()
        for part in ("Hizmet seferi", "T-1", "Ali Veli", "bölge: Merkez", "kWh"):
            self.assertIn(part, summary)

    # Bölge adındaki boşluklar temizlenir
    def test_area_is_stripped(self):
        self.assertEqual(ServiceTrip(**service_data(service_area="  Çorum Merkez ")).service_area, "Çorum Merkez")

    # Geçersiz bölge adları reddedilir
    def test_invalid_area(self):
        for bad in ("", "   ", "A", None, 5):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidServiceAreaError):
                    ServiceTrip(**service_data(service_area=bad))

    # Setter geçerli değeri kaydeder, hatalı değerde eskisini korur
    def test_setter_validates(self):
        trip = ServiceTrip(**service_data())
        trip.service_area = "Sanayi"
        self.assertEqual(trip.service_area, "Sanayi")
        with self.assertRaises(InvalidServiceAreaError):
            trip.service_area = ""
        self.assertEqual(trip.service_area, "Sanayi")

    # Biten seferin bölgesi değiştirilemez
    def test_setter_blocked_when_finished(self):
        for status in (TripBase.STATUS_COMPLETED, TripBase.STATUS_CANCELLED):
            with self.subTest(status=status):
                trip = ServiceTrip(**service_data(status=status))
                with self.assertRaises(InvalidTripStatusError):
                    trip.service_area = "Sanayi"
                self.assertEqual(trip.service_area, "Merkez")

    # serves_area büyük/küçük harf farkını yok sayar ve metin olmayan girdiyi reddeder
    def test_serves_area(self):
        trip = ServiceTrip(**service_data(service_area="Merkez"))
        self.assertTrue(trip.serves_area("merkez"))
        self.assertTrue(trip.serves_area(" MERKEZ "))
        self.assertFalse(trip.serves_area("Sanayi"))
        self.assertFalse(trip.serves_area(None))

    # to_dict bölgeyi içerir ve from_dict ile geri çevrilir
    def test_dict_round_trip(self):
        data = ServiceTrip(**service_data(status="active")).to_dict()
        self.assertEqual(data["service_area"], "Merkez")
        self.assertEqual(ServiceTrip.from_dict(data).to_dict(), data)

    # from_dict bölge eksikse hata verir
    def test_from_dict_requires_service_area(self):
        with self.assertRaises(TripError) as context:
            ServiceTrip.from_dict(make_data())
        self.assertIn("service_area", str(context.exception))

    # Üç tür aynı çağrıya farklı tüketimle cevap verir (çok biçimlilik)
    def test_three_types_polymorphism(self):
        trips = repo_trips()
        self.assertEqual([trip.calculate_battery_consumption() for trip in trips], [25.75, 19.8, 23.5])
        self.assertIsInstance(max(trips, key=lambda trip: trip.calculate_battery_consumption()), DeliveryTrip)
        self.assertTrue(all(isinstance(trip, TripBase) for trip in trips))


# TripRepository sınıfının davranışlarını test eder
class TripRepositoryTests(unittest.TestCase):
    # Eklenen sefer numarasıyla bulunur ve aynı nesne döner
    def test_add_and_find_by_id(self):
        repository, trip = TripRepository(), repo_trips()[0]
        repository.add(trip)
        self.assertIs(repository.find_by_id("T-1"), trip)
        self.assertEqual(len(repository), 1)

    # Aynı numaralı ikinci sefer reddedilir
    def test_duplicate_id_rejected(self):
        repository = filled_repository()
        with self.assertRaises(DuplicateTripError):
            repository.add(make_trip(trip_id="T-1"))
        self.assertEqual(len(repository), 3)

    # TripBase olmayan nesneler reddedilir
    def test_non_trip_rejected(self):
        for bad in (None, {"trip_id": "T-9"}, "T-9", 5):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    TripRepository().add(bad)

    # Olmayan numara TripNotFoundError verir
    def test_find_by_id_not_found(self):
        with self.assertRaises(TripNotFoundError):
            filled_repository().find_by_id("T-99")

    # Geçersiz numara InvalidIdentifierError verir
    def test_find_by_id_invalid_identifier(self):
        for bad in ("", None, 0, True):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidIdentifierError):
                    filled_repository().find_by_id(bad)

    # Numara aranırken baştaki ve sondaki boşluklar yok sayılır
    def test_find_by_id_strips_text(self):
        self.assertEqual(filled_repository().find_by_id(" T-2 ").trip_id, "T-2")

    # Silinen sefer geri döner, depodan çıkar ve ikinci silme hata verir
    def test_remove(self):
        repository = filled_repository()
        removed = repository.remove("T-2")
        self.assertEqual(removed.trip_id, "T-2")
        self.assertEqual(len(repository), 2)
        with self.assertRaises(TripNotFoundError):
            repository.remove("T-2")

    # Silinen numara yeniden kullanılabilir
    def test_removed_id_can_be_reused(self):
        repository = filled_repository()
        repository.remove("T-1")
        repository.add(make_trip(trip_id="T-1"))
        self.assertEqual(len(repository), 3)

    # Araca göre filtre yalnızca o aracın seferlerini tarih sırasıyla verir
    def test_find_by_vehicle(self):
        repository = filled_repository()
        self.assertEqual(ids_of(repository.find_by_vehicle("V-1")), ["T-1", "T-2"])
        self.assertEqual(ids_of(repository.find_by_vehicle("V-2")), ["T-3"])
        self.assertEqual(repository.find_by_vehicle("V-99"), [])

    # Tarih aralığı filtresi sınırları dahil eder ve date nesnesi de kabul eder
    def test_find_by_date_range(self):
        repository = filled_repository()
        self.assertEqual(ids_of(repository.find_by_date_range("2026-12-01", "2026-12-05")), ["T-1", "T-2"])
        self.assertEqual(ids_of(repository.find_by_date_range("2026-12-05", "2026-12-05")), ["T-2"])
        self.assertEqual(ids_of(repository.find_by_date_range(date(2026, 12, 2), date(2026, 12, 31))), ["T-2", "T-3"])
        self.assertEqual(repository.find_by_date_range("2027-01-01", "2027-01-31"), [])

    # Başlangıcı bitişten sonra olan veya hatalı tarih aralığı reddedilir
    def test_invalid_date_range(self):
        repository = filled_repository()
        with self.assertRaises(InvalidTripDateError):
            repository.find_by_date_range("2026-12-10", "2026-12-01")
        with self.assertRaises(InvalidTripDateError):
            repository.find_by_date_range("dün", "2026-12-01")

    # Duruma göre filtre sefer durumu değişince güncel sonucu verir
    def test_find_by_status(self):
        repository = filled_repository()
        self.assertEqual(ids_of(repository.find_by_status("planned")), ["T-1", "T-2", "T-3"])
        repository.find_by_id("T-1").start()
        self.assertEqual(ids_of(repository.find_by_status(" ACTIVE ")), ["T-1"])
        self.assertEqual(repository.find_by_status("completed"), [])
        with self.assertRaises(InvalidTripStatusError):
            repository.find_by_status("flying")

    # list_all tarihe göre sıralı yeni liste döndürür; listeyi değiştirmek depoyu etkilemez
    def test_list_all_is_sorted_copy(self):
        repository = filled_repository()
        trips = repository.list_all()
        self.assertEqual(ids_of(trips), ["T-1", "T-2", "T-3"])
        trips.clear()
        self.assertEqual(len(repository), 3)

    # Boş depo boş liste döndürür
    def test_empty_repository(self):
        repository = TripRepository()
        self.assertEqual((len(repository), repository.list_all(), repository.find_by_vehicle("V-1")), (0, [], []))


# Servis testlerinde kullanılan, tür bazında ek alanlar
EXTRA_FIELDS = {"delivery": {"delivery_count": 5}, "passenger": {"passenger_count": 10}, "service": {"service_area": "Merkez"}}


# Boş bir depoyla yeni bir servis üretir
def new_service():
    return TripService(TripRepository())


# Verilen türde (100 km'lik) seferi servis üzerinden oluşturur; istenen alanlar değiştirilebilir
def create_via_service(service, trip_type="delivery", **overrides):
    return service.create_trip(trip_type, **{**make_data(distance_km=100), **EXTRA_FIELDS[trip_type], **overrides})


# TripService sınıfının davranışlarını test eder
class TripServiceTests(unittest.TestCase):
    # Servis her türde sefer oluşturur ve depoya ekler
    def test_create_each_type(self):
        for trip_type, trip_class in (("delivery", DeliveryTrip), ("passenger", PassengerTrip), ("service", ServiceTrip)):
            with self.subTest(trip_type=trip_type):
                service = new_service()
                trip = create_via_service(service, trip_type)
                self.assertIsInstance(trip, trip_class)
                self.assertIs(service.get_trip("T-1"), trip)

    # Tür adındaki büyük harf ve boşluklar yok sayılır
    def test_trip_type_is_normalized(self):
        trip = new_service().create_trip(" PASSENGER ", **make_data(), passenger_count=3)
        self.assertIsInstance(trip, PassengerTrip)

    # Bilinmeyen sefer türü InvalidTripTypeError verir
    def test_unknown_trip_type(self):
        for bad in ("night", "", None, 5):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidTripTypeError):
                    new_service().create_trip(bad, **make_data())

    # Geçersiz alanla oluşturma hata verir ve depoya kayıt eklenmez
    def test_invalid_fields_not_stored(self):
        service = new_service()
        with self.assertRaises(InvalidDistanceError):
            create_via_service(service, "delivery", distance_km=-5)
        with self.assertRaises(TripNotFoundError):
            service.get_trip("T-1")

    # Türe özgü alan eksikse program çökmez, TripError fırlatılır
    def test_missing_type_specific_field(self):
        with self.assertRaises(TripError):
            new_service().create_trip("delivery", **make_data())

    # Aynı numaralı ikinci sefer DuplicateTripError verir
    def test_duplicate_trip_rejected(self):
        service = new_service()
        create_via_service(service)
        with self.assertRaises(DuplicateTripError):
            create_via_service(service, "passenger")

    # Başlatma ve tamamlama durumu depodaki nesnede günceller
    def test_start_and_complete(self):
        service = new_service()
        create_via_service(service)
        self.assertEqual(service.start_trip("T-1").status, TripBase.STATUS_ACTIVE)
        self.assertEqual(service.complete_trip("T-1").status, TripBase.STATUS_COMPLETED)
        self.assertEqual(service.get_trip("T-1").status, TripBase.STATUS_COMPLETED)

    # İptal edilmiş sefer yeniden başlatılamaz
    def test_cancelled_trip_cannot_restart(self):
        service = new_service()
        create_via_service(service)
        service.cancel_trip("T-1")
        with self.assertRaises(InvalidTripStatusError):
            service.start_trip("T-1")
        self.assertEqual(service.get_trip("T-1").status, TripBase.STATUS_CANCELLED)

    # Başlamamış sefer tamamlanamaz
    def test_planned_trip_cannot_complete(self):
        service = new_service()
        create_via_service(service)
        with self.assertRaises(InvalidTripStatusError):
            service.complete_trip("T-1")

    # Olmayan numaralı seferde hiçbir işlem yapılamaz
    def test_unknown_trip_id(self):
        service = new_service()
        for action in (service.start_trip, service.complete_trip, service.cancel_trip, service.simulate_trip, service.calculate_consumption):
            with self.subTest(action=action.__name__):
                with self.assertRaises(TripNotFoundError):
                    action("T-99")

    # Simülasyon planlı seferi başlatıp tamamlar, aktif seferi yalnızca tamamlar
    def test_simulate_trip(self):
        service = new_service()
        create_via_service(service)
        create_via_service(service, "passenger", trip_id="T-2")
        service.start_trip("T-2")
        self.assertEqual(service.simulate_trip("T-1").status, TripBase.STATUS_COMPLETED)
        self.assertEqual(service.simulate_trip("T-2").status, TripBase.STATUS_COMPLETED)

    # Tamamlanmış veya iptal edilmiş sefer simüle edilemez
    def test_simulate_finished_trip_rejected(self):
        service = new_service()
        create_via_service(service)
        create_via_service(service, "service", trip_id="T-2")
        service.cancel_trip("T-2")
        service.simulate_trip("T-1")
        for trip_id in ("T-1", "T-2"):
            with self.subTest(trip_id=trip_id):
                with self.assertRaises(InvalidTripStatusError):
                    service.simulate_trip(trip_id)

    # Servis her türün kendi tüketim formülünü kullanır
    def test_calculate_consumption_per_type(self):
        for trip_type, expected in (("delivery", 25.75), ("passenger", 19.8), ("service", 23.5)):
            with self.subTest(trip_type=trip_type):
                service = new_service()
                create_via_service(service, trip_type)
                self.assertEqual(service.calculate_consumption("T-1"), expected)

    # Tüketim batarya kapasitesine göre yüzde olarak hesaplanır, hatalı kapasite reddedilir
    def test_calculate_battery_percent(self):
        service = new_service()
        create_via_service(service)
        self.assertEqual(service.calculate_battery_percent("T-1", 60), 42.92)
        for bad in (0, -5, "60", None):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    service.calculate_battery_percent("T-1", bad)

    # Tahmin seferi değiştirmeden farklı mesafe için türe özgü tüketimi verir
    def test_estimate_consumption(self):
        service = new_service()
        create_via_service(service)
        create_via_service(service, "passenger", trip_id="T-2")
        self.assertEqual(service.estimate_consumption("T-1", 200), 50.75)
        self.assertEqual(service.estimate_consumption("T-2", 200), 39.6)
        self.assertEqual(service.get_trip("T-1").distance_km, 100.0)
        self.assertEqual(service.get_trip("T-1").status, TripBase.STATUS_PLANNED)

    # Tahmin biten sefer için de çalışır ve geçersiz mesafeyi reddeder
    def test_estimate_consumption_edge_cases(self):
        service = new_service()
        create_via_service(service)
        service.simulate_trip("T-1")
        self.assertEqual(service.estimate_consumption("T-1", 100), 25.75)
        for bad in (0, -1, "5", None, MAX_DISTANCE_KM + 1):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidDistanceError):
                    service.estimate_consumption("T-1", bad)

    # Servis yalnızca TripRepository ile kurulabilir
    def test_constructor_requires_repository(self):
        for bad in (None, [], {}, "depo"):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    TripService(bad)

    # Dışarıdan verilen dolu depo servis tarafından kullanılır
    def test_service_uses_given_repository(self):
        repository = filled_repository()
        TripService(repository).start_trip("T-1")
        self.assertEqual(repository.find_by_id("T-1").status, TripBase.STATUS_ACTIVE)

    # Sınıf metotları desteklenen türleri ve karşılık gelen sınıfları verir
    def test_class_methods(self):
        self.assertEqual(TripService.available_types(), ("delivery", "passenger", "service"))
        self.assertIs(TripService.get_trip_class("SERVICE"), ServiceTrip)
        with self.assertRaises(InvalidTripTypeError):
            TripService.get_trip_class("night")


# Dört seferli (farklı sürücü yazımı, tarih ve durumda) bir servis hazırlar
def report_service():
    service = new_service()
    create_via_service(service, "delivery", trip_id="T-1", driver_name="Ali Veli", trip_date="2026-12-01")
    create_via_service(service, "passenger", trip_id="T-2", driver_name="Ayşe Kaya", trip_date="2026-12-05")
    create_via_service(service, "service", trip_id="T-3", driver_name="ali veli", trip_date="2026-12-10")
    create_via_service(service, "delivery", trip_id="T-4", driver_name="Ali Veli", trip_date="2026-12-12", distance_km=50, delivery_count=2)
    service.simulate_trip("T-1")
    service.start_trip("T-2")
    service.cancel_trip("T-3")
    return service


# TripRepository.find_by_driver filtresini test eder
class DriverFilterTests(unittest.TestCase):
    # Sürücü adı büyük/küçük harf ve boşluk farkı gözetmeden eşleşir
    def test_find_by_driver_ignores_case_and_spaces(self):
        for name in ("Ali Veli", "ali veli", "  ALI VELI "):
            with self.subTest(name=name):
                self.assertEqual(ids_of(filled_repository().find_by_driver(name)), ["T-1", "T-2", "T-3"])

    # Eşleşmeyen sürücü için boş liste döner
    def test_find_by_driver_unknown_driver(self):
        self.assertEqual(filled_repository().find_by_driver("Kimse Yok"), [])

    # Boş veya metin olmayan sürücü adı reddedilir
    def test_find_by_driver_invalid_name(self):
        for bad in (None, "", "   ", 5):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidDriverError):
                    filled_repository().find_by_driver(bad)


# TripService sürücü sorgularını test eder
class TripServiceDriverTests(unittest.TestCase):
    # Sürücünün seferleri tarihe göre sıralı gelir, yazım farkı yok sayılır
    def test_list_trips_by_driver(self):
        service = report_service()
        self.assertEqual(ids_of(service.list_trips_by_driver("ali veli")), ["T-1", "T-3", "T-4"])
        self.assertEqual(ids_of(service.list_trips_by_driver("AYŞE KAYA")), ["T-2"])
        self.assertEqual(service.list_trips_by_driver("Kimse Yok"), [])

    # Varsayılan olarak yalnızca tamamlanan seferlerin kilometresi toplanır
    def test_total_distance_default_counts_completed_only(self):
        service = report_service()
        self.assertEqual(service.total_distance_by_driver("Ali Veli"), 100.0)
        self.assertEqual(service.total_distance_by_driver("Ayşe Kaya"), 0.0)

    # status=None bütün seferleri, status verilirse yalnızca o durumdakileri toplar
    def test_total_distance_with_status_options(self):
        service = report_service()
        self.assertEqual(service.total_distance_by_driver("Ali Veli", status=None), 250.0)
        self.assertEqual(service.total_distance_by_driver("Ali Veli", status="planned"), 50.0)
        self.assertEqual(service.total_distance_by_driver("Ali Veli", status=" CANCELLED "), 100.0)

    # Bilinmeyen sürücünün toplamı sıfırdır
    def test_total_distance_unknown_driver_is_zero(self):
        self.assertEqual(report_service().total_distance_by_driver("Kimse Yok", status=None), 0.0)

    # Geçersiz sürücü adı veya durum hata verir
    def test_total_distance_invalid_arguments(self):
        service = report_service()
        with self.assertRaises(InvalidDriverError):
            service.total_distance_by_driver("")
        with self.assertRaises(InvalidTripStatusError):
            service.total_distance_by_driver("Ali Veli", status="flying")


# TripService rapor üretimini test eder
class TripServiceReportTests(unittest.TestCase):
    # Geniş aralıkta sayılar, toplamlar ve türe/duruma göre dağılım doğru çıkar
    def test_full_range_report(self):
        report = report_service().generate_report("2026-12-01", "2026-12-31")
        self.assertEqual(report["trip_count"], 4)
        self.assertEqual(report["by_status"], {"completed": 1, "active": 1, "cancelled": 1, "planned": 1})
        self.assertEqual(report["by_type"], {"DeliveryTrip": 2, "PassengerTrip": 1, "ServiceTrip": 1})
        self.assertEqual(report["total_distance_km"], 250.0)
        self.assertEqual(report["total_consumption_kwh"], 58.35)

    # Rapor tarihleri metin olarak yazılır ve date nesnesi de kabul edilir
    def test_report_dates(self):
        report = report_service().generate_report(date(2026, 12, 1), date(2026, 12, 31))
        self.assertEqual((report["start_date"], report["end_date"], report["trip_count"]), ("2026-12-01", "2026-12-31", 4))

    # Çok biçimlilik: aynı çağrıyla her türün kendi özeti rapora girer
    def test_report_summaries_are_type_specific(self):
        report = report_service().generate_report("2026-12-01", "2026-12-31")
        titles = [summary.split(" |")[0] for summary in report["summaries"]]
        self.assertEqual(titles, ["Teslimat seferi", "Yolcu seferi", "Hizmet seferi", "Teslimat seferi"])

    # Dar aralık yalnızca o tarihlerdeki seferleri içerir; iptal edilen toplamlara girmez
    def test_narrow_range_excludes_cancelled_from_totals(self):
        report = report_service().generate_report("2026-12-05", "2026-12-10")
        self.assertEqual(report["trip_count"], 2)
        self.assertEqual(report["total_distance_km"], 100.0)
        self.assertEqual(report["total_consumption_kwh"], 19.8)

    # Seferi olmayan aralıkta rapor boş ama geçerlidir
    def test_empty_range_report(self):
        report = report_service().generate_report("2027-01-01", "2027-01-31")
        self.assertEqual((report["trip_count"], report["by_status"], report["by_type"], report["summaries"]), (0, {}, {}, []))
        self.assertEqual((report["total_distance_km"], report["total_consumption_kwh"]), (0.0, 0.0))

    # Başlangıcı bitişten sonra olan veya hatalı tarih reddedilir
    def test_report_invalid_range(self):
        service = report_service()
        with self.assertRaises(InvalidTripDateError):
            service.generate_report("2026-12-31", "2026-12-01")
        with self.assertRaises(InvalidTripDateError):
            service.generate_report("dün", "2026-12-01")

    # format_report başlık, toplamlar ve her sefer için bir satır üretir
    def test_format_report(self):
        service = report_service()
        text = TripService.format_report(service.generate_report("2026-12-01", "2026-12-31"))
        self.assertIn("Sefer raporu: 2026-12-01 - 2026-12-31", text)
        self.assertIn("Sefer sayısı: 4", text)
        self.assertIn("Toplam mesafe (iptal hariç): 250.0 km", text)
        self.assertIn("Toplam tüketim (iptal hariç): 58.35 kWh", text)
        self.assertEqual(len(text.splitlines()), 6 + 4)
        self.assertEqual(sum(line.startswith("  - ") for line in text.splitlines()), 4)


# Modül 1'in VehicleService sözleşmesini taklit eden, testlerde kullanılan sahte araç servisi
class FakeVehicleService:
    # Araçları {numara: (kapasite_kwh, batarya_yüzdesi)} sözlüğünden kurar
    def __init__(self, vehicles):
        self.vehicles = {}
        self.status_changes = []
        for key, (capacity, level) in vehicles.items():
            self.vehicles[key] = SimpleNamespace(vehicle_id=key, battery_capacity_kwh=capacity, battery_level=level, status="available")

    # Aracı numarasıyla döndürür
    def get_vehicle(self, vehicle_id):
        return self.vehicles[vehicle_id]

    # Araç müsaitse ve batarya yeterliyse hazır sonucunu, değilse nedenini döndürür
    def check_trip_readiness(self, vehicle_id, required_battery=20.0):
        vehicle = self.get_vehicle(vehicle_id)
        if vehicle.status != "available":
            return {"is_ready": False, "reason": "vehicle_not_available"}
        if vehicle.battery_level < required_battery:
            return {"is_ready": False, "reason": "insufficient_battery"}
        return {"is_ready": True, "reason": "ready"}

    # Aracı sefere atar (durumu on_trip olur)
    def assign_vehicle_to_trip(self, vehicle_id, min_battery=20.0):
        vehicle = self.get_vehicle(vehicle_id)
        vehicle.status = "on_trip"
        return vehicle

    # Bataryayı kilometre başına 0.2 kWh düşürür, aracı müsait yapar ve sonucu döndürür
    def complete_trip_for_vehicle(self, vehicle_id, distance_km):
        vehicle = self.get_vehicle(vehicle_id)
        consumed = round(distance_km * 0.2 / vehicle.battery_capacity_kwh * 100, 2)
        vehicle.battery_level = round(vehicle.battery_level - consumed, 2)
        vehicle.status = "available"
        return {"distance_km": distance_km, "battery_consumed": consumed, "remaining_battery": vehicle.battery_level, "needs_charging": vehicle.battery_level < 20.0}

    # Araç durumunu değiştirir ve değişikliği kayıt altına alır
    def change_vehicle_status(self, vehicle_id, target_status):
        self.get_vehicle(vehicle_id).status = target_status
        self.status_changes.append((vehicle_id, target_status))


# Sahte araç servisine bağlı bir sefer servisi üretir (VH-1: 100 kWh, %80 batarya; VH-2: 100 kWh, %15 batarya)
def integrated_service():
    vehicles = FakeVehicleService({"VH-1": (100.0, 80.0), "VH-2": (100.0, 15.0)})
    return TripService(TripRepository(), vehicles), vehicles


# Verilen araç için 100 km'lik, 10 yolculu (tahmini 19.8 kWh) yolcu seferi planlar; istenen alanlar değiştirilebilir
def plan_trip(service, vehicle_id="VH-1", **overrides):
    return service.create_trip("passenger", **{**make_data(distance_km=100, vehicle_id=vehicle_id), "passenger_count": 10, **overrides})


# TripService'in araç servisiyle (Modül 1) entegrasyonunu sahte servisle test eder
class TripVehicleIntegrationTests(unittest.TestCase):
    # Tahmini tüketim, aracın batarya kapasitesine göre yüzde olarak hesaplanır
    def test_estimate_battery_percent(self):
        service, _ = integrated_service()
        plan_trip(service)
        self.assertEqual(service.estimate_battery_percent("T-1"), 19.8)

    # Batarya yeterliyse araç hazır sayılır
    def test_vehicle_ready(self):
        service, _ = integrated_service()
        plan_trip(service)
        self.assertEqual(service.check_vehicle_ready("T-1"), {"is_ready": True, "reason": "ready"})

    # Batarya tahmini tüketim ve yedek paya yetmiyorsa araç hazır sayılmaz
    def test_vehicle_not_ready_when_battery_low(self):
        service, _ = integrated_service()
        plan_trip(service, "VH-2")
        self.assertEqual(service.check_vehicle_ready("T-1"), {"is_ready": False, "reason": "insufficient_battery"})

    # Yedek payı büyüdükçe sınırdaki araç hazır olmaktan çıkar
    def test_reserve_percent_matters(self):
        service, _ = integrated_service()
        plan_trip(service)
        self.assertTrue(service.check_vehicle_ready("T-1", reserve_percent=50)["is_ready"])
        self.assertFalse(service.check_vehicle_ready("T-1", reserve_percent=70)["is_ready"])

    # Geçersiz yedek payı reddedilir
    def test_invalid_reserve_percent(self):
        service, _ = integrated_service()
        plan_trip(service)
        for bad in (-1, 101, "10", None, True):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    service.check_vehicle_ready("T-1", reserve_percent=bad)

    # Sefer aracın bataryasından fazlasını gerektiriyorsa hazır sayılmaz
    def test_trip_exceeding_capacity_is_not_ready(self):
        service, _ = integrated_service()
        plan_trip(service, trip_id="T-9", distance_km=1000)
        readiness = service.check_vehicle_ready("T-9")
        self.assertEqual((readiness["is_ready"], readiness["reason"]), (False, "trip_exceeds_battery_capacity"))

    # Hazır araçla sefer başlar: sefer aktif olur, araç sefere atanır
    def test_start_trip_with_vehicle(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        trip = service.start_trip_with_vehicle("T-1")
        self.assertEqual((trip.status, vehicles.get_vehicle("VH-1").status), (TripBase.STATUS_ACTIVE, "on_trip"))

    # Hazır olmayan araçla sefer başlamaz; sefer planlı, araç müsait kalır
    def test_start_trip_vehicle_not_ready(self):
        service, vehicles = integrated_service()
        plan_trip(service, "VH-2")
        with self.assertRaises(VehicleNotReadyError) as context:
            service.start_trip_with_vehicle("T-1")
        self.assertIn("insufficient_battery", str(context.exception))
        self.assertEqual((service.get_trip("T-1").status, vehicles.get_vehicle("VH-2").status), (TripBase.STATUS_PLANNED, "available"))

    # İptal edilmiş sefer başlatılamaz ve araca dokunulmaz
    def test_start_cancelled_trip_leaves_vehicle_alone(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        service.cancel_trip("T-1")
        with self.assertRaises(InvalidTripStatusError):
            service.start_trip_with_vehicle("T-1")
        self.assertEqual(vehicles.get_vehicle("VH-1").status, "available")

    # Tamamlama seferi bitirir, aracın bataryasını düşürür ve aracı müsait yapar
    def test_complete_trip_with_vehicle(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        service.start_trip_with_vehicle("T-1")
        result = service.complete_trip_with_vehicle("T-1")
        self.assertEqual(service.get_trip("T-1").status, TripBase.STATUS_COMPLETED)
        self.assertEqual((result["battery_consumed"], result["remaining_battery"], result["needs_charging"]), (20.0, 60.0, False))
        self.assertEqual(vehicles.get_vehicle("VH-1").status, "available")

    # Başlamamış sefer tamamlanamaz ve araç bataryasına dokunulmaz
    def test_complete_planned_trip_rejected(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        with self.assertRaises(InvalidTripStatusError):
            service.complete_trip_with_vehicle("T-1")
        self.assertEqual(vehicles.get_vehicle("VH-1").battery_level, 80.0)

    # Aktif seferi iptal etmek aracı tekrar müsait yapar
    def test_cancel_active_trip_releases_vehicle(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        service.start_trip_with_vehicle("T-1")
        service.cancel_trip_with_vehicle("T-1")
        self.assertEqual((service.get_trip("T-1").status, vehicles.get_vehicle("VH-1").status), (TripBase.STATUS_CANCELLED, "available"))
        self.assertEqual(vehicles.status_changes, [("VH-1", "available")])

    # Planlı seferi iptal etmek araç servisine hiç dokunmaz
    def test_cancel_planned_trip_does_not_touch_vehicle(self):
        service, vehicles = integrated_service()
        plan_trip(service)
        service.cancel_trip_with_vehicle("T-1")
        self.assertEqual((service.get_trip("T-1").status, vehicles.status_changes), (TripBase.STATUS_CANCELLED, []))

    # Biten seferi iptal etmeye çalışmak hata verir
    def test_cancel_finished_trip_rejected(self):
        service, _ = integrated_service()
        plan_trip(service)
        service.start_trip_with_vehicle("T-1")
        service.complete_trip_with_vehicle("T-1")
        with self.assertRaises(InvalidTripStatusError):
            service.cancel_trip_with_vehicle("T-1")

    # Araç servisi verilmeden entegre işlemler yapılamaz
    def test_vehicle_service_is_required(self):
        service = new_service()
        create_via_service(service)
        actions = (service.estimate_battery_percent, service.check_vehicle_ready, service.start_trip_with_vehicle)
        for action in actions + (service.complete_trip_with_vehicle, service.cancel_trip_with_vehicle):
            with self.subTest(action=action.__name__):
                with self.assertRaises(TripError) as context:
                    action("T-1")
                self.assertIn("araç servisiyle", str(context.exception))


# run_integrated_trip_step senaryo fonksiyonunu test eder
class IntegratedScenarioTests(unittest.TestCase):
    # Senaryoyu çalıştırır; sefer servisini ve yazdırılan metni döndürür
    def run_scenario(self, vehicles, **kwargs):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            service = run_integrated_trip_step(vehicles, **kwargs)
        return service, buffer.getvalue()

    # main.py'deki araçlarla varsayılan senaryo: iki sefer tamamlanır, düşük bataryalı aracın seferi iptal edilir
    def test_default_scenario(self):
        vehicles = FakeVehicleService({"VH-001": (88.5, 85.0), "VH-002": (68.0, 65.0), "VH-003": (88.0, 15.0)})
        service, output = self.run_scenario(vehicles)
        statuses = [service.get_trip(trip_id).status for trip_id in ("T-001", "T-002", "T-003")]
        self.assertEqual(statuses, ["completed", "completed", "cancelled"])
        self.assertIn("insufficient_battery", output)
        self.assertIn("Sefer raporu", output)
        self.assertEqual(vehicles.get_vehicle("VH-003").status, "available")

    # Dışarıdan verilen tek planla senaryo çalışır
    def test_custom_plan(self):
        vehicles = FakeVehicleService({"V-1": (100.0, 80.0)})
        plan = {"type": "service", "fields": {**make_data(distance_km=50), "service_area": "Merkez"}}
        service, output = self.run_scenario(vehicles, trip_plans=[plan])
        self.assertEqual(service.get_trip("T-1").status, TripBase.STATUS_COMPLETED)
        self.assertIn("Hizmet seferi", output)

    # Boş plan listesi hata vermez ve rapor yazdırmaz
    def test_empty_plan_list(self):
        service, output = self.run_scenario(FakeVehicleService({}), trip_plans=[])
        self.assertEqual(output, "")
        self.assertEqual(service.generate_report("2026-01-01", "2026-12-31")["trip_count"], 0)


# Teslimat seferi için {"type", "fields"} planı üretir; istenen alanlar değiştirilebilir
def delivery_plan(**overrides):
    return {"type": "delivery", "fields": delivery_data(**overrides)}


# Gece teslimatını da ayrı bir tür olarak kaydeden, testte yazılan servis
class NightService(TripService):
    TRIP_TYPES = {**TripService.TRIP_TYPES, "night": NightDelivery}


# Seferlerin dışa aktarılmasını ve geri yüklenmesini (export_trips, import_trips) test eder
class TripExportImportTests(unittest.TestCase):
    # get_type_name her kayıtlı sefer sınıfı için tür adını döndürür
    def test_get_type_name_for_each_type(self):
        for trip_type in ("delivery", "passenger", "service"):
            with self.subTest(trip_type=trip_type):
                trip = create_via_service(new_service(), trip_type)
                self.assertEqual(TripService.get_type_name(trip), trip_type)

    # Kayıtlı bir türden türeyen sınıf üst sınıfın tür adını alır
    def test_get_type_name_for_subclass(self):
        self.assertEqual(TripService.get_type_name(NightDelivery(**delivery_data())), "delivery")

    # Alt sınıf ayrı tür olarak kayıtlıysa en özel ad seçilir ve dışa/içe aktarmada korunur
    def test_registered_subclass_keeps_its_own_type(self):
        service = NightService(TripRepository())
        service.create_trip("night", **delivery_data())
        plans = service.export_trips()
        self.assertEqual(plans[0]["type"], "night")
        self.assertEqual(NightService.get_type_name(DeliveryTrip(**delivery_data())), "delivery")
        restored = NightService(TripRepository())
        self.assertIsInstance(restored.import_trips(plans)[0], NightDelivery)
        self.assertEqual(restored.calculate_consumption("T-1"), 37.8)

    # Kayıtlı olmayan sefer sınıfı InvalidTripTypeError verir
    def test_get_type_name_unregistered_class(self):
        with self.assertRaises(InvalidTripTypeError):
            TripService.get_type_name(make_trip())

    # Boş depo boş liste olarak dışa aktarılır
    def test_export_empty_repository(self):
        self.assertEqual(new_service().export_trips(), [])

    # Dışa aktarma tür adını ve sefer sözlüğünü tarih sırasıyla verir
    def test_export_contains_type_and_fields_sorted_by_date(self):
        service = new_service()
        create_via_service(service, "passenger", trip_id="T-2", trip_date="2026-12-05")
        create_via_service(service, "delivery", trip_id="T-1", trip_date="2026-12-01")
        plans = service.export_trips()
        self.assertEqual([(plan["type"], plan["fields"]["trip_id"]) for plan in plans], [("delivery", "T-1"), ("passenger", "T-2")])
        self.assertEqual((plans[0]["fields"]["delivery_count"], plans[0]["fields"]["status"]), (5, "planned"))

    # Dışa aktarılan veri sefer nesnesinden bağımsız bir kopyadır
    def test_export_is_a_copy(self):
        service = new_service()
        create_via_service(service)
        service.export_trips()[0]["fields"]["distance_km"] = 999
        self.assertEqual(service.get_trip("T-1").distance_km, 100.0)

    # Dışa aktarılıp yeni servise yüklenen seferler türleri ve durumlarıyla geri gelir
    def test_round_trip_keeps_everything(self):
        service = new_service()
        create_via_service(service, "delivery", trip_id="T-1")
        create_via_service(service, "passenger", trip_id="T-2", trip_date="2026-12-02")
        create_via_service(service, "service", trip_id="T-3", trip_date="2026-12-03")
        service.simulate_trip("T-1")
        service.start_trip("T-2")
        created = new_service().import_trips(service.export_trips())
        self.assertEqual([type(trip) for trip in created], [DeliveryTrip, PassengerTrip, ServiceTrip])
        self.assertEqual([trip.status for trip in created], ["completed", "active", "planned"])

    # Yüklenen servisin dışa aktarımı kaynağıyla aynıdır
    def test_restored_service_exports_same_data(self):
        service = new_service()
        create_via_service(service, "passenger")
        restored = new_service()
        restored.import_trips(service.export_trips())
        self.assertEqual(restored.export_trips(), service.export_trips())

    # Dışa aktarılan veri JSON metnine çevrilip geri yüklenebilir
    def test_export_survives_json_round_trip(self):
        service = new_service()
        create_via_service(service, "service")
        restored = new_service()
        restored.import_trips(json.loads(json.dumps(service.export_trips(), ensure_ascii=False)))
        self.assertEqual(restored.export_trips(), service.export_trips())

    # Yüklenen bitmiş sefer bitmiş kalır ve yeniden başlatılamaz
    def test_imported_finished_trip_stays_finished(self):
        trip = new_service().import_trips([delivery_plan(status="cancelled")])[0]
        self.assertTrue(trip.is_finished())
        with self.assertRaises(InvalidTripStatusError):
            trip.start()

    # import_trips oluşturulan seferleri döndürür ve depoya ekler
    def test_import_adds_trips_and_returns_them(self):
        service = new_service()
        created = service.import_trips([delivery_plan()])
        self.assertEqual([trip.trip_id for trip in created], ["T-1"])
        self.assertIs(service.get_trip("T-1"), created[0])

    # Boş liste yüklemek hiçbir şeyi değiştirmez
    def test_import_empty_list(self):
        service = new_service()
        self.assertEqual(service.import_trips([]), [])
        self.assertEqual(service.export_trips(), [])

    # Liste olmayan veri reddedilir
    def test_import_rejects_non_list(self):
        for bad in (None, "T-1", {"type": "delivery"}, 5):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    new_service().import_trips(bad)

    # 'type' veya 'fields' eksik ya da sözlük olmayan plan reddedilir
    def test_import_rejects_malformed_plan(self):
        for bad in (None, "plan", {}, {"type": "delivery"}, {"fields": delivery_data()}):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    new_service().import_trips([bad])

    # Bilinmeyen tür InvalidTripTypeError, türe özgü alanın eksikliği TripError verir
    def test_import_rejects_unknown_type_and_missing_field(self):
        with self.assertRaises(InvalidTripTypeError):
            new_service().import_trips([{"type": "night", "fields": delivery_data()}])
        with self.assertRaises(TripError):
            new_service().import_trips([{"type": "delivery", "fields": make_data()}])

    # Planlardan biri geçersizse hiçbir sefer eklenmez
    def test_invalid_plan_adds_nothing(self):
        service = new_service()
        with self.assertRaises(InvalidDistanceError):
            service.import_trips([delivery_plan(), delivery_plan(trip_id="T-2", distance_km=-5)])
        self.assertEqual(service.export_trips(), [])

    # Depoda zaten kayıtlı sefer varsa daha önce eklenenler geri alınır, eskisi korunur
    def test_duplicate_in_repository_rolls_back(self):
        service = new_service()
        create_via_service(service, trip_id="T-1")
        with self.assertRaises(DuplicateTripError):
            service.import_trips([delivery_plan(trip_id="T-2"), delivery_plan(trip_id="T-1")])
        self.assertEqual([plan["fields"]["trip_id"] for plan in service.export_trips()], ["T-1"])

    # Aynı yüklemede iki kez geçen sefer numarası tüm yüklemeyi geri alır
    def test_duplicate_inside_batch_rolls_back(self):
        service = new_service()
        with self.assertRaises(DuplicateTripError):
            service.import_trips([delivery_plan(), delivery_plan()])
        self.assertEqual(service.export_trips(), [])


# demo.py senaryosunu test eder
class DemoTests(unittest.TestCase):
    # Demoyu çalıştırır; sefer servisini ve yazdırılan metni döndürür
    def run_demo(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            service = run_trip_demo()
        return service, buffer.getvalue()

    # Demo hata vermeden biter ve bütün bölüm başlıklarını yazdırır
    def test_demo_prints_all_sections(self):
        _, output = self.run_demo()
        for title in ("1. Sefer oluşturma", "2. Sefer yaşam döngüsü", "3. Hata yönetimi", "4. Batarya tüketimi", "5. Sorgular", "6. Sefer raporu"):
            self.assertIn(title, output)

    # Demo sonunda seferler beklenen durumlarda kalır
    def test_demo_final_statuses(self):
        service, _ = self.run_demo()
        statuses = [service.get_trip(trip_id).status for trip_id in ("T-1", "T-2", "T-3", "T-4", "T-5")]
        self.assertEqual(statuses, ["completed", "completed", "cancelled", "active", "planned"])

    # Hata senaryoları program çökmeden yakalanır ve hata adları yazdırılır
    def test_demo_handles_errors_without_crashing(self):
        _, output = self.run_demo()
        for name in ("InvalidTripStatusError", "InvalidDistanceError", "DuplicateTripError", "InvalidTripTypeError", "TripNotFoundError"):
            self.assertIn(name, output)
        self.assertNotIn("hata beklenirken işlem başarılı oldu", output)

    # Sürücü toplamları demo çıktısında doğru yazdırılır
    def test_demo_driver_totals(self):
        _, output = self.run_demo()
        self.assertIn("Ali Veli toplam km (tamamlanan): 100.0", output)
        self.assertIn("Ali Veli toplam km (hepsi): 310.0", output)

    # Demo dışa/içe aktarmanın aynı veriyi geri getirdiğini ve hatalı yüklemenin kayıt bırakmadığını gösterir
    def test_demo_export_section(self):
        _, output = self.run_demo()
        self.assertIn("7. Dışa ve içe aktarma", output)
        self.assertIn("Yüklenen veri dışa aktarılanla aynı mı: True", output)
        self.assertIn("Hatalı yüklemeden sonra sefer sayısı: 5", output)

    # Demo verisindeki her kayıt geçerli bir sefer oluşturur
    def test_demo_data_is_valid(self):
        for trip_type, fields in DEMO_TRIPS:
            with self.subTest(trip_id=fields["trip_id"]):
                self.assertIsInstance(TripService.get_trip_class(trip_type).from_dict(fields), TripBase)

    # Demo verisi üç sefer türünün hepsini kullanır
    def test_demo_data_covers_all_types(self):
        self.assertEqual({trip_type for trip_type, _ in DEMO_TRIPS}, set(TripService.available_types()))


# Türkçe harflerde (i, ı, İ, I) büyük/küçük harf farkını yok sayan metin karşılaştırmasını test eder
class TurkishTextMatchingTests(unittest.TestCase):
    # normalize_text i, ı, İ, I ve büyük/küçük harf farklarını aynı sonuca indirger
    def test_normalize_text_folds_turkish_letters(self):
        for group in (("Yıldız", "YILDIZ", "yildiz", "  YıLDİZ "), ("İbrahim", "IBRAHIM", "ibrahim", "ıbrahim"), ("Çorum", "ÇORUM", "çorum")):
            with self.subTest(group=group):
                self.assertEqual(len({TripBase.normalize_text(text) for text in group}), 1)

    # Farklı metinler ve aksanlı harfler birbirine karışmaz
    def test_normalize_text_keeps_different_texts_apart(self):
        self.assertNotEqual(TripBase.normalize_text("Ali Veli"), TripBase.normalize_text("Ali"))
        self.assertNotEqual(TripBase.normalize_text("Çorum"), TripBase.normalize_text("Corum"))
        self.assertNotEqual(TripBase.normalize_text("Gürkan"), TripBase.normalize_text("Gurkan"))

    # Metin olmayan değer reddedilir
    def test_normalize_text_rejects_non_text(self):
        for bad in (None, 5, ["a"]):
            with self.subTest(bad=bad):
                with self.assertRaises(TripError):
                    TripBase.normalize_text(bad)

    # Sürücü araması Türkçe büyük harfli yazımı da bulur, aksanı farklı yazımı bulmaz
    def test_find_by_driver_with_turkish_letters(self):
        repository = TripRepository()
        repository.add(make_trip(driver_name="Gürkan Yılmaz"))
        for name in ("GÜRKAN YILMAZ", "gürkan yilmaz", "Gürkan Yılmaz"):
            with self.subTest(name=name):
                self.assertEqual(ids_of(repository.find_by_driver(name)), ["T-1"])
        self.assertEqual(repository.find_by_driver("Gurkan Yilmaz"), [])

    # Servis üzerinden sürücü toplamı Türkçe büyük harfli yazımla da hesaplanır
    def test_total_distance_with_turkish_driver_name(self):
        service = new_service()
        create_via_service(service, driver_name="Gürkan Yılmaz")
        service.simulate_trip("T-1")
        self.assertEqual(service.total_distance_by_driver("GÜRKAN YILMAZ"), 100.0)

    # Hizmet bölgesi eşleşmesi Türkçe büyük harfli yazımı da kabul eder
    def test_serves_area_with_turkish_letters(self):
        trip = ServiceTrip(**service_data(service_area="Iğdır"))
        for area in ("IĞDIR", "ığdır", "iğdir", " Iğdır "):
            with self.subTest(area=area):
                self.assertTrue(trip.serves_area(area))
        self.assertFalse(trip.serves_area("Igdir"))


if __name__ == "__main__":
    unittest.main()