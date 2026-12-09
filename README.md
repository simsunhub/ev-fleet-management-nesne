# Elektrikli Araç Filo Yönetim Sistemi (EV Fleet Management System)

## Ekip Bilgileri
- **Ekip Numarası ve Adı:** Ekip 22 — **Nesne**
- **Proje Konusu:** Proje 1 — Elektrikli Araç Filo Yönetim Sistemi
- **Ders:** Hitit Üniversitesi Bilgisayar Mühendisliği — Nesne Yönelimli Programlama (2026–2027 Güz)

| Öğrenci No | Ad Soyad | Grup | GitHub Kullanıcı Adı | Sorumlu Olduğu Modül |
| :--- | :--- | :--- | :--- | :--- |
| 244210073 | Syimyk Suiunbekov | B | `simsunhub` | Modül 1: Araç Yönetim Modülü (`vehicle`) |
| 214210094 | Gürkan Yılmaz | B | `Grkn270` | Modül 3: Sefer Yönetim Modülü (`trip`) |

---

## Bağımlılıklar
- **Python Sürümü:** Python 3.10 veya üzeri (test edildiği sürüm: Python 3.x)
- **Harici Kütüphaneler:** Yok. Proje yalnızca Python standart kütüphanesini (`abc`, `datetime`, `json`, `pathlib`, `re`, `unittest`, `tempfile`, `typing`, `importlib`) kullanır. Ek kurulum gerekmez.

---

## Kurulum ve Çalıştırma

### 1. Projeyi İndirme
```bash
git clone https://github.com/simsunhub/ev-fleet-management-nesne.git
cd ev-fleet-management-nesne
```

### 2. Entegrasyon Senaryosunu Çalıştırma (`main.py`)
```bash
python3 main.py
```

### 3. Modül Demolarını Çalıştırma
- **Modül 1 (Araç Yönetim Modülü):**
```bash
python3 -m app.modules.module_1.demo
```
- **Modül 3 (Sefer Yönetim Modülü):**
```bash
python3 -m app.modules.module_3.demo
```

### 4. Testleri Çalıştırma
Tüm testleri çalıştırmak için:
```bash
python3 -m unittest discover -s tests -v
```
Yalnızca Modül 1 testlerini çalıştırmak için:
```bash
python3 -m unittest tests/test_module_1.py -v
```

---

## Üyelerin Yazdığı Bölümler

### Syimyk Suiunbekov (`simsunhub`) — Modül 1 (`vehicle`)
- `app/modules/module_1/exceptions.py`: `VehicleError`, `InvalidBatteryLevelError`, `InvalidVehicleStatusError`, `VehicleStatusTransitionError`, `InvalidVehicleDataError`, `VehicleNotFoundError`, `DuplicateVehicleError`, `DuplicatePlateError`
- `app/modules/module_1/base.py`: `VehicleBase` (ABC, 4 soyut metot, `@property`/`setter` doğrulamaları, durum geçiş kuralları, `@classmethod` ve `@staticmethod` yardımcıları)
- `app/modules/module_1/implementations.py`: `ElectricCar`, `ElectricVan`, `ElectricMinibus` alt sınıfları ve `VehicleService` (iş kuralları, 3 çok biçimlilik örneği, Modül 3 entegrasyon metotları)
- `app/modules/module_1/repository.py`: `VehicleRepository` (ekleme, silme, güncelleme, ID/plaka arama, durum/tür/batarya filtreleri, JSON kaydetme ve yükleme)
- `app/modules/module_1/demo.py`: `run_vehicle_demo` (Modül 1 tekil demo senaryosu)
- `tests/test_module_1.py`: `TestVehicleCreationAndValidation`, `TestStatusAndSubclassBehavior`, `TestVehicleRepository`, `TestVehicleService` (25 birim testi)
- `main.py`: 1. adım (araç kaydı), 2. adım (sefer öncesi uygunluk ve batarya kontrolü) ve genel entegrasyon iskeleti

### Gürkan Yılmaz (`Grkn270`) — Modül 3 (`trip`)
- app/modules/module_3/exceptions.py: TripError, InvalidTripStatusError, InvalidDistanceError, InvalidDriverError, InvalidTripDateError, InvalidIdentifierError, InvalidCountError, InvalidServiceAreaError, InvalidTripTypeError, VehicleNotReadyError, TripNotFoundError, DuplicateTripError
- app/modules/module_3/base.py: TripBase (ABC, 2 soyut metot, @property/setter doğrulamaları, durum geçiş kuralları, @classmethod ve @staticmethod yardımcıları)
- app/modules/module_3/implementations.py: DeliveryTrip, PassengerTrip, ServiceTrip alt sınıfları ve TripService (iş kuralları, rapor, sefer dışa/içe aktarma, Modül 1 entegrasyon metotları), run_integrated_trip_step
- app/modules/module_3/repository.py: TripRepository (ekleme, silme, ID/araç/sürücü/durum/tarih arama ve filtreleri)
- app/modules/module_3/demo.py: run_trip_demo (Modül 3 tekil demo senaryosu, 7 bölüm)
- tests/test_module_3.py: 194 birim ve entegrasyon testi (soyut sınıf, durum geçişleri, çok biçimlilik, repository, servis, Modül 1 entegrasyonu, demo, dışa/içe aktarma)
- main.py: 3. adım (trip -> vehicle entegrasyonu)