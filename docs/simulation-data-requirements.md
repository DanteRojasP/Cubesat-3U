# Datos requeridos para las simulaciones en Python

Este documento lista, por subsistema, los parámetros y fuentes de datos que hay que investigar
antes de escribir las simulaciones en Python del CubeSat 3U de observación de ozono estratosférico.
La idea es tener todos los insumos numéricos listos para modelar: órbita/contactos, energía,
payload (UV/ozono), comunicaciones y manejo de datos a bordo.

## 1. Órbita y ventanas de contacto (propagación orbital)

Necesario para simular pases sobre estaciones terrenas, iluminación solar/eclipses y geometría de
observación.

- **Elementos orbitales (TLE) o parámetros de diseño de órbita**: altitud (típico 400–600 km SSO
  o LEO), inclinación, excentricidad (~0 para CubeSats), RAAN, hora local del nodo ascendente
  (LTAN) si es heliosíncrona.
- **Fecha de lanzamiento / época de referencia** para propagar TLEs (afecta la posición inicial).
- **Ubicación(es) de estación(es) terrena(s)**: latitud, longitud, altitud, y ángulo mínimo de
  elevación de contacto (típico 5–10°).
- **Modelo de propagación**: SGP4 (biblioteca `sgp4` o `skyfield`/`poliastro` en Python).
- **Duración de vida orbital / decaimiento** (si se quiere estimar vida útil): coeficiente
  balístico, densidad atmosférica (modelo NRLMSISE-00), área/masa del satélite.
- **Datos de eclipse solar**: para cruzar con presupuesto energético (fracción de órbita en
  sombra según altitud/inclinación/estación del año).

Fuentes: Celestrak (TLEs de referencia), NASA/ESA mission design guides, poliastro/skyfield docs.

## 2. Presupuesto energético (power budget)

- **Generación solar**:
  - Área efectiva y disposición de paneles solares en las 6 caras de un 3U (normalmente
    desplegables o body-mounted).
  - Eficiencia de celdas solares (GaAs triple-junction típico ~28–30%; Si ~18–20%).
  - Factor de degradación por radiación/temperatura a lo largo de la misión.
  - Ángulo de incidencia solar promedio según modo de apuntamiento (nadir-pointing, sun-pointing,
    detumbled/tumbling).
- **Almacenamiento de energía**:
  - Capacidad de batería (Wh), tecnología (Li-ion típico en CubeSats), profundidad de descarga
    máxima recomendada, ciclos de vida.
  - Eficiencia de carga/descarga y del regulador (PCU/EPS).
- **Consumo por subsistema** (modos de operación: standby, adquisición científica, transmisión):
  - OBC: consumo activo/idle (mA @ voltaje de bus, ej. 3.3V/5V).
  - Payload UV (sensores + acondicionamiento): consumo en modo medición vs. reposo.
  - Comunicaciones: consumo en TX (pico) vs RX/idle.
  - ADCS (si aplica apuntamiento activo): consumo de ruedas de reacción/magnetorquers.
- **Perfil de operación temporal**: duty cycle de cada modo por órbita, para integrar energía
  generada vs. consumida por órbita (balance energético).

Fuentes: datasheets de componentes candidatos (EPS, baterías, celdas solares comerciales para
CubeSat, p.ej. GomSpace, ClydeSpace, ISISpace), papers de presupuesto energético de misiones 3U
similares.

## 3. Payload: sensores UV y estimación de ozono

- **Especificaciones de sensores UV candidatos**:
  - Rango espectral (UV-B: 280–315 nm, UV-C: 100–280 nm) y resolución espectral si es
    espectrómetro, o bandas si es radiómetro de banda ancha/estrecha.
  - Responsividad, rango dinámico, relación señal-ruido (SNR), tiempo de integración.
  - Consumo eléctrico, interfaz de salida (analógica/I2C/SPI), tasa de muestreo.
- **Modelo físico para columna total de ozono (Dobson Units)**:
  - Método tipo Dobson/Brewer o algoritmo simplificado tipo BUV/TOMS: relación entre absorción UV
    diferencial (razón de irradiancias en pares de longitudes de onda) y columna de ozono.
  - Coeficientes de absorción del ozono (sección eficaz) en función de longitud de onda
    (base de datos HITRAN o tablas de la referencia Bass–Paur).
  - Datos de irradiancia solar de referencia extraterrestre (TSI/espectro solar de referencia,
    ej. ASTM E490 o modelos tipo TSIS).
