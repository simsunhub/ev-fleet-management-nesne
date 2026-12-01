from typing import Dict, List, Optional, Type

from app.modules.module_1.base import VehicleBase
from app.modules.module_1.exceptions import (
    InvalidBatteryLevelError,
    InvalidVehicleDataError,
    VehicleNotFoundError,
)
from app.modules.module_1.repository import VehicleRepository


# Electric passenger car subclass with seat count and drive mode behavior.
class ElectricCar(VehicleBase):
    ALLOWED_DRIVE_MODES: Dict[str, float] = {
        "eco": 0.90,
        "normal": 1.00,
        "sport": 1.25,
    }
    BASE_KWH_PER_KM: float = 0.16

    # Initialize an electric car with passenger car specific attributes.
    def __init__(
        self,
        vehicle_id: str,
        plate: str,
        model: str,
        battery_capacity_kwh: float,
        battery_level: float,
        seat_count: int = 5,
        drive_mode: str = "normal",
        has_autopilot: bool = False,
        status: str = "available",
        odometer_km: float = 0.0,
    ) -> None:
        super().__init__(
            vehicle_id=vehicle_id,
            plate=plate,
            model=model,
            battery_capacity_kwh=battery_capacity_kwh,
            battery_level=battery_level,
            status=status,
            odometer_km=odometer_km,
        )
        self._seat_count: int = 5
        self._drive_mode: str = "normal"
        self._has_autopilot: bool = False
        self.seat_count = seat_count
        self.drive_mode = drive_mode
        self.has_autopilot = has_autopilot

    # Return number of passenger seats in the car.
    @property
    def seat_count(self) -> int:
        return self._seat_count

    # Validate seat count is an integer between 2 and 7.
    @seat_count.setter
    def seat_count(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or not (2 <= value <= 7):
            raise InvalidVehicleDataError("ElectricCar seat_count must be an integer between 2 and 7.", "seat_count")
        self._seat_count = value
        self._touch_timestamp()

    # Return active driving mode (eco, normal, sport).
    @property
    def drive_mode(self) -> str:
        return self._drive_mode

    # Validate and set driving mode.
    @drive_mode.setter
    def drive_mode(self, value: str) -> None:
        if not isinstance(value, str) or value.strip().lower() not in self.ALLOWED_DRIVE_MODES:
            raise InvalidVehicleDataError(f"Unsupported drive mode: '{value}'.", "drive_mode")
        self._drive_mode = value.strip().lower()
        self._touch_timestamp()

    # Return whether autopilot assistance is enabled on this car.
    @property
    def has_autopilot(self) -> bool:
        return self._has_autopilot

    # Validate boolean flag for autopilot capability.
    @has_autopilot.setter
    def has_autopilot(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise InvalidVehicleDataError("has_autopilot must be a boolean.", "has_autopilot")
        self._has_autopilot = value
        self._touch_timestamp()

    # Estimate remaining driving range accounting for drive mode efficiency.
    def calculate_estimated_range_km(self) -> float:
        remaining_kwh = self.get_remaining_energy_kwh()
        mode_multiplier = self.get_drive_mode_multiplier(self._drive_mode)
        effective_kwh_per_km = self.BASE_KWH_PER_KM * mode_multiplier
        return round(remaining_kwh / effective_kwh_per_km, 2)

    # Calculate expected battery percentage consumed for a car trip.
    def calculate_energy_consumption(self, distance_km: float, load_factor: float = 1.0) -> float:
        if isinstance(distance_km, bool) or not isinstance(distance_km, (int, float)) or distance_km < 0:
            raise InvalidVehicleDataError("Distance must be a non-negative number.", "distance_km")
        if isinstance(load_factor, bool) or not isinstance(load_factor, (int, float)) or load_factor <= 0:
            raise InvalidVehicleDataError("Load factor must be a positive number.", "load_factor")
        mode_multiplier = self.get_drive_mode_multiplier(self._drive_mode)
        autopilot_factor = 0.96 if self._has_autopilot else 1.0
        used_kwh = float(distance_km) * self.BASE_KWH_PER_KM * mode_multiplier * autopilot_factor * float(load_factor)
        percent_used = (used_kwh / self._battery_capacity_kwh) * 100.0
        return round(min(100.0, percent_used), 2)

    # Return canonical type identifier for electric cars.
    def get_vehicle_type(self) -> str:
        return "electric_car"

    # Return operational summary dictionary with car-specific fields.
    def get_operational_summary(self) -> dict:
        return {
            "vehicle_id": self._vehicle_id,
            "plate": self._plate,
            "type": self.get_vehicle_type(),
            "model": self._model,
            "status": self._status,
            "battery_level": self._battery_level,
            "estimated_range_km": self.calculate_estimated_range_km(),
            "seat_count": self._seat_count,
            "drive_mode": self._drive_mode,
            "has_autopilot": self._has_autopilot,
        }

    # Serialize electric car state to dictionary.
    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "seat_count": self._seat_count,
                "drive_mode": self._drive_mode,
                "has_autopilot": self._has_autopilot,
            }
        )
        return data

    # Construct an ElectricCar instance from a dictionary payload.
    @classmethod
    def from_dict(cls, data: dict) -> "ElectricCar":
        return cls(
            vehicle_id=data["vehicle_id"],
            plate=data["plate"],
            model=data["model"],
            battery_capacity_kwh=data["battery_capacity_kwh"],
            battery_level=data["battery_level"],
            seat_count=data.get("seat_count", 5),
            drive_mode=data.get("drive_mode", "normal"),
            has_autopilot=data.get("has_autopilot", False),
            status=data.get("status", "available"),
            odometer_km=data.get("odometer_km", 0.0),
        )

    # Return consumption multiplier associated with a drive mode.
    @staticmethod
    def get_drive_mode_multiplier(drive_mode: str) -> float:
        normalized = drive_mode.strip().lower()
        if normalized not in ElectricCar.ALLOWED_DRIVE_MODES:
            raise InvalidVehicleDataError(f"Unsupported drive mode: '{drive_mode}'.", "drive_mode")
        return ElectricCar.ALLOWED_DRIVE_MODES[normalized]


