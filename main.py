import importlib

from app.modules.module_1.implementations import (
    ElectricCar,
    ElectricMinibus,
    ElectricVan,
    VehicleService,
)


# Attempt to import Module 3 (Trip Management) once implemented by team member.
def _load_trip_module():
    try:
        return importlib.import_module("app.modules.module_3.implementations")
    except ModuleNotFoundError:
        return None


# Run end-to-end fleet integration scenario for Team Nesne (Module 1 + Module 3).
def main() -> None:
    print("============================================================")
    print("  EV FLEET MANAGEMENT SYSTEM - TEAM NESNE (EKIP 22)")
    print("  Modules: Module 1 (vehicle) + Module 3 (trip)")
    print("============================================================")

    # Step 1 (Module 1 - Syimyk): Register fleet vehicles.
    vehicle_service = VehicleService()
    car = ElectricCar(
        vehicle_id="VH-001",
        plate="19 NSN 01",
        model="Togg T10X",
        battery_capacity_kwh=88.5,
        battery_level=85.0,
        seat_count=5,
        drive_mode="normal",
        has_autopilot=True,
    )
    van = ElectricVan(
        vehicle_id="VH-002",
        plate="19 NSN 02",
        model="Ford E-Transit",
        battery_capacity_kwh=68.0,
        battery_level=65.0,
        cargo_capacity_kg=1400.0,
        current_load_kg=500.0,
        is_refrigerated=False,
    )
    minibus = ElectricMinibus(
        vehicle_id="VH-003",
        plate="19 NSN 03",
        model="Karsan e-JEST",
        battery_capacity_kwh=88.0,
        battery_level=15.0,
        passenger_capacity=20,
        current_passengers=0,
    )

    for vehicle in (car, van, minibus):
        vehicle_service.add_vehicle(vehicle)

    print("\n[Step 1] Vehicles registered in fleet (Module 1):")
    for summary in vehicle_service.generate_fleet_summary_report():
        print(" ", VehicleService.format_summary_line(summary))

    # Step 2 (Integration: Module 3 -> Module 1): Check availability & battery before trip.
    print("\n[Step 2] Pre-trip vehicle availability and battery verification:")
    readiness_car = vehicle_service.check_trip_readiness("VH-001", required_battery=25.0)
    readiness_bus = vehicle_service.check_trip_readiness("VH-003", required_battery=25.0)
    print(f"  VH-001 ready: {readiness_car['is_ready']} ({readiness_car['reason']})")
    print(f"  VH-003 ready: {readiness_bus['is_ready']} ({readiness_bus['reason']})")

    trip_module = _load_trip_module()
    if trip_module is not None and hasattr(trip_module, "run_integrated_trip_step"):
        # Step 3 (Module 3 - Gurkan): Execute trip lifecycle with vehicle_service.
        print("\n[Step 3] Running integrated Module 3 (trip) workflow...")
        trip_module.run_integrated_trip_step(vehicle_service)
    else:
        # Fallback demonstration of Module 1 side of the trip integration contract.
        print("\n[Step 3] Module 1 trip handoff simulation (awaiting Module 3 merge):")
        vehicle_service.assign_vehicle_to_trip("VH-001", min_battery=25.0)
        print(f"  VH-001 status after assignment: {vehicle_service.get_vehicle('VH-001').status}")
        result = vehicle_service.complete_trip_for_vehicle("VH-001", distance_km=120.0)
        print(
            f"  Trip completed: distance={result['distance_km']} km, "
            f"consumed={result['battery_consumed']}%, "
            f"remaining={result['remaining_battery']}%, "
            f"needs_charging={result['needs_charging']}"
        )

    print("\n[Final Fleet Snapshot]")
    print(f"  Total estimated fleet range: {vehicle_service.calculate_fleet_total_range()} km")
    low_battery = vehicle_service.list_low_battery_vehicles(threshold=25.0)
    print(f"  Low battery alerts (<25%): {[v.vehicle_id for v in low_battery]}")
    print("============================================================")


if __name__ == "__main__":
    main()
