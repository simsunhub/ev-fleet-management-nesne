# Modül 3'teki tüm hataların ortak üst sınıfı
class TripError(Exception):
    pass


# Geçersiz sefer durumu veya izin verilmeyen durum geçişi hatası
class InvalidTripStatusError(TripError):
    pass


# Geçersiz mesafe değeri hatası
class InvalidDistanceError(TripError):
    pass


# Geçersiz sürücü adı hatası
class InvalidDriverError(TripError):
    pass


# Geçersiz tarih değeri hatası
class InvalidTripDateError(TripError):
    pass


# Geçersiz sefer veya araç numarası hatası
class InvalidIdentifierError(TripError):
    pass


# Geçersiz adet (teslimat veya yolcu sayısı) hatası
class InvalidCountError(TripError):
    pass


# Geçersiz hizmet bölgesi hatası
class InvalidServiceAreaError(TripError):
    pass


# Bilinmeyen sefer türü hatası
class InvalidTripTypeError(TripError):
    pass


# Araç sefere hazır olmadığında (müsait değil veya batarya yetersiz) fırlatılan hata
class VehicleNotReadyError(TripError):
    pass


# İstenen sefer kaydı bulunamadığında fırlatılan hata
class TripNotFoundError(TripError):
    pass


# Aynı numaralı sefer ikinci kez eklenmeye çalışıldığında fırlatılan hata
class DuplicateTripError(TripError):
    pass