# Electric cargo van subclass tracking load weight and refrigeration penalty.
class ElectricVan(VehicleBase):
    BASE_KWH_PER_KM: float = 0.28
    REFRIGERATION_MULTIPLIER: float = 1.15

    # Initialize an electric cargo van with load capacity attributes.
    def __init__(
        self,
        vehicle_id: str,
        plate: str,
        model: str,
        battery_capacity_kwh: float,
        battery_level: float,
        cargo_capacity_kg: float = 1200.0,
        current_load_kg: float = 0.0,
        is_refrigerated: bool = False,
        status: str = "available",
        odometer_km: float = 0.0,
    ) -> None:
        super().__init__(
            vehicle_id=vehicle_id,
            plate=plate,
            model=model,
            battery_capacity_kwh=battery_capacity_kwh,
            battery_level=battery_level,
            status=status,
            odometer_km=odometer_km,
        )
        self._cargo_capacity_kg: float = 1200.0
        self._current_load_kg: float = 0.0
        self._is_refrigerated: bool = False
        self.cargo_capacity_kg = cargo_capacity_kg
        self.current_load_kg = current_load_kg
        self.is_refrigerated = is_refrigerated

    # Return maximum cargo capacity in kilograms.
    @property
    def cargo_capacity_kg(self) -> float:
        return self._cargo_capacity_kg

    # Validate positive cargo capacity in kilograms.
    @cargo_capacity_kg.setter
    def cargo_capacity_kg(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0 or value > 10000:
            raise InvalidVehicleDataError("cargo_capacity_kg must be between 0 and 10000 kg.", "cargo_capacity_kg")
        if hasattr(self, "_current_load_kg") and self._current_load_kg > float(value):
            raise InvalidVehicleDataError("cargo_capacity_kg cannot be smaller than current_load_kg.", "cargo_capacity_kg")
        self._cargo_capacity_kg = round(float(value), 2)
        self._touch_timestamp()

    # Return current cargo load in kilograms.
    @property
    def current_load_kg(self) -> float:
        return self._current_load_kg

    # Validate current load stays within 0 and cargo capacity.
    @current_load_kg.setter
    def current_load_kg(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise InvalidVehicleDataError("current_load_kg must be a non-negative number.", "current_load_kg")
        if float(value) > self._cargo_capacity_kg:
            raise InvalidVehicleDataError("current_load_kg exceeds cargo_capacity_kg.", "current_load_kg")
        self._current_load_kg = round(float(value), 2)
        self._touch_timestamp()

    # Return whether van uses an active refrigeration unit.
    @property
    def is_refrigerated(self) -> bool:
        return self._is_refrigerated

    # Validate boolean flag for refrigeration unit.
    @is_refrigerated.setter
    def is_refrigerated(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise InvalidVehicleDataError("is_refrigerated must be a boolean.", "is_refrigerated")
        self._is_refrigerated = value
        self._touch_timestamp()

    # Add cargo weight in kilograms if capacity allows.
    def load_cargo(self, weight_kg: float) -> float:
        if isinstance(weight_kg, bool) or not isinstance(weight_kg, (int, float)) or weight_kg <= 0:
            raise InvalidVehicleDataError("Cargo weight to load must be positive.", "weight_kg")
        self.current_load_kg = self._current_load_kg + float(weight_kg)
        return self._current_load_kg

    # Remove cargo weight in kilograms down to zero.
    def unload_cargo(self, weight_kg: float) -> float:
        if isinstance(weight_kg, bool) or not isinstance(weight_kg, (int, float)) or weight_kg <= 0:
            raise InvalidVehicleDataError("Cargo weight to unload must be positive.", "weight_kg")
        if float(weight_kg) > self._current_load_kg:
            raise InvalidVehicleDataError("Cannot unload more cargo than currently loaded.", "weight_kg")
        self.current_load_kg = self._current_load_kg - float(weight_kg)
        return self._current_load_kg

    # Return current cargo load ratio between 0.0 and 1.0.
    def get_load_ratio(self) -> float:
        return round(self._current_load_kg / self._cargo_capacity_kg, 4)

    # Estimate remaining driving range factoring in cargo load and refrigeration.
    def calculate_estimated_range_km(self) -> float:
        remaining_kwh = self.get_remaining_energy_kwh()
        load_penalty = 1.0 + (0.30 * self.get_load_ratio())
        cooling_penalty = self.REFRIGERATION_MULTIPLIER if self._is_refrigerated else 1.0
        effective_kwh_per_km = self.BASE_KWH_PER_KM * load_penalty * cooling_penalty
        return round(remaining_kwh / effective_kwh_per_km, 2)

    # Calculate expected battery percentage consumed for a cargo van route.
    def calculate_energy_consumption(self, distance_km: float, load_factor: float = 1.0) -> float:
        if isinstance(distance_km, bool) or not isinstance(distance_km, (int, float)) or distance_km < 0:
            raise InvalidVehicleDataError("Distance must be a non-negative number.", "distance_km")
        if isinstance(load_factor, bool) or not isinstance(load_factor, (int, float)) or load_factor <= 0:
            raise InvalidVehicleDataError("Load factor must be a positive number.", "load_factor")
        load_penalty = 1.0 + (0.30 * self.get_load_ratio())
        cooling_penalty = self.REFRIGERATION_MULTIPLIER if self._is_refrigerated else 1.0
        used_kwh = float(distance_km) * self.BASE_KWH_PER_KM * load_penalty * cooling_penalty * float(load_factor)
        percent_used = (used_kwh / self._battery_capacity_kwh) * 100.0
        return round(min(100.0, percent_used), 2)

    # Return canonical type identifier for electric vans.
    def get_vehicle_type(self) -> str:
        return "electric_van"

    # Return operational summary dictionary with van-specific cargo metrics.
    def get_operational_summary(self) -> dict:
        return {
            "vehicle_id": self._vehicle_id,
            "plate": self._plate,
            "type": self.get_vehicle_type(),
            "model": self._model,
            "status": self._status,
            "battery_level": self._battery_level,
            "estimated_range_km": self.calculate_estimated_range_km(),
            "cargo_capacity_kg": self._cargo_capacity_kg,
            "current_load_kg": self._current_load_kg,
            "load_ratio": self.get_load_ratio(),
            "is_refrigerated": self._is_refrigerated,
        }

    # Serialize electric van state to dictionary.
    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "cargo_capacity_kg": self._cargo_capacity_kg,
                "current_load_kg": self._current_load_kg,
                "is_refrigerated": self._is_refrigerated,
            }
        )
        return data

    # Construct an ElectricVan instance from a dictionary payload.
    @classmethod
    def from_dict(cls, data: dict) -> "ElectricVan":
        return cls(
            vehicle_id=data["vehicle_id"],
            plate=data["plate"],
            model=data["model"],
            battery_capacity_kwh=data["battery_capacity_kwh"],
            battery_level=data["battery_level"],
            cargo_capacity_kg=data.get("cargo_capacity_kg", 1200.0),
            current_load_kg=data.get("current_load_kg", 0.0),
            is_refrigerated=data.get("is_refrigerated", False),
            status=data.get("status", "available"),
            odometer_km=data.get("odometer_km", 0.0),
        )


# Electric shuttle minibus subclass tracking passenger capacity and occupancy.
class ElectricMinibus(VehicleBase):
    BASE_KWH_PER_KM: float = 0.35

    # Initialize an electric minibus with passenger capacity attributes.
    def __init__(
        self,
        vehicle_id: str,
        plate: str,
        model: str,
        battery_capacity_kwh: float,
        battery_level: float,
        passenger_capacity: int = 16,
        current_passengers: int = 0,
        has_accessibility_ramp: bool = True,
        status: str = "available",
        odometer_km: float = 0.0,
    ) -> None:
        super().__init__(
            vehicle_id=vehicle_id,
            plate=plate,
            model=model,
            battery_capacity_kwh=battery_capacity_kwh,
            battery_level=battery_level,
            status=status,
            odometer_km=odometer_km,
        )
        self._passenger_capacity: int = 16
        self._current_passengers: int = 0
        self._has_accessibility_ramp: bool = True
        self.passenger_capacity = passenger_capacity
        self.current_passengers = current_passengers
        self.has_accessibility_ramp = has_accessibility_ramp

    # Return maximum passenger capacity of the minibus.
    @property
    def passenger_capacity(self) -> int:
        return self._passenger_capacity

    # Validate passenger capacity is an integer between 8 and 35.
    @passenger_capacity.setter
    def passenger_capacity(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or not (8 <= value <= 35):
            raise InvalidVehicleDataError("passenger_capacity must be an integer between 8 and 35.", "passenger_capacity")
        if hasattr(self, "_current_passengers") and self._current_passengers > value:
            raise InvalidVehicleDataError("passenger_capacity cannot be less than current_passengers.", "passenger_capacity")
        self._passenger_capacity = value
        self._touch_timestamp()

    # Return number of passengers currently onboard.
    @property
    def current_passengers(self) -> int:
        return self._current_passengers

    # Validate onboard passenger count stays within 0 and capacity.
    @current_passengers.setter
    def current_passengers(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise InvalidVehicleDataError("current_passengers must be a non-negative integer.", "current_passengers")
        if value > self._passenger_capacity:
            raise InvalidVehicleDataError("current_passengers exceeds passenger_capacity.", "current_passengers")
        self._current_passengers = value
        self._touch_timestamp()

    # Return whether minibus is equipped with an accessibility ramp.
    @property
    def has_accessibility_ramp(self) -> bool:
        return self._has_accessibility_ramp

    # Validate boolean flag for accessibility ramp.
    @has_accessibility_ramp.setter
    def has_accessibility_ramp(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise InvalidVehicleDataError("has_accessibility_ramp must be a boolean.", "has_accessibility_ramp")
        self._has_accessibility_ramp = value
        self._touch_timestamp()

    # Board passengers onto the minibus without exceeding capacity.
    def board_passengers(self, count: int) -> int:
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise InvalidVehicleDataError("Boarding passenger count must be a positive integer.", "count")
        self.current_passengers = self._current_passengers + count
        return self._current_passengers

    # Alight passengers from the minibus without dropping below zero.
    def alight_passengers(self, count: int) -> int:
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise InvalidVehicleDataError("Alighting passenger count must be a positive integer.", "count")
        if count > self._current_passengers:
            raise InvalidVehicleDataError("Cannot alight more passengers than currently onboard.", "count")
        self.current_passengers = self._current_passengers - count
        return self._current_passengers

    # Return current passenger occupancy rate between 0.0 and 1.0.
    def get_occupancy_rate(self) -> float:
        return round(self._current_passengers / self._passenger_capacity, 4)

    # Estimate remaining driving range accounting for passenger occupancy.
    def calculate_estimated_range_km(self) -> float:
        remaining_kwh = self.get_remaining_energy_kwh()
        occupancy_penalty = 1.0 + (0.25 * self.get_occupancy_rate())
        effective_kwh_per_km = self.BASE_KWH_PER_KM * occupancy_penalty
        return round(remaining_kwh / effective_kwh_per_km, 2)

    # Calculate expected battery percentage consumed for a minibus trip.
    def calculate_energy_consumption(self, distance_km: float, load_factor: float = 1.0) -> float:
        if isinstance(distance_km, bool) or not isinstance(distance_km, (int, float)) or distance_km < 0:
            raise InvalidVehicleDataError("Distance must be a non-negative number.", "distance_km")
        if isinstance(load_factor, bool) or not isinstance(load_factor, (int, float)) or load_factor <= 0:
            raise InvalidVehicleDataError("Load factor must be a positive number.", "load_factor")
        occupancy_penalty = 1.0 + (0.25 * self.get_occupancy_rate())
        used_kwh = float(distance_km) * self.BASE_KWH_PER_KM * occupancy_penalty * float(load_factor)
        percent_used = (used_kwh / self._battery_capacity_kwh) * 100.0
        return round(min(100.0, percent_used), 2)

    # Return canonical type identifier for electric minibuses.
    def get_vehicle_type(self) -> str:
        return "electric_minibus"

    # Return operational summary dictionary with minibus passenger metrics.
    def get_operational_summary(self) -> dict:
        return {
            "vehicle_id": self._vehicle_id,
            "plate": self._plate,
            "type": self.get_vehicle_type(),
            "model": self._model,
            "status": self._status,
            "battery_level": self._battery_level,
            "estimated_range_km": self.calculate_estimated_range_km(),
            "passenger_capacity": self._passenger_capacity,
            "current_passengers": self._current_passengers,
            "occupancy_rate": self.get_occupancy_rate(),
            "has_accessibility_ramp": self._has_accessibility_ramp,
        }

    # Serialize electric minibus state to dictionary.
    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(
            {
                "passenger_capacity": self._passenger_capacity,
                "current_passengers": self._current_passengers,
                "has_accessibility_ramp": self._has_accessibility_ramp,
            }
        )
        return data

    # Construct an ElectricMinibus instance from a dictionary payload.
    @classmethod
    def from_dict(cls, data: dict) -> "ElectricMinibus":
        return cls(
            vehicle_id=data["vehicle_id"],
            plate=data["plate"],
            model=data["model"],
            battery_capacity_kwh=data["battery_capacity_kwh"],
            battery_level=data["battery_level"],
            passenger_capacity=data.get("passenger_capacity", 16),
            current_passengers=data.get("current_passengers", 0),
            has_accessibility_ramp=data.get("has_accessibility_ramp", True),
            status=data.get("status", "available"),
            odometer_km=data.get("odometer_km", 0.0),
        )


# Service class coordinating fleet vehicle business rules, queries, and polymorphism.
class VehicleService:
    VEHICLE_REGISTRY: Dict[str, Type[VehicleBase]] = {
        "electric_car": ElectricCar,
        "electric_van": ElectricVan,
        "electric_minibus": ElectricMinibus,
    }
    DEFAULT_LOW_BATTERY_THRESHOLD: float = 20.0

    # Initialize vehicle service with a repository instance.
    def __init__(self, repository: Optional[VehicleRepository] = None) -> None:
        self._repository = repository if repository is not None else VehicleRepository()

    # Return underlying repository instance.
    @property
    def repository(self) -> VehicleRepository:
        return self._repository

    # Register a new vehicle instance into the fleet repository.
    def add_vehicle(self, vehicle: VehicleBase) -> VehicleBase:
        return self._repository.add(vehicle)

    # Create and register a vehicle dynamically from a dictionary payload.
    def register_vehicle_from_dict(self, data: dict) -> VehicleBase:
        vehicle = self.deserialize_vehicle(data)
        return self._repository.add(vehicle)

    # Remove a vehicle from the fleet by ID.
    def remove_vehicle(self, vehicle_id: str) -> VehicleBase:
        return self._repository.delete(vehicle_id)

    # Retrieve a vehicle by its unique ID.
    def get_vehicle(self, vehicle_id: str) -> VehicleBase:
        return self._repository.get_by_id(vehicle_id)

    # Update editable vehicle properties and persist changes in repository.
    def update_vehicle(
        self,
        vehicle_id: str,
        plate: Optional[str] = None,
        model: Optional[str] = None,
        battery_capacity_kwh: Optional[float] = None,
        battery_level: Optional[float] = None,
        odometer_km: Optional[float] = None,
    ) -> VehicleBase:
        vehicle = self._repository.get_by_id(vehicle_id)
        original_plate = vehicle.plate
        try:
            if plate is not None:
                vehicle.plate = plate
            if model is not None:
                vehicle.model = model
            if battery_capacity_kwh is not None:
                vehicle.battery_capacity_kwh = battery_capacity_kwh
            if battery_level is not None:
                vehicle.battery_level = battery_level
            if odometer_km is not None:
                vehicle.odometer_km = odometer_km
            return self._repository.update(vehicle)
        except Exception:
            if vehicle.plate != original_plate:
                vehicle.plate = original_plate
            raise

    # Change a vehicle's operational status following allowed transitions.
    def change_vehicle_status(self, vehicle_id: str, target_status: str) -> VehicleBase:
        vehicle = self._repository.get_by_id(vehicle_id)
        vehicle.transition_status(target_status)
        return self._repository.update(vehicle)

    # Search for a vehicle using its license plate and raise if missing.
    def find_by_plate(self, plate: str) -> VehicleBase:
        vehicle = self._repository.get_by_plate(plate)
        if vehicle is None:
            raise VehicleNotFoundError(plate)
        return vehicle

    # List all vehicles registered in the fleet.
    def list_all_vehicles(self) -> List[VehicleBase]:
        return self._repository.list_all()

    # List vehicles filtered by status, vehicle type, or both.
    def list_by_status_and_type(
        self,
        status: Optional[str] = None,
        vehicle_type: Optional[str] = None,
    ) -> List[VehicleBase]:
        return self._repository.filter_by_status_and_type(status=status, vehicle_type=vehicle_type)

    # List vehicles whose battery level is strictly below the threshold.
    def list_low_battery_vehicles(self, threshold: Optional[float] = None) -> List[VehicleBase]:
        effective_threshold = self.DEFAULT_LOW_BATTERY_THRESHOLD if threshold is None else threshold
        return self._repository.filter_by_battery_below(effective_threshold)

    # Check if a vehicle is available and has enough battery for a trip (Module 3 integration).
    def check_trip_readiness(self, vehicle_id: str, required_battery: float = 20.0) -> dict:
        vehicle = self._repository.get_by_id(vehicle_id)
        if not VehicleBase.validate_battery_range(required_battery):
            raise InvalidBatteryLevelError("Required battery must be between 0 and 100.", required_battery)
        is_ready = vehicle.is_ready_for_trip(required_battery)
        reason = "ready"
        if vehicle.status != "available":
            reason = f"vehicle_status_is_{vehicle.status}"
        elif vehicle.battery_level < float(required_battery):
            reason = "insufficient_battery"
        return {
            "vehicle_id": vehicle.vehicle_id,
            "plate": vehicle.plate,
            "status": vehicle.status,
            "battery_level": vehicle.battery_level,
            "required_battery": float(required_battery),
            "is_ready": is_ready,
            "reason": reason,
        }

    # Mark an available vehicle as on_trip after verifying readiness (Module 3 integration).
    def assign_vehicle_to_trip(self, vehicle_id: str, min_battery: float = 20.0) -> VehicleBase:
        readiness = self.check_trip_readiness(vehicle_id, min_battery)
        if not readiness["is_ready"]:
            raise InvalidVehicleDataError(
                f"Vehicle '{vehicle_id}' is not ready for trip: {readiness['reason']}.",
                "status",
            )
        return self.change_vehicle_status(vehicle_id, "on_trip")

    # Apply trip battery consumption and return vehicle to available status (Module 3 integration).
    def complete_trip_for_vehicle(
        self,
        vehicle_id: str,
        distance_km: float,
        consumed_battery_percent: Optional[float] = None,
    ) -> dict:
        vehicle = self._repository.get_by_id(vehicle_id)
        if vehicle.status != "on_trip":
            raise InvalidVehicleDataError(f"Vehicle '{vehicle_id}' is not currently on a trip.", "status")
        battery_used = (
            vehicle.calculate_energy_consumption(distance_km)
            if consumed_battery_percent is None
            else float(consumed_battery_percent)
        )
        remaining_battery = vehicle.consume_battery(battery_used, distance_km=distance_km)
        vehicle.transition_status("available")
        self._repository.update(vehicle)
        return {
            "vehicle_id": vehicle.vehicle_id,
            "distance_km": float(distance_km),
            "battery_consumed": round(battery_used, 2),
            "remaining_battery": remaining_battery,
            "needs_charging": vehicle.needs_charging(self.DEFAULT_LOW_BATTERY_THRESHOLD),
            "status": vehicle.status,
        }

    # Recharge a vehicle battery and optionally return it to available status.
    def recharge_vehicle(self, vehicle_id: str, amount_percent: float, set_available: bool = True) -> VehicleBase:
        vehicle = self._repository.get_by_id(vehicle_id)
        if vehicle.status == "available":
            vehicle.transition_status("charging")
        vehicle.recharge_battery(amount_percent)
        if set_available and vehicle.status == "charging":
            vehicle.transition_status("available")
        return self._repository.update(vehicle)

    # Polymorphism example 1: sum estimated ranges across mixed VehicleBase subclasses.
    def calculate_fleet_total_range(self, vehicles: Optional[List[VehicleBase]] = None) -> float:
        target_vehicles = self._repository.list_all() if vehicles is None else vehicles
        total_range = 0.0
        for vehicle in target_vehicles:
            total_range += vehicle.calculate_estimated_range_km()
        return round(total_range, 2)

    # Polymorphism example 2: simulate battery consumption for a route across mixed subclasses.
    def simulate_fleet_trip_consumption(
        self,
        distance_km: float,
        vehicles: Optional[List[VehicleBase]] = None,
        load_factor: float = 1.0,
    ) -> Dict[str, float]:
        target_vehicles = self._repository.list_all() if vehicles is None else vehicles
        results: Dict[str, float] = {}
        for vehicle in target_vehicles:
            results[vehicle.vehicle_id] = vehicle.calculate_energy_consumption(distance_km, load_factor)
        return results

    # Polymorphism example 3: build operational summary report from subclass implementations.
    def generate_fleet_summary_report(self, vehicles: Optional[List[VehicleBase]] = None) -> List[dict]:
        target_vehicles = self._repository.list_all() if vehicles is None else vehicles
        return [vehicle.get_operational_summary() for vehicle in target_vehicles]

    # Save current fleet repository state to JSON storage.
    def save_fleet(self, file_path: Optional[str] = None) -> str:
        saved_path = self._repository.save_to_file(file_path)
        return str(saved_path)

    # Load fleet records from JSON storage into repository.
    def load_fleet(self, file_path: Optional[str] = None) -> int:
        return self._repository.load_from_file(self.deserialize_vehicle, file_path)

    # Deserialize a dictionary record into the matching VehicleBase subclass.
    @classmethod
    def deserialize_vehicle(cls, data: dict) -> VehicleBase:
        if not isinstance(data, dict) or "vehicle_type" not in data:
            raise InvalidVehicleDataError("Vehicle record must include 'vehicle_type'.", "vehicle_type")
        vehicle_type = str(data["vehicle_type"]).strip().lower()
        vehicle_cls = cls.VEHICLE_REGISTRY.get(vehicle_type)
        if vehicle_cls is None:
            raise InvalidVehicleDataError(f"Unsupported vehicle_type: '{vehicle_type}'.", "vehicle_type")
        return vehicle_cls.from_dict(data)

    # Build a VehicleService preconfigured with a JSON file repository.
    @classmethod
    def with_json_storage(cls, storage_path: str) -> "VehicleService":
        repo = VehicleRepository(storage_path=storage_path)
        return cls(repository=repo)

    # Format a single vehicle operational summary into a readable report line.
    @staticmethod
    def format_summary_line(summary: dict) -> str:
        return (
            f"[{summary['vehicle_id']}] {summary['plate']} | {summary['type']} | "
            f"{summary['model']} | Battery: {summary['battery_level']}% | "
            f"Range: {summary['estimated_range_km']} km | Status: {summary['status']}"
        )

    # Compute overall fleet readiness percentage from a list of vehicles.
    @staticmethod
    def calculate_readiness_percentage(vehicles: List[VehicleBase], min_battery: float = 20.0) -> float:
        if not vehicles:
            return 0.0
        ready_count = sum(1 for vehicle in vehicles if vehicle.is_ready_for_trip(min_battery))
        return round((ready_count / len(vehicles)) * 100.0, 2)
