# Datalogger ambiental

Coleta de **temperatura, umidade e pressão** num Raspberry Pi, gravando os dados em CSV na própria placa. Feito para funcionar sem rede: a coleta continua mesmo sem conexão, e os arquivos podem ser copiados depois para análise.

## Como funciona

- A cada 2 segundos, lê o **BMP280** (temperatura, pressão e altitude estimada) e o **DHT22** (temperatura e umidade).
- Grava uma linha por leitura em `data/raw_AAAA-MM-DD.csv` (um arquivo por dia).
- Registra eventos e erros em `log/raw_AAAA-MM-DD.txt`.
- Se um sensor falha, o erro vai para o log, o LED pisca e a coleta segue com o outro sensor.

Colunas do CSV:

```text
bmp280_timestamp, bmp280_temperature, bmp280_pressure, bmp280_altitude,
dht22_timestamp, dht22_temperature, dht22_humidity
```

## Hardware

| Componente | Ligação |
| --- | --- |
| BMP280 | I²C (SDA/SCL), endereço `0x76` |
| DHT22 | dados no GPIO10 |
| LED de status | GPIO26 |

O mapa de pinos do Raspberry Pi está em `pinout/GPIO-Pinout-Diagram.png`.

## Instalação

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

## Uso

```bash
source venv/bin/activate
python datalogger.py
```

Para parar, `Ctrl+C`. Os scripts em `scripts/` ajudam no dia a dia da placa (mapa de pinos, reiniciar e desligar).

## Tecnologia

Python 3, Adafruit Blinka (`board`), `adafruit-circuitpython-bmp280`, `adafruit-circuitpython-dht` e `RPi.GPIO`.

## Status

Protótipo funcional, usado para testes de coleta offline.
