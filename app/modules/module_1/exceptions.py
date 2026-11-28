# Base exception for all vehicle management errors.
class VehicleError(Exception):
    # Initialize vehicle error with message and optional error code.
    def __init__(self, message: str, error_code: str = "VEHICLE_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code

    # Return structured dictionary representation of the error.
    def to_dict(self) -> dict:
        return {"error_code": self.error_code, "message": self.message}


# Raised when battery level or capacity violates valid bounds.
class InvalidBatteryLevelError(VehicleError):
    # Initialize battery error with invalid value context.
    def __init__(self, message: str, battery_value: object = None) -> None:
        super().__init__(message, error_code="INVALID_BATTERY_LEVEL")
        self.battery_value = battery_value


# Raised when an unsupported vehicle status is assigned.
class InvalidVehicleStatusError(VehicleError):
    # Initialize status error with the rejected status value.
    def __init__(self, message: str, status_value: object = None) -> None:
        super().__init__(message, error_code="INVALID_VEHICLE_STATUS")
        self.status_value = status_value


# Raised when a status transition is not permitted by fleet rules.
class VehicleStatusTransitionError(VehicleError):
    # Initialize transition error with current and target statuses.
    def __init__(self, current_status: str, target_status: str) -> None:
        msg = f"Invalid status transition from '{current_status}' to '{target_status}'."
        super().__init__(msg, error_code="INVALID_STATUS_TRANSITION")
        self.current_status = current_status
        self.target_status = target_status


# Raised when vehicle input fields fail domain validation.
class InvalidVehicleDataError(VehicleError):
    # Initialize data error with field name context.
    def __init__(self, message: str, field_name: str = "") -> None:
        super().__init__(message, error_code="INVALID_VEHICLE_DATA")
        self.field_name = field_name


# Raised when a requested vehicle cannot be found in repository.
class VehicleNotFoundError(VehicleError):
    # Initialize not-found error with lookup identifier.
    def __init__(self, identifier: str) -> None:
        msg = f"Vehicle not found for identifier: '{identifier}'."
        super().__init__(msg, error_code="VEHICLE_NOT_FOUND")
        self.identifier = identifier


# Raised when attempting to register an already existing vehicle ID.
class DuplicateVehicleError(VehicleError):
    # Initialize duplicate ID error with conflicting vehicle ID.
    def __init__(self, vehicle_id: str) -> None:
        msg = f"Vehicle with ID '{vehicle_id}' already exists."
        super().__init__(msg, error_code="DUPLICATE_VEHICLE_ID")
        self.vehicle_id = vehicle_id


# Raised when attempting to register a plate already assigned to another vehicle.
class DuplicatePlateError(VehicleError):
    # Initialize duplicate plate error with conflicting license plate.
    def __init__(self, plate: str) -> None:
        msg = f"Vehicle with plate '{plate}' already exists."
        super().__init__(msg, error_code="DUPLICATE_PLATE")
        self.plate = plate
