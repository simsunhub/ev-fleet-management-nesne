from pathlib import Path
import tempfile
import unittest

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


# Unit tests for VehicleBase creation, encapsulation, and validation rules.
class TestVehicleCreationAndValidation(unittest.TestCase):
    # Verify abstract base class cannot be instantiated directly.
    def test_cannot_instantiate_abstract_base(self) -> None:
        with self.assertRaises(TypeError):
            VehicleBase("VH-0", "19AB123", "Generic", 50.0, 80.0)

    # Verify creating an ElectricCar sets base and car-specific fields properly.
    def test_create_electric_car_success(self) -> None:
        car = ElectricCar(
            vehicle_id="VH-1",
            plate="19 ab 123",
            model="Togg T10X",
            battery_capacity_kwh=88.5,
            battery_level=75.0,
            seat_count=5,
            drive_mode="eco",
            has_autopilot=True,
        )
        self.assertEqual(car.vehicle_id, "VH-1")
        self.assertEqual(car.plate, "19AB123")
        self.assertEqual(car.model, "Togg T10X")
        self.assertEqual(car.battery_capacity_kwh, 88.5)
        self.assertEqual(car.battery_level, 75.0)
        self.assertEqual(car.status, "available")
        self.assertEqual(car.seat_count, 5)
        self.assertEqual(car.drive_mode, "eco")
        self.assertTrue(car.has_autopilot)
        self.assertEqual(car.get_vehicle_type(), "electric_car")

    # Verify creating an ElectricVan sets cargo capacity and refrigeration fields.
    def test_create_electric_van_success(self) -> None:
        van = ElectricVan(
            vehicle_id="VH-2",
            plate="34 VAN 45",
            model="Ford E-Transit",
            battery_capacity_kwh=68.0,
            battery_level=60.0,
            cargo_capacity_kg=1500.0,
            current_load_kg=450.0,
            is_refrigerated=True,
        )
        self.assertEqual(van.plate, "34VAN45")
        self.assertEqual(van.cargo_capacity_kg, 1500.0)
        self.assertEqual(van.current_load_kg, 450.0)
        self.assertTrue(van.is_refrigerated)
        self.assertAlmostEqual(van.get_load_ratio(), 0.3, places=4)
        self.assertEqual(van.get_vehicle_type(), "electric_van")

    # Verify creating an ElectricMinibus sets passenger capacity and ramp fields.
    def test_create_electric_minibus_success(self) -> None:
        bus = ElectricMinibus(
            vehicle_id="VH-3",
            plate="06 BUS 99",
            model="Karsan e-JEST",
            battery_capacity_kwh=88.0,
            battery_level=90.0,
            passenger_capacity=20,
            current_passengers=5,
            has_accessibility_ramp=True,
        )
        self.assertEqual(bus.plate, "06BUS99")
        self.assertEqual(bus.passenger_capacity, 20)
        self.assertEqual(bus.current_passengers, 5)
        self.assertAlmostEqual(bus.get_occupancy_rate(), 0.25, places=4)
        self.assertEqual(bus.get_vehicle_type(), "electric_minibus")

    # Verify invalid vehicle ID, model, and plate formats are rejected.
    def test_invalid_identity_fields_raise_error(self) -> None:
        with self.assertRaises(InvalidVehicleDataError):
            ElectricCar("", "19AB123", "Togg T10X", 80.0, 50.0)
        with self.assertRaises(InvalidVehicleDataError):
            ElectricCar("VH-1", "INVALID-PLATE", "Togg T10X", 80.0, 50.0)
        with self.assertRaises(InvalidVehicleDataError):
            ElectricCar("VH-1", "19AB123", "A", 80.0, 50.0)
        with self.assertRaises(InvalidVehicleDataError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, 50.0, odometer_km=-10.0)

    # Verify invalid battery levels below 0, above 100, or wrong type raise error.
    def test_invalid_battery_level_rejected(self) -> None:
        with self.assertRaises(InvalidBatteryLevelError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, -5.0)
        with self.assertRaises(InvalidBatteryLevelError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, 101.0)
        with self.assertRaises(InvalidBatteryLevelError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, True)
        with self.assertRaises(InvalidBatteryLevelError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 0.0, 50.0)
        with self.assertRaises(InvalidBatteryLevelError):
            ElectricCar("VH-1", "19AB123", "Togg T10X", 1500.0, 50.0)

    # Verify battery setter rejects out-of-range updates after initialization.
    def test_battery_setter_validation(self) -> None:
        car = ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, 50.0)
        with self.assertRaises(InvalidBatteryLevelError):
            car.battery_level = -0.1
        with self.assertRaises(InvalidBatteryLevelError):
            car.battery_level = 100.5
        car.battery_level = 0.0
        self.assertEqual(car.battery_level, 0.0)
        car.battery_level = 100.0
        self.assertEqual(car.battery_level, 100.0)

    # Verify battery consume and recharge operations respect boundaries.
    def test_battery_consume_and_recharge(self) -> None:
        car = ElectricCar("VH-1", "19AB123", "Togg T10X", 80.0, 30.0, odometer_km=100.0)
        remaining = car.consume_battery(45.0, distance_km=50.0)
        self.assertEqual(remaining, 0.0)
        self.assertEqual(car.odometer_km, 150.0)
        recharged = car.recharge_battery(120.0)
        self.assertEqual(recharged, 100.0)
        with self.assertRaises(InvalidBatteryLevelError):
            car.consume_battery(-5.0)
        with self.assertRaises(InvalidBatteryLevelError):
            car.recharge_battery(0.0)

    # Verify static and class helper methods on VehicleBase.
    def test_base_class_and_static_methods(self) -> None:
        self.assertEqual(VehicleBase.normalize_plate(" 34 abc 123 "), "34ABC123")
        self.assertTrue(VehicleBase.validate_plate_format("19EV101"))
        self.assertFalse(VehicleBase.validate_plate_format("ABC1234"))
        self.assertTrue(VehicleBase.validate_battery_range(0))
        self.assertTrue(VehicleBase.validate_battery_range(100))
        self.assertFalse(VehicleBase.validate_battery_range(105))
        self.assertIn("maintenance", VehicleBase.get_allowed_statuses())
        self.assertTrue(VehicleBase.is_transition_allowed("available", "on_trip"))
        self.assertFalse(VehicleBase.is_transition_allowed("charging", "on_trip"))


