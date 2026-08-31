"""
Balance energetico orbita-a-orbita para el 3U (EPS + paneles solares + bateria).

Metodologia basada en:
- Wertz & Larson, SMAD, cap. 11 (presupuesto de potencia de naves espaciales).
- Popescu, O. (2017) "Power Budgets for CubeSat Radios to Support Ground
  Communications and Inter-Satellite Links" (valores tipicos de consumo de
  radios UHF de CubeSats en Tx/Rx/idle).
- Datasheets comerciales usados como referencia de orden de magnitud:
  celdas AzurSpace 3G30A (~29.8% BOL), microcontroladores STM32 serie L4
  (bajo consumo, ~decenas de mA en modo activo).

LIMITACIONES:
- Generacion solar promediada por orbita (no se simula la actitud real del
  satelite); se usa un factor de "cosine loss" promedio configurable para
  aproximar paneles body-mounted sin apuntamiento activo al Sol.
- Degradacion de celdas por radiacion modelada como una tasa anual
  constante; en la realidad depende del espectro de radiacion acumulada
  (TID) especifico de la orbita.
- No se modela variacion de eficiencia con temperatura del panel.
- La bateria se modela como un integrador simple de energia con eficiencia
  de carga/descarga constante; no incluye efectos de C-rate, temperatura
  ni envejecimiento electroquimico.
- Los consumos por subsistema son valores tipicos de catalogo, no medidos;
  deben reemplazarse por los datasheets reales de los componentes elegidos.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SOLAR_CONSTANT_W_M2 = 1361.0  # AM0, W/m^2


@dataclass
class SolarPanelConfig:
    cell_efficiency_bol: float = 0.298  # AzurSpace 3G30A, beginning-of-life
    packing_factor: float = 0.85  # fraccion de area cubierta por celdas
    area_m2: float = 0.03 * 0.1 * 4 + 0.01  # 4 caras laterales de 3U (0.03x0.1 m) + 1 cara superior aprox
    cosine_loss_factor: float = 0.55  # promedio para body-mounted sin apuntamiento activo al Sol
    annual_degradation: float = 0.02  # 2%/anio, orden de magnitud tipico por TID en LEO

    def power_w(self, years_in_orbit: float = 0.0) -> float:
        degradation = (1 - self.annual_degradation) ** years_in_orbit
        eff = self.cell_efficiency_bol * self.packing_factor * degradation
        return SOLAR_CONSTANT_W_M2 * self.area_m2 * eff * self.cosine_loss_factor


@dataclass
class LoadProfile:
    """Consumo (W) por modo de operacion."""
    obc_idle_w: float = 0.10   # STM32 en bajo consumo, referencia STM32L4 datasheet
    obc_active_w: float = 0.30  # STM32 muestreando ADC de fotodiodos + logica
    payload_w: float = 0.15    # fotodiodos + acondicionamiento analogico
    comms_idle_w: float = 0.20  # radio UHF en Rx/idle (orden de magnitud Popescu 2017)
    comms_tx_w: float = 2.0     # radio UHF en Tx (~1W RF con ~50% eficiencia de PA)
    adcs_w: float = 0.20        # magnetorquers/detumbling, si aplica


@dataclass
class BatteryConfig:
    capacity_wh: float = 20.0   # p.ej. 2x celdas 18650 en serie/paralelo, tipico 3U
    max_dod: float = 0.4        # profundidad de descarga maxima recomendada (Li-ion)
    charge_efficiency: float = 0.9
    discharge_efficiency: float = 0.95


def orbit_average_generation_w(panel: SolarPanelConfig, eclipse_fraction: float, years_in_orbit: float = 0.0) -> float:
    """Potencia generada promediada en una orbita, asumiendo que no hay
    generacion durante el eclipse (aproximacion de primer orden)."""
    return panel.power_w(years_in_orbit) * (1 - eclipse_fraction)


def energy_balance(panel: SolarPanelConfig, battery: BatteryConfig, loads: LoadProfile,
                    period_s: float, eclipse_fraction: float,
                    duty_cycle: dict, years_in_orbit: float = 0.0) -> dict:
    """duty_cycle: fraccion de la orbita en cada modo, claves:
    'idle', 'science' (payload+obc activo), 'downlink' (comms tx)."""
    assert abs(sum(duty_cycle.values()) - 1.0) < 1e-6, "duty_cycle debe sumar 1"

    p_gen_avg = orbit_average_generation_w(panel, eclipse_fraction, years_in_orbit)
    e_gen_wh = p_gen_avg * period_s / 3600.0

    p_idle = loads.obc_idle_w + loads.comms_idle_w
    p_science = loads.obc_active_w + loads.payload_w + loads.comms_idle_w
    p_downlink = loads.obc_active_w + loads.comms_tx_w

    e_cons_wh = period_s / 3600.0 * (
        duty_cycle.get("idle", 0.0) * p_idle
        + duty_cycle.get("science", 0.0) * p_science
        + duty_cycle.get("downlink", 0.0) * p_downlink
    )

    e_net_wh = e_gen_wh * battery.charge_efficiency - e_cons_wh / battery.discharge_efficiency
    usable_capacity_wh = battery.capacity_wh * battery.max_dod

    return {
        "generation_wh_per_orbit": e_gen_wh,
        "consumption_wh_per_orbit": e_cons_wh,
        "net_wh_per_orbit": e_net_wh,
        "usable_battery_wh": usable_capacity_wh,
        "orbits_of_autonomy_if_no_gen": usable_capacity_wh / (e_cons_wh) if e_cons_wh > 0 else float("inf"),
        "positive_margin": e_net_wh >= 0,
    }


if __name__ == "__main__":
    from orbit import OrbitParams

    panel = SolarPanelConfig()
    battery = BatteryConfig()
    loads = LoadProfile()

    op = OrbitParams(altitude_km=500.0, inclination_deg=97.4, raan0_deg=0.0)
    eclipse_fraction = 0.366  # tomado de la corrida de orbit.py para esta orbita/fecha

    duty_cycle = {"idle": 0.7, "science": 0.25, "downlink": 0.05}

    for years in (0.0, 1.0, 2.0):
        res = energy_balance(panel, battery, loads, op.period_s, eclipse_fraction, duty_cycle, years)
        print(f"--- Anio {years:.0f} en orbita ---")
        print(f"  Generacion:   {res['generation_wh_per_orbit']:.3f} Wh/orbita")
        print(f"  Consumo:      {res['consumption_wh_per_orbit']:.3f} Wh/orbita")
        print(f"  Balance neto: {res['net_wh_per_orbit']:+.3f} Wh/orbita "
              f"({'OK' if res['positive_margin'] else 'DEFICIT'})")
        print(f"  Autonomia sin generacion: {res['orbits_of_autonomy_if_no_gen']:.1f} orbitas")
