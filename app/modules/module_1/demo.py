from pathlib import Path
import sys
import tempfile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.modules.module_1.exceptions import (
    DuplicatePlateError,
    InvalidBatteryLevelError,
    VehicleStatusTransitionError,
)
from app.modules.module_1.implementations import (
    ElectricCar,
    ElectricMinibus,
    ElectricVan,
    VehicleService,
)


# Run standalone demonstration scenario for Module 1 (Vehicle Management).
def run_vehicle_demo() -> None:
    print("=== MODULE 1 DEMO: ELECTRIC VEHICLE MANAGEMENT ===")
    service = VehicleService()

    car = ElectricCar(
        vehicle_id="VH-101",
        plate="19 EV 101",
        model="Togg T10X",
        battery_capacity_kwh=88.5,
        battery_level=82.0,
        seat_count=5,
        drive_mode="eco",
        has_autopilot=True,
    )
    van = ElectricVan(
        vehicle_id="VH-102",
        plate="34 EV 204",
        model="Ford E-Transit",
        battery_capacity_kwh=68.0,
        battery_level=45.0,
        cargo_capacity_kg=1500.0,
        current_load_kg=600.0,
        is_refrigerated=True,
    )
    minibus = ElectricMinibus(
        vehicle_id="VH-103",
        plate="06 EV 309",
        model="Karsan e-JEST",
        battery_capacity_kwh=88.0,
        battery_level=16.0,
        passenger_capacity=22,
        current_passengers=10,
        has_accessibility_ramp=True,
    )

    for vehicle in (car, van, minibus):
        service.add_vehicle(vehicle)
    print(f"Registered vehicles: {service.repository.count()}")

    print("\n--- 1. Operational Summaries (Polymorphism) ---")
    for summary in service.generate_fleet_summary_report():
        print(" ", VehicleService.format_summary_line(summary))

    print("\n--- 2. Fleet Range & Trip Consumption Simulation (Polymorphism) ---")
    total_range = service.calculate_fleet_total_range()
    print(f"Total estimated fleet range: {total_range} km")
    consumption_map = service.simulate_fleet_trip_consumption(distance_km=50.0)
    for vid, pct in consumption_map.items():
        print(f"  {vid} estimated battery usage for 50 km: {pct}%")

    print("\n--- 3. Search, Filtering & Updates ---")
    found = service.find_by_plate("34 ev 204")
    print(f"Found by plate: {found}")
    service.update_vehicle("VH-101", model="Togg T10X Long Range")
    low_battery = service.list_low_battery_vehicles(threshold=25.0)
    print(f"Vehicles below 25% battery: {[v.vehicle_id for v in low_battery]}")

    print("\n--- 4. Status Lifecycle & Trip Integration Helpers ---")
    readiness = service.check_trip_readiness("VH-101", required_battery=30.0)
    print(f"Trip readiness for VH-101: {readiness}")
    service.assign_vehicle_to_trip("VH-101", min_battery=30.0)
    trip_result = service.complete_trip_for_vehicle("VH-101", distance_km=60.0)
    print(f"Trip completion result: {trip_result}")
    service.recharge_vehicle("VH-103", amount_percent=40.0)
    print(f"Recharged VH-103 battery: {service.get_vehicle('VH-103').battery_level}%")

    print("\n--- 5. Exception Handling Checks ---")
    try:
        service.update_vehicle("VH-101", battery_level=150.0)
    except InvalidBatteryLevelError as exc:
        print(f"Caught expected battery error: {exc}")

    try:
        duplicate_car = ElectricCar("VH-999", "19EV101", "Duplicate Test", 60.0, 50.0)
        service.add_vehicle(duplicate_car)
    except DuplicatePlateError as exc:
        print(f"Caught expected duplicate plate error: {exc}")

    try:
        service.change_vehicle_status("VH-102", "charging")
        service.change_vehicle_status("VH-102", "on_trip")
    except VehicleStatusTransitionError as exc:
        print(f"Caught expected status transition error: {exc}")

    print("\n--- 6. JSON Save & Reload Demonstration ---")
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_file = Path(tmp_dir) / "fleet_snapshot.json"
        service.save_fleet(str(json_file))
        reloaded_service = VehicleService.with_json_storage(str(json_file))
        loaded_count = reloaded_service.load_fleet()
        print(f"Reloaded {loaded_count} vehicles from JSON snapshot.")
        readiness_pct = VehicleService.calculate_readiness_percentage(reloaded_service.list_all_vehicles())
        print(f"Fleet readiness score: {readiness_pct}%")

    print("=== MODULE 1 DEMO COMPLETED SUCCESSFULLY ===")


if __name__ == "__main__":
    run_vehicle_demo()
