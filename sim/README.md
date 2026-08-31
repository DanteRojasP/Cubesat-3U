# Simulaciones (Python) — CubeSat 3U de monitoreo de ozono

Este directorio contiene las simulaciones "full software" mencionadas en el abstract
(órbita, energía, payload UV→ozono y comunicaciones), complementarias al hardware que se
diseña aparte en PCB (fotodiodos UV + interfaz con el STM32 del OBC).

**Enfoque:** el bus (EPS, batería, paneles solares, OBC, radio) es esencialmente el de un 3U
clásico, así que en `power_budget.py` se usan valores de datasheets reales de componentes
comerciales típicos de este tipo de misión (GomSpace, EnduroSat, ISISpace, STM32L4) en vez de
diseñarlo desde cero. Lo único genuinamente nuevo — y donde vale la pena poner el esfuerzo de
modelado detallado — es el payload de fotodiodos UV, cubierto en `ozone_retrieval.py`.

## Cómo correr

```bash
pip install -r requirements.txt
python3 orbit.py              # pases y eclipse (un día)
python3 seasonal_analysis.py  # variación de eclipse/pases a lo largo de un año
python3 orbit_decay.py        # vida orbital por arrastre atmosférico
python3 power_budget.py       # balance energético por órbita
python3 ozone_retrieval.py    # cadena fotodiodo -> columna de ozono (Monte Carlo)
python3 link_budget.py        # presupuesto de enlace UHF
python3 data_budget.py        # ciencia generada vs. capacidad de downlink por día
```

Todos los módulos son ejecutables de forma independiente y también importables entre sí
(`data_budget.py` usa `orbit.py` y `link_budget.py`, `power_budget.py` usa `orbit.py`).

## Papers de referencia (acceso abierto)

Para cada subsistema, así fue como equipos reales atacaron el mismo problema — vale la pena
leerlos antes de tocar las constantes de los módulos:

**Órbita / propagación / SGP4 (para comparar con la propagación de dos cuerpos + J2 de `orbit.py`):**
- Vallado, D. & Crawford, P. (2006 y ediciones posteriores), *"Revisiting Spacetrack Report #3"*
  — el paper de referencia del modelo SGP4 usado en casi todo el software de propagación
  orbital open source. Ampliamente citado/reproducido; buscar copias open access con ese título
  exacto (p.ej. vía AIAA/celestrak.org).
- Honors thesis, *"Energy Analysis and Orbit Simulation"* (Univ. of Dayton eCommons, open
  access), simulación de órbitas heliosíncronas noon/midnight para CubeSats:
  https://core.ac.uk/download/pdf/232846052.pdf
- *"Improved Orbital Propagator Integrated with SGP4"* (AIAA/Utah State SmallSat Conference,
  open access), aplicado a un CubeSat real (QuakeSat):
  https://digitalcommons.usu.edu/cgi/viewcontent.cgi?article=5067&context=smallsat

**Pases / ventanas de contacto con estación terrena:**
- *"CubeSat quantum communications mission"* (arXiv, open access) — reporta ~150
  oportunidades de contacto en 12 meses con ~6 min de duración promedio, buen punto de
  comparación con los resultados de `orbit.py`/`seasonal_analysis.py`:
  https://arxiv.org/pdf/1704.08707
- *"Optimal Ground Station Selection for Low-Earth Orbiting Satellites"* (arXiv, open access):
  https://arxiv.org/pdf/2410.16282
- *"Free-Placement Optimization of Ground Station Locations for Low-Earth Orbit Satellites"*
  (arXiv, open access): https://arxiv.org/pdf/2606.12667

**Vida orbital / decaimiento por arrastre atmosférico (para `orbit_decay.py`):**
- Brito, T.P. et al. (2015), *"Study of the decay time of a CubeSat type satellite considering
  perturbations due to the Earth's oblateness and atmospheric drag"*, J. Phys.: Conf. Series
  641, 012026, open access: https://s3vi.ndc.nasa.gov/ssri-kb/static/resources/Brito_2015_J._Phys.__Conf._Ser._641_012026.pdf
- Sang, J. et al., *"Atmospheric density uncertainty effects on the orbital lifetime estimation
  for CubeSats at LEO"*, arXiv, open access — la referencia correcta para reemplazar el modelo
  exponencial simplificado de `orbit_decay.py` por algo mas riguroso (NRLMSISE-00/JB2008):
  https://arxiv.org/pdf/1709.09128

**Payload UV / fotodiodos para variables climáticas (incluye ozono):**
- Meftah, M. et al. (2020), *"UVSQ-SAT, a Pathfinder CubeSat Mission for Observing Essential
  Climate Variables"*, Remote Sensing 12(1):92. MDPI, open access:
  https://www.mdpi.com/2072-4292/12/1/92
