"""
Propagacion orbital simplificada (dos cuerpos + J2 secular) para un 3U en
orbita circular baja, calculo de pases sobre una estacion terrena y fraccion
de eclipse por orbita.

Referencias de las ecuaciones:
- Vallado, D. "Fundamentals of Astrodynamics and Applications" (regresion
  nodal J2, algoritmo de posicion solar de baja precision, modelo de sombra
  cilindrica de la Tierra).
- Wertz & Larson, "Space Mission Analysis and Design" (SMAD) para el rango
  oblicuo (slant range) maximo en funcion del angulo de elevacion minimo.

LIMITACIONES (importante leer antes de usar los resultados):
- Orbita asumida circular (e=0): no hay perturbaciones por arrastre
  atmosferico ni maniobras; la altitud se mantiene constante en la
  simulacion (en la realidad decae con el tiempo, ver seccion 1 del
  documento docs/simulation-data-requirements.md).
- Solo se modela la deriva del nodo ascendente (RAAN) por J2; no se
  modelan otros armonicos zonales/tesserales del geopotencial.
- Rotacion de la Tierra aproximada con una formula de tiempo sideral de
  baja precision (sin precesion/nutacion ni UT1-UTC); suficiente para
  fases conceptuales de diseno, no para operaciones reales.
- Posicion del Sol calculada con el algoritmo de baja precision de Vallado
  (error tipico < 0.01 rad), ignorando paralaje y refraccion atmosferica.
- Tierra modelada como esfera de radio ecuatorial (no elipsoide WGS84) para
  el calculo de la estacion terrena y la sombra; introduce un error de
  pocos km en la posicion geodetica.
- El modelo de sombra es cilindrico (no considera la penumbra ni el
  achatamiento terrestre), adecuado para el balance energetico de primer
  orden pero no para instantes exactos de entrada/salida de eclipse.
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass

MU_EARTH = 398600.4418  # km^3/s^2
R_EARTH = 6378.137  # km (radio ecuatorial, WGS84)
J2 = 1.08262668e-3
OMEGA_EARTH = 7.2921150e-5  # rad/s, rotacion sideral de la Tierra
AU = 149597870.7  # km


@dataclass
class OrbitParams:
    altitude_km: float
    inclination_deg: float
    raan0_deg: float
    arg_lat0_deg: float = 0.0

    @property
    def sma_km(self) -> float:
        return R_EARTH + self.altitude_km

    @property
    def mean_motion(self) -> float:
        return np.sqrt(MU_EARTH / self.sma_km ** 3)  # rad/s

    @property
    def period_s(self) -> float:
        return 2 * np.pi / self.mean_motion

    @property
    def raan_dot(self) -> float:
        """Deriva nodal secular por J2 (rad/s)."""
        n = self.mean_motion
        i = np.radians(self.inclination_deg)
        p = self.sma_km  # e=0 -> semi-latus rectum = sma
        return -1.5 * n * J2 * (R_EARTH / p) ** 2 * np.cos(i)


def sun_position_eci_lowprec(jd_ut1: np.ndarray) -> np.ndarray:
    """Vector unitario Sol->satelite en ECI (algoritmo de baja precision,
    Vallado Alg. 29). jd_ut1: array de fechas julianas. Devuelve (N,3)."""
    t_ut1 = (jd_ut1 - 2451545.0) / 36525.0
    lambda_M = np.radians((280.460 + 36000.771 * t_ut1) % 360.0)
    M = np.radians((357.5291092 + 35999.05034 * t_ut1) % 360.0)
    lambda_ecl = lambda_M + np.radians(1.914666471) * np.sin(M) + np.radians(0.019994643) * np.sin(2 * M)
    eps = np.radians(23.439291 - 0.0130042 * t_ut1)
    x = np.cos(lambda_ecl)
    y = np.cos(eps) * np.sin(lambda_ecl)
    z = np.sin(eps) * np.sin(lambda_ecl)
    return np.stack([x, y, z], axis=-1)


def gmst_rad(jd_ut1: np.ndarray) -> np.ndarray:
    """Tiempo sideral medio de Greenwich (formula IAU-82 simplificada)."""
    t = (jd_ut1 - 2451545.0) / 36525.0
    gmst_sec = (67310.54841 + (876600 * 3600 + 8640184.812866) * t
                + 0.093104 * t ** 2 - 6.2e-6 * t ** 3)
    gmst_rad_ = np.deg2rad((gmst_sec % 86400.0) / 240.0)
    return gmst_rad_ % (2 * np.pi)


def propagate(op: OrbitParams, t_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Propaga la orbita circular + J2 y devuelve (r_eci_km, r_ecef_km),
    ambos de forma (N,3). t_s: tiempos desde epoca en segundos."""
    n = op.mean_motion
    i = np.radians(op.inclination_deg)
    raan = np.radians(op.raan0_deg) + op.raan_dot * t_s
    u = np.radians(op.arg_lat0_deg) + n * t_s  # argumento de latitud (orbita circular)

    r = op.sma_km
    x_orb = r * np.cos(u)
    y_orb = r * np.sin(u)

    cos_raan, sin_raan = np.cos(raan), np.sin(raan)
    cos_i, sin_i = np.cos(i), np.sin(i)

    x_eci = cos_raan * x_orb - sin_raan * cos_i * y_orb
    y_eci = sin_raan * x_orb + cos_raan * cos_i * y_orb
    z_eci = sin_i * y_orb
    r_eci = np.stack([x_eci, y_eci, z_eci], axis=-1)

    return r_eci, r_eci  # r_ecef se calcula aparte via rotate_eci_to_ecef


