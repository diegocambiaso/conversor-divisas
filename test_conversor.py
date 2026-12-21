"""Pruebas unitarias para conversor.py sin dependencia de internet."""

import io
import json
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

import conversor


def crear_respuesta_mock(cuerpo_bytes):
    """Crea un mock compatible con context manager para urllib.request.urlopen."""
    respuesta = MagicMock()
    respuesta.read.return_value = cuerpo_bytes
    respuesta.__enter__.return_value = respuesta
    respuesta.__exit__.return_value = False
    return respuesta


class TestValidarEntrada(unittest.TestCase):
    def test_entrada_valida_mayusculas(self):
        self.assertEqual(
            conversor.validar_entrada(100, "EUR", "COP"),
            (100.0, "EUR", "COP"),
        )
        self.assertEqual(
            conversor.validar_entrada("50.5", "USD", "EUR"),
            (50.5, "USD", "EUR"),
        )

    def test_entrada_valida_minusculas_y_espacios(self):
        self.assertEqual(
            conversor.validar_entrada(100, "eur", "cop"),
            (100.0, "EUR", "COP"),
        )
        self.assertEqual(
            conversor.validar_entrada(20, " usd ", " eur "),
            (20.0, "USD", "EUR"),
        )

    def test_monto_cero(self):
        with self.assertRaisesRegex(ValueError, "mayor que 0"):
            conversor.validar_entrada(0, "EUR", "COP")

    def test_monto_negativo(self):
        with self.assertRaisesRegex(ValueError, "mayor que 0"):
            conversor.validar_entrada(-25, "EUR", "USD")

    def test_monto_no_numerico_o_no_finito(self):
        for valor in ("abc", True, None, float("nan"), float("inf")):
            with self.subTest(valor=valor):
                with self.assertRaises(ValueError):
                    conversor.validar_entrada(valor, "EUR", "COP")

    def test_moneda_origen_no_admitida(self):
        with self.assertRaisesRegex(ValueError, "GBP"):
            conversor.validar_entrada(100, "GBP", "COP")

    def test_moneda_destino_no_admitida(self):
        with self.assertRaisesRegex(ValueError, "MXN"):
            conversor.validar_entrada(100, "EUR", "MXN")


class TestConvertir(unittest.TestCase):
    def test_calculo_conversion_exacto(self):
        tasas = {"EUR": 1.0, "COP": 4500.5, "USD": 1.1}
        resultado = conversor.convertir(100, "EUR", "COP", tasas)
        self.assertAlmostEqual(resultado, 450050.0)

    def test_conversion_con_monedas_en_minusculas(self):
        tasas = {"COP": 4200.25}
        resultado = conversor.convertir(10, "eur", "cop", tasas)
        self.assertAlmostEqual(resultado, 42002.5)

    def test_error_si_falta_tasa_destino(self):
        with self.assertRaisesRegex(ValueError, "USD"):
            conversor.convertir(100, "EUR", "USD", {"COP": 4500.0})


class TestObtenerTasas(unittest.TestCase):
    @patch("conversor.urllib.request.urlopen")
    def test_respuesta_json_valida(self, mock_urlopen):
        carga = {
            "result": "success",
            "rates": {"EUR": 1.0, "COP": 4500.5, "USD": 1.08},
        }
        mock_urlopen.return_value = crear_respuesta_mock(
            json.dumps(carga).encode("utf-8")
        )

        tasas = conversor.obtener_tasas("eur")

        self.assertEqual(tasas, carga["rates"])
        mock_urlopen.assert_called_once_with(
            "https://open.er-api.com/v6/latest/EUR",
            timeout=10,
        )

    @patch("conversor.urllib.request.urlopen")
    def test_error_de_red(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError("sin conexión")

        with self.assertRaisesRegex(RuntimeError, "Error de red"):
            conversor.obtener_tasas("EUR")

    @patch("conversor.urllib.request.urlopen")
    def test_timeout_directo(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("tiempo agotado")

        with self.assertRaisesRegex(RuntimeError, "Tiempo de espera agotado"):
            conversor.obtener_tasas("EUR")

    @patch("conversor.urllib.request.urlopen")
    def test_timeout_en_url_error(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.URLError(TimeoutError())

        with self.assertRaisesRegex(RuntimeError, "Tiempo de espera agotado"):
            conversor.obtener_tasas("EUR")

    @patch("conversor.urllib.request.urlopen")
    def test_error_http(self, mock_urlopen):
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://open.er-api.com/v6/latest/EUR",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=None,
        )

        with self.assertRaisesRegex(RuntimeError, "503"):
            conversor.obtener_tasas("EUR")

    @patch("conversor.urllib.request.urlopen")
    def test_json_invalido(self, mock_urlopen):
        mock_urlopen.return_value = crear_respuesta_mock(b"{json invalido")

        with self.assertRaisesRegex(RuntimeError, "JSON válido"):
            conversor.obtener_tasas("EUR")

    @patch("conversor.urllib.request.urlopen")
    def test_respuesta_api_no_exitosa(self, mock_urlopen):
        carga = {"result": "error", "error-type": "unsupported-code"}
        mock_urlopen.return_value = crear_respuesta_mock(
            json.dumps(carga).encode("utf-8")
        )

        with self.assertRaisesRegex(RuntimeError, "unsupported-code"):
            conversor.obtener_tasas("EUR")


class TestCli(unittest.TestCase):
    @patch("conversor.obtener_tasas", return_value={"COP": 4500.5, "USD": 1.1})
    def test_cli_conversion_valida(self, mock_obtener_tasas):
        salida = io.StringIO()
        with patch("sys.stdout", salida):
            codigo = conversor.main(["100", "EUR", "COP"])

        self.assertEqual(codigo, 0)
        mock_obtener_tasas.assert_called_once_with("EUR")
        texto = salida.getvalue()
        self.assertIn("Monto origen: 100.00 EUR", texto)
        self.assertIn("Tasa aplicada: 1 EUR = 4,500.5000 COP", texto)
        self.assertIn("Resultado: 450,050.00 COP", texto)

    def test_cli_monto_negativo_devuelve_error(self):
        errores = io.StringIO()
        with patch("sys.stderr", errores):
            codigo = conversor.main(["-10", "EUR", "COP"])

        self.assertEqual(codigo, 1)
        self.assertIn("mayor que 0", errores.getvalue())


if __name__ == "__main__":
    unittest.main()
