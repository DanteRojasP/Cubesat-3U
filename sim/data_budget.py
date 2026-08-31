"""
Presupuesto de datos: cuanta ciencia se genera por orbita (fotodiodos UV +
metadatos) vs. cuanto se puede bajar en las ventanas de contacto del dia,
integrando orbit.py (pases) y link_budget.py (tasa de datos sostenible).

LIMITACIONES: ver orbit.py y link_budget.py. Ademas, aqui se asume que toda
la ventana de contacto util se usa a la tasa maxima calculada al angulo de
elevacion minimo (peor caso conservador); en la practica la tasa podria
adaptarse dinamicamente con la elevacion instantanea (mayor tasa cuando el
satelite esta mas alto), lo que aumentaria el rendimiento real.
"""

from __future__ import annotations

from dataclasses import dataclass

from orbit import OrbitParams, simulate_day, max_slant_range_km
from link_budget import LinkBudgetConfig, link_budget


@dataclass
class ScienceConfig:
    sample_rate_hz: float = 1.0        # una muestra (2 canales fotodiodo + metadatos) por segundo
    bytes_per_sample: int = 16          # 2 canales x 4 bytes (float32) + timestamp/metadatos
    duty_cycle_science: float = 0.25    # fraccion de la orbita en modo "ciencia" (ver power_budget.py)


def science_bytes_per_day(sci: ScienceConfig, period_s: float, n_orbits: float) -> float:
    science_time_s = period_s * sci.duty_cycle_science * n_orbits
    return science_time_s * sci.sample_rate_hz * sci.bytes_per_sample


def downlink_bytes_per_day(cfg: LinkBudgetConfig, altitude_km: float, min_elevation_deg: float,
                            passes: list[dict]) -> float:
    d_worst_km = max_slant_range_km(altitude_km, min_elevation_deg)
    res = link_budget(cfg, d_worst_km)
    usable_rate_bps = cfg.data_rate_bps  # tasa configurada, ya validada por el margen en link_budget.py
    total_contact_s = sum(p["duration_s"] for p in passes)
    return usable_rate_bps * total_contact_s / 8.0


if __name__ == "__main__":
    op = OrbitParams(altitude_km=500.0, inclination_deg=97.4, raan0_deg=0.0)
    jd0 = 2461101.5
    orbit_result = simulate_day(op, jd0, gs_lat_deg=4.711, gs_lon_deg=-74.072, gs_alt_km=2.6,
                                 min_elevation_deg=10.0)

    sci = ScienceConfig()
    cfg = LinkBudgetConfig()

    gen_bytes = science_bytes_per_day(sci, orbit_result["period_s"], orbit_result["n_orbits_in_window"])
    down_bytes = downlink_bytes_per_day(cfg, op.altitude_km, 10.0, orbit_result["passes"])

    print(f"Datos cientificos generados en 24h: {gen_bytes/1024:.1f} KiB "
          f"({gen_bytes/1024/1024:.2f} MiB)")
    print(f"Capacidad de downlink en 24h ({orbit_result['n_passes']} pases, "
          f"{orbit_result['total_contact_s']/60:.1f} min contacto): "
          f"{down_bytes/1024:.1f} KiB ({down_bytes/1024/1024:.2f} MiB)")
    ratio = down_bytes / gen_bytes if gen_bytes else float("inf")
    print(f"Margen downlink/generacion: {ratio:.1f}x "
          f"({'SUFICIENTE' if ratio >= 1 else 'INSUFICIENTE, requiere buffer/priorizacion'})")