def rotate_eci_to_ecef(r_eci: np.ndarray, jd_ut1: np.ndarray) -> np.ndarray:
    theta = gmst_rad(jd_ut1)
    ct, st = np.cos(theta), np.sin(theta)
    x = ct * r_eci[..., 0] + st * r_eci[..., 1]
    y = -st * r_eci[..., 0] + ct * r_eci[..., 1]
    z = r_eci[..., 2]
    return np.stack([x, y, z], axis=-1)


def geodetic_to_ecef(lat_deg: float, lon_deg: float, alt_km: float = 0.0) -> np.ndarray:
    """Estacion terrena en ECEF, Tierra esferica (ver limitaciones)."""
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    r = R_EARTH + alt_km
    return np.array([
        r * np.cos(lat) * np.cos(lon),
        r * np.cos(lat) * np.sin(lon),
        r * np.sin(lat),
    ])


def elevation_angle(sat_ecef: np.ndarray, gs_ecef: np.ndarray, gs_lat_deg: float, gs_lon_deg: float) -> np.ndarray:
    """Angulo de elevacion (deg) del satelite visto desde la estacion,
    usando marco topocentrico ENU."""
    lat, lon = np.radians(gs_lat_deg), np.radians(gs_lon_deg)
    d = sat_ecef - gs_ecef
    # Matriz ECEF -> ENU
    e = -np.sin(lon) * d[..., 0] + np.cos(lon) * d[..., 1]
    n = (-np.sin(lat) * np.cos(lon) * d[..., 0] - np.sin(lat) * np.sin(lon) * d[..., 1]
         + np.cos(lat) * d[..., 2])
    u = (np.cos(lat) * np.cos(lon) * d[..., 0] + np.cos(lat) * np.sin(lon) * d[..., 1]
         + np.sin(lat) * d[..., 2])
    rng = np.sqrt(e ** 2 + n ** 2 + u ** 2)
    return np.degrees(np.arcsin(u / rng)), rng


def eclipse_mask(r_eci_km: np.ndarray, sun_hat: np.ndarray) -> np.ndarray:
    """Modelo de sombra cilindrica: True si el satelite esta en eclipse."""
    r_dot_s = np.einsum("ij,ij->i", r_eci_km, sun_hat)
    r_norm2 = np.einsum("ij,ij->i", r_eci_km, r_eci_km)
    perp2 = r_norm2 - r_dot_s ** 2
    return (r_dot_s < 0) & (perp2 < R_EARTH ** 2)


