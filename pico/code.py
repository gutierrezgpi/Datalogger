"""
Datalogger ambiental offline - Raspberry Pi Pico (CircuitPython)

Lê BMP280, DHT22 e LDR a cada 2 segundos, mostra no OLED SSD1306
e grava uma linha por leitura em CSV no cartão micro SD.

Ligações (ver README):
  BMP280  I2C1  SDA GP14 / SCL GP15  (0x76)
  OLED    I2C0  SDA GP8  / SCL GP9   (0x3C)
  DHT22   dados GP16
  LDR     GP26 (A0), divisor com 10 kΩ
  SD      SPI1  SCK GP10 / MOSI GP11 / MISO GP12 / CS GP13
"""

import os
import time

import analogio
import board
import busio
import digitalio
import microcontroller
import storage

import adafruit_bmp280
import adafruit_dht
import adafruit_sdcard
import adafruit_ssd1306

PAUSA = 2  # segundos entre leituras (o DHT22 precisa de pelo menos 2 s)
PASTA_SD = "/sd"
CABECALHO = (
    "uptime_s,data_hora,bmp_temp_c,pressao_hpa,altitude_m,"
    "dht_temp_c,umidade_pct,indice_calor_c,luz_pct,cpu_temp_c"
)

# ==========================================
# HARDWARE
# ==========================================

# Barramentos I2C independentes
i2c_bmp = busio.I2C(scl=board.GP15, sda=board.GP14)
i2c_oled = busio.I2C(scl=board.GP9, sda=board.GP8)

# Sensores
bmp280 = adafruit_bmp280.Adafruit_BMP280_I2C(i2c_bmp, address=0x76)
bmp280.sea_level_pressure = 1013.25
bmp280.mode = adafruit_bmp280.MODE_NORMAL
bmp280.standby_period = adafruit_bmp280.STANDBY_TC_500
bmp280.iir_filter = adafruit_bmp280.IIR_FILTER_X16
bmp280.overscan_pressure = adafruit_bmp280.OVERSCAN_X16
bmp280.overscan_temperature = adafruit_bmp280.OVERSCAN_X2

dht22 = adafruit_dht.DHT22(board.GP16)
ldr = analogio.AnalogIn(board.A0)

# Display OLED 128x64 (16 colunas x 7 linhas com a fonte 5x8)
oled = adafruit_ssd1306.SSD1306_I2C(128, 64, i2c_oled, addr=0x3C)

# Cartão SD
spi = busio.SPI(board.GP10, MOSI=board.GP11, MISO=board.GP12)
cs = digitalio.DigitalInOut(board.GP13)


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================

def mensagem(*linhas):
    """Mostra até 7 linhas curtas no OLED."""
    oled.fill(0)
    for i, linha in enumerate(linhas[:7]):
        oled.text(str(linha)[:16], 0, i * 9, 1)
    oled.show()


def data_hora():
    t = time.localtime()
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
        t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec
    )


def montar_sd():
    """Tenta montar o cartão até conseguir, avisando no OLED."""
    tentativa = 0
    while True:
        tentativa += 1
        try:
            sdcard = adafruit_sdcard.SDCard(spi, cs)
            storage.mount(storage.VfsFat(sdcard), PASTA_SD)
            return
        except Exception as e:
            print(f"[{time.monotonic():.0f}] Erro ao montar o SD: {e}")
            mensagem("Cartao SD", "nao encontrado", f"tentativa {tentativa}")
            time.sleep(2)


def proximo_arquivo():
    """Um arquivo novo a cada ligação: dados_001.csv, dados_002.csv...

    Sem RTC o relógio do Pico volta a 2000-01-01 a cada boot, então o
    nome não usa a data, para não misturar sessões no mesmo arquivo.
    """
    numeros = [
        int(nome[6:9])
        for nome in os.listdir(PASTA_SD)
        if nome.startswith("dados_") and nome.endswith(".csv") and nome[6:9].isdigit()
    ]
    proximo = (max(numeros) if numeros else 0) + 1
    nome = "{}/dados_{:03d}.csv".format(PASTA_SD, proximo)
    with open(nome, "w") as f:
        print(CABECALHO, file=f)
    return nome