- **Variables adicionales mencionadas en el abstract**:
  - Temperatura estratosférica: requiere sensor/proxy o dato de reanálisis para validar/calibrar.
  - NOx y compuestos halogenados: si no hay sensor químico embarcado, definir si se estiman por
    proxy (correlación con UV) o se excluyen de la simulación y solo se dejan como variables de
    diseño futuro.
- **Datos de validación/referencia**: mediciones de ozono de satélites operativos (ej. Aura/OMI,
  Sentinel-5P/TROPOMI, Suomi NPP/OMPS) o estaciones terrestres (redes Dobson/Brewer, WOUDC) para
  comparar contra la salida simulada.

Fuentes: NASA Ozone Watch, WOUDC (World Ozone and UV Data Centre), ESA Copernicus/Sentinel-5P,
HITRAN spectral database, datasheets de sensores UV comerciales (ej. Hamamatsu, AMS, Vishay).

## 4. Enlace de comunicaciones (link budget)

- **Banda y frecuencia de operación** (UHF/VHF para telemetría, S-band para downlink de datos,
  típico en 3U).
- **Potencia de transmisión (Tx power)** del transceptor candidato.
- **Ganancia de antenas** (satélite: dipolo/patch; tierra: Yagi/parabólica) y pérdidas de
  polarización.
- **Tasa de datos (bps)** soportada por el enlace y modulación/codificación (ej. GMSK, FSK,
  codificación de canal tipo convolucional/Reed-Solomon).
- **Presupuesto de pérdidas**: distancia máxima slant range (según elevación mínima y altitud),
  pérdidas de espacio libre, atmosféricas, de apuntamiento, margen de enlace requerido (dB).
- **Figura de mérito de la estación terrena (G/T)** y temperatura de ruido del sistema.
- **Ventanas de contacto por órbita**: duración típica de pase (minutos) y número de pases/día
  sobre la(s) estación(es) — se obtiene cruzando con el punto 1 (propagación orbital).

Fuentes: datasheets de transceptores CubeSat (ej. AstroDev, ISISpace, GomSpace), ITU-R
recomendaciones de propagación, ecuaciones estándar de link budget (Wertz, "Space Mission
Analysis and Design").

## 5. Procesamiento y almacenamiento de datos a bordo (OBC)

- **Volumen de datos generado por adquisición científica**: resolución/tamaño de cada medición
  UV, tasa de muestreo, metadatos (timestamp, posición GPS/estimada, temperatura).
- **Capacidad de almacenamiento** (memoria flash/SD candidata) y política de buffer circular.
- **Tasa de generación de datos vs. tasa de downlink**: para dimensionar cuántas órbitas de
  ciencia se pueden bajar por pase de contacto (relaciona los puntos 3 y 4).
- **Compresión/preprocesamiento a bordo** (si aplica): factor de reducción de datos esperado.
- **Especificaciones del microcontrolador/OBC candidato**: velocidad de reloj, RAM, consumo,
  interfaces disponibles para el sensor UV (relevante también para el diseño de la PCB de
  interfaz sensor–OBC).

Fuentes: datasheets de OBCs comerciales para CubeSat (ej. ISISpace OBC, Pumpkin, GomSpace NanoMind),
datasheets de memorias flash/SD industriales (rango de temperatura y radiación tolerada).

## Resumen: mapeo dato → simulación Python

| Simulación | Librerías sugeridas | Datos clave de este documento |
|---|---|---|
| Propagación orbital y contactos | `sgp4`, `skyfield`, `poliastro` | Sección 1 |
| Balance energético por órbita | `numpy`, `pandas` (integración numérica) | Secciones 1 (eclipses) y 2 |
| Estimación de ozono a partir de señal UV | `numpy`, `scipy` (ajuste de curvas) | Sección 3 |
| Link budget y presupuesto de datos | `numpy` | Secciones 4 y 5 |

## Próximos pasos sugeridos

1. Elegir componentes candidatos concretos (sensor UV, MCU/OBC, EPS, transceptor, batería) para
   fijar valores numéricos en vez de rangos.
2. Definir la órbita objetivo (altitud, inclinación) y estación(es) terrena(s) de referencia.
3. Con estos datos, implementar los módulos de simulación en Python (uno por subsistema) y un
   script que integre resultados por órbita/día para validar los márgenes de energía y datos.