def max_slant_range_km(altitude_km: float, min_elevation_deg: float) -> float:
    """Rango oblicuo maximo para un angulo de elevacion minimo dado
    (formula geometrica estandar, ver SMAD cap. 5)."""
    re = R_EARTH
    rs = re + altitude_km
    el = np.radians(min_elevation_deg)
    gamma = np.arcsin(re / rs * np.cos(el))
    lam = np.pi / 2 - el - gamma
    return np.sqrt(re ** 2 + rs ** 2 - 2 * re * rs * np.cos(lam))


def simulate_day(op: OrbitParams, jd0_ut1: float, gs_lat_deg: float, gs_lon_deg: float,
                  gs_alt_km: float = 0.0, min_elevation_deg: float = 10.0,
                  dt_s: float = 10.0, duration_s: float = 86400.0) -> dict:
    t = np.arange(0.0, duration_s, dt_s)
    jd = jd0_ut1 + t / 86400.0

    r_eci, _ = propagate(op, t)
    r_ecef = rotate_eci_to_ecef(r_eci, jd)
    gs_ecef = geodetic_to_ecef(gs_lat_deg, gs_lon_deg, gs_alt_km)

    el_deg, rng_km = elevation_angle(r_ecef, gs_ecef, gs_lat_deg, gs_lon_deg)
    visible = el_deg >= min_elevation_deg

    sun_hat = sun_position_eci_lowprec(jd)
    eclipsed = eclipse_mask(r_eci, sun_hat)

    passes = []
    in_pass = False
    for k in range(len(t)):
        if visible[k] and not in_pass:
            in_pass = True
            start = k
        elif not visible[k] and in_pass:
            in_pass = False
            seg = slice(start, k)
            passes.append({
                "start_s": t[start],
                "end_s": t[k - 1],
                "duration_s": t[k - 1] - t[start],
                "max_elevation_deg": float(np.max(el_deg[seg])),
            })
    if in_pass:
        seg = slice(start, len(t))
        passes.append({
            "start_s": t[start],
            "end_s": t[-1],
            "duration_s": t[-1] - t[start],
            "max_elevation_deg": float(np.max(el_deg[seg])),
        })

    n_orbits = duration_s / op.period_s
    eclipse_fraction = float(np.mean(eclipsed))

    return {
        "period_s": op.period_s,
        "n_orbits_in_window": n_orbits,
        "eclipse_fraction": eclipse_fraction,
        "passes": passes,
        "n_passes": len(passes),
        "total_contact_s": sum(p["duration_s"] for p in passes),
    }


if __name__ == "__main__":
    # Ejemplo: 3U en orbita heliosincrona a 500 km, inclinacion tipica ~97.4 deg,
    # estacion terrena en Bogota, Colombia.
    op = OrbitParams(altitude_km=500.0, inclination_deg=97.4, raan0_deg=0.0)
    jd0 = 2461101.5  # 2026-08-31 00:00 UT1 (aprox, ver limitaciones sobre UT1-UTC)

    result = simulate_day(op, jd0, gs_lat_deg=4.711, gs_lon_deg=-74.072, gs_alt_km=2.6,
                           min_elevation_deg=10.0)

    print(f"Periodo orbital: {result['period_s']/60:.2f} min")
    print(f"Orbitas en 24 h: {result['n_orbits_in_window']:.2f}")
    print(f"Fraccion de eclipse (24 h): {result['eclipse_fraction']*100:.1f} %")
    print(f"Pases sobre la estacion (24 h): {result['n_passes']}")
    print(f"Tiempo total de contacto: {result['total_contact_s']/60:.1f} min")
    for p in result["passes"]:
        print(f"  pase: dur={p['duration_s']:.0f}s, el_max={p['max_elevation_deg']:.1f} deg")