# Unit tests for vehicle status transitions and subclass-specific behavior.
class TestStatusAndSubclassBehavior(unittest.TestCase):
    # Verify valid status transitions succeed and invalid ones raise errors.
    def test_status_transitions(self) -> None:
        car = ElectricCar("VH-10", "19EV100", "Togg T10X", 88.0, 80.0)
        self.assertEqual(car.transition_status("on_trip"), "on_trip")
        self.assertEqual(car.transition_status("available"), "available")
        self.assertEqual(car.transition_status("charging"), "charging")
        with self.assertRaises(VehicleStatusTransitionError):
            car.transition_status("on_trip")
        self.assertEqual(car.transition_status("maintenance"), "maintenance")
        with self.assertRaises(VehicleStatusTransitionError):
            car.transition_status("on_trip")
        self.assertEqual(car.transition_status("available"), "available")

    # Verify unsupported status strings raise InvalidVehicleStatusError.
    def test_invalid_status_rejected(self) -> None:
        car = ElectricCar("VH-10", "19EV100", "Togg T10X", 88.0, 80.0)
        with self.assertRaises(InvalidVehicleStatusError):
            car.status = "retired"
        with self.assertRaises(InvalidVehicleStatusError):
            car.transition_status("unknown")

    # Verify ElectricCar drive mode affects range and energy consumption.
    def test_electric_car_drive_modes(self) -> None:
        eco_car = ElectricCar("VH-11", "19EV111", "Togg T10X", 80.0, 80.0, drive_mode="eco")
        sport_car = ElectricCar("VH-12", "19EV112", "Togg T10X", 80.0, 80.0, drive_mode="sport")
        self.assertGreater(eco_car.calculate_estimated_range_km(), sport_car.calculate_estimated_range_km())
        self.assertLess(
            eco_car.calculate_energy_consumption(100.0),
            sport_car.calculate_energy_consumption(100.0),
        )
        with self.assertRaises(InvalidVehicleDataError):
            eco_car.drive_mode = "turbo"
        with self.assertRaises(InvalidVehicleDataError):
            eco_car.seat_count = 10

    # Verify ElectricVan cargo loading, unloading, and range impact.
    def test_electric_van_cargo_operations(self) -> None:
        van = ElectricVan("VH-20", "34VN200", "Ford E-Transit", 70.0, 80.0, cargo_capacity_kg=1000.0)
        empty_range = van.calculate_estimated_range_km()
        van.load_cargo(800.0)
        self.assertEqual(van.current_load_kg, 800.0)
        loaded_range = van.calculate_estimated_range_km()
        self.assertLess(loaded_range, empty_range)
        van.unload_cargo(300.0)
        self.assertEqual(van.current_load_kg, 500.0)
        with self.assertRaises(InvalidVehicleDataError):
            van.load_cargo(600.0)
        with self.assertRaises(InvalidVehicleDataError):
            van.unload_cargo(600.0)

    # Verify ElectricMinibus passenger boarding, alighting, and occupancy impact.
    def test_electric_minibus_passenger_operations(self) -> None:
        bus = ElectricMinibus("VH-30", "06MB300", "Karsan e-JEST", 88.0, 70.0, passenger_capacity=16)
        empty_range = bus.calculate_estimated_range_km()
        bus.board_passengers(12)
        self.assertEqual(bus.current_passengers, 12)
        occupied_range = bus.calculate_estimated_range_km()
        self.assertLess(occupied_range, empty_range)
        bus.alight_passengers(4)
        self.assertEqual(bus.current_passengers, 8)
        with self.assertRaises(InvalidVehicleDataError):
            bus.board_passengers(10)
        with self.assertRaises(InvalidVehicleDataError):
            bus.alight_passengers(15)

    # Verify custom exception dictionary serialization works cleanly.
    def test_exception_to_dict(self) -> None:
        err = VehicleError("Test failure", error_code="TEST_CODE")
        self.assertEqual(err.to_dict(), {"error_code": "TEST_CODE", "message": "Test failure"})