- Meftah, M. et al. (2021), *"The UVSQ-SAT/INSPIRESat-5 CubeSat Mission: First In-Orbit
  Results"*, Remote Sensing 13(8):1449. MDPI, open access:
  https://www.mdpi.com/2072-4292/13/8/1449
  (Payload real basado en termopilas + 4 fotodiodos, banda UV/visible, muy cercano a lo que
  estás construyendo con fotodiodos + STM32.)
- CubeMAP consortium, *"CubeSats for monitoring atmospheric processes (CubeMAP)"*, Proc. SPIE
  (PDF institucional, open access): https://centaur.reading.ac.uk/93219/3/12Oct2020CubeMAP_paper_ProcSPIETemplate_A4_v2.pdf
  (Constelación de CubeSats para la atmósfera media, contexto de misión de ozono con múltiples
  satélites pequeños.)

**Columna total de ozono / técnica de absorción diferencial UV (Dobson/DOAS):**
- De Bock, V. et al. (2021), *"Total column ozone measurements by the Dobson intercomparison
  campaign"*, Earth System Science Data 13:4425. Copernicus, open access:
  https://essd.copernicus.org/articles/13/4425/2021/essd-13-4425-2021.pdf
- Van Roozendael, M. et al. (2024), *"The transition to new ozone absorption cross sections for
  Brewer and Dobson total ozone retrieval"*, Atmos. Meas. Tech. 17:2277. Copernicus, open access:
  https://amt.copernicus.org/articles/17/2277/2024/
  (Ambos son la referencia primaria correcta para las secciones eficaces σ(O₃) y coeficientes
  Rayleigh que en `ozone_retrieval.py` están puestos como orden de magnitud — hay que
  reemplazarlos por los valores tabulados de estos papers/HITRAN antes de un diseño final.)

**Presupuesto energético (power budget) de CubeSats en LEO:**
- *"Power Budgeting of LEO Satellites: An Electrical Power System Design for 5G Missions"*,
  IEEE Access / QUB Pure repository, open access PDF:
  https://pure.qub.ac.uk/files/347896477/Power_Budgeting_of_LEO_Satellites_An_Electrical_Power_System_Design_for_5G_Missions.pdf
- *"Implementation of a power simulator for energy balance analysis of a LEO satellite"*
  (3U a 700 km, generación/batería/consumo por modo — misma estructura que `power_budget.py`).
  Buscar por título en ResearchGate/repositorio institucional si el PDF directo no carga.

**Componentes de bus reales usados como valores citados (no de memoria) en `power_budget.py`,
dado que la idea es NO reinventar el bus — solo el payload es lo novedoso de la misión:**
- GomSpace NanoPower P31u (EPS): consumo propio ~250 mW, eficiencia del convertidor de entrada
  ~93%. https://gomspace.com/shop/subsystems/powersupplies/nanopower-p31u.aspx
- GomSpace NanoPower BP4 (batería): pack Li-ion 4 celdas, 38.5 Wh.
- EnduroSat 3U Solar Panel / ISISpace Solar Panels: celdas GaAs triple-junction ~30% BOL,
  tolerancia a radiación citada por ISIS de al menos 2 años en LEO.
  https://www.endurosat.com/products/3u-solar-panel/ ·
  https://www.cubesatshop.com/wp-content/uploads/2016/06/ISIS-Solar-Panels-Brochure-v1.pdf
- STMicroelectronics AN4621, *"STM32L4 and STM32L4+ ultra-low-power features overview"*:
  ~100–131 µA/MHz en modo Run, ~130–170 µA a 1 MHz en Low-Power Run.
  https://www.st.com/resource/en/application_note/an4621-stm32l4-and-stm32l4-ultralowpower-features-overview-stmicroelectronics.pdf
- EnduroSat UHF Transceiver II: ~1.2 W típico en Rx/idle, ~8 W típico en Tx a 33 dBm RF.
  https://www.endurosat.com/products/uhf-transceiver-ii/

**Enlace de comunicaciones (link budget) UHF/VHF:**
- Popescu, O. (2017), *"Power Budgets for CubeSat Radios to Support Ground Communications and
  Inter-Satellite Links"*, open access vía Old Dominion University DigitalCommons:
  https://digitalcommons.odu.edu/cgi/viewcontent.cgi?article=1029&context=engtech_fac_pubs
  (Base directa de las ecuaciones y órdenes de magnitud de Pt/Gt/Gr/Ts usados en
  `link_budget.py`.)

## Resultados de referencia (con los parámetros de ejemplo en cada script)

Órbita SSO a 500 km, inclinación 97.4°, estación terrena en Bogotá, 2026-08-31:

