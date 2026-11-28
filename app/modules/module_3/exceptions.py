
# Sefer modülüne ait özel hata sınıflarını tanımlar.

class TripError(Exception):
    """Sefer modülünün temel hata sınıfı."""
    pass


class InvalidTripStatusError(TripError):
    """Geçersiz sefer durumlarında kullanılır."""
    pass


class InvalidTripDataError(TripError):
    """Geçersiz sefer bilgilerinde kullanılır."""
    pass


class TripNotFoundError(TripError):
    """Aranan sefer bulunamadığında kullanılır."""
    pass


class TripAlreadyExistsError(TripError):
    """Aynı ID ile sefer eklenmeye çalışıldığında kullanılır."""
    pass


class TripOperationError(TripError):
    """İzin verilmeyen sefer işlemlerinde kullanılır."""
    pass
