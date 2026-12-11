# Datalogger ambiental offline

Coleta de **temperatura, umidade, pressão e luminosidade** gravada em CSV no próprio equipamento. Feito para funcionar sem rede: a coleta continua mesmo sem conexão, e os arquivos são copiados depois para análise.

Há duas versões:

| Versão | Placa | Onde grava | Pasta |
| --- | --- | --- | --- |
| **Pico** (atual) | Raspberry Pi Pico, CircuitPython | Cartão micro SD + display OLED | [`pico/`](pico/) |
| Raspberry Pi | Raspberry Pi 3 B+ (Linux), Adafruit Blinka | Cartão do sistema | raiz do repositório |

---

## Versão Pico (CircuitPython)

### Como funciona

- A cada 2 segundos lê o **BMP280** (temperatura, pressão, altitude estimada), o **DHT22** (temperatura e umidade), o **LDR** (luz) e a temperatura interna do RP2040.
- Calcula o **índice de calor** (heat index da NOAA) a partir do DHT22.
- Mostra tudo no **OLED SSD1306** de 128×64.
- Grava uma linha por leitura no cartão SD. A cada vez que a placa liga, um arquivo novo: `dados_001.csv`, `dados_002.csv`... (o Pico não tem relógio com bateria, então a data volta a 2000-01-01 em cada boot e não serve para nomear arquivos).
- O arquivo é aberto e fechado a cada linha: se faltar energia, perde-se no máximo a última leitura.
- Se o DHT22 falhar numa leitura (comum nesse sensor), os campos dele ficam vazios e a coleta segue. Se o cartão falhar ou for removido, o OLED avisa e o programa tenta montá-lo de novo.

Colunas do CSV:

```text
uptime_s, data_hora, bmp_temp_c, pressao_hpa, altitude_m,
dht_temp_c, umidade_pct, indice_calor_c, luz_pct, cpu_temp_c
```

`uptime_s` é o tempo desde que a placa ligou; use-o para ordenar as leituras de uma sessão.

### Ligações

| Componente | Pico | Observação |
| --- | --- | --- |
| BMP280 | SDA GP14, SCL GP15 (I2C1) | endereço `0x76`, VCC em 3V3(OUT) |
| OLED SSD1306 128×64 | SDA GP8, SCL GP9 (I2C0) | endereço `0x3C`, barramento separado do BMP280 |
| DHT22 | dados GP16 | VCC em 3V3(OUT) |
| LDR | GP26 (A0) | `3V3 — LDR — GP26 — 10 kΩ — GND` |
| Módulo micro SD | SCK GP10, MOSI GP11, MISO GP12, CS GP13 (SPI1) | VCC em VSYS |

### Estabilidade da alimentação

Sem estes capacitores o display e o SD travavam ou davam leituras falhas:

- **DHT22:** um capacitor de **100 µF** e um de **100 nF** em paralelo entre VCC e GND, junto ao sensor.
- **Módulo SD:** o mesmo par, **100 µF + 100 nF**, junto ao módulo.
- **Linha de 3V3:** um capacitor de **470 µF** na rede de 3,3 V.

### Instalação

1. Instale o CircuitPython 9.x no Pico.
2. Copie para `CIRCUITPY/lib` as bibliotecas do [bundle da Adafruit](https://circuitpython.org/libraries):
   `adafruit_bmp280`, `adafruit_dht`, `adafruit_sdcard`, `adafruit_ssd1306`, `adafruit_framebuf` e `adafruit_bus_device`.
3. Copie o arquivo `font5x8.bin` (vem nos exemplos do `adafruit_framebuf`) para a raiz do `CIRCUITPY`; sem ele o OLED não escreve texto.
4. Copie [`pico/code.py`](pico/code.py) para a raiz do `CIRCUITPY`. A coleta começa sozinha ao ligar a placa.

Os testes de cada sensor separado ficam em [Raspberry-Pi-Tests](https://github.com/gutierrezgpi/Raspberry-Pi-Tests).

---

## Versão Raspberry Pi (Linux)

### Como funciona

- A cada 2 segundos, lê o **BMP280** (temperatura, pressão e altitude estimada) e o **DHT22** (temperatura e umidade).
- Grava uma linha por leitura em `data/raw_AAAA-MM-DD.csv` (um arquivo por dia).
- Registra eventos e erros em `log/raw_AAAA-MM-DD.txt`.
- Se um sensor falha, o erro vai para o log, o LED pisca e a coleta segue com o outro sensor.

Colunas do CSV:

```text
bmp280_timestamp, bmp280_temperature, bmp280_pressure, bmp280_altitude,
dht22_timestamp, dht22_temperature, dht22_humidity
```

### Hardware

| Componente | Ligação |
| --- | --- |
| BMP280 | I²C (SDA/SCL), endereço `0x76` |
| DHT22 | dados no GPIO10 |
| LED de status | GPIO26 |

O mapa de pinos do Raspberry Pi está em `pinout/GPIO-Pinout-Diagram.png`.

### Instalação

No Raspberry Pi OS, a partir da pasta do projeto:

```bash
bash dependencias/installDependencies.sh   # libgpiod2, python3-smbus e i2c-tools
bash dependencias/create_venv.sh           # cria o venv e instala as bibliotecas da Adafruit
```

Confira se os sensores aparecem no barramento I²C e teste cada peça:

```bash
bash scripts/detectar_i2c.sh
source venv/bin/activate
bash teste_hardware.sh   # BMP280, DHT22, LED e dados da placa (CPU, RAM, temperatura)
```

### Uso

```bash
source venv/bin/activate
python datalogger.py
```

Para parar, `Ctrl+C`. Os scripts em `scripts/` ajudam no dia a dia da placa (mapa de pinos, reiniciar e desligar).

### Tecnologia

Python 3, Adafruit Blinka (`board`), `adafruit-circuitpython-bmp280`, `adafruit-circuitpython-dht` e `RPi.GPIO`.

---

## Status

- **Pico:** em validação física (versão com OLED, LDR e cartão SD).
- **Raspberry Pi:** protótipo funcional, usado para testes de coleta offline.
