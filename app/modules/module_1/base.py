from abc import ABC, abstractmethod
from datetime import datetime
import re
from typing import Dict, List, Set

from app.modules.module_1.exceptions import (
    InvalidBatteryLevelError,
    InvalidVehicleDataError,
    InvalidVehicleStatusError,
    VehicleStatusTransitionError,
)


# Abstract base class defining shared state and behavior for all fleet electric vehicles.
class VehicleBase(ABC):
    ALLOWED_STATUSES: tuple = ("available", "on_trip", "charging", "maintenance")
    VALID_TRANSITIONS: Dict[str, Set[str]] = {
        "available": {"on_trip", "charging", "maintenance"},
        "on_trip": {"available", "charging", "maintenance"},
        "charging": {"available", "maintenance"},
        "maintenance": {"available", "charging"},
    }
    PLATE_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{1,3}[0-9]{2,4}$")

    # Initialize core vehicle fields with encapsulated validation.
    def __init__(
        self,
        vehicle_id: str,
        plate: str,
        model: str,
        battery_capacity_kwh: float,
        battery_level: float,
        status: str = "available",
        odometer_km: float = 0.0,
    ) -> None:
        self._vehicle_id: str = ""
        self._plate: str = ""
        self._model: str = ""
        self._battery_capacity_kwh: float = 0.0
        self._battery_level: float = 0.0
        self._status: str = "available"
        self._odometer_km: float = 0.0
        self._created_at: str = datetime.now().isoformat(timespec="seconds")
        self._updated_at: str = self._created_at
        self.vehicle_id = vehicle_id
        self.plate = plate
        self.model = model
        self.battery_capacity_kwh = battery_capacity_kwh
        self.battery_level = battery_level
        self.status = status
        self.odometer_km = odometer_km

    # Return unique vehicle identifier.
    @property
    def vehicle_id(self) -> str:
        return self._vehicle_id

    # Validate and set unique vehicle identifier.
    @vehicle_id.setter
    def vehicle_id(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise InvalidVehicleDataError("Vehicle ID must be a non-empty string.", "vehicle_id")
        self._vehicle_id = value.strip()
        self._touch_timestamp()

    # Return normalized license plate.
    @property
    def plate(self) -> str:
        return self._plate

    # Validate format and set normalized license plate.
    @plate.setter
    def plate(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise InvalidVehicleDataError("Plate must be a non-empty string.", "plate")
        normalized = self.normalize_plate(value)
        if not self.validate_plate_format(normalized):
            raise InvalidVehicleDataError(f"Invalid plate format: '{value}'.", "plate")
        self._plate = normalized
        self._touch_timestamp()

    # Return vehicle model name.
    @property
    def model(self) -> str:
        return self._model

    # Validate and set vehicle model name.
    @model.setter
    def model(self, value: str) -> None:
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise InvalidVehicleDataError("Model must be at least 2 characters.", "model")
        self._model = value.strip()
        self._touch_timestamp()

    # Return total battery capacity in kWh.
    @property
    def battery_capacity_kwh(self) -> float:
        return self._battery_capacity_kwh

    # Validate positive battery capacity in kWh.
    @battery_capacity_kwh.setter
    def battery_capacity_kwh(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InvalidBatteryLevelError("Battery capacity must be a number.", value)
        if value <= 0 or value > 1000:
            raise InvalidBatteryLevelError("Battery capacity must be between 0 and 1000 kWh.", value)
        self._battery_capacity_kwh = round(float(value), 2)
        self._touch_timestamp()

    # Return current battery percentage between 0 and 100.
    @property
    def battery_level(self) -> float:
        return self._battery_level

    # Validate battery percentage stays within 0 to 100 inclusive.
    @battery_level.setter
    def battery_level(self, value: float) -> None:
        if not self.validate_battery_range(value):
            raise InvalidBatteryLevelError("Battery level must be a number between 0 and 100.", value)
        self._battery_level = round(float(value), 2)
        self._touch_timestamp()

    # Return current operational status of the vehicle.
    @property
    def status(self) -> str:
        return self._status

    # Validate and assign operational status.
    @status.setter
    def status(self, value: str) -> None:
        if not isinstance(value, str) or value.strip().lower() not in self.ALLOWED_STATUSES:
            raise InvalidVehicleStatusError(f"Unsupported vehicle status: '{value}'.", value)
        self._status = value.strip().lower()
        self._touch_timestamp()

    # Return total recorded odometer distance in kilometers.
    @property
    def odometer_km(self) -> float:
        return self._odometer_km

    # Validate non-negative odometer distance.
    @odometer_km.setter
    def odometer_km(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise InvalidVehicleDataError("Odometer must be a non-negative number.", "odometer_km")
        self._odometer_km = round(float(value), 2)
        self._touch_timestamp()

    # Return vehicle creation timestamp.
    @property
    def created_at(self) -> str:
        return self._created_at

    # Return last modification timestamp.
    @property
    def updated_at(self) -> str:
        return self._updated_at

    # Update modification timestamp to current local ISO time.
    def _touch_timestamp(self) -> None:
        self._updated_at = datetime.now().isoformat(timespec="seconds")

    # Calculate estimated remaining driving range in kilometers for this vehicle.
    @abstractmethod
    def calculate_estimated_range_km(self) -> float:
        raise NotImplementedError

    # Calculate expected battery percentage consumed for a given distance.
    @abstractmethod
    def calculate_energy_consumption(self, distance_km: float, load_factor: float = 1.0) -> float:
        raise NotImplementedError

    # Return canonical vehicle type identifier for subclass.
    @abstractmethod
    def get_vehicle_type(self) -> str:
        raise NotImplementedError

    # Return structured operational summary including subclass-specific metrics.
    @abstractmethod
    def get_operational_summary(self) -> dict:
        raise NotImplementedError

    # Return remaining usable energy in kilowatt-hours.
    def get_remaining_energy_kwh(self) -> float:
        return round(self._battery_capacity_kwh * (self._battery_level / 100.0), 2)

    # Transition vehicle to a new status while enforcing allowed workflow rules.
    def transition_status(self, target_status: str) -> str:
        if not isinstance(target_status, str):
            raise InvalidVehicleStatusError("Target status must be a string.", target_status)
        normalized = target_status.strip().lower()
        if normalized not in self.ALLOWED_STATUSES:
            raise InvalidVehicleStatusError(f"Unsupported status: '{target_status}'.", target_status)
        if normalized == self._status:
            return self._status
        if not self.is_transition_allowed(self._status, normalized):
            raise VehicleStatusTransitionError(self._status, normalized)
        self._status = normalized
        self._touch_timestamp()
        return self._status

    # Deduct battery percentage after travel and optionally advance odometer.
    def consume_battery(self, percent_amount: float, distance_km: float = 0.0) -> float:
        if isinstance(percent_amount, bool) or not isinstance(percent_amount, (int, float)) or percent_amount < 0:
            raise InvalidBatteryLevelError("Consumed battery percent must be non-negative.", percent_amount)
        if isinstance(distance_km, bool) or not isinstance(distance_km, (int, float)) or distance_km < 0:
            raise InvalidVehicleDataError("Distance must be non-negative.", "distance_km")
        new_level = max(0.0, self._battery_level - float(percent_amount))
        self.battery_level = new_level
        if distance_km > 0:
            self.odometer_km = self._odometer_km + float(distance_km)
        return self._battery_level

    # Increase battery percentage up to 100 percent ceiling.
    def recharge_battery(self, percent_amount: float) -> float:
        if isinstance(percent_amount, bool) or not isinstance(percent_amount, (int, float)) or percent_amount <= 0:
            raise InvalidBatteryLevelError("Recharge amount must be positive.", percent_amount)
        self.battery_level = min(100.0, self._battery_level + float(percent_amount))
        return self._battery_level

    # Check whether vehicle is available and has enough battery for a trip.
    def is_ready_for_trip(self, min_battery_level: float = 20.0) -> bool:
        if not self.validate_battery_range(min_battery_level):
            raise InvalidBatteryLevelError("Minimum battery threshold must be between 0 and 100.", min_battery_level)
        return self._status == "available" and self._battery_level >= float(min_battery_level)

    # Check whether vehicle battery is strictly below given alert threshold.
    def needs_charging(self, threshold: float = 20.0) -> bool:
        if not self.validate_battery_range(threshold):
            raise InvalidBatteryLevelError("Charging threshold must be between 0 and 100.", threshold)
        return self._battery_level < float(threshold)

    # Serialize base vehicle fields to a dictionary.
    def to_dict(self) -> dict:
        return {
            "vehicle_type": self.get_vehicle_type(),
            "vehicle_id": self._vehicle_id,
            "plate": self._plate,
            "model": self._model,
            "battery_capacity_kwh": self._battery_capacity_kwh,
            "battery_level": self._battery_level,
            "status": self._status,
            "odometer_km": self._odometer_km,
            "created_at": self._created_at,
            "updated_at": self._updated_at,
        }

    # Return tuple of all valid fleet vehicle statuses.
    @classmethod
    def get_allowed_statuses(cls) -> List[str]:
        return list(cls.ALLOWED_STATUSES)

    # Check whether a transition between two statuses is permitted.
    @classmethod
    def is_transition_allowed(cls, current_status: str, target_status: str) -> bool:
        allowed_targets = cls.VALID_TRANSITIONS.get(current_status, set())
        return target_status in allowed_targets

    # Normalize a license plate string by removing spaces and uppercasing.
    @staticmethod
    def normalize_plate(plate: str) -> str:
        return "".join(plate.split()).upper()

    # Validate license plate matches standard Turkish plate format.
    @staticmethod
    def validate_plate_format(plate: str) -> bool:
        if not isinstance(plate, str):
            return False
        cleaned = VehicleBase.normalize_plate(plate)
        return bool(VehicleBase.PLATE_PATTERN.match(cleaned))

    # Validate battery percentage is a numeric value between 0 and 100.
    @staticmethod
    def validate_battery_range(level: object) -> bool:
        if isinstance(level, bool) or not isinstance(level, (int, float)):
            return False
        return 0.0 <= float(level) <= 100.0

    # Return concise human-readable representation of vehicle.
    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(id='{self._vehicle_id}', plate='{self._plate}', "
            f"model='{self._model}', battery={self._battery_level}%, status='{self._status}')"
        )
