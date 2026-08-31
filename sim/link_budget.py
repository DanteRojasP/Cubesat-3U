"""
Presupuesto de enlace (link budget) UHF downlink CubeSat -> estacion terrena.

Metodologia y valores tipicos basados en:
- Popescu, O. (2017), "Power Budgets for CubeSat Radios to Support Ground
  Communications and Inter-Satellite Links", Aerospace/MDPI (open access,
  digitalcommons.odu.edu/engtech_fac_pubs/29) - ecuaciones de Friis y
  ordenes de magnitud de Pt, Gt, Gr, Ts para UHF/VHF en CubeSats.
- Wertz & Larson, SMAD, cap. 13 (ecuacion de enlace, Eb/N0, margen).
- EnduroSat UHF Transceiver II datasheet (Pt RF y consumo de bus real,
  ver power_budget.py): https://www.endurosat.com/products/uhf-transceiver-ii/

LIMITACIONES:
- No incluye perdidas atmosfericas/ionosfericas variables (scintillacion),
  solo un termino fijo de margen adicional.
- Ganancias de antena constantes (no se modela el patron de radiacion real
  del dipolo/monopolo desplegable ni la orientacion instantanea del
  satelite respecto a la estacion).
- Temperatura de sistema de la estacion terrena fija; en la realidad varia
  con la elevacion (mas ruido de la Tierra a baja elevacion).
- Se asume un unico enlace punto a punto; no se modela contencion de la red
  de estaciones ni Doppler (relevante para el diseno del receptor, no para
  el balance de potencia).
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass

C_LIGHT = 299792458.0  # m/s
K_BOLTZMANN_DBW_HZ = -228.6  # 10*log10(1.380649e-23), dBW/K/Hz


@dataclass
class LinkBudgetConfig:
    freq_hz: float = 437.5e6  # UHF, banda de radioaficionados tipica en CubeSats
    tx_power_w: float = 2.0   # 33 dBm RF, EnduroSat UHF Transceiver II (potencia mas alta configurable);
                              # el consumo de bus correspondiente (~8W, ver power_budget.py) refleja la
                              # eficiencia limitada del PA de clase C/D en UHF a esta potencia
    tx_line_loss_db: float = 1.0
    tx_antenna_gain_dbi: float = 2.0   # dipolo/monopolo desplegable
    rx_antenna_gain_dbi: float = 14.0  # Yagi de estacion terrena, orden de magnitud tipico
    rx_line_loss_db: float = 1.0
    system_noise_temp_k: float = 500.0  # estacion terrena UHF tipica (LNA + ruido de antena)
    pointing_loss_db: float = 1.0
    atmospheric_loss_db: float = 0.5
    implementation_loss_db: float = 1.0
    data_rate_bps: float = 9600.0
    required_eb_n0_db: float = 9.6  # BPSK + FEC convolucional r=1/2, BER=1e-5 (orden de magnitud SMAD)
    link_margin_target_db: float = 3.0


def free_space_path_loss_db(distance_m: float, freq_hz: float) -> float:
    return 20 * np.log10(4 * np.pi * distance_m * freq_hz / C_LIGHT)


def link_budget(cfg: LinkBudgetConfig, distance_km: float) -> dict:
    distance_m = distance_km * 1000.0
    eirp_dbw = 10 * np.log10(cfg.tx_power_w) - cfg.tx_line_loss_db + cfg.tx_antenna_gain_dbi
    fspl_db = free_space_path_loss_db(distance_m, cfg.freq_hz)

    total_losses_db = (fspl_db + cfg.pointing_loss_db + cfg.atmospheric_loss_db
                        + cfg.rx_line_loss_db + cfg.implementation_loss_db)

    pr_dbw = eirp_dbw - total_losses_db + cfg.rx_antenna_gain_dbi

    c_n0_dbhz = pr_dbw - (K_BOLTZMANN_DBW_HZ + 10 * np.log10(cfg.system_noise_temp_k))
    eb_n0_db = c_n0_dbhz - 10 * np.log10(cfg.data_rate_bps)
    margin_db = eb_n0_db - cfg.required_eb_n0_db

    return {
        "distance_km": distance_km,
        "eirp_dbw": eirp_dbw,
        "fspl_db": fspl_db,
        "pr_dbw": pr_dbw,
        "c_n0_dbhz": c_n0_dbhz,
        "eb_n0_db": eb_n0_db,
        "link_margin_db": margin_db,
        "closes_with_target_margin": margin_db >= cfg.link_margin_target_db,
    }


def max_supportable_data_rate_bps(cfg: LinkBudgetConfig, distance_km: float) -> float:
    """Despeja la tasa de datos maxima que cierra el enlace con el margen
    objetivo, a la distancia dada."""
    base = link_budget(cfg, distance_km)
    eb_n0_at_current_rate = base["eb_n0_db"]
    available_db = eb_n0_at_current_rate - cfg.required_eb_n0_db - cfg.link_margin_target_db
    return cfg.data_rate_bps * 10 ** (available_db / 10)


if __name__ == "__main__":
    from orbit import max_slant_range_km

    cfg = LinkBudgetConfig()
    altitude_km = 500.0

    for min_el in (10.0, 20.0, 40.0, 90.0):
        d = max_slant_range_km(altitude_km, min_el) if min_el < 90 else altitude_km
        res = link_budget(cfg, d)
        print(f"elev_min={min_el:4.0f} deg, dist={d:7.1f} km -> "
              f"Pr={res['pr_dbw']:6.1f} dBW, Eb/N0={res['eb_n0_db']:5.1f} dB, "
              f"margen={res['link_margin_db']:+5.1f} dB "
              f"({'CIERRA' if res['closes_with_target_margin'] else 'NO CIERRA'})")

    d_worst = max_slant_range_km(altitude_km, 10.0)
    rate = max_supportable_data_rate_bps(cfg, d_worst)
    print(f"\nTasa de datos maxima sostenible a {d_worst:.0f} km "
          f"(elev=10 deg, margen>=3dB): {rate:.0f} bps")
