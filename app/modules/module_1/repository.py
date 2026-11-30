import json
from pathlib import Path
from typing import Callable, Dict, List, Optional

from app.modules.module_1.base import VehicleBase
from app.modules.module_1.exceptions import (
    DuplicatePlateError,
    DuplicateVehicleError,
    InvalidBatteryLevelError,
    InvalidVehicleDataError,
    InvalidVehicleStatusError,
    VehicleNotFoundError,
)


# Repository managing persistence, indexing, and filtering for fleet vehicles.
class VehicleRepository:
    # Initialize in-memory vehicle storage with optional JSON backing path.
    def __init__(self, storage_path: Optional[str] = None) -> None:
        self._vehicles: Dict[str, VehicleBase] = {}
        self._plate_index: Dict[str, str] = {}
        self._storage_path: Optional[Path] = None
        if storage_path is not None:
            self.validate_storage_path(storage_path)
            self._storage_path = Path(storage_path)

    # Return configured JSON storage path if present.
    @property
    def storage_path(self) -> Optional[Path]:
        return self._storage_path

    # Add a new vehicle while enforcing unique ID and unique plate constraints.
    def add(self, vehicle: VehicleBase) -> VehicleBase:
        if not isinstance(vehicle, VehicleBase):
            raise InvalidVehicleDataError("Only VehicleBase instances can be stored.", "vehicle")
        if vehicle.vehicle_id in self._vehicles:
            raise DuplicateVehicleError(vehicle.vehicle_id)
        if vehicle.plate in self._plate_index:
            raise DuplicatePlateError(vehicle.plate)
        self._vehicles[vehicle.vehicle_id] = vehicle
        self._plate_index[vehicle.plate] = vehicle.vehicle_id
        return vehicle

    # Remove a vehicle by ID and return the removed instance.
    def delete(self, vehicle_id: str) -> VehicleBase:
        vehicle = self.get_by_id(vehicle_id)
        del self._vehicles[vehicle_id]
        self._plate_index.pop(vehicle.plate, None)
        return vehicle

    # Update an existing vehicle and synchronize the license plate index.
    def update(self, vehicle: VehicleBase) -> VehicleBase:
        if not isinstance(vehicle, VehicleBase):
            raise InvalidVehicleDataError("Only VehicleBase instances can be updated.", "vehicle")
        if vehicle.vehicle_id not in self._vehicles:
            raise VehicleNotFoundError(vehicle.vehicle_id)
        existing_plate_owner = self._plate_index.get(vehicle.plate)
        if existing_plate_owner is not None and existing_plate_owner != vehicle.vehicle_id:
            raise DuplicatePlateError(vehicle.plate)
        for plate_key, mapped_id in list(self._plate_index.items()):
            if mapped_id == vehicle.vehicle_id and plate_key != vehicle.plate:
                del self._plate_index[plate_key]
        self._vehicles[vehicle.vehicle_id] = vehicle
        self._plate_index[vehicle.plate] = vehicle.vehicle_id
        return vehicle

    # Retrieve a vehicle by its unique ID or raise VehicleNotFoundError.
    def get_by_id(self, vehicle_id: str) -> VehicleBase:
        if not isinstance(vehicle_id, str) or not vehicle_id.strip():
            raise InvalidVehicleDataError("Vehicle ID must be a non-empty string.", "vehicle_id")
        vehicle = self._vehicles.get(vehicle_id.strip())
        if vehicle is None:
            raise VehicleNotFoundError(vehicle_id)
        return vehicle

    # Find a vehicle by normalized license plate or return None.
    def get_by_plate(self, plate: str) -> Optional[VehicleBase]:
        if not isinstance(plate, str) or not plate.strip():
            raise InvalidVehicleDataError("Plate must be a non-empty string.", "plate")
        normalized = VehicleBase.normalize_plate(plate)
        vehicle_id = self._plate_index.get(normalized)
        if vehicle_id is None:
            return None
        return self._vehicles.get(vehicle_id)

    # Check whether a vehicle ID is currently stored.
    def exists(self, vehicle_id: str) -> bool:
        return isinstance(vehicle_id, str) and vehicle_id.strip() in self._vehicles

    # Check whether a license plate is already registered.
    def plate_exists(self, plate: str) -> bool:
        if not isinstance(plate, str) or not plate.strip():
            return False
        return VehicleBase.normalize_plate(plate) in self._plate_index

    # Return all vehicles currently stored in insertion order.
    def list_all(self) -> List[VehicleBase]:
        return list(self._vehicles.values())

    # Filter stored vehicles matching a validated operational status.
    def filter_by_status(self, status: str) -> List[VehicleBase]:
        if not isinstance(status, str) or status.strip().lower() not in VehicleBase.ALLOWED_STATUSES:
            raise InvalidVehicleStatusError(f"Unsupported filter status: '{status}'.", status)
        normalized = status.strip().lower()
        return [v for v in self._vehicles.values() if v.status == normalized]

    # Filter stored vehicles matching a canonical vehicle type string.
    def filter_by_type(self, vehicle_type: str) -> List[VehicleBase]:
        if not isinstance(vehicle_type, str) or not vehicle_type.strip():
            raise InvalidVehicleDataError("Vehicle type filter must be a non-empty string.", "vehicle_type")
        normalized = vehicle_type.strip().lower()
        return [v for v in self._vehicles.values() if v.get_vehicle_type() == normalized]

    # Filter vehicles matching optional status and optional vehicle type simultaneously.
    def filter_by_status_and_type(
        self,
        status: Optional[str] = None,
        vehicle_type: Optional[str] = None,
    ) -> List[VehicleBase]:
        results = self.list_all()
        if status is not None:
            if not isinstance(status, str) or status.strip().lower() not in VehicleBase.ALLOWED_STATUSES:
                raise InvalidVehicleStatusError(f"Unsupported filter status: '{status}'.", status)
            normalized_status = status.strip().lower()
            results = [v for v in results if v.status == normalized_status]
        if vehicle_type is not None:
            if not isinstance(vehicle_type, str) or not vehicle_type.strip():
                raise InvalidVehicleDataError("Vehicle type filter must be a non-empty string.", "vehicle_type")
            normalized_type = vehicle_type.strip().lower()
            results = [v for v in results if v.get_vehicle_type() == normalized_type]
        return results

    # Filter vehicles whose battery level is strictly below threshold.
    def filter_by_battery_below(self, threshold: float) -> List[VehicleBase]:
        if not VehicleBase.validate_battery_range(threshold):
            raise InvalidBatteryLevelError("Threshold must be between 0 and 100.", threshold)
        return [v for v in self._vehicles.values() if v.battery_level < float(threshold)]

    # Filter vehicles whose battery level falls within an inclusive range.
    def filter_by_battery_range(self, min_level: float, max_level: float) -> List[VehicleBase]:
        if not VehicleBase.validate_battery_range(min_level) or not VehicleBase.validate_battery_range(max_level):
            raise InvalidBatteryLevelError("Battery range bounds must be between 0 and 100.")
        if float(min_level) > float(max_level):
            raise InvalidBatteryLevelError("Minimum battery bound cannot exceed maximum bound.")
        return [
            v for v in self._vehicles.values()
            if float(min_level) <= v.battery_level <= float(max_level)
        ]

    # Filter available vehicles meeting the minimum battery requirement for trips.
    def filter_available_for_trip(self, min_battery_level: float = 20.0) -> List[VehicleBase]:
        return [v for v in self._vehicles.values() if v.is_ready_for_trip(min_battery_level)]

    # Return total number of vehicles stored in the repository.
    def count(self) -> int:
        return len(self._vehicles)

    # Return dictionary mapping each allowed status to its vehicle count.
    def count_by_status(self) -> Dict[str, int]:
        counts = {status: 0 for status in VehicleBase.ALLOWED_STATUSES}
        for vehicle in self._vehicles.values():
            counts[vehicle.status] = counts.get(vehicle.status, 0) + 1
        return counts

    # Return dictionary mapping each present vehicle type to its count.
    def count_by_type(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for vehicle in self._vehicles.values():
            v_type = vehicle.get_vehicle_type()
            counts[v_type] = counts.get(v_type, 0) + 1
        return counts

    # Remove all vehicles and clear internal indexes.
    def clear(self) -> None:
        self._vehicles.clear()
        self._plate_index.clear()

    # Persist all vehicles as JSON records to disk.
    def save_to_file(self, file_path: Optional[str] = None) -> Path:
        target = Path(file_path) if file_path is not None else self._storage_path
        if target is None:
            raise InvalidVehicleDataError("No storage file path configured for saving.", "file_path")
        self.validate_storage_path(str(target))
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = [vehicle.to_dict() for vehicle in self._vehicles.values()]
        with target.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
        return target

    # Load vehicles from a JSON file using the provided deserializer callback.
    def load_from_file(
        self,
        deserializer: Callable[[dict], VehicleBase],
        file_path: Optional[str] = None,
    ) -> int:
        target = Path(file_path) if file_path is not None else self._storage_path
        if target is None:
            raise InvalidVehicleDataError("No storage file path configured for loading.", "file_path")
        if not target.exists():
            raise InvalidVehicleDataError(f"Storage file does not exist: '{target}'.", "file_path")
        with target.open("r", encoding="utf-8") as handle:
            records = json.load(handle)
        if not isinstance(records, list):
            raise InvalidVehicleDataError("JSON storage payload must be a list of vehicle records.", "file_path")
        self.clear()
        for record in records:
            vehicle = deserializer(record)
            self.add(vehicle)
        return len(self._vehicles)

    # Create a repository preloaded with an existing sequence of vehicles.
    @classmethod
    def from_vehicles(cls, vehicles: List[VehicleBase]) -> "VehicleRepository":
        repo = cls()
        for vehicle in vehicles:
            repo.add(vehicle)
        return repo

    # Validate that a storage path string ends with .json and is non-empty.
    @staticmethod
    def validate_storage_path(path_str: str) -> bool:
        if not isinstance(path_str, str) or not path_str.strip():
            raise InvalidVehicleDataError("Storage path must be a non-empty string.", "storage_path")
        if not path_str.strip().lower().endswith(".json"):
            raise InvalidVehicleDataError("Storage path must have a .json extension.", "storage_path")
        return True