# Unit tests for VehicleRepository CRUD, filtering, and JSON persistence.
class TestVehicleRepository(unittest.TestCase):
    # Prepare fresh repository and sample fleet vehicles before each test.
    def setUp(self) -> None:
        self.repo = VehicleRepository()
        self.car = ElectricCar("VH-1", "19EV001", "Togg T10X", 88.0, 80.0, status="available")
        self.van = ElectricVan("VH-2", "34EV002", "Ford E-Transit", 68.0, 15.0, status="charging")
        self.bus = ElectricMinibus("VH-3", "06EV003", "Karsan e-JEST", 88.0, 55.0, status="maintenance")
        self.repo.add(self.car)
        self.repo.add(self.van)
        self.repo.add(self.bus)

    # Verify adding duplicate ID or duplicate plate raises corresponding errors.
    def test_duplicate_id_and_plate_rejected(self) -> None:
        with self.assertRaises(DuplicateVehicleError):
            self.repo.add(ElectricCar("VH-1", "19EV999", "Other", 60.0, 50.0))
        with self.assertRaises(DuplicatePlateError):
            self.repo.add(ElectricCar("VH-9", "19 EV 001", "Other", 60.0, 50.0))

    # Verify lookup by ID and plate as well as delete operation.
    def test_get_and_delete(self) -> None:
        self.assertEqual(self.repo.get_by_id("VH-1").plate, "19EV001")
        self.assertEqual(self.repo.get_by_plate("34 ev 002").vehicle_id, "VH-2")
        self.assertIsNone(self.repo.get_by_plate("99ZZ999"))
        removed = self.repo.delete("VH-2")
        self.assertEqual(removed.vehicle_id, "VH-2")
        self.assertFalse(self.repo.exists("VH-2"))
        self.assertFalse(self.repo.plate_exists("34EV002"))
        with self.assertRaises(VehicleNotFoundError):
            self.repo.get_by_id("VH-2")

    # Verify repository filtering by status, type, and battery levels.
    def test_repository_filters(self) -> None:
        self.assertEqual(len(self.repo.filter_by_status("available")), 1)
        self.assertEqual(len(self.repo.filter_by_status("charging")), 1)
        self.assertEqual(len(self.repo.filter_by_type("electric_van")), 1)
        self.assertEqual(len(self.repo.filter_by_type("electric_minibus")), 1)
        self.assertEqual(len(self.repo.filter_by_battery_below(20.0)), 1)
        self.assertEqual(len(self.repo.filter_by_battery_range(50.0, 85.0)), 2)
        self.assertEqual(len(self.repo.filter_available_for_trip(20.0)), 1)
        self.assertEqual(self.repo.count_by_status()["maintenance"], 1)
        self.assertEqual(self.repo.count_by_type()["electric_car"], 1)

    # Verify repository updates plate index when vehicle plate changes.
    def test_repository_update_plate_index(self) -> None:
        self.car.plate = "19EV777"
        self.repo.update(self.car)
        self.assertIsNone(self.repo.get_by_plate("19EV001"))
        self.assertEqual(self.repo.get_by_plate("19EV777").vehicle_id, "VH-1")

    # Verify repository JSON save and load preserves subclass types and fields.
    def test_repository_json_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "vehicles.json"
            self.repo.save_to_file(str(file_path))
            loaded_repo = VehicleRepository(storage_path=str(file_path))
            count = loaded_repo.load_from_file(VehicleService.deserialize_vehicle)
            self.assertEqual(count, 3)
            self.assertIsInstance(loaded_repo.get_by_id("VH-1"), ElectricCar)
            self.assertIsInstance(loaded_repo.get_by_id("VH-2"), ElectricVan)
            self.assertIsInstance(loaded_repo.get_by_id("VH-3"), ElectricMinibus)


