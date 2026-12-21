"""Conversor de divisas CLI (EUR, COP, USD) usando solo la librería estándar."""

import argparse
import json
import math
import sys
import urllib.error
import urllib.request

MONEDAS_ADMITIDAS = ("EUR", "COP", "USD")
URL_BASE_API = "https://open.er-api.com/v6/latest/{moneda_origen}"
TIMEOUT_SEGUNDOS = 10


def _normalizar_moneda(moneda, etiqueta):
    """Valida y normaliza un código de moneda admitido."""
    if not isinstance(moneda, str):
        lista_monedas = ", ".join(MONEDAS_ADMITIDAS)
        raise ValueError(
            f"La moneda de {etiqueta} debe ser texto. "
            f"Monedas admitidas: {lista_monedas}."
        )

    codigo = moneda.strip().upper()
    if codigo not in MONEDAS_ADMITIDAS:
        lista_monedas = ", ".join(MONEDAS_ADMITIDAS)
        raise ValueError(
            f"Moneda de {etiqueta} no admitida: '{moneda}'. "
            f"Monedas admitidas: {lista_monedas}."
        )
    return codigo


def validar_entrada(monto, origen, destino):
    """Valida monto positivo y monedas admitidas, devolviendo valores normalizados."""
    if isinstance(monto, bool):
        raise ValueError("El monto debe ser un valor numérico válido.")

    try:
        monto_numerico = float(monto)
    except (TypeError, ValueError) as error:
        raise ValueError("El monto debe ser un valor numérico válido.") from error

    if not math.isfinite(monto_numerico) or monto_numerico <= 0:
        raise ValueError("El monto debe ser un número mayor que 0.")

    origen_normalizado = _normalizar_moneda(origen, "origen")
    destino_normalizado = _normalizar_moneda(destino, "destino")
    return monto_numerico, origen_normalizado, destino_normalizado


def obtener_tasas(moneda_origen):
    """Consulta tasas en vivo desde open.er-api.com y devuelve el diccionario rates."""
    origen_normalizado = _normalizar_moneda(moneda_origen, "origen")
    url = URL_BASE_API.format(moneda_origen=origen_normalizado)

    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            cuerpo = respuesta.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"Error HTTP al consultar tasas de cambio (código {error.code})."
        ) from error
    except TimeoutError as error:
        raise RuntimeError(
            "Tiempo de espera agotado al consultar las tasas de cambio."
        ) from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise RuntimeError(
                "Tiempo de espera agotado al consultar las tasas de cambio."
            ) from error
        raise RuntimeError(
            f"Error de red al consultar las tasas de cambio: {error.reason}."
        ) from error
    except UnicodeDecodeError as error:
        raise RuntimeError(
            "La respuesta de la API contiene texto con codificación inválida."
        ) from error

    try:
        datos = json.loads(cuerpo)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "La respuesta de la API no contiene un JSON válido."
        ) from error

    if not isinstance(datos, dict):
        raise RuntimeError("La respuesta de la API no tiene el formato esperado.")

    if datos.get("result") != "success":
        detalle_error = datos.get("error-type")
        if detalle_error:
            raise RuntimeError(
                f"La API no devolvió una respuesta exitosa: {detalle_error}."
            )
        raise RuntimeError("La API no devolvió una respuesta exitosa.")

    tasas = datos.get("rates")
    if not isinstance(tasas, dict):
        raise RuntimeError(
            "La respuesta de la API no contiene un diccionario válido de tasas."
        )

    return tasas


def convertir(monto, origen, destino, tasas):
    """Calcula el monto convertido usando el diccionario de tasas proporcionado."""
    monto_valido, _, destino_valido = validar_entrada(monto, origen, destino)

    if not isinstance(tasas, dict) or destino_valido not in tasas:
        raise ValueError(
            f"No se encontró tasa de cambio para la moneda destino '{destino_valido}'."
        )

    tasa = tasas[destino_valido]
    if isinstance(tasa, bool) or not isinstance(tasa, (int, float)):
        raise ValueError(
            f"La tasa de cambio para '{destino_valido}' no es un valor numérico válido."
        )

    tasa_numerica = float(tasa)
    if not math.isfinite(tasa_numerica) or tasa_numerica <= 0:
        raise ValueError(
            f"La tasa de cambio para '{destino_valido}' debe ser mayor que 0."
        )

    return monto_valido * tasa_numerica


def construir_parser():
    """Construye el parser de argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Conversor de divisas CLI (EUR, COP, USD)."
    )
    parser.add_argument("monto", help="Monto a convertir (debe ser mayor que 0).")
    parser.add_argument("origen", help="Moneda de origen (EUR, COP o USD).")
    parser.add_argument("destino", help="Moneda de destino (EUR, COP o USD).")
    return parser


def formatear_resultado(monto, origen, destino, tasa, resultado):
    """Formatea la salida legible de la conversión."""
    tasa_texto = f"{tasa:,.6f}" if tasa < 1 else f"{tasa:,.4f}"
    return (
        f"Monto origen: {monto:,.2f} {origen}\n"
        f"Tasa aplicada: 1 {origen} = {tasa_texto} {destino}\n"
        f"Resultado: {resultado:,.2f} {destino}"
    )


def main(argumentos=None):
    """Punto de entrada principal de la herramienta CLI."""
    parser = construir_parser()
    opciones = parser.parse_args(argumentos)

    try:
        monto, origen, destino = validar_entrada(
            opciones.monto, opciones.origen, opciones.destino
        )
        tasas = obtener_tasas(origen)
        resultado = convertir(monto, origen, destino, tasas)
        tasa_aplicada = float(tasas[destino])
    except (ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(formatear_resultado(monto, origen, destino, tasa_aplicada, resultado))
    return 0


if __name__ == "__main__":
    sys.exit(main())
