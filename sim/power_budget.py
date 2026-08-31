"""
Balance energetico orbita-a-orbita para el 3U (EPS + paneles solares + bateria).

El bus (EPS, bateria, paneles, OBC, radio) se modela con componentes
comerciales reales tipicos de un 3U "clasico", ya que la parte novedosa de
esta mision es el payload (fotodiodos UV), no el bus. Los valores de
consumo del payload siguen siendo un placeholder de diseno (ver mas abajo)
hasta que se cierre el circuito de acondicionamiento de los fotodiodos.

Metodologia y valores citados:
- Wertz & Larson, SMAD, cap. 11 (estructura del presupuesto de potencia).
- EPS: GomSpace NanoPower P31u datasheet -- consumo propio del EPS ~250 mW,
  eficiencia promedio del convertidor de entrada (paneles->bus) ~93%.
  https://gomspace.com/shop/subsystems/powersupplies/nanopower-p31u.aspx
- Bateria: GomSpace NanoPower BP4 -- pack Li-ion 4 celdas, 38.5 Wh.
- Paneles solares: EnduroSat 3U Solar Panel / ISISpace Solar Panels --
  celdas GaAs triple-junction ~30% eficiencia BOL, tolerancia a radiacion
  citada por ISIS de al menos 2 anios en LEO.
  https://www.endurosat.com/products/3u-solar-panel/
  https://www.cubesatshop.com/wp-content/uploads/2016/06/ISIS-Solar-Panels-Brochure-v1.pdf
- OBC (STM32L4, familia de bajo consumo): modo Run ~100-131 uA/MHz, modo
  Low-Power Run ~130-170 uA a 1 MHz (@3.0-3.6V). AN4621 "STM32L4 and
  STM32L4+ ultra-low-power features overview" (STMicroelectronics).
  https://www.st.com/resource/en/application_note/an4621-stm32l4-and-stm32l4-ultralowpower-features-overview-stmicroelectronics.pdf
- Radio UHF: EnduroSat UHF Transceiver II -- ~1.2 W tipico en Rx/idle,
  ~8 W tipico en Tx a la potencia RF mas alta (33 dBm / 2W RF, PA con
  eficiencia limitada tipica de clase C/D en UHF).
  https://www.endurosat.com/products/uhf-transceiver-ii/

*** PLACEHOLDER DE DISENO (payload) ***
El consumo del payload (fotodiodos + TIA) NO viene de un datasheet
especifico porque es justamente lo que se esta disenando; el valor puesto
aqui es un orden de magnitud tipico de un par de fotodiodos + amplificador
de transimpedancia de bajo consumo (ver sim/ozone_retrieval.py para el
modelo de ruido del sensor). Debe reemplazarse por el consumo real medido
del circuito una vez definido el fotodiodo y el TIA elegidos.

LIMITACIONES:
- Generacion solar promediada por orbita (no se simula la actitud real del
  satelite); se usa un factor de "cosine loss" promedio configurable para
  aproximar paneles body-mounted sin apuntamiento activo al Sol. Un panel
  desplegable tipo EnduroSat/ISIS bajo incidencia normal directa entrega
  del orden de 8 W por panel (BOL), usado aqui solo como cota superior de
  sanity-check, no como configuracion por defecto (se asume body-mounted).
- Degradacion de celdas por radiacion modelada como una tasa anual
  constante; en la realidad depende del espectro de radiacion acumulada
  (TID) especifico de la orbita.
- No se modela variacion de eficiencia con temperatura del panel.
- La bateria se modela como un integrador simple de energia con eficiencia
  de carga/descarga constante; no incluye efectos de C-rate, temperatura
  ni envejecimiento electroquimico.
- El consumo propio del EPS (bus_overhead_w) se modela como constante;
  en la realidad varia levemente con la carga total conmutada.
"""

from __future__ import annotations

from dataclasses import dataclass

SOLAR_CONSTANT_W_M2 = 1361.0  # AM0, W/m^2


@dataclass
class SolarPanelConfig:
    cell_efficiency_bol: float = 0.30  # GaAs triple-junction, EnduroSat/ISIS 3U panels, BOL
    packing_factor: float = 0.85  # fraccion de area cubierta por celdas
    area_m2: float = 0.03 * 0.1 * 4 + 0.01  # 4 caras laterales de 3U (0.03x0.1 m) + 1 cara superior aprox (body-mounted)
    cosine_loss_factor: float = 0.55  # promedio para body-mounted sin apuntamiento activo al Sol
    annual_degradation: float = 0.02  # 2%/anio, orden de magnitud tipico por TID en LEO (ISIS cita >=2 anios de tolerancia)

    def power_w(self, years_in_orbit: float = 0.0) -> float:
        degradation = (1 - self.annual_degradation) ** years_in_orbit
        eff = self.cell_efficiency_bol * self.packing_factor * degradation
        return SOLAR_CONSTANT_W_M2 * self.area_m2 * eff * self.cosine_loss_factor


@dataclass
class LoadProfile:
    """Consumo (W) por modo de operacion. Bus = componentes comerciales
    citados arriba; payload = placeholder de diseno (ver docstring)."""
    bus_overhead_w: float = 0.25       # EPS (GomSpace NanoPower P31u), siempre activo
    obc_idle_w: float = 0.0006         # STM32L4 en Low-Power Run ~150 uA @ 3.3-3.6V (AN4621)
    obc_active_w: float = 0.006        # STM32L4 en Run @ ~10 MHz muestreando ADC (~1.2mA @ 3.3-3.6V, AN4621)
    payload_w: float = 0.03            # PLACEHOLDER: fotodiodos + TIA, ver nota de diseno arriba
    comms_idle_w: float = 1.2          # EnduroSat UHF Transceiver II, tipico en Rx/idle
    comms_tx_w: float = 8.0            # EnduroSat UHF Transceiver II, tipico en Tx (33 dBm RF)


@dataclass
class BatteryConfig:
    capacity_wh: float = 38.5   # GomSpace NanoPower BP4, pack Li-ion 4 celdas
    max_dod: float = 0.4        # profundidad de descarga maxima recomendada para Li-ion, orden de magnitud SMAD
    charge_efficiency: float = 0.93   # eficiencia promedio del convertidor de entrada del P31u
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

    p_idle = loads.bus_overhead_w + loads.obc_idle_w + loads.comms_idle_w
    p_science = loads.bus_overhead_w + loads.obc_active_w + loads.payload_w + loads.comms_idle_w
    p_downlink = loads.bus_overhead_w + loads.obc_active_w + loads.comms_tx_w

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
