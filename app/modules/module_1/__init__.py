# Module 1 package for electric vehicle management.
from app.modules.module_1.base import VehicleBase
from app.modules.module_1.exceptions import (
    DuplicatePlateError,
    DuplicateVehicleError,
    InvalidBatteryLevelError,
    InvalidVehicleDataError,
    InvalidVehicleStatusError,
    VehicleError,
    VehicleNotFoundError,
    VehicleStatusTransitionError,
)
from app.modules.module_1.implementations import (
    ElectricCar,
    ElectricMinibus,
    ElectricVan,
    VehicleService,
)
from app.modules.module_1.repository import VehicleRepository

__all__ = [
    "VehicleBase",
    "VehicleError",
    "InvalidBatteryLevelError",
    "InvalidVehicleStatusError",
    "InvalidVehicleDataError",
    "VehicleNotFoundError",
    "DuplicateVehicleError",
    "DuplicatePlateError",
    "VehicleStatusTransitionError",
    "ElectricCar",
    "ElectricVan",
    "ElectricMinibus",
    "VehicleService",
    "VehicleRepository",
]
