## Modül 3: Sefer Yönetimi (Gürkan Yılmaz)

Elektrikli filodaki araçların yaptığı seferleri (teslimat, yolcu, hizmet) kaydeder, sefer durumunu yönetir, batarya tüketimini hesaplar ve Modül 1 (Araç Yönetimi) ile birlikte çalışır.

### Dosyalar

| Dosya | İçerik |
| --- | --- |
| `app/modules/module_3/exceptions.py` | `TripError` kökünden türeyen özel hata sınıfları |
| `app/modules/module_3/base.py` | `TripBase`: soyut taban sınıf (ortak alanlar, doğrulama, durum geçişleri) |
| `app/modules/module_3/implementations.py` | `DeliveryTrip`, `PassengerTrip`, `ServiceTrip`, `TripService`, `run_integrated_trip_step` |
| `app/modules/module_3/repository.py` | `TripRepository`: seferlerin bellekte saklanması ve filtrelenmesi |
| `app/modules/module_3/demo.py` | Modül 3'ün bağımsız demo senaryosu |
| `tests/test_module_3.py` | Modül 3 birim ve entegrasyon testleri |

### Sefer türleri ve batarya tüketimi

| Tür | Sınıf | Tüketim (kWh) |
| --- | --- | --- |
| Teslimat | `DeliveryTrip` | mesafe x 0.25 + teslimat sayısı x 0.15 |
| Yolcu | `PassengerTrip` | mesafe x 0.18 x (1 + yolcu sayısı x 0.01) |
| Hizmet | `ServiceTrip` | mesafe x 0.22 + 1.5 |

Üç sınıf da `TripBase` sınıfındaki `calculate_battery_consumption` ve `get_trip_summary` soyut metotlarını kendi biçiminde yazar (çok biçimlilik).

### Sefer durumları

`planned` seferi `active` veya `cancelled` yapar, `active` seferi `completed` veya `cancelled` yapar. `completed` ve `cancelled` son durumlardır; iptal edilen veya biten sefer yeniden başlatılamaz.

### Modül 1 ile bağlantı

`main.py` 3. adımda `run_integrated_trip_step(vehicle_service)` fonksiyonunu çağırır. `TripService`, Modül 1'in `VehicleService` nesnesini dışarıdan alır ve her sefer için şu metotları kullanır:

- `get_vehicle`: aracın batarya kapasitesini alır
- `check_trip_readiness`: aracın sefere uygun olup olmadığını denetler
- `assign_vehicle_to_trip`: uygun aracı sefere atar
- `complete_trip_for_vehicle`: sefer bitince aracın bataryasını düşürür
- `change_vehicle_status`: başlamış sefer iptal edilirse aracı tekrar müsait yapar

### Çalıştırma

Gereksinim: Python 3.8 veya üzeri (3.12 ile denendi), harici kütüphane gerekmez.

```
py main.py
py -m app.modules.module_3.demo
py -m unittest discover -s tests -v
```

### Katkı

Gürkan Yılmaz: Modül 3 (sefer yönetimi), `main.py` 3. adımın `run_integrated_trip_step` kısmı ve `tests/test_module_3.py`. Modül 3 dosyaları ve testleri toplam 1656 kod satırıdır (boş satır, yorum ve docstring hariç).