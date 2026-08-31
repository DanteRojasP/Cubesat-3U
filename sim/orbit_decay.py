"""
Estimacion de vida orbital (decaimiento de altitud por arrastre atmosferico)
para el 3U en LEO, integrando dia a dia el cambio en el semieje mayor.

Ecuacion de decaimiento (orbita circular, aproximacion de primer orden,
Vallado "Fundamentals of Astrodynamics and Applications", cap. 8):

    da/dt = -B * rho(a) * sqrt(mu * a)

con B = Cd * A / m el "coeficiente balistico" (area de arrastre / masa,
ponderada por el coeficiente de arrastre Cd), y rho(a) la densidad
atmosferica a la altitud del satelite, modelada aqui con un perfil
exponencial simple: rho(h) = rho0 * exp(-(h-h0)/H).

Referencias:
- Vallado, D., "Fundamentals of Astrodynamics and Applications" (formula de
  decaimiento y modelo exponencial de atmosfera).
- Brito, T.P. et al. (2015), "Study of the decay time of a CubeSat type
  satellite considering perturbations due to the Earth's oblateness and
  atmospheric drag", J. Phys.: Conf. Series 641, 012026 (open access):
  https://s3vi.ndc.nasa.gov/ssri-kb/static/resources/Brito_2015_J._Phys.__Conf._Ser._641_012026.pdf
- Sang, J. et al., "Atmospheric density uncertainty effects on the orbital
  lifetime estimation for CubeSats at LEO" (arXiv, open access):
  https://arxiv.org/pdf/1709.09128
  (Este paper es justamente sobre la incertidumbre del modelo de densidad
  atmosferica que aqui se simplifica al maximo -- lectura recomendada antes
  de tomar el numero de vida util como definitivo.)

*** CAUTION / LIMITACION IMPORTANTE ***
rho0 y H (densidad de referencia y altura de escala) estan tomados como
ORDEN DE MAGNITUD para la banda 400-600 km bajo actividad solar moderada
(a partir de tablas tipo US Standard Atmosphere / NRLMSISE-00 reproducidas
en la literatura). La densidad atmosferica real en esa banda varia en mas
de un orden de magnitud entre minimo y maximo del ciclo solar de 11 anios
(ver el paper de Sang et al. arriba). Estos valores DEBEN reemplazarse por
una corrida real de NRLMSISE-00/JB2008 (p.ej. via el paquete `pymsis`)
antes de dar una cifra de vida util con confianza operacional.

LIMITACIONES ADICIONALES:
- No modela variacion diurna/estacional de la densidad, ni la actividad
  solar (indice F10.7) ni geomagnetica (Ap/Kp).
- Asume orbita circular durante todo el decaimiento (en la practica la
  excentricidad tambien evoluciona).
- No modela reentrada final (solo hasta que la altitud cae por debajo de
  un umbral de "reentrada efectiva", tipicamente ~120-150 km).
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass

from orbit import MU_EARTH, R_EARTH

# Densidad de referencia aproximada para 400-600 km, actividad solar moderada
# (orden de magnitud, ver CAUTION arriba).
RHO0_KG_M3 = 2.0e-13   # densidad de referencia a H0_KM
H0_KM = 500.0
SCALE_HEIGHT_KM = 60.0  # altura de escala tipica en esa banda


def rho_kg_m3(altitude_km: float) -> float:
    return RHO0_KG_M3 * np.exp(-(altitude_km - H0_KM) / SCALE_HEIGHT_KM)


@dataclass
class SatelliteDragConfig:
    mass_kg: float = 4.0          # 3U tipico, 1.33 kg/U
    drag_coefficient: float = 2.2  # Cd tipico para satelites en forma de caja (orden de magnitud estandar)
    cross_section_m2: float = 0.01  # cara minima de un 3U (10x10 cm), caso mas favorable con eje largo alineado al vector velocidad

    @property
    def ballistic_coefficient(self) -> float:
        """B = Cd*A/m, en m^2/kg."""
        return self.drag_coefficient * self.cross_section_m2 / self.mass_kg


def simulate_decay(altitude0_km: float, drag: SatelliteDragConfig,
                    reentry_altitude_km: float = 150.0,
                    dt_days: float = 1.0, max_days: float = 3650.0) -> dict:
    """Integra da/dt dia a dia (Euler explicito) hasta reentrada o max_days."""
    altitude_km = altitude0_km
    t_days = 0.0
    history = [(0.0, altitude_km)]

    dt_s = dt_days * 86400.0
    b = drag.ballistic_coefficient  # m^2/kg

    while altitude_km > reentry_altitude_km and t_days < max_days:
        a_km = R_EARTH + altitude_km
        a_m = a_km * 1000.0
        rho = rho_kg_m3(altitude_km)  # kg/m^3

        mu_m3s2 = MU_EARTH * 1e9  # km^3/s^2 -> m^3/s^2
        da_dt_m_s = -b * rho * np.sqrt(mu_m3s2 * a_m)  # m/s

        da_km = da_dt_m_s * dt_s / 1000.0
        altitude_km += da_km
        t_days += dt_days
        history.append((t_days, altitude_km))

    return {
        "lifetime_days": t_days,
        "lifetime_years": t_days / 365.25,
        "reentered": altitude_km <= reentry_altitude_km,
        "history": history,
    }


if __name__ == "__main__":
    # Caso favorable: eje largo del 3U alineado con el vector velocidad (cara minima, 10x10 cm)
    drag_min = SatelliteDragConfig(cross_section_m2=0.01)
    # Caso conservador: satelite en tumbling no controlado, cara maxima expuesta en promedio (10x34 cm)
    drag_max = SatelliteDragConfig(cross_section_m2=0.10 * 0.34)

    for label, drag in (("cara minima (10x10cm, estabilizado)", drag_min),
                         ("cara maxima (10x34cm, tumbling)", drag_max)):
        print(f"--- {label}: B = Cd*A/m = {drag.ballistic_coefficient:.5f} m^2/kg ---")
        for h0 in (400.0, 500.0, 600.0):
            res = simulate_decay(h0, drag, dt_days=1.0)
            estado = "reentro" if res["reentered"] else f"no reentro en {res['lifetime_days']:.0f} dias (limite de simulacion)"
            print(f"  Altitud inicial {h0:.0f} km -> vida orbital ~{res['lifetime_years']:.2f} anios "
                  f"({res['lifetime_days']:.0f} dias), {estado}")
        print()