| Simulación | Resultado |
|---|---|
| Periodo orbital | 94.6 min, 15.2 órbitas/día |
| Fracción de eclipse | ~36.6% de la órbita |
| Pases/día sobre estación (elev≥10°) | 4 pases, ~15.3 min de contacto total |
| Balance energético (año 0, componentes reales citados, duty cycle 70/25/5% idle/ciencia/downlink) | +0.92 Wh/órbita (positivo, pero con margen mucho más ajustado que con valores genéricos — el radio UHF en Tx a 8 W domina el consumo) |
| Link budget UHF (peor caso, elev=10°, 1695 km, EnduroSat UHF Transceiver II @33dBm) | margen ~+16.8 dB a 9600 bps (cierra con margen amplio) |
| Datos generados vs. downlink disponible por día | ~0.33 MiB generados vs. ~1.05 MiB de capacidad (3.2x de margen) |
| Variación estacional de eclipse (`seasonal_analysis.py`, 1 día/mes en 2026) | 0% a ~38.4% de la órbita — hay meses con **eclipse nulo** (órbita en "full-sun"), típico de una SSO cerca del LTAN dawn-dusk/solsticio |
| Vida orbital por arrastre (`orbit_decay.py`, densidad atmosférica moderada) | 400 km: ~1.8–6.2 años según orientación (tumbling vs. estabilizado); 500–600 km: >10 años (no reentra en la ventana simulada) |

**Nota sobre el balance energético con componentes reales:** al pasar de valores genéricos a
los datasheets reales del bus (GomSpace P31u/BP4, EnduroSat UHF Transceiver II, STM32L4), el
margen energético por órbita bajó de ~+2.9 Wh a ~+0.92 Wh — el radio UHF en transmisión (8 W,
EnduroSat @33dBm) es, por lejos, la carga dominante del presupuesto, no el payload ni el OBC.
Esto sugiere que conviene evaluar operar el transceptor a menor potencia (24 dBm) cuando el
link budget lo permita (hay ~17 dB de margen de sobra en el peor caso, ver tabla de arriba), o
reducir el duty cycle de downlink, para ampliar el margen energético real de la misión.

**Hallazgo importante de `ozone_retrieval.py`:** con el par de longitudes de onda clásico de
Dobson (305.5/325.4 nm) y las secciones eficaces de orden de magnitud usadas aquí, el canal de
305.5 nm queda casi totalmente absorbido a ángulos cenitales solares altos (SZA=50° da un
espesor óptico ~12, señal prácticamente en el piso de ruido), lo que produce sesgos grandes en
la columna de ozono recuperada (ver salida de `python3 ozone_retrieval.py`). Esto es consistente
con por qué los espectrofotómetros Dobson reales usan tubos fotomultiplicadores de alta
sensibilidad y no fotodiodos simples. **Implicación para el diseño:** para un instrumento basado
en fotodiodos hay que evaluar pares de longitud de onda con menor absorción (más hacia 310-320
nm) o aceptar mayor incertidumbre/menor cobertura de SZA, y de todas formas conviene volver a
correr el Monte Carlo con las secciones eficaces reales (papers de arriba) antes de fijar el
diseño óptico/filtros de los fotodiodos.

## Limitaciones generales (léanse los docstrings de cada módulo para el detalle completo)

- `orbit.py`: órbita circular sin arrastre atmosférico, sombra cilíndrica, Tierra esférica,
  tiempo sideral de baja precisión.
- `power_budget.py`: sin modelo de actitud real, degradación de celdas como tasa anual
  constante, batería como integrador simple de energía.
- `ozone_retrieval.py`: secciones eficaces y coeficientes Rayleigh **aproximados de memoria**,
  deben verificarse contra HITRAN/Bass-Paur/los papers listados arriba antes de cualquier
  decisión de diseño óptico definitiva; no modela filtros ópticos reales ni ruido 1/f.
- `link_budget.py`: ganancias de antena y temperatura de sistema constantes, sin Doppler ni
  variación de Ts con elevación.
- `data_budget.py`: asume tasa de downlink constante al peor caso (elevación mínima) durante
  todo el contacto, es decir, es conservador (el rendimiento real debería ser mayor).
- `seasonal_analysis.py`: muestrea un día representativo por mes (no los 365 días), por lo que
  puede perderse el mínimo/máximo exacto de eclipse; hereda todas las limitaciones de `orbit.py`.
- `orbit_decay.py`: densidad atmosférica (rho0, altura de escala) **aproximada de memoria**,
  sin variación solar/geomagnética ni diurna — debe reemplazarse por NRLMSISE-00/JB2008 real
  (ver paper de Sang et al. arriba) antes de usar la cifra de vida útil operacionalmente; asume
  órbita circular durante todo el decaimiento y no modela la reentrada final en detalle.
