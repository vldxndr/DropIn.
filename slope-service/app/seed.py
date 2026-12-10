"""Date demonstrative (regula 4: aplicatia trebuie sa mearga out-of-the-box)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Difficulty as D
from .models import Lift, LiftStatus, LiftType, Resort, Slope, WeatherReading

DEMO_RESORTS = [
    {
        "name": "Sinaia",
        "location": "Prahova, Muntii Bucegi",
        "altitude_min_m": 1050,
        "altitude_max_m": 2000,
        "max_capacity": 6000,
        "slopes": [("Valea Dorului", D.RED, 2500, True), ("Carp", D.BLACK, 1800, True),
                   ("Kalinderu", D.BLUE, 2000, True), ("Wonderland", D.GREEN, 700, False)],
        "lifts": [("Telegondola Sinaia - Cota 1400", LiftType.GONDOLA, 1200, LiftStatus.OPERATIONAL),
                  ("Telescaun Valea Dorului", LiftType.CHAIRLIFT, 1800, LiftStatus.OPERATIONAL),
                  ("Teleschi Kalinderu", LiftType.SKI_TOW, 900, LiftStatus.MAINTENANCE)],
        "weather": (-6.5, 85, 22.0, "ninsoare usoara"),
    },
    {
        "name": "Poiana Brasov",
        "location": "Brasov, Masivul Postavarul",
        "altitude_min_m": 1020,
        "altitude_max_m": 1775,
        "max_capacity": 8000,
        "slopes": [("Lupului", D.BLACK, 2860, True), ("Sulinar", D.RED, 2400, True),
                   ("Drumul Rosu", D.BLUE, 4500, True), ("Bradul", D.GREEN, 500, True)],
        "lifts": [("Telecabina Kanzel", LiftType.CABLE_CAR, 1000, LiftStatus.OPERATIONAL),
                  ("Telegondola Capra Neagra", LiftType.GONDOLA, 2000, LiftStatus.OPERATIONAL),
                  ("Telescaun Ruia", LiftType.CHAIRLIFT, 1500, LiftStatus.STOPPED)],
        "weather": (-3.0, 60, 10.0, "senin"),
    },
    {
        "name": "Straja",
        "location": "Hunedoara, Muntii Valcan",
        "altitude_min_m": 1400,
        "altitude_max_m": 1868,
        "max_capacity": 3500,
        "slopes": [("Constantinescu", D.RED, 1500, True), ("Mutu", D.BLUE, 1200, False),
                   ("Canal", D.BLACK, 900, False)],
        "lifts": [("Telescaun Straja", LiftType.CHAIRLIFT, 1600, LiftStatus.OPERATIONAL),
                  ("Teleschi Mutu", LiftType.SKI_TOW, 700, LiftStatus.STOPPED)],
        "weather": (-9.0, 110, 35.0, "viscol"),
    },
    {
        "name": "Transalpina Ski Resort",
        "location": "Valcea, Voineasa",
        "altitude_min_m": 1300,
        "altitude_max_m": 2050,
        "max_capacity": 4000,
        "slopes": [("Partia 1", D.RED, 2000, True), ("Partia 2", D.BLUE, 1700, True)],
        "lifts": [("Telegondola Transalpina", LiftType.GONDOLA, 1600, LiftStatus.OPERATIONAL)],
        "weather": (-4.5, 70, 15.0, "innorat"),
    },
]


def seed_demo_data(conn) -> None:
    """Insereaza datele demo doar daca tabela resorts e goala (idempotent)."""
    with Session(bind=conn) as db:
        if db.scalar(select(func.count(Resort.id))):
            return
        for data in DEMO_RESORTS:
            resort = Resort(
                name=data["name"],
                location=data["location"],
                altitude_min_m=data["altitude_min_m"],
                altitude_max_m=data["altitude_max_m"],
                max_capacity=data["max_capacity"],
                current_occupancy=0,
            )
            resort.slopes = [Slope(name=n, difficulty=d, length_m=l, is_open=o) for n, d, l, o in data["slopes"]]
            resort.lifts = [Lift(name=n, type=t, capacity_per_hour=c, status=s) for n, t, c, s in data["lifts"]]
            db.add(resort)
            db.flush()
            t, snow, wind, cond = data["weather"]
            db.add(WeatherReading(resort_id=resort.id, temperature_c=t, snow_depth_cm=snow,
                                  wind_kmh=wind, conditions=cond))
        db.commit()
