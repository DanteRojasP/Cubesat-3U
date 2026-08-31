"""
Simulacion de la cadena fotodiodo UV -> estimacion de columna total de ozono
(en Dobson Units), usando el metodo de absorcion diferencial de dos
longitudes de onda (tecnica tipo Dobson AD-pair / DOAS simplificado).

Fisica (ley de Beer-Lambert-Bouguer para dos canales lambda1, lambda2):

    I(lambda) = I0(lambda) * exp[-(alpha_R(lambda) * m_R + sigma_O3(lambda) * m_O3 * X)]

donde X es la columna total de ozono (moleculas/cm^2), m_O3 y m_R son masas
de aire (air mass factors) para la trayectoria oblicua del ozono y de
Rayleigh, sigma_O3 es la seccion eficaz de absorcion del ozono y alpha_R es
el coeficiente de dispersion Rayleigh. Restando los log en dos longitudes de
onda se cancela I0 y gran parte del ruido de banda ancha:

    Delta log(I0/I) = (sigma_O3(l1)-sigma_O3(l2)) * m_O3 * X + terminos Rayleigh

Referencias:
- Dobson, G.M.B. (1957), tecnica AD-pair clasica (pares de longitud de onda
  ~305.5/325.4 nm en la banda Huggins de absorcion del ozono).
- Komhyr et al., WMO/GAW reports sobre la calibracion del espectrofotometro
  Dobson.
- Bass & Paur (1985) / IGACO, secciones eficaces de absorcion del ozono en
  la banda Huggins (200-350 nm), tambien disponibles en la base HITRAN.

*** CAUTION / LIMITACION IMPORTANTE ***
Los valores de sigma_O3 y alpha_R usados abajo son ORDENES DE MAGNITUD
tomados de memoria de la literatura de la banda Huggins y DEBEN verificarse
contra una tabla primaria (HITRAN, Bass-Paur 1985, o WMO/GAW Report No. 40)
antes de usarse para dimensionar un instrumento real. Se dejan como
constantes explicitas y documentadas para facilitar ese reemplazo.

LIMITACIONES ADICIONALES:
- Los fotodiodos UV comerciales de bajo costo (ej. familia GUVA/GUVC) son de
  banda ancha; para replicar el metodo AD-pair se requieren filtros
  interferenciales estrechos (~1-2 nm FWHM) delante de cada fotodiodo, o un
  fotodiodo con respuesta espectral intrinsecamente angosta. Esto no esta
  modelado a nivel de filtro optico aqui, solo a nivel de "canal efectivo".
- No se modela la dependencia de la seccion eficaz con la temperatura
  estratosferica (el coeficiente de Bass-Paur tiene un termino termico).
- Se ignora la dispersion por aerosoles/nubes (relevante para mediciones
  nadir, menos para geometrias tipo "solar occultation" u ocultacion
  estelar que evitan la columna troposferica).
- El ruido del fotodiodo se modela como shot noise + ruido termico del
  amplificador de transimpedancia (TIA); no incluye ruido 1/f ni deriva
  termica del propio fotodiodo.
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass

DU_TO_MOLEC_CM2 = 2.6867e16  # 1 DU = 2.6867e16 moleculas/cm^2 (definicion estandar)

# --- Constantes espectrales (ver CAUTION arriba: verificar contra HITRAN/Bass-Paur) ---
LAMBDA_1_NM = 305.5  # banda "fuertemente absorbida" por ozono (par A de Dobson)
LAMBDA_2_NM = 325.4  # banda "debilmente absorbida" (referencia)
SIGMA_O3_1_CM2 = 9.7e-19   # seccion eficaz aproximada a 305.5 nm, banda Huggins
SIGMA_O3_2_CM2 = 1.3e-20   # seccion eficaz aproximada a 325.4 nm
ALPHA_RAYLEIGH_1 = 0.128   # coeficiente Rayleigh aprox. (atm-cm^-1), orden de magnitud
ALPHA_RAYLEIGH_2 = 0.092


@dataclass
class PhotodiodeChannel:
    responsivity_a_w: float = 0.15  # A/W tipico de fotodiodo Si en UV-B, orden de magnitud
    dark_current_a: float = 1e-11   # 10 pA, tipico de fotodiodos de area pequenya
    tia_feedback_ohm: float = 1e8   # amplificador de transimpedancia, 100 Mohm
    tia_noise_density_v_sqrthz: float = 20e-9  # ruido de tension del opamp, orden de magnitud
    bandwidth_hz: float = 10.0      # ancho de banda efectivo tras integracion/filtrado
    q_electron: float = 1.602176634e-19
    temp_k: float = 300.0
    k_boltzmann: float = 1.380649e-23

    def measure(self, irradiance_w_cm2: float, area_cm2: float = 0.01, rng: np.random.Generator = None) -> float:
        """Devuelve la corriente medida (A), con shot noise + ruido termico del TIA."""
        rng = rng or np.random.default_rng()
        p_incident_w = irradiance_w_cm2 * area_cm2
        i_signal = self.responsivity_a_w * p_incident_w + self.dark_current_a

        # Shot noise (A, rms) sobre el ancho de banda efectivo
        i_shot_std = np.sqrt(2 * self.q_electron * i_signal * self.bandwidth_hz)
        # Ruido termico de la resistencia de realimentacion (Johnson-Nyquist)
        i_johnson_std = np.sqrt(4 * self.k_boltzmann * self.temp_k * self.bandwidth_hz / self.tia_feedback_ohm)
        # Ruido de tension del opamp referido a la salida, convertido a corriente equivalente
        i_opamp_std = self.tia_noise_density_v_sqrthz * np.sqrt(self.bandwidth_hz) / self.tia_feedback_ohm

        i_noise_std = np.sqrt(i_shot_std ** 2 + i_johnson_std ** 2 + i_opamp_std ** 2)
        return i_signal + rng.normal(0.0, i_noise_std)


def solar_irradiance_toa_w_cm2(lambda_nm: float) -> float:
    """Irradiancia solar de referencia extraterrestre en una banda estrecha
    alrededor de lambda_nm, orden de magnitud tomado de espectros solares
    tipo ASTM E490 en la banda Huggins UV-B (~0.1-0.4 W/m^2/nm ahi).
    CAUTION: valor aproximado, reemplazar por el espectro ASTM E490 real
    integrado sobre el ancho de banda del filtro elegido."""
    spectral_irradiance_w_m2_nm = 0.6  # W/m^2/nm, orden de magnitud en 300-330nm
    filter_bandwidth_nm = 2.0
    irradiance_w_m2 = spectral_irradiance_w_m2_nm * filter_bandwidth_nm
    return irradiance_w_m2 * 1e-4  # W/cm^2


def forward_model(toc_du: float, sza_deg: float = 30.0) -> tuple[float, float]:
    """Dado el ozono real (DU) y el angulo cenital solar, devuelve la
    irradiancia UV en superficie/orbita en los dos canales (W/cm^2),
    aplicando Beer-Lambert. sza_deg se usa como proxy simplificado del air
    mass factor (m = 1/cos(sza)), valido para sza moderados (< ~70 deg)."""
    x_molec_cm2 = toc_du * DU_TO_MOLEC_CM2
    air_mass = 1.0 / np.cos(np.radians(sza_deg))

    tau1 = SIGMA_O3_1_CM2 * x_molec_cm2 * air_mass
    tau2 = SIGMA_O3_2_CM2 * x_molec_cm2 * air_mass

    i0_1 = solar_irradiance_toa_w_cm2(LAMBDA_1_NM)
    i0_2 = solar_irradiance_toa_w_cm2(LAMBDA_2_NM)

    i1 = i0_1 * np.exp(-tau1)
    i2 = i0_2 * np.exp(-tau2)
    return i1, i2


def retrieve_toc_du(i1_w_cm2: float, i2_w_cm2: float, sza_deg: float = 30.0) -> float:
    """Inversion: a partir de las irradiancias medidas en los dos canales,
    estima la columna total de ozono en DU (metodo AD-pair)."""
    i0_1 = solar_irradiance_toa_w_cm2(LAMBDA_1_NM)
    i0_2 = solar_irradiance_toa_w_cm2(LAMBDA_2_NM)
    air_mass = 1.0 / np.cos(np.radians(sza_deg))

    delta_log = np.log(i0_1 / i1_w_cm2) - np.log(i0_2 / i2_w_cm2)
    delta_sigma = SIGMA_O3_1_CM2 - SIGMA_O3_2_CM2
    x_molec_cm2 = delta_log / (delta_sigma * air_mass)
    return x_molec_cm2 / DU_TO_MOLEC_CM2


def monte_carlo_retrieval_error(true_toc_du: float, sza_deg: float, n_samples: int = 2000,
                                 seed: int = 42) -> dict:
    rng = np.random.default_rng(seed)
    ch1 = PhotodiodeChannel()
    ch2 = PhotodiodeChannel()

    i1_true, i2_true = forward_model(true_toc_du, sza_deg)

    retrieved = []
    for _ in range(n_samples):
        i1_meas = ch1.measure(i1_true, rng=rng) / ch1.responsivity_a_w
        i2_meas = ch2.measure(i2_true, rng=rng) / ch2.responsivity_a_w
        if i1_meas <= 0 or i2_meas <= 0:
            continue
        retrieved.append(retrieve_toc_du(i1_meas, i2_meas, sza_deg))

    retrieved = np.array(retrieved)
    return {
        "true_toc_du": true_toc_du,
        "mean_retrieved_du": float(np.mean(retrieved)),
        "bias_du": float(np.mean(retrieved) - true_toc_du),
        "std_du": float(np.std(retrieved)),
        "n_valid": len(retrieved),
    }


if __name__ == "__main__":
    for toc in (250.0, 300.0, 350.0):
        for sza in (20.0, 50.0):
            res = monte_carlo_retrieval_error(toc, sza, n_samples=2000)
            print(f"TOC real={toc:.0f} DU, SZA={sza:.0f} deg -> "
                  f"recuperado={res['mean_retrieved_du']:.1f} DU "
                  f"(bias={res['bias_du']:+.1f}, sigma={res['std_du']:.1f}, n={res['n_valid']})")