def indice_de_calor(temp_c, umidade):
    """Heat index da NOAA (fórmula simples + Rothfusz com ajustes), em °C."""
    if temp_c is None or umidade is None:
        return None
    t = temp_c * 9 / 5 + 32
    hi = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + umidade * 0.094)
    if (hi + t) / 2 >= 80:
        hi = (
            -42.379 + 2.04901523 * t + 10.14333127 * umidade
            - 0.22475541 * t * umidade - 0.00683783 * t * t
            - 0.05481717 * umidade * umidade
            + 0.00122874 * t * t * umidade
            + 0.00085282 * t * umidade * umidade
            - 0.00000199 * t * t * umidade * umidade
        )
        if umidade < 13 and 80 <= t <= 112:
            hi -= ((13 - umidade) / 4) * ((17 - abs(t - 95)) / 17) ** 0.5
        elif umidade > 85 and 80 <= t <= 87:
            hi += ((umidade - 85) / 10) * ((87 - t) / 5)
    return (hi - 32) * 5 / 9


def ler_dht():
    """O DHT22 falha com frequência; nesse caso devolve (None, None)."""
    try:
        return dht22.temperature, dht22.humidity
    except RuntimeError as e:
        print(f"[{time.monotonic():.0f}] DHT22: {e}")
        return None, None


def fmt(valor, casas=1):
    return "" if valor is None else ("%." + str(casas) + "f") % valor


def atualizar_display(l, arquivo):
    def num(v, unidade):
        return "---" if v is None else "{:.0f}{}".format(v, unidade)

    mensagem(
        "{} {}".format(data_hora()[11:], arquivo[-7:-4]),
        "Temp:{}|{}".format(num(l["bmp_temp"], "C"), num(l["dht_temp"], "C")),
        "Pres: " + num(l["pressao"], " hPa"),
        "Alti: " + num(l["altitude"], " m"),
        "Umid: " + num(l["umidade"], " %"),
        "HeIn: " + num(l["indice_calor"], " C"),
        "Luz : " + num(l["luz"], " %"),
    )


# ==========================================
# INÍCIO
# ==========================================

mensagem("Datalogger", "montando SD...")
montar_sd()
arquivo = proximo_arquivo()
print(f"Gravando em {arquivo}")

while True:
    try:
        dht_temp, umidade = ler_dht()
        leitura = {
            "bmp_temp": bmp280.temperature,
            "pressao": bmp280.pressure,
            "altitude": bmp280.altitude,
            "dht_temp": dht_temp,
            "umidade": umidade,
            "indice_calor": indice_de_calor(dht_temp, umidade),
            "luz": ldr.value / 65535 * 100,
            "cpu_temp": microcontroller.cpu.temperature,
        }

        atualizar_display(leitura, arquivo)

        linha = ",".join((
            "{:.0f}".format(time.monotonic()),
            data_hora(),
            fmt(leitura["bmp_temp"]),
            fmt(leitura["pressao"]),
            fmt(leitura["altitude"]),
            fmt(leitura["dht_temp"]),
            fmt(leitura["umidade"]),
            fmt(leitura["indice_calor"]),
            fmt(leitura["luz"], 0),
            fmt(leitura["cpu_temp"]),
        ))
        # Abrir e fechar a cada linha: se faltar energia, perde-se no máximo uma leitura
        with open(arquivo, "a") as f:
            print(linha, file=f)

    except OSError as e:
        # Cartão removido ou com falha: avisa e tenta montar de novo
        print(f"[{time.monotonic():.0f}] Erro no SD: {e}")
        mensagem("Erro no SD:", str(e), "remontando...")
        try:
            storage.umount(PASTA_SD)
        except OSError:
            pass
        montar_sd()
        arquivo = proximo_arquivo()

    except Exception as e:
        print(f"[{time.monotonic():.0f}] {e.__class__.__name__}: {e}")
        mensagem("Erro:", e.__class__.__name__, str(e)[:16], str(e)[16:32])

    time.sleep(PAUSA)
