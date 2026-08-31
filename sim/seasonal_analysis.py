"""
Variacion estacional de la fraccion de eclipse y de los pases de contacto a
lo largo de un anio, reutilizando el propagador de orbit.py. Relevante para
el presupuesto energetico (power_budget.py): la fraccion de eclipse cambia
con la epoca del anio segun la geometria Sol-orbita, incluso en una orbita
nominalmente heliosincrona con LTAN fijo (el LTAN aqui no se controla
activamente, solo se deja derivar por J2 desde una RAAN inicial).

LIMITACIONES: ver orbit.py. Ademas, aqui se muestrea un dia representativo
por mes (no los 365 dias) para mantener el costo computacional bajo; picos
locales de eclipse minimo/maximo pueden caer entre muestras.
"""

from __future__ import annotations

from orbit import OrbitParams, simulate_day

JD_2026_01_01 = 2461041.5  # 2026-01-01 00:00 UT1 (aprox)


def run_year(op: OrbitParams, gs_lat_deg: float, gs_lon_deg: float, gs_alt_km: float = 0.0,
             min_elevation_deg: float = 10.0) -> list[dict]:
    results = []
    for month in range(12):
        jd = JD_2026_01_01 + month * 30.44  # muestreo mensual aproximado
        res = simulate_day(op, jd, gs_lat_deg, gs_lon_deg, gs_alt_km, min_elevation_deg)
        results.append({
            "month": month + 1,
            "eclipse_fraction": res["eclipse_fraction"],
            "n_passes": res["n_passes"],
            "total_contact_min": res["total_contact_s"] / 60.0,
        })
    return results


if __name__ == "__main__":
    op = OrbitParams(altitude_km=500.0, inclination_deg=97.4, raan0_deg=0.0)
    results = run_year(op, gs_lat_deg=4.711, gs_lon_deg=-74.072, gs_alt_km=2.6)

    print(f"{'Mes':>4} {'Eclipse %':>10} {'Pases/dia':>10} {'Contacto (min)':>15}")
    for r in results:
        print(f"{r['month']:>4} {r['eclipse_fraction']*100:>9.1f}% {r['n_passes']:>10} "
              f"{r['total_contact_min']:>15.1f}")

    ecl = [r["eclipse_fraction"] for r in results]
    print(f"\nFraccion de eclipse: min={min(ecl)*100:.1f}%, max={max(ecl)*100:.1f}%, "
          f"rango={max(ecl)*100 - min(ecl)*100:.1f} puntos porcentuales a lo largo del anio")