# Unit tests for VehicleService workflows, polymorphism, and Module 3 integration.
class TestVehicleService(unittest.TestCase):
    # Prepare VehicleService with three distinct vehicle subclasses.
    def setUp(self) -> None:
        self.service = VehicleService()
        self.service.add_vehicle(
            ElectricCar("VH-1", "19EV101", "Togg T10X", 88.0, 80.0, seat_count=5, drive_mode="eco")
        )
        self.service.add_vehicle(
            ElectricVan("VH-2", "34EV202", "Ford E-Transit", 68.0, 40.0, cargo_capacity_kg=1200.0, current_load_kg=600.0)
        )
        self.service.add_vehicle(
            ElectricMinibus("VH-3", "06EV303", "Karsan e-JEST", 88.0, 15.0, passenger_capacity=20, current_passengers=10)
        )

    # Verify service updates, plate lookup, and low battery listing.
    def test_service_crud_and_queries(self) -> None:
        found = self.service.find_by_plate("19 ev 101")
        self.assertEqual(found.vehicle_id, "VH-1")
        updated = self.service.update_vehicle("VH-1", model="Togg T10X V2", battery_level=90.0)
        self.assertEqual(updated.model, "Togg T10X V2")
        self.assertEqual(updated.battery_level, 90.0)
        low_list = self.service.list_low_battery_vehicles(20.0)
        self.assertEqual([v.vehicle_id for v in low_list], ["VH-3"])
        filtered = self.service.list_by_status_and_type(status="available", vehicle_type="electric_van")
        self.assertEqual(len(filtered), 1)

    # Verify updating a plate to an existing plate rolls back cleanly.
    def test_service_update_duplicate_plate_rollback(self) -> None:
        with self.assertRaises(DuplicatePlateError):
            self.service.update_vehicle("VH-1", plate="34EV202")
        self.assertEqual(self.service.get_vehicle("VH-1").plate, "19EV101")

    # Verify polymorphic fleet calculations execute across all subclasses.
    def test_service_polymorphism_methods(self) -> None:
        total_range = self.service.calculate_fleet_total_range()
        self.assertGreater(total_range, 0.0)
        consumption = self.service.simulate_fleet_trip_consumption(distance_km=40.0)
        self.assertEqual(set(consumption.keys()), {"VH-1", "VH-2", "VH-3"})
        self.assertGreater(consumption["VH-2"], consumption["VH-1"])
        summaries = self.service.generate_fleet_summary_report()
        self.assertEqual(len(summaries), 3)
        self.assertIn("seat_count", summaries[0])
        self.assertIn("cargo_capacity_kg", summaries[1])
        self.assertIn("passenger_capacity", summaries[2])

    # Verify Module 3 integration lifecycle: readiness, assign, and complete trip.
    def test_trip_integration_lifecycle(self) -> None:
        ready = self.service.check_trip_readiness("VH-1", required_battery=25.0)
        self.assertTrue(ready["is_ready"])
        not_ready = self.service.check_trip_readiness("VH-3", required_battery=25.0)
        self.assertFalse(not_ready["is_ready"])
        self.assertEqual(not_ready["reason"], "insufficient_battery")

        self.service.assign_vehicle_to_trip("VH-1", min_battery=25.0)
        self.assertEqual(self.service.get_vehicle("VH-1").status, "on_trip")
        result = self.service.complete_trip_for_vehicle("VH-1", distance_km=100.0)
        self.assertEqual(result["status"], "available")
        self.assertLess(result["remaining_battery"], 80.0)
        self.assertEqual(self.service.get_vehicle("VH-1").odometer_km, 100.0)

    # Verify registering from dictionary and static readiness score calculation.
    def test_register_from_dict_and_readiness_percentage(self) -> None:
        payload = {
            "vehicle_type": "electric_car",
            "vehicle_id": "VH-4",
            "plate": "35EV404",
            "model": "Renault Megane E-Tech",
            "battery_capacity_kwh": 60.0,
            "battery_level": 70.0,
            "seat_count": 5,
        }
        created = self.service.register_vehicle_from_dict(payload)
        self.assertIsInstance(created, ElectricCar)
        score = VehicleService.calculate_readiness_percentage(self.service.list_all_vehicles(), min_battery=20.0)
        self.assertEqual(score, 75.0)


if __name__ == "__main__":
    unittest.main()